#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""中华帝国国徽 · 按《国家象征物(2026)》§二 规格绘制（第二版）。

形制：圆形徽章，直径 D。
  · 中心：长安城墙剪影（瓮城形制，宽 0.42D，圆心偏下）
  · 主体：金蟠龙盘于城墙之上，龙首向观者右前方，高 0.50D
  · 环抱：稻穗左右各 5 穗，自下方成环
  · 底部：齿轮（8 齿）居下正中，宽 0.26D
  · 绶带：城墙基座下方横绶带，书「金瓯永固」四字
  · 色：红底金纹白绶带

用法：py -3 tools/build_emblem.py
输出：研究/工作证/国徽.svg
"""

import math
import os

OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "研究", "工作证")

D = 1000
CX = CY = D / 2.0
RED = "#C8102E"
GOLD = "#C9A227"
GOLD_L = "#F0D57E"
GOLD_D = "#6B4F10"
WHITE = "#F7F2E6"


def star(cx, cy, R, rot=-90.0, ratio=0.382):
    r = R * ratio
    pts = []
    for i in range(10):
        a = math.radians(rot + i * 36.0)
        rad = R if i % 2 == 0 else r
        pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    return " ".join("%.2f,%.2f" % (x, y) for x, y in pts)


def bez(p0, p1, p2, p3, n=24):
    out = []
    for i in range(n + 1):
        t = i / float(n)
        mt = 1 - t
        x = mt**3 * p0[0] + 3 * mt**2 * t * p1[0] + 3 * mt * t**2 * p2[0] + t**3 * p3[0]
        y = mt**3 * p0[1] + 3 * mt**2 * t * p1[1] + 3 * mt * t**2 * p2[1] + t**3 * p3[1]
        out.append((x, y))
    return out


def gear_path(cx, cy, r_out, r_in, teeth=8):
    pts = []
    step = 2 * math.pi / teeth
    for i in range(teeth):
        a0 = i * step
        for frac, rad in ((0.00, r_in), (0.10, r_in), (0.26, r_out), (0.64, r_out), (0.80, r_in)):
            a = a0 + frac * step
            pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    return "M" + " L".join("%.2f %.2f" % p for p in pts) + " Z"


def rice_ear(side, base_x, base_y, top_x, top_y, grains=13):
    """单侧稻穗：弯曲主茎 + 沿茎两侧密集穗粒 + 顶端尖。"""
    s = []
    ctrl_x = (base_x + top_x) / 2 + side * 60
    ctrl_y = (base_y + top_y) / 2
    s.append('<path d="M%.1f %.1f Q%.1f %.1f %.1f %.1f" fill="none" stroke="url(#gold)" stroke-width="6" stroke-linecap="round"/>'
             % (base_x, base_y, ctrl_x, ctrl_y, top_x, top_y))
    # 采样主茎
    pts = bez((base_x, base_y), (ctrl_x, ctrl_y), (ctrl_x, ctrl_y), (top_x, top_y), 40)
    for k in range(grains):
        t = 0.12 + k * 0.062
        idx = min(len(pts) - 1, int(t * (len(pts) - 1)))
        x, y = pts[idx]
        # 切线
        x2, y2 = pts[min(len(pts) - 1, idx + 1)]
        ang = math.degrees(math.atan2(y2 - y, x2 - x))
        for d in (-1, 1):
            gx = x + d * 13 - math.sin(math.radians(ang)) * 4
            gy = y - abs(math.cos(math.radians(ang))) * 0
            s.append('<ellipse cx="%.1f" cy="%.1f" rx="6.2" ry="11.5" fill="url(#gold)" stroke="%s" stroke-width="0.8" transform="rotate(%.1f %.1f %.1f)"/>'
                     % (gx, gy, GOLD_D, ang + d * 34, gx, gy))
    # 顶端尖
    s.append('<path d="M%.1f %.1f l-7 -20 l7 6 l7 -6 Z" fill="url(#gold)"/>' % (top_x, top_y))
    return "".join(s)


def wall_path():
    """瓮城形制：主墙 + 金色垛口 + 中央城门拱 + 两侧翼墙。"""
    x0, y0, w, h = CX - 210, CY - 20, 420, 130
    s = []
    # 两侧翼墙
    for sx in (x0 - 74, x0 + w):
        s.append('<path d="M%.1f %.1f h50 v-24 h24 v24 h20 V%.1f h-94 Z" fill="url(#gold)" stroke="%s" stroke-width="2"/>'
                 % (sx, y0 + 24, y0 + h, GOLD_D))
    # 主墙
    s.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="url(#gold)" stroke="%s" stroke-width="2.2"/>' % (x0, y0, w, h, GOLD_D))
    # 垛口（金色凸起，间隙透红）
    n = 9
    bw = w / n
    for i in range(n):
        if i % 2 == 1:
            s.append('<rect x="%.1f" y="%.1f" width="%.1f" height="22" fill="url(#gold)" stroke="%s" stroke-width="1.6"/>' % (x0 + i * bw, y0 - 22, bw, GOLD_D))
        else:
            s.append('<rect x="%.1f" y="%.1f" width="%.1f" height="22" fill="%s"/>' % (x0 + i * bw, y0 - 22, bw, RED))
    # 城门（拱洞）
    gw, gh = 92, 78
    gx = CX - gw / 2
    s.append('<path d="M%.1f %.1f v-%.1f a%.1f %.1f 0 0 1 %.1f 0 v%.1f Z" fill="%s"/>'
             % (gx, y0 + h, gh - gw / 2, gw / 2, gw / 2, gw, gh - gw / 2, RED))
    # 门钉
    for r in range(2):
        for c in range(2):
            s.append('<circle cx="%.1f" cy="%.1f" r="3.4" fill="%s"/>' % (CX - 22 + c * 14, y0 + h - 34 + r * 14, GOLD_D))
    # 城楼（城门上方一层小楼 + 歇山顶）
    lw, lh = 150, 46
    lx, ly = CX - lw / 2, y0 - 22 - lh
    s.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="url(#gold)" stroke="%s" stroke-width="2"/>' % (lx, ly, lw, lh, GOLD_D))
    s.append('<path d="M%.1f %.1f L%.1f %.1f L%.1f %.1f Z" fill="url(#gold)" stroke="%s" stroke-width="2"/>'
             % (lx - 18, ly, CX, ly - 26, lx + lw + 18, ly, GOLD_D))
    for i in range(4):
        s.append('<rect x="%.1f" y="%.1f" width="14" height="22" fill="%s"/>' % (lx + 18 + i * 34, ly + 12, RED))
    return "".join(s)


def dragon():
    """金蟠龙：S 形盘于城墙之上，龙首朝右前，四爪三趾，脊鳍与鳞。"""
    s = []
    body = "M250,470 C286,338 380,244 504,286 C628,328 654,432 706,358"
    s.append('<path d="%s" fill="none" stroke="%s" stroke-width="76" stroke-linecap="round"/>' % (body, GOLD_D))
    s.append('<path d="%s" fill="none" stroke="url(#gold)" stroke-width="64" stroke-linecap="round"/>' % body)
    s.append('<path d="%s" fill="none" stroke="%s" stroke-width="16" stroke-linecap="round" opacity="0.5"/>' % (body, GOLD_L))
    p0 = (250, 470); p1 = (286, 338); p2 = (380, 244); p3 = (504, 286)
    q1 = (628, 328); q2 = (654, 432); q3 = (706, 358)
    pts = bez(p0, p1, p2, p3, 30) + bez(p3, q1, q2, q3, 22)[1:]
    # 脊鳍
    for i in range(5, len(pts) - 7, 5):
        x, y = pts[i]
        x2, y2 = pts[i + 1]
        ang = math.degrees(math.atan2(y2 - y, x2 - x))
        s.append('<path d="M0,0 l-11,-26 l22,10 Z" fill="url(#gold)" stroke="%s" stroke-width="1" transform="translate(%.1f,%.1f) rotate(%.1f)"/>'
                 % (GOLD_D, x, y, ang - 90))
    # 鳞（人字，沿切线）
    for i in range(4, len(pts) - 5, 3):
        x, y = pts[i]
        x2, y2 = pts[min(len(pts) - 1, i + 1)]
        ang = math.degrees(math.atan2(y2 - y, x2 - x))
        s.append('<path d="M-12,6 L0,-8 L12,6" fill="none" stroke="%s" stroke-width="2.0" opacity="0.55" transform="translate(%.1f,%.1f) rotate(%.1f)"/>'
                 % (GOLD_D, x, y, ang))
    # 龙尾
    s.append('<path d="M250,470 C212,494 200,540 230,560 C256,578 280,562 272,540 C266,524 250,528 252,542" fill="none" stroke="url(#gold)" stroke-width="40" stroke-linecap="round"/>')
    s.append('<path d="M230,560 l18,-12 l-6,18 Z" fill="url(#gold)"/>')
    # 四爪
    for cx, cy, ang in ((398, 348, 205), (556, 268, 248), (620, 408, 302), (322, 438, 172)):
        s.append('<g transform="translate(%.1f,%.1f) rotate(%d)">' % (cx, cy, ang))
        s.append('<path d="M0,0 L0,50" stroke="url(#gold)" stroke-width="16" stroke-linecap="round"/>')
        for k in (-1, 0, 1):
            s.append('<path d="M0,44 q%d,18 %d,30" fill="none" stroke="url(#gold)" stroke-width="8" stroke-linecap="round"/>' % (k * 14, k * 24))
            s.append('<path d="M%d,%d l%d,8 l%d,-5 Z" fill="url(#gold)"/>' % (k * 24, 72, -7, 11))
        s.append('</g>')
    # 龙头
    s.append('<g transform="translate(706,358) scale(1.18)">')
    # 头基
    s.append('<path d="M-32,-26 C-4,-40 28,-32 44,-16 L44,12 C24,28 -8,28 -32,16 Z" fill="url(#gold)" stroke="%s" stroke-width="2"/>' % GOLD_D)
    # 上颚（吻，略上翘）
    s.append('<path d="M40,-16 C62,-24 84,-22 94,-10 L90,2 C74,-6 56,-8 40,-2 Z" fill="url(#gold)" stroke="%s" stroke-width="2"/>' % GOLD_D)
    # 下颚
    s.append('<path d="M40,2 C58,8 74,8 82,2 L80,-4 C66,0 52,-2 40,-4 Z" fill="url(#gold)" stroke="%s" stroke-width="1.8"/>' % GOLD_D)
    # 口
    s.append('<path d="M40,-6 C58,-2 72,-2 82,-4 L82,2 C68,4 54,2 40,0 Z" fill="%s"/>' % RED)
    # 鼻
    s.append('<circle cx="90" cy="-6" r="3" fill="%s"/>' % RED)
    # 眼
    s.append('<circle cx="20" cy="-14" r="6" fill="%s"/>' % RED)
    s.append('<circle cx="20" cy="-14" r="2.4" fill="%s"/>' % GOLD_L)
    # 角（鹿角，向上后分叉）
    s.append('<path d="M-10,-26 C-14,-54 -30,-72 -52,-76" fill="none" stroke="url(#gold)" stroke-width="10" stroke-linecap="round"/>')
    s.append('<path d="M-26,-56 l-16,-10 M-38,-66 l-12,-12" fill="none" stroke="url(#gold)" stroke-width="7" stroke-linecap="round"/>')
    s.append('<path d="M-18,-24 C-26,-46 -40,-56 -54,-56" fill="none" stroke="url(#gold)" stroke-width="8" stroke-linecap="round"/>')
    # 须（向后飘）
    s.append('<path d="M8,-6 C-18,2 -46,-2 -64,-10" fill="none" stroke="url(#gold)" stroke-width="5" stroke-linecap="round"/>')
    s.append('<path d="M10,4 C-10,16 -36,18 -54,12" fill="none" stroke="url(#gold)" stroke-width="5" stroke-linecap="round"/>')
    # 鬃毛
    for k in range(3):
        s.append('<path d="M-26,%d C-46,%d -62,%d -76,%d" fill="none" stroke="url(#gold)" stroke-width="6" stroke-linecap="round"/>'
                 % (-8 + k * 10, -14 + k * 14, -24 + k * 16, -34 + k * 20))
    s.append('</g>')
    return "".join(s)


def emblem_svg():
    s = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">' % (D, D, D, D)]
    s.append("""<defs>
<linearGradient id="gold" x1="0" y1="0" x2="0.25" y2="1">
  <stop offset="0" stop-color="#F5DC8A"/><stop offset="0.42" stop-color="#C9A227"/>
  <stop offset="1" stop-color="#8A6618"/>
</linearGradient>
<linearGradient id="redb" x1="0" y1="0" x2="0.4" y2="1">
  <stop offset="0" stop-color="#D0122F"/><stop offset="0.55" stop-color="#B00E28"/>
  <stop offset="1" stop-color="#7E0A18"/>
</linearGradient>
<radialGradient id="sheen" cx="0.38" cy="0.28" r="0.8">
  <stop offset="0" stop-color="#FFFFFF" stop-opacity="0.13"/>
  <stop offset="0.5" stop-color="#FFFFFF" stop-opacity="0.02"/>
  <stop offset="1" stop-color="#000000" stop-opacity="0.12"/>
</radialGradient>
</defs>""")
    # 外环 + 红底
    s.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="url(#gold)"/>' % (CX, CY, D * 0.5 - 4))
    s.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="url(#redb)"/>' % (CX, CY, D * 0.5 - 36))
    s.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="none" stroke="%s" stroke-width="1.6" opacity="0.65"/>' % (CX, CY, D * 0.5 - 36, GOLD_L))
    # 稻穗（左右各 5 支，自下成环）
    for side in (-1, 1):
        for k in range(5):
            t = k / 4.0
            bx = CX + side * (150 + t * 34)
            by = 706 - t * 10
            tx = CX + side * (268 + t * 86)
            ty = 246 + t * 96
            s.append(rice_ear(side, bx, by, tx, ty))
    # 齿轮
    s.append('<path d="%s" fill="url(#gold)" stroke="%s" stroke-width="2"/>' % (gear_path(CX, 788, 128, 104, 8), GOLD_D))
    s.append('<circle cx="%.1f" cy="788" r="62" fill="%s"/>' % (CX, RED))
    s.append('<circle cx="%.1f" cy="788" r="62" fill="none" stroke="%s" stroke-width="2"/>' % (CX, GOLD_L))
    s.append('<circle cx="%.1f" cy="788" r="9" fill="url(#gold)"/>' % CX)
    # 城墙
    s.append(wall_path())
    # 龙
    s.append(dragon())
    # 绶带
    by = CY + 104
    s.append('<path d="M%.1f %.1f h430 l-22 58 h-386 Z" fill="%s" stroke="%s" stroke-width="2"/>' % (CX - 215, by, WHITE, GOLD_D))
    s.append('<text x="%.1f" y="%.1f" text-anchor="middle" font-size="38" letter-spacing="10" fill="%s" font-family="\'LiSu\',\'SimLi\',\'STLiti\',\'STKaiti\',serif" font-weight="bold">金瓯永固</text>'
             % (CX, by + 44, RED))
    # 高光
    s.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="url(#sheen)"/>' % (CX, CY, D * 0.5 - 36))
    s.append('</svg>')
    return "".join(s)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    p = os.path.join(OUT_DIR, "国徽.svg")
    with open(p, "w", encoding="utf-8") as f:
        f.write(emblem_svg())
    print("written:", p)


if __name__ == "__main__":
    main()
