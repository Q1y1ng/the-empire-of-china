#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""中华帝国国徽 · 精细版（按《国家象征物(2026)》§二 规格）。

细节层级：外环细齿、城墙砖缝、垛口、城门拱与门钉、城楼两层飞檐与斗拱、
稻穗每支 18 粒、齿轮 8 齿带辐条、龙身密集鳞片与鬃毛、绶带褶皱与隶书。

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
GOLD_L = "#F2D989"
GOLD_D = "#6E520F"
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


def ring():
    s = []
    # 外环
    s.append('<circle cx="%.1f" cy="%.1f" r="496" fill="url(#gold)"/>' % (CX, CY))
    s.append('<circle cx="%.1f" cy="%.1f" r="482" fill="url(#redb)"/>' % (CX, CY))
    # 内缘细齿（硬币边纹）
    for i in range(120):
        a = math.radians(i * 3.0)
        x1 = CX + 482 * math.cos(a)
        y1 = CY + 482 * math.sin(a)
        x2 = CX + 496 * math.cos(a)
        y2 = CY + 496 * math.sin(a)
        s.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1.6" opacity="0.55"/>' % (x1, y1, x2, y2, GOLD_D))
    # 内圈双线
    s.append('<circle cx="%.1f" cy="%.1f" r="482" fill="none" stroke="%s" stroke-width="2.2"/>' % (CX, CY, GOLD_L))
    s.append('<circle cx="%.1f" cy="%.1f" r="474" fill="none" stroke="%s" stroke-width="1" opacity="0.7"/>' % (CX, CY, GOLD_D))
    return "".join(s)


def wall():
    """瓮城城墙 + 城楼（两层飞檐、斗拱、门窗、栏杆）。"""
    s = []
    x0, y0, w, h = 290, 486, 420, 116
    # 翼墙
    for sx in (x0 - 62, x0 + w):
        s.append('<path d="M%.1f %.1f h42 v-18 h22 v18 h18 V%.1f h-82 Z" fill="url(#gold)" stroke="%s" stroke-width="1.8"/>'
                 % (sx, y0 + 18, y0 + h, GOLD_D))
    # 主墙
    s.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="url(#gold)" stroke="%s" stroke-width="2"/>' % (x0, y0, w, h, GOLD_D))
    # 砖缝（横线 + 错位竖缝）
    for r in range(1, 9):
        yy = y0 + r * 13
        s.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="0.8" opacity="0.55"/>' % (x0, yy, x0 + w, yy, GOLD_D))
    for r in range(9):
        yy = y0 + r * 13
        off = 0 if r % 2 == 0 else 17
        xx = x0 + off
        while xx < x0 + w:
            s.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="0.7" opacity="0.45"/>' % (xx, yy, xx, yy + 13, GOLD_D))
            xx += 34
    # 垛口（金色凸起，间隙透红）
    n = 9
    bw = w / n
    for i in range(n):
        if i % 2 == 1:
            s.append('<rect x="%.1f" y="%.1f" width="%.1f" height="20" fill="url(#gold)" stroke="%s" stroke-width="1.4"/>' % (x0 + i * bw, y0 - 20, bw, GOLD_D))
        else:
            s.append('<rect x="%.1f" y="%.1f" width="%.1f" height="20" fill="%s"/>' % (x0 + i * bw, y0 - 20, bw, RED))
    # 城门拱
    gw, gh = 96, 82
    gx = CX - gw / 2
    s.append('<path d="M%.1f %.1f v-%.1f a%.1f %.1f 0 0 1 %.1f 0 v%.1f Z" fill="%s"/>'
             % (gx, y0 + h, gh - gw / 2, gw / 2, gw / 2, gw, gh - gw / 2, RED))
    s.append('<path d="M%.1f %.1f v-%.1f a%.1f %.1f 0 0 1 %.1f 0" fill="none" stroke="%s" stroke-width="2" opacity="0.8"/>'
             % (gx, y0 + h, gh - gw / 2, gw / 2, gw / 2, gw, GOLD_D))
    # 门钉（4x4）
    for r in range(4):
        for c in range(4):
            s.append('<circle cx="%.1f" cy="%.1f" r="3.2" fill="url(#gold)" stroke="%s" stroke-width="0.7"/>' % (gx + 14 + c * 21, y0 + h - 66 + r * 20, GOLD_D))
    # 门环
    s.append('<circle cx="%.1f" cy="%.1f" r="9" fill="none" stroke="%s" stroke-width="3"/>' % (CX, y0 + h - 30, GOLD_D))
    # 台基
    s.append('<rect x="%.1f" y="%.1f" width="%.1f" height="14" fill="url(#gold)" stroke="%s" stroke-width="1.6"/>' % (x0 - 18, y0 - 34, w + 36, GOLD_D))
    # 栏杆（台基上）
    for i in range(26):
        xx = x0 - 12 + i * 17
        s.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1.6" opacity="0.75"/>' % (xx, y0 - 34, xx, y0 - 46, GOLD_D))
    s.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="2" opacity="0.8"/>' % (x0 - 12, y0 - 46, x0 + w + 12, y0 - 46, GOLD_D))
    # 城楼：下层
    lw = 176
    lx = CX - lw / 2
    ly = y0 - 112
    s.append('<rect x="%.1f" y="%.1f" width="%.1f" height="66" fill="url(#gold)" stroke="%s" stroke-width="1.8"/>' % (lx, ly, lw, GOLD_D))
    # 下层门窗
    for i in range(5):
        s.append('<rect x="%.1f" y="%.1f" width="16" height="34" fill="%s" stroke="%s" stroke-width="1"/>' % (lx + 18 + i * 30, ly + 18, RED, GOLD_D))
    # 下层斗拱（檐下小方块）
    for i in range(12):
        s.append('<rect x="%.1f" y="%.1f" width="9" height="7" fill="%s" stroke="%s" stroke-width="0.6"/>' % (lx + 8 + i * 14, ly + 6, GOLD_L, GOLD_D))
    # 下层飞檐（两端翘角）
    s.append('<path d="M%.1f %.1f Q%.1f %.1f %.1f %.1f Q%.1f %.1f %.1f %.1f L%.1f %.1f Q%.1f %.1f %.1f %.1f Z" fill="url(#gold)" stroke="%s" stroke-width="1.8"/>'
             % (lx - 32, ly + 8, lx + 26, ly - 12, CX, ly - 18,
                lx + lw - 26, ly - 12, lx + lw + 32, ly + 8,
                lx + lw + 32, ly + 16, CX, ly + 2, lx - 32, ly + 8,
                GOLD_D))
    # 上层墙
    uy = ly - 58
    s.append('<rect x="%.1f" y="%.1f" width="120" height="40" fill="url(#gold)" stroke="%s" stroke-width="1.6"/>' % (CX - 60, uy, GOLD_D))
    for i in range(3):
        s.append('<rect x="%.1f" y="%.1f" width="16" height="24" fill="%s" stroke="%s" stroke-width="1"/>' % (CX - 44 + i * 36, uy + 10, RED, GOLD_D))
    # 上层飞檐
    s.append('<path d="M%.1f %.1f Q%.1f %.1f %.1f %.1f Q%.1f %.1f %.1f %.1f L%.1f %.1f Q%.1f %.1f %.1f %.1f Z" fill="url(#gold)" stroke="%s" stroke-width="1.6"/>'
             % (CX - 92, uy + 8, CX - 30, uy - 12, CX, uy - 18,
                CX + 30, uy - 12, CX + 92, uy + 8,
                CX + 92, uy + 16, CX, uy + 2, CX - 92, uy + 8,
                GOLD_D))
    # 屋脊宝顶
    s.append('<circle cx="%.1f" cy="%.1f" r="5" fill="url(#gold)" stroke="%s" stroke-width="1.2"/>' % (CX, uy - 20, GOLD_D))
    return "".join(s)


def rice(side, base_x, base_y, top_x, top_y):
    """单支稻穗：弯茎 + 18 粒 + 2 叶。"""
    s = []
    ctrl_x = (base_x + top_x) / 2 + side * 52
    ctrl_y = (base_y + top_y) / 2
    s.append('<path d="M%.1f %.1f Q%.1f %.1f %.1f %.1f" fill="none" stroke="url(#gold)" stroke-width="5" stroke-linecap="round"/>'
             % (base_x, base_y, ctrl_x, ctrl_y, top_x, top_y))
    pts = bez((base_x, base_y), (ctrl_x, ctrl_y), (ctrl_x, ctrl_y), (top_x, top_y), 60)
    for k in range(18):
        t = 0.10 + k * 0.048
        idx = min(len(pts) - 1, int(t * (len(pts) - 1)))
        x, y = pts[idx]
        x2, y2 = pts[min(len(pts) - 1, idx + 1)]
        ang = math.degrees(math.atan2(y2 - y, x2 - x))
        d = -1 if k % 2 == 0 else 1
        gx = x + d * 11
        gy = y + 3
        s.append('<ellipse cx="%.1f" cy="%.1f" rx="4.6" ry="8.8" fill="url(#gold)" stroke="%s" stroke-width="0.6" transform="rotate(%.1f %.1f %.1f)"/>'
                 % (gx, gy, GOLD_D, ang + d * 30, gx, gy))
    # 叶
    for d in (-1, 1):
        ex = base_x + side * d * 26
        ey = base_y - 60
        s.append('<path d="M%.1f %.1f Q%.1f %.1f %.1f %.1f" fill="none" stroke="url(#gold)" stroke-width="4" stroke-linecap="round"/>'
                 % (base_x, base_y - 40, ex + side * 10, ey - 20, ex, ey))
    # 顶端尖
    s.append('<path d="M%.1f %.1f l-5 -16 l5 5 l5 -5 Z" fill="url(#gold)"/>' % (top_x, top_y))
    return "".join(s)


def gear():
    s = []
    cy = 792
    r_out, r_in = 128, 106
    teeth = 8
    pts = []
    step = 2 * math.pi / teeth
    for i in range(teeth):
        a0 = i * step
        for frac, rad in ((0.00, r_in), (0.12, r_in), (0.24, r_out), (0.66, r_out), (0.78, r_in)):
            a = a0 + frac * step
            pts.append((CX + rad * math.cos(a), cy + rad * math.sin(a)))
    d = "M" + " L".join("%.2f %.2f" % p for p in pts) + " Z"
    s.append('<path d="%s" fill="url(#gold)" stroke="%s" stroke-width="2"/>' % (d, GOLD_D))
    s.append('<circle cx="%.1f" cy="%d" r="62" fill="%s"/>' % (CX, cy, RED))
    s.append('<circle cx="%.1f" cy="%d" r="62" fill="none" stroke="%s" stroke-width="2"/>' % (CX, cy, GOLD_L))
    # 辐条
    for i in range(8):
        a = math.radians(i * 45 + 22.5)
        s.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="3" opacity="0.5"/>'
                 % (CX + 62 * math.cos(a), cy + 62 * math.sin(a), CX + 100 * math.cos(a), cy + 100 * math.sin(a), GOLD_D))
    s.append('<circle cx="%.1f" cy="%d" r="8" fill="url(#gold)" stroke="%s" stroke-width="1"/>' % (CX, cy, GOLD_D))
    return "".join(s)


def dragon():
    s = []
    body = "M250,470 C286,338 380,244 504,286 C628,328 654,432 706,358"
    s.append('<path d="%s" fill="none" stroke="%s" stroke-width="64" stroke-linecap="round"/>' % (body, GOLD_D))
    s.append('<path d="%s" fill="none" stroke="url(#gold)" stroke-width="54" stroke-linecap="round"/>' % body)
    s.append('<path d="%s" fill="none" stroke="%s" stroke-width="12" stroke-linecap="round" opacity="0.4"/>' % (body, GOLD_L))
    p0 = (250, 470); p1 = (286, 338); p2 = (380, 244); p3 = (504, 286)
    q1 = (628, 328); q2 = (654, 432); q3 = (706, 358)
    pts = bez(p0, p1, p2, p3, 40) + bez(p3, q1, q2, q3, 28)[1:]
    # 脊鳍
    for i in range(6, len(pts) - 8, 6):
        x, y = pts[i]
        x2, y2 = pts[i + 1]
        ang = math.degrees(math.atan2(y2 - y, x2 - x))
        s.append('<path d="M0,0 l-12,-26 l22,10 Z" fill="url(#gold)" stroke="%s" stroke-width="0.9" transform="translate(%.1f,%.1f) rotate(%.1f)"/>'
                 % (GOLD_D, x, y, ang - 90))
    # 鳞（密集半圆，沿切线）
    for i in range(4, len(pts) - 5, 2):
        x, y = pts[i]
        x2, y2 = pts[min(len(pts) - 1, i + 1)]
        ang = math.degrees(math.atan2(y2 - y, x2 - x))
        s.append('<path d="M-12,5 a12,12 0 0 1 24,0" fill="none" stroke="%s" stroke-width="1.5" opacity="0.5" transform="translate(%.1f,%.1f) rotate(%.1f)"/>'
                 % (GOLD_D, x, y, ang))
    # 尾
    s.append('<path d="M250,470 C210,494 198,542 230,562 C258,580 282,564 274,540 C268,522 250,526 252,542" fill="none" stroke="url(#gold)" stroke-width="40" stroke-linecap="round"/>')
    s.append('<path d="M230,562 l20,-14 l-8,20 Z" fill="url(#gold)"/>')
    # 四爪
    for cx, cy, ang in ((398, 348, 205), (556, 268, 248), (620, 408, 302), (322, 438, 172)):
        s.append('<g transform="translate(%.1f,%.1f) rotate(%d)">' % (cx, cy, ang))
        s.append('<path d="M0,0 L0,52" stroke="url(#gold)" stroke-width="15" stroke-linecap="round"/>')
        s.append('<circle cx="0" cy="52" r="9" fill="url(#gold)" stroke="%s" stroke-width="1"/>' % GOLD_D)
        for k in (-1, 0, 1):
            s.append('<path d="M0,50 q%d,16 %d,26" fill="none" stroke="url(#gold)" stroke-width="7" stroke-linecap="round"/>' % (k * 15, k * 26))
            s.append('<path d="M%d,%d l%d,9 l%d,-5 Z" fill="url(#gold)"/>' % (k * 26, 74, -7, 12))
        s.append('</g>')
    # 龙头
    s.append('<g transform="translate(706,358) scale(1.2)">')
    s.append('<path d="M-32,-26 C-4,-40 28,-32 44,-16 L44,12 C24,28 -8,28 -32,16 Z" fill="url(#gold)" stroke="%s" stroke-width="2"/>' % GOLD_D)
    s.append('<path d="M40,-16 C62,-24 84,-22 94,-10 L90,2 C74,-6 56,-8 40,-2 Z" fill="url(#gold)" stroke="%s" stroke-width="2"/>' % GOLD_D)
    s.append('<path d="M40,2 C58,8 74,8 82,2 L80,-4 C66,0 52,-2 40,-4 Z" fill="url(#gold)" stroke="%s" stroke-width="1.8"/>' % GOLD_D)
    s.append('<path d="M40,-6 C58,-2 72,-2 82,-4 L82,2 C68,4 54,2 40,0 Z" fill="%s"/>' % RED)
    s.append('<circle cx="90" cy="-6" r="3" fill="%s"/>' % RED)
    s.append('<circle cx="20" cy="-14" r="6" fill="%s"/>' % RED)
    s.append('<circle cx="20" cy="-14" r="2.4" fill="%s"/>' % GOLD_L)
    # 鹿角
    s.append('<path d="M-10,-26 C-14,-54 -30,-72 -52,-76" fill="none" stroke="url(#gold)" stroke-width="10" stroke-linecap="round"/>')
    s.append('<path d="M-26,-56 l-16,-10 M-38,-66 l-12,-12" fill="none" stroke="url(#gold)" stroke-width="7" stroke-linecap="round"/>')
    s.append('<path d="M-18,-24 C-26,-46 -40,-56 -54,-56" fill="none" stroke="url(#gold)" stroke-width="8" stroke-linecap="round"/>')
    # 须
    s.append('<path d="M8,-6 C-18,2 -46,-2 -64,-10" fill="none" stroke="url(#gold)" stroke-width="5" stroke-linecap="round"/>')
    s.append('<path d="M10,4 C-10,16 -36,18 -54,12" fill="none" stroke="url(#gold)" stroke-width="5" stroke-linecap="round"/>')
    # 鬃毛
    for k in range(3):
        s.append('<path d="M-26,%d C-46,%d -62,%d -76,%d" fill="none" stroke="url(#gold)" stroke-width="6" stroke-linecap="round"/>'
                 % (-8 + k * 10, -14 + k * 14, -24 + k * 16, -34 + k * 20))
    s.append('</g>')
    return "".join(s)


def ribbon():
    s = []
    by = CY + 104
    s.append('<path d="M%.1f %.1f h430 l-22 58 h-386 Z" fill="%s" stroke="%s" stroke-width="2"/>' % (CX - 215, by, WHITE, GOLD_D))
    # 褶皱线
    for i in range(4):
        xx = CX - 150 + i * 100
        s.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1" opacity="0.35"/>' % (xx, by + 4, xx - 4, by + 52, GOLD_D))
    s.append('<text x="%.1f" y="%.1f" text-anchor="middle" font-size="38" letter-spacing="10" fill="%s" font-family="\'LiSu\',\'SimLi\',\'STLiti\',\'STKaiti\',serif" font-weight="bold">金瓯永固</text>'
             % (CX, by + 44, RED))
    return "".join(s)


def emblem_svg():
    s = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">' % (D, D, D, D)]
    s.append("""<defs>
<linearGradient id="gold" x1="0" y1="0" x2="0.25" y2="1">
  <stop offset="0" stop-color="#F6DE90"/><stop offset="0.4" stop-color="#C9A227"/>
  <stop offset="1" stop-color="#8A6618"/>
</linearGradient>
<linearGradient id="redb" x1="0" y1="0" x2="0.4" y2="1">
  <stop offset="0" stop-color="#D0122F"/><stop offset="0.55" stop-color="#B00E28"/>
  <stop offset="1" stop-color="#7E0A18"/>
</linearGradient>
<radialGradient id="sheen" cx="0.38" cy="0.28" r="0.8">
  <stop offset="0" stop-color="#FFFFFF" stop-opacity="0.10"/>
  <stop offset="0.5" stop-color="#FFFFFF" stop-opacity="0.01"/>
  <stop offset="1" stop-color="#000000" stop-opacity="0.10"/>
</radialGradient>
</defs>""")
    s.append(ring())
    # 稻穗
    for side in (-1, 1):
        for k in range(5):
            t = k / 4.0
            bx = CX + side * (150 + t * 34)
            by = 706 - t * 10
            tx = CX + side * (268 + t * 86)
            ty = 246 + t * 96
            s.append(rice(side, bx, by, tx, ty))
    s.append(gear())
    s.append(wall())
    s.append(dragon())
    s.append(ribbon())
    s.append('<circle cx="%.1f" cy="%.1f" r="482" fill="url(#sheen)"/>' % (CX, CY))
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
