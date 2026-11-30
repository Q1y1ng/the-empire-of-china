# -*- coding: utf-8 -*-
"""ref_spec：把「像不像」量成可判定的比例（板宽高比 / 三杠中心与宽 / 帅星宽 / 月桂外宽）。

用法：
    py -3 tools/audit/ref_spec.py --dump tools/insignia/refs/帅官三等·真品参考.jpg
    py -3 tools/audit/ref_spec.py --spec tools/insignia/ref_spec.json \\
        --image "docs/assets/军衔肩章(2026)·帅官三等·正投.png" --panel 2 \\
        --board-mm 52,129.6 --px-per-mm 6.857

亮部用 compare.bright()（板内取亮度高分位），不用金色阈值——参考图是照片、成图是
渲染，金色判据两边漂移大；亮度分位对两者一致。找板/裁切复用 compare.py，避免两套检测。
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def _load_compare():
    sp = importlib.util.spec_from_file_location("cmp", os.path.join(HERE, "compare.py"))
    mod = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(mod)
    return mod


CMP = _load_compare()


def _merge(rr, gap):
    if not rr:
        return []
    out = [list(rr[0])]
    for s, e in rr[1:]:
        if s - out[-1][1] <= gap:
            out[-1][1] = e
        else:
            out.append([s, e])
    return [tuple(x) for x in out]


def measure(path, panel=0, board_mm=None, px_per_mm=0.0, box_arg=None):
    a = CMP.load_rgb(path)
    if box_arg:
        box = tuple(int(v) for v in box_arg.split(","))
    else:
        boxes, _ = CMP.detect_boards(a)
        if not boxes:
            raise SystemExit("找不到板框: " + path)
        box = boxes[min(panel, len(boxes) - 1)]
        if board_mm and px_per_mm:
            box = CMP.refine_box(a, box, board_mm, px_per_mm)
    sub = CMP.crop_box(a, box)
    h, w = sub.shape[:2]
    g = CMP.bright(sub, 92.0)

    top = g[int(h * 0.06):int(h * 0.16)]
    rr = _merge(CMP.runs(top.mean(0).astype(np.float32), 0.30), max(1, int(w * 0.015)))
    bars = [( (s + e) * 0.5 / w * 100.0, (e - s + 1) / w * 100.0) for s, e in rr
            if 3.0 < (s + e) * 0.5 / w * 100.0 < 97.0]
    bars = sorted(bars)[:3]

    star_w = 0.0
    for y in range(int(h * 0.28), int(h * 0.72)):
        for s, e in CMP.runs(g[y].astype(np.float32), 0.5):
            star_w = max(star_w, (e - s + 1) / w * 100.0)

    band = g[int(h * 0.22):int(h * 0.80)]
    ys, xs = np.where(band)
    wreath_w = (xs.max() - xs.min() + 1) / w * 100.0 if len(xs) else 0.0
    return dict(aspect=round(w / h, 4),
                bars=[[round(c, 2), round(bw, 2)] for c, bw in bars],
                star_w=round(star_w, 2), wreath_w=round(wreath_w, 2),
                board_px=[w, h])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--image")
    ap.add_argument("--spec")
    ap.add_argument("--panel", type=int, default=0)
    ap.add_argument("--board-mm")
    ap.add_argument("--px-per-mm", type=float, default=0.0)
    ap.add_argument("--dump")
    ap.add_argument("--box")
    args = ap.parse_args()
    if args.dump:
        print(json.dumps(measure(args.dump, args.panel, args.board_mm, args.px_per_mm, args.box),
                         ensure_ascii=False, indent=1))
        return 0
    got = measure(args.image, args.panel, args.board_mm, args.px_per_mm, args.box)
    spec = json.load(open(args.spec, encoding="utf-8"))
    bad, rows = 0, []

    def chk(name, v, tgt, tol):
        nonlocal bad
        ok = abs(v - tgt) <= tol
        bad += 0 if ok else 1
        rows.append((name, v, tgt, tol, ok))

    chk("板宽高比", got["aspect"] * 100, spec["aspect"] * 100, spec.get("aspect_tol", 0.03) * 100)
    winfo = []
    for i, (c, bw) in enumerate(zip(spec["bar_centers"], spec["bar_widths"])):
        gc, gw = got["bars"][i] if i < len(got["bars"]) else (0.0, 0.0)
        chk(f"杠{i+1}中心%", gc, c[0], c[1])
        winfo.append((f"杠{i+1}宽%", gw, bw[0]))
    info = winfo + [("帅星宽%", got["star_w"], spec["star_w"][0]), ("月桂外宽%", got["wreath_w"], spec["wreath_w"][0])]
    print(f"{'项':<10}{'实测':>8}{'目标':>8}{'容差':>7}  判定")
    for n, v, t, tol, ok in rows:
        print(f"{n:<10}{v:>8.2f}{t:>8.2f}{tol:>7.2f}  {'PASS' if ok else 'FAIL'}")
    for n, v, t in info:
        print(f"{n:<10}{v:>8.2f}{t:>8.2f}   INFO")
    print(f"共 {len(rows)} 项判定，FAIL {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
