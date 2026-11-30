# -*- coding: utf-8 -*-
"""fit_iou：剪影归一化对齐后算 IoU + 高度分位的宽度剖面（特征点）。

    py -3 tools/audit/fit_iou.py --render SIL.png --ref REF.jpg [--out cmp.png]

渲染图用 alpha（build_v2.py --silhouette 出 RGBA）；参考图按「与边框背景色的距离」取前景。
两边都裁到 bbox、按高度缩放到 H=600、底边与中线对齐，再算 IoU。
"""
from __future__ import annotations

import argparse
import sys

import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")
H = 600


def alpha_mask(path):
    a = np.asarray(Image.open(path).convert("RGBA"))
    return a[..., 3] > 128


def ref_mask(path, thr=28.0):
    a = np.asarray(Image.open(path).convert("RGB")).astype(np.float32)
    h, w = a.shape[:2]
    edge = np.concatenate([a[:4].reshape(-1, 3), a[-4:].reshape(-1, 3),
                           a[:, :4].reshape(-1, 3), a[:, -4:].reshape(-1, 3)])
    bg = np.median(edge, axis=0)
    dist = np.sqrt(((a - bg) ** 2).sum(2))
    return dist > thr


def crop(m):
    ys, xs = np.where(m)
    if len(xs) == 0:
        raise SystemExit("空掩膜")
    return m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def norm(m):
    c = crop(m)
    h, w = c.shape
    nw = max(1, int(round(w * H / h)))
    img = Image.fromarray((c * 255).astype(np.uint8)).resize((nw, H), Image.NEAREST)
    return np.asarray(img) > 127


def place(m, W):
    out = np.zeros((H, W), bool)
    x0 = (W - m.shape[1]) // 2
    out[:, x0:x0 + m.shape[1]] = m
    return out


def profile(m, fracs=(0.10, 0.25, 0.40, 0.55, 0.70, 0.85)):
    h, w = m.shape
    rows = []
    for f in fracs:
        y = min(h - 1, int((1 - f) * h))
        xs = np.where(m[y])[0]
        rows.append((f, (xs.max() - xs.min() + 1) / h if len(xs) else 0.0))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--render", required=True)
    ap.add_argument("--ref", required=True)
    ap.add_argument("--thr", type=float, default=28.0)
    ap.add_argument("--ref-mask", help="手工描的剪影 PNG（白=人），优先于自动分割")
    args = ap.parse_args()
    mr = norm(alpha_mask(args.render))
    if args.ref_mask:
        mf = norm(np.asarray(Image.open(args.ref_mask).convert("L")) > 127)
    else:
        mf = norm(ref_mask(args.ref, args.thr))
    W = max(mr.shape[1], mf.shape[1]) + 20
    R, F = place(mr, W), place(mf, W)
    inter = (R & F).sum()
    union = (R | F).sum()
    iou = inter / max(1, union)
    print(f"render 前景 {R.sum()} px  参考前景 {F.sum()} px")
    print(f"轮廓 IoU = {iou:.4f}  {'PASS' if iou >= 0.90 else 'FAIL'}（门槛 0.90）")
    pr, pf = profile(R), profile(F)
    print(f"{'高度分位':>8}{'渲染宽/高':>10}{'参考宽/高':>10}{'差':>8}")
    bad = 0
    for (f, a), (_, b) in zip(pr, pf):
        d = a - b
        bad += 0 if abs(d) <= 0.02 else 1
        print(f"{f:>8.2f}{a:>10.3f}{b:>10.3f}{d:>8.3f}{'' if abs(d) <= 0.02 else '  >2%'}")
    print(f"宽度特征点超 2%：{bad} / {len(pr)}")
    return 0 if iou >= 0.90 and bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
