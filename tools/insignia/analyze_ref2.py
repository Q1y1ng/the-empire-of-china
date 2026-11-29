# -*- coding: utf-8 -*-
"""精测参考图：杠宽/杠距、星径、桂环径、板轮廓。
用法: python analyze_ref2.py <图>
"""
import sys
import numpy as np
from PIL import Image

src = sys.argv[1]
im = Image.open(src).convert("RGB")
W, H = im.size
a = np.asarray(im).astype(np.float32) / 255.0
r, g, b = a[..., 0], a[..., 1], a[..., 2]
lum = 0.299 * r + 0.587 * g + 0.114 * b
gold = np.clip(lum * (0.5 + 0.9 * (r - b)), 0, 1)
print(f"size {W}x{H}")

# ---------- 1. 精确杠边（避开星/桂/边缘反光） ----------
def edges(prof, lo, hi):
    th = (lo + hi) / 2
    on = prof > th
    segs, s = [], None
    for i, v in enumerate(on):
        if v and s is None: s = i
        elif not v and s is not None: segs.append((s, i - 1)); s = None
    if s is not None: segs.append((s, len(on) - 1))
    return [x for x in segs if x[1] - x[0] >= 4]

for label, y0, y1 in [("A", 22, 58), ("B", 60, 96), ("C", 320, 356)]:
    prof = gold[y0:y1].mean(axis=0)
    print(f"\n[{label}] y {y0}..{y1}: black~{np.percentile(prof,10):.3f} gold~{np.percentile(prof,92):.3f}")
    for s, e in edges(prof, np.percentile(prof, 10), np.percentile(prof, 92)):
        cx = (s + e) / 2
        print(f"   {s:3d}..{e:3d} w={e-s+1:3d} c={cx:6.1f}  c/W={cx/W*100:5.1f}%  w/W={(e-s+1)/W*100:4.1f}%")

# ---------- 2. 板轮廓（用黑底整体，含金） ----------
inner = lum[int(H*0.45):int(H*0.55)].mean(axis=0)
print(f"\nboard left edge: first x with lum>0.10 = {int(np.argmax(inner>0.10))}")
print(f"board right edge: last  x with lum>0.10 = {W-1-int(np.argmax(inner[::-1]>0.10))}")
colp = lum.mean(axis=1)
print(f"board top: first y lum>0.10 = {int(np.argmax(colp>0.10))}, bottom = {H-1-int(np.argmax(colp[::-1]>0.10))}")
# 山形头：逐行找左右边界
print("row edges (top 40 rows): y, xl, xr")
for y in range(0, 44, 4):
    row = lum[y]
    xs = np.where(row > 0.10)[0]
    if len(xs): print(f"   y={y:3d} xl={xs[0]:3d} xr={xs[-1]:3d} w={xs[-1]-xs[0]+1:3d}")

# ---------- 3. 星 / 桂 ----------
mask = gold > 0.30
ys, xs = np.where(mask)
print(f"\ngold pixels {len(xs)}")
# 中心：用金色重心（星最重）
cx, cy = xs.mean(), ys.mean()
print(f"gold centroid ({cx:.1f},{cy:.1f}) = ({cx/W*100:.1f}%,{cy/H*100:.1f}%)")

# 星：取中心 40% 区域内、连续固态区（每行金色段长度>6）
sub = mask.copy()
y0, y1 = int(H*0.30), int(H*0.72)
star_pts = []
for y in range(y0, y1):
    rowx = np.where(mask[y])[0]
    if len(rowx) == 0: continue
    # 找包含中心的连续段
    segs, s = [], None
    for i in range(W):
        v = mask[y, i]
        if v and s is None: s = i
        elif not v and s is not None: segs.append((s, i-1)); s = None
    if s is not None: segs.append((s, W-1))
    for (s, e) in segs:
        if s - 2 <= cx <= e + 2 and e - s >= 8:
            star_pts.append((y, s, e))
            break
if star_pts:
    ty = [p[0] for p in star_pts]
    tx = [v for p in star_pts for v in (p[1], p[2])]
    print(f"star bbox y {min(ty)}..{max(ty)} (h={max(ty)-min(ty)+1})  x {min(tx)}..{max(tx)} (w={max(tx)-min(tx)+1})")
    print(f"star center ({(min(tx)+max(tx))/2:.1f},{(min(ty)+max(ty))/2:.1f})  R~{(max(tx)-min(tx)+1)/2:.1f}")
    # 星尖到中心距离（五点星外接圆）
    print(f"star w/W = {(max(tx)-min(tx)+1)/W*100:.1f}%  h/H = {(max(ty)-min(ty)+1)/H*100:.1f}%")

# 桂环：距星心径向分布
import math
hist = np.zeros(int(W))
for y, x in zip(ys, xs):
    d = math.hypot(x - cx, y - cy)
    di = int(d)
    if di < len(hist): hist[di] += 1
print("\nradial histogram of gold (r: count) [skip bars by showing all]")
print(" ".join(f"{i}:{int(hist[i])}" for i in range(0, 90, 2)))
