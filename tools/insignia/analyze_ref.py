# -*- coding: utf-8 -*-
"""量测参考图：竖杠位置/宽度、帅星半径、月桂环径、人字纹密度与方向。
用法: python analyze_ref.py <参考图>
"""
import sys, os
import numpy as np
from PIL import Image

src = sys.argv[1] if len(sys.argv) > 1 else r"E:\DeepSeekHarness\attachments\v1\objects\af\af28d2ef446739daf7a07fbb7624d15b5a82c69ffa227c0a148cc0cb52be26a6"
im = Image.open(src).convert("RGB")
W, H = im.size
a = np.asarray(im).astype(np.float32) / 255.0
print(f"size = {W}x{H}")

r, g, b = a[..., 0], a[..., 1], a[..., 2]
lum = 0.299 * r + 0.587 * g + 0.114 * b
# 金色度量：暖、亮
gold = np.clip(lum * (0.5 + 0.9 * (r - b)), 0, 1)

# ---- 板的上下边界：行亮度
rows = gold.mean(axis=1)
th = rows.max() * 0.25
ys = np.where(rows > th)[0]
print(f"board rows {ys.min()}..{ys.max()}  (h={ys.max()-ys.min()+1})")

# ---- 找竖杠：在避开星/桂的横带上取样
def segments(profile, thresh):
    on = profile > thresh
    segs, s = [], None
    for i, v in enumerate(on):
        if v and s is None:
            s = i
        elif not v and s is not None:
            segs.append((s, i - 1)); s = None
    if s is not None:
        segs.append((s, len(on) - 1))
    return [sg for sg in segs if sg[1] - sg[0] + 1 >= 3]

for label, y0, y1 in [("top band", int(H*0.05), int(H*0.16)),
                      ("mid band", int(H*0.84), int(H*0.92)),
                      ("bottom band", int(H*0.90), int(H*0.96))]:
    prof = gold[y0:y1].mean(axis=0)
    segs = segments(prof, prof.max() * 0.45)
    print(f"\n[{label}] y={y0}..{y1} max={prof.max():.3f}")
    for (s, e) in segs:
        cx = (s + e) / 2
        print(f"   bar x {s:3d}..{e:3d}  w={e-s+1:3d}  center={cx:6.1f}  ({cx/W*100:5.1f}%)  peak={prof[s:e+1].max():.3f}")

# ---- 星：中心行/列找最亮核心
# 星占据中部，取 gold 最强的团块重心
mid = gold[int(H*0.30):int(H*0.72)]
coll = mid.mean(axis=0)
rowl = mid.mean(axis=1)
print(f"\nstar region col peak at x={int(np.argmax(coll))} ({np.argmax(coll)/W*100:.1f}%)")
print(f"star region row peak at y={int(H*0.30)+int(np.argmax(rowl))}")

# ---- 人字纹：底板黑区（左边缘内侧）的 FFT 主频
patch = lum[int(H*0.55):int(H*0.62), 2:14]
patch = patch - patch.mean()
spec = np.abs(np.fft.rfft(patch, axis=1)).mean(axis=0)[1:]
if len(spec):
    k = int(np.argmax(spec)) + 1
    print(f"\nweave vertical period ~ {H*0.07/1:.1f}px window, dominant k={k} -> period {patch.shape[1]/k:.2f}px")

print("\n--- column profile (top band, step 2) ---")
prof = gold[int(H*0.05):int(H*0.16)].mean(axis=0)
print(" ".join(f"{i}:{prof[i]:.2f}" for i in range(0, W, 2)))
