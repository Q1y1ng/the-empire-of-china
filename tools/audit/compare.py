# -*- coding: utf-8 -*-
"""参考图 vs 渲染图：同尺度对齐、并排出图，把「像不像」变成数字。

为什么要有这一层（2026-11-29）
--------------------------------
肩章那 6 轮翻车（搓绳→平贴→扁织带→两枝月桂→环贴星→手绘重做）里，
每一轮 agent 都说「改好了」，作者一看还是不对。原因不是谁不认真，是
**没有可对齐的比较**：参考图 156×384、成图 1920×1267，尺度不同、背景不同、
板在画面里的位置不同，人只能整体「感觉像不像」。

这个工具做三件事：
  ① 两张图各自找到「板」的外轮廓（背景色估计 + 前景掩膜 + 分段）；
  ② 按**板宽**归一到同一像素尺度，居中并排；
  ③ 把两张图的亮部叠成一张（参考=红、渲染=青、重合=白），并报一串数字。

判据不是「像不像」，而是：板的长宽比差多少、星心偏了几像素、亮部 IoU 多少。

用法
----
    py -3 tools/audit/compare.py \\
        --ref    tools/insignia/refs/帅官三等·真品参考.jpg \\
        --render "docs/assets/军衔肩章(2026)·帅官三等·正投.png" \\
        --panel 2 --board-mm 52,110 \\
        --out "$TEMP/insignia/cmp.png"

    --panel 2      渲染图里第 3 块板（三联图用；-1=自动选宽高比最接近参考的）
    --board-mm     板的设计尺寸（宽,高），给了才把像素换算成 mm 并报「设计 vs 实测」
    --ref-box / --render-box   手动指定外框 x0,y0,x1,y1，覆盖自动检测

退出码：0 正常；2 输入/检测失败。
"""
from __future__ import annotations

import argparse
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

try:  # MSYS 控制台是 cp936，不重配会乱码
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


# ---------------------------------------------------------------- 基础图像处理
def load_rgb(path: str) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB")).astype(np.float32)


def bg_color(a: np.ndarray) -> np.ndarray:
    """取四角的中位色当背景（参考图是浅灰白、渲染图是近黑球面渐变）。"""
    h, w, _ = a.shape
    k = max(2, min(h, w) // 32)
    corners = np.concatenate([
        a[:k, :k].reshape(-1, 3), a[:k, -k:].reshape(-1, 3),
        a[-k:, :k].reshape(-1, 3), a[-k:, -k:].reshape(-1, 3),
    ])
    return np.median(corners, axis=0)


def fg_mask(a: np.ndarray, tol: float = 30.0) -> np.ndarray:
    """与背景色任一通道差超过 tol 的像素 = 前景。

    注意：黑板面和黑背景在渲染图里本来就接近，所以掩膜主要落在金/银/滚条上。
    两张图都有这个偏差，且方向一致（都偏小），用来比「相对尺度」是安全的；
    真要比到毫米，得让构建端输出板框（manifest），那是下一步。
    """
    d = np.abs(a - bg_color(a)).max(axis=2)
    return d > tol


def _smooth(v: np.ndarray, k: int = 5) -> np.ndarray:
    if k <= 1 or v.size < k:
        return v
    ker = np.ones(k, dtype=np.float32) / k
    return np.convolve(v.astype(np.float32), ker, mode="same")


def runs(profile: np.ndarray, thr: float):
    """一维剖面上超过阈值的连续段。"""
    on = profile > thr
    segs, s = [], None
    for i, b in enumerate(on):
        if b and s is None:
            s = i
        elif not b and s is not None:
            segs.append((s, i))
            s = None
    if s is not None:
        segs.append((s, len(on)))
    return segs


def _dilate(v: np.ndarray, k: int) -> np.ndarray:
    """一维滑动最大值：把「杠与杠之间的暗槽」填平，同时保留板与板之间的大间隙。"""
    if k <= 1:
        return v
    p = k // 2
    vp = np.pad(v.astype(np.float32), p, mode="edge")
    return np.lib.stride_tricks.sliding_window_view(vp, 2 * p + 1).max(axis=1)


def detect_boards(a: np.ndarray, tol: float = 30.0, mode: str = "auto"):
    """返回若干块候选板的 (x0,y0,x1,y1)，按 x 从左到右。

    mode:
      diff  背景差分（浅底、彩色底都行）
      dark  浅底找暗区（参考图的浅灰白背景 + 黑板，这条比差分准）
      auto  按背景亮度自动选：背景亮 → dark，否则 diff
    """
    if mode == "auto":
        bg = float(bg_color(a).mean())
        mode = "dark" if bg > 128 else "diff"
    if mode == "dark":
        g = a.mean(axis=2)
        m = g < float(bg_color(a).mean()) * 0.40
    else:
        m = fg_mask(a, tol)
    h, w = m.shape
    cols = _smooth(m.sum(axis=0))
    if cols.max() <= 0:
        return [], m
    # 阈值取「占满一列/一行的比例」，而不是「相对峰值」——
    # 相对峰值会让背景残影也过线（参考图那圈浅灰边曾被框进来，亮部 IoU 掉到 0.06）
    thr_c = max(cols.max() * 0.15, h * 0.12)
    # 渲染图（黑背景）里板内是「金杠—黑缎—金杠」交替，直接按低谷切会把一块板切成 8 段；
    # 先按板宽量级做膨胀填槽。参考图是整块暗区，不需要这一步。
    cols_r = _dilate(cols, max(5, int(w * 0.032))) if mode == "diff" else cols
    segs = runs(cols_r, thr_c)
    out = []
    for x0, x1 in segs:
        if x1 - x0 < w * 0.06:          # 太窄，不是板
            continue
        sub = m[:, x0:x1]
        rows = _smooth(sub.sum(axis=1))
        ys = np.where(rows > max(1.0, (x1 - x0) * 0.15))[0]
        if ys.size < h * 0.25:          # 太矮，不是板
            continue
        out.append((int(x0), int(ys.min()), int(x1), int(ys.max()) + 1))
    return out, m


def refine_box(a: np.ndarray, box, board_mm: str, px_per_mm: float):
    """用「段中心 + 设计尺寸 × px/mm」重建精确框。

    Blender 正投下板宽严格 = 设计宽 × px/mm，段的中心又关于板轴对称（金银元素
    左右对称），所以这两个量就够定框，不依赖掩膜是否吃到黑边。
    """
    if not board_mm or px_per_mm <= 0:
        return box
    bw, bh = (float(v) for v in board_mm.split(","))
    x0, y0, x1, y1 = box
    cx = (x0 + x1) / 2.0
    hw = bw * px_per_mm / 2.0
    hh = bh * px_per_mm / 2.0
    # 垂直中心：优先沿用检测到的中心（板在山形头下大致对称）
    cy = (y0 + y1) / 2.0
    return (int(round(cx - hw)), int(round(cy - hh)),
            int(round(cx + hw)), int(round(cy + hh)))


def crop_box(a: np.ndarray, box) -> np.ndarray:
    x0, y0, x1, y1 = box
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(a.shape[1], x1), min(a.shape[0], y1)
    return a[y0:y1, x0:x1]


def aspect(box) -> float:
    x0, y0, x1, y1 = box
    return (x1 - x0) / max(1, (y1 - y0))


# ---------------------------------------------------------------- 对齐与合成
def to_common(a: np.ndarray, box, target_w: int) -> tuple[np.ndarray, float, float]:
    """裁板并按板宽归一到 target_w 像素；返回 (图, 板宽px, 板高px)。"""
    sub = crop_box(a, box)
    h, w = sub.shape[:2]
    nh = max(1, int(round(h * target_w / w)))
    im = Image.fromarray(np.clip(sub, 0, 255).astype(np.uint8)).resize(
        (target_w, nh), Image.LANCZOS)
    return np.asarray(im).astype(np.float32), float(w), float(h), nh


def to_fit(a: np.ndarray, box, W: int, H: int) -> np.ndarray:
    """裁板后**强制**拉到 W×H（忽略真实比例）。

    用途：宽高比已经由 aspect 单独报，这里只回答「元素在板内的相对位置对不对」。
    不这样做的话，两图比例一差，垂直方向必然错位，IoU 会被拖到无意义。
    """
    sub = crop_box(a, box)
    im = Image.fromarray(np.clip(sub, 0, 255).astype(np.uint8)).resize(
        (W, H), Image.LANCZOS)
    return np.asarray(im).astype(np.float32)


def bright(a: np.ndarray, q: float = 90.0) -> np.ndarray:
    """亮部掩膜：按本图亮度分位，避免两张图曝光不同导致阈值失真。"""
    lum = a.max(axis=2)
    if lum.size == 0:
        return np.zeros(a.shape[:2], bool)
    return lum >= np.percentile(lum, q)


def overlay(ref: np.ndarray, ren: np.ndarray) -> tuple[np.ndarray, float]:
    """红=参考亮部，青=渲染亮部，白=重合。返回 (叠合图, 亮部IoU)。"""
    h = max(ref.shape[0], ren.shape[0])
    w = max(ref.shape[1], ren.shape[1])
    canvas = np.zeros((h, w, 3), np.float32)

    def put(img, chans):
        ih, iw = img.shape[:2]
        y0 = (h - ih) // 2
        x0 = (w - iw) // 2
        bm = bright(img)
        full = np.zeros((h, w), bool)
        full[y0:y0 + ih, x0:x0 + iw] = bm
        for c in chans:
            canvas[..., c] = np.maximum(canvas[..., c], full * 255.0)

    put(ref, (0,))       # 参考 → 红
    put(ren, (1, 2))     # 渲染 → 青

    br, bn = bright(ref), bright(ren)
    H = max(br.shape[0], bn.shape[0])
    W = max(br.shape[1], bn.shape[1])
    A = np.zeros((H, W), bool)
    B = np.zeros((H, W), bool)
    A[( H - br.shape[0]) // 2:(H - br.shape[0]) // 2 + br.shape[0],
      ( W - br.shape[1]) // 2:(W - br.shape[1]) // 2 + br.shape[1]] = br
    B[( H - bn.shape[0]) // 2:(H - bn.shape[0]) // 2 + bn.shape[0],
      ( W - bn.shape[1]) // 2:(W - bn.shape[1]) // 2 + bn.shape[1]] = bn
    inter = (A & B).sum()
    union = (A | B).sum()
    return canvas, (inter / union if union else 0.0)


def peaks(prof: np.ndarray, n: int = 6, min_gap_frac: float = 0.04,
          thr: float = 0.30):
    """一维剖面的局部峰位置（间隔不少于 min_gap_frac，按高度取前 n）。"""
    L = int(prof.size)
    if L == 0 or prof.max() <= 0:
        return []
    p = prof / prof.max()
    order = np.argsort(p)[::-1]
    gap = max(1, int(L * min_gap_frac))
    out = []
    for i in order:
        if p[i] < thr or len(out) >= n:
            break
        if all(abs(int(i) - j) >= gap for j in out):
            out.append(int(i))
    # 板框边缘常有一条伪峰（描边/压缩），掐掉
    return sorted(i for i in out if 0.01 * L < i < 0.99 * L)


def describe(img: np.ndarray, name: str) -> dict:
    """亮元素在板内的分布：列峰 = 「竖杠在哪」，行质心 = 「主体偏上还是偏下」。"""
    lum = img.max(axis=2).astype(np.float32)
    if lum.max() <= 0:
        return {}
    colp = lum.sum(axis=0)
    H, W = lum.shape
    ps = peaks(colp, n=6, min_gap_frac=0.05)
    pos = " / ".join(f"{i / W * 100:.1f}%" for i in ps) if ps else "—"
    wsum = lum.sum()
    cy = (lum * np.arange(H)[:, None]).sum() / wsum / H * 100 if wsum else 0
    cx = (lum * np.arange(W)[None, :]).sum() / wsum / W * 100 if wsum else 0
    print(f"  {name}亮部列峰  {pos}")
    print(f"  {name}亮部质心  x={cx:.1f}%  y={cy:.1f}%")
    return {"peaks": ps, "W": W, "cx": cx, "cy": cy}


def peak_delta(ref: dict, ren: dict) -> str:
    """两组列峰逐对相减（渲染 − 参考）。数量不等时按最近邻配对。"""
    pr, pn = ref.get("peaks", []), ren.get("peaks", [])
    if not pr or not pn:
        return "—"
    Wr, Wn = ref["W"], ren["W"]
    if len(pr) != len(pn):
        return f"峰数不等（{len(pr)} vs {len(pn)}），不配对——先看两组列峰"
    ds = [(b / Wn - a / Wr) * 100 for a, b in zip(pr, pn)]
    return "  ".join(f"{d:+.1f}%" for d in ds)


def label(img: np.ndarray, text: str) -> np.ndarray:
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 8 * len(text) + 8, 16], fill=(0, 0, 0))
    d.text((4, 3), text, fill=(255, 255, 255))
    return np.asarray(im).astype(np.float32)


def hstack(imgs, gap: int = 12):
    h = max(i.shape[0] for i in imgs)
    w = sum(i.shape[1] for i in imgs) + gap * (len(imgs) - 1)
    out = np.zeros((h, w, 3), np.float32) + 24
    x = 0
    for im in imgs:
        y = (h - im.shape[0]) // 2
        out[y:y + im.shape[0], x:x + im.shape[1]] = im
        x += im.shape[1] + gap
    return out


def pad_width(img: np.ndarray, W: int, bg: int = 24) -> np.ndarray:
    """把一行补宽到 W（居中），这样上下两行才能 vstack。"""
    h, w = img.shape[:2]
    if w >= W:
        return img
    out = np.zeros((h, W, 3), np.float32) + bg
    x = (W - w) // 2
    out[:, x:x + w] = img
    return out


# ---------------------------------------------------------------- 主流程
def main() -> int:
    ap = argparse.ArgumentParser(description="参考图 vs 渲染图：同尺度对齐 + 并排 + 叠合")
    ap.add_argument("--ref", required=True)
    ap.add_argument("--render", required=True)
    ap.add_argument("--panel", type=int, default=-1,
                    help="渲染图取第几块板（0 起）；-1=自动选宽高比最接近参考的")
    ap.add_argument("--ref-box", default="", help="手动外框 x0,y0,x1,y1")
    ap.add_argument("--render-box", default="", help="手动外框 x0,y0,x1,y1")
    ap.add_argument("--board-mm", default="", help="设计尺寸 宽,高（mm）")
    ap.add_argument("--px-per-mm", type=float, default=0.0,
                    help="渲染图像素/毫米（Blender 正投 = res_x / ortho_scale_mm；"
                         "例：1920 / 235 = 8.1702）。给了就用它重建精确板框")
    ap.add_argument("--tol", type=float, default=30.0, help="前景阈值（默认 30）")
    ap.add_argument("--width", type=int, default=560, help="对齐后板宽像素")
    ap.add_argument("--out", default="", help="输出 png（默认 $TEMP/compare.png）")
    args = ap.parse_args()

    for p in (args.ref, args.render):
        if not os.path.exists(p):
            print(f"找不到文件：{p}", file=sys.stderr)
            return 2

    ref_a = load_rgb(args.ref)
    ren_a = load_rgb(args.render)

    # ① 参考图（单块板）
    if args.ref_box:
        ref_box = tuple(int(v) for v in args.ref_box.split(","))
    else:
        cands, _ = detect_boards(ref_a, args.tol, mode="auto")
        if not cands:
            print("参考图里没检测到板，请用 --ref-box 手动给外框", file=sys.stderr)
            return 2
        ref_box = max(cands, key=lambda b: (b[2] - b[0]) * (b[3] - b[1]))

    # ② 渲染图（可能三联）
    if args.render_box:
        ren_box = tuple(int(v) for v in args.render_box.split(","))
        panel_note = "手动"
    else:
        cands, _ = detect_boards(ren_a, args.tol, mode="auto")
        if not cands:
            print("渲染图里没检测到板，请用 --render-box 手动给外框", file=sys.stderr)
            return 2
        if args.panel >= 0:
            if args.panel >= len(cands):
                print(f"--panel {args.panel} 超范围（只找到 {len(cands)} 块）", file=sys.stderr)
                return 2
            ren_box = cands[args.panel]
            panel_note = str(args.panel)
        else:
            ar = aspect(ref_box)
            ren_box = min(cands, key=lambda b: abs(aspect(b) - ar))
            panel_note = str(cands.index(ren_box))
        # 正投下用「段中心 + 设计尺寸」重建，绕开「黑板 vs 黑背景」测窄的问题
        raw = ren_box
        ren_box = refine_box(ren_a, ren_box, args.board_mm, args.px_per_mm)
        if ren_box != raw and args.px_per_mm:
            print(f"[refine] 板框按 px/mm 重建：{raw[2]-raw[0]}px → {ren_box[2]-ren_box[0]}px 宽")

    # ③ 归一 + 并排
    ref_im, rw, rh, _ = to_common(ref_a, ref_box, args.width)
    ren_im, nw, nh, _ = to_common(ren_a, ren_box, args.width)

    # 叠合与 IoU 用「强制归一」：比例差已由 aspect 单独报，
    # 这里只问「元素在板内的相对位置对不对」。
    fit_h = int(args.width * 2.0)
    ref_f = to_fit(ref_a, ref_box, args.width, fit_h)
    ren_f = to_fit(ren_a, ren_box, args.width, fit_h)
    ov, iou = overlay(ref_f, ren_f)
    top = hstack([label(ref_im, "REF"), label(ren_im, "RENDER")])
    bot = pad_width(hstack([label(ov, "OVERLAY  ref=red / render=cyan")]), top.shape[1])
    out = np.vstack([top, bot])

    dest = args.out or os.path.join(os.environ.get("TEMP", "."), "compare.png")
    os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
    Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).save(dest)

    # ④ 数字
    ra, na = aspect(ref_box), aspect(ren_box)
    print("=" * 62)
    print(f"参考图  {os.path.basename(args.ref)}")
    print(f"  板框   x{ref_box[0]}..{ref_box[2]}  y{ref_box[1]}..{ref_box[3]}"
          f"   {ref_box[2]-ref_box[0]}×{ref_box[3]-ref_box[1]} px")
    print(f"  宽高比 {ra:.4f}  ({rw:.0f}×{rh:.0f})")
    print(f"渲染图  {os.path.basename(args.render)}  第 {panel_note} 块")
    print(f"  板框   x{ren_box[0]}..{ren_box[2]}  y{ren_box[1]}..{ren_box[3]}"
          f"   {ren_box[2]-ren_box[0]}×{ren_box[3]-ren_box[1]} px")
    print(f"  宽高比 {na:.4f}  ({nw:.0f}×{nh:.0f})")
    print("-" * 62)
    d = (na - ra) / ra * 100.0
    verdict = "PASS" if abs(d) <= 3.0 else "FAIL"
    print(f"宽高比差   {d:+.1f}%   [{verdict}]（门槛 ±3%）")

    if args.board_mm:
        bw, bh = (float(v) for v in args.board_mm.split(","))
        print(f"设计尺寸   {bw:.1f}×{bh:.1f} mm  → 宽高比 {bw/bh:.4f}")
        print(f"  参考图实测 {ra:.4f} → 若宽={bw} mm，则长应为 {bw/ra:.1f} mm"
              f"（{bw/ra - bh:+.1f} mm）")
        print(f"  渲染图实测 {na:.4f} → 若宽={bw} mm，则长应为 {bw/na:.1f} mm"
              f"（{bw/na - bh:+.1f} mm）")

    print(f"亮部 IoU   {iou:.3f}   [{'高' if iou > 0.75 else '中' if iou > 0.55 else '低'}]")
    if abs(d) > 3.0:
        print("  ⚠ 宽高比已 FAIL：IoU 会被比例差拖低，先修比例再看 IoU")
    print("【板内分布】两张图都按各自板框榨到同一框，百分比可直接对比")
    r_ref = describe(ref_f, "参考 ")
    r_ren = describe(ren_f, "渲染 ")
    print(f"  列峰配对差（渲染−参考）  {peak_delta(r_ref, r_ren)}")
    print(f"出图       {dest}")
    print("=" * 62)
    return 0


if __name__ == "__main__":
    sys.exit(main())
