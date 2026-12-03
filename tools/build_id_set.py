#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""中华帝国工作证配套图像生成器：公章 / 胸牌 / 证书 / 封皮。

用法：py -3 tools/build_id_set.py
输出：研究/工作证/*.svg
"""

import math
import os

OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "研究", "工作证")
RED = "#C8102E"


# ============================ 公共 ============================
def star(cx, cy, R, rot=-90.0, ratio=0.382):
    r = R * ratio
    pts = []
    for i in range(10):
        a = math.radians(rot + i * 36.0)
        rad = R if i % 2 == 0 else r
        pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    return " ".join("%.2f,%.2f" % (x, y) for x, y in pts)


def arc_text(cx, cy, R, text, start_deg, end_deg, font_size, fill, bold=True):
    n = len(text)
    angs = [(start_deg + end_deg) / 2.0] if n == 1 else \
        [start_deg + i * (end_deg - start_deg) / (n - 1) for i in range(n)]
    out = []
    for ch, a in zip(text, angs):
        rad = math.radians(a)
        x = cx + R * math.cos(rad)
        y = cy + R * math.sin(rad)
        rot = a + 90.0
        w = ' font-weight="bold"' if bold else ''
        out.append('<text x="%.2f" y="%.2f" font-size="%d" fill="%s" stroke="%s" stroke-width="0.8" '
                   'text-anchor="middle" dominant-baseline="central"%s transform="rotate(%.2f %.2f %.2f)">%s</text>'
                   % (x, y, font_size, fill, fill, w, rot, x, y, ch))
    return "".join(out)


def emblem_gold(cx, cy, r, color="#D9B44A", line=1.0):
    """金线国徽示意：圆环 + 左右稻穗 + 齿轮 + 城墙 + 蟠龙。"""
    s = []
    # 外环 / 内环
    s.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="none" stroke="%s" stroke-width="%.1f"/>' % (cx, cy, r, color, r * 0.085 * line))
    s.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="none" stroke="%s" stroke-width="0.8" opacity="0.75"/>' % (cx, cy, r * 0.88, color))
    # 左右稻穗：外弧 + 穗粒
    for side in (-1, 1):
        x0 = cx + side * (r * 0.30)
        y0 = cy + r * 0.58
        x1 = cx + side * (r * 0.82)
        y1 = cy - r * 0.18
        s.append('<path d="M%.1f %.1f Q%.1f %.1f %.1f %.1f" fill="none" stroke="%s" stroke-width="%.1f" stroke-linecap="round"/>'
                 % (x0, y0, cx + side * (r * 0.80), cy + r * 0.30, x1, y1, color, r * 0.045 * line))
        for k in range(4):
            t = 0.28 + k * 0.17
            xa = x0 + (x1 - x0) * t
            ya = y0 + (y1 - y0) * t
            s.append('<ellipse cx="%.1f" cy="%.1f" rx="%.1f" ry="%.1f" fill="%s" transform="rotate(%d %.1f %.1f)"/>'
                     % (xa, ya, r * 0.075, r * 0.038, color, side * 34, xa, ya))
    # 齿轮（8 齿）
    gx, gy, gr = cx, cy + r * 0.60, r * 0.135
    s.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="none" stroke="%s" stroke-width="%.1f"/>' % (gx, gy, gr, color, r * 0.045 * line))
    for i in range(8):
        a = math.radians(i * 45.0)
        tx = gx + (gr + r * 0.045) * math.cos(a)
        ty = gy + (gr + r * 0.045) * math.sin(a)
        s.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s" transform="rotate(%.1f %.1f %.1f)"/>'
                 % (tx - r * 0.032, ty - r * 0.028, r * 0.064, r * 0.056, color, i * 45.0, tx, ty))
    # 城墙（垛口 + 墙体）
    wx = r * 0.62
    wy = cy + r * 0.34
    s.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="none" stroke="%s" stroke-width="%.1f"/>'
             % (cx - wx / 2, wy, wx, r * 0.24, color, r * 0.05 * line))
    for i in range(4):
        s.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s"/>'
                 % (cx - wx / 2 + i * wx / 4 + wx * 0.07, wy - r * 0.09, wx * 0.16, r * 0.09, color))
    # 城门（拱洞）
    s.append('<path d="M%.1f %.1f v%.1f a%.1f %.1f 0 0 1 %.1f 0 v%.1f Z" fill="%s"/>'
             % (cx - r * 0.075, wy + r * 0.24, -r * 0.10, r * 0.075, r * 0.075, r * 0.15, r * 0.10, color))
    # 蟠龙：S 形盘于城墙之上
    s.append('<path d="M%.1f %.1f C%.1f %.1f, %.1f %.1f, %.1f %.1f S%.1f %.1f, %.1f %.1f" fill="none" stroke="%s" stroke-width="%.1f" stroke-linecap="round"/>'
             % (cx - r * 0.40, cy + r * 0.16, cx - r * 0.54, cy - r * 0.24, cx - r * 0.12, cy - r * 0.52,
                cx + r * 0.16, cy - r * 0.30, cx + r * 0.48, cy - r * 0.06, cx + r * 0.40, cy + r * 0.14,
                color, r * 0.085 * line))
    # 龙头 + 角
    s.append('<path d="M%.1f %.1f l%.1f %.1f l%.1f %.1f Z" fill="%s"/>'
             % (cx + r * 0.40, cy + r * 0.14, r * 0.14, -r * 0.02, -r * 0.02, r * 0.13, color))
    s.append('<path d="M%.1f %.1f l%.1f %.1f" fill="none" stroke="%s" stroke-width="%.1f" stroke-linecap="round"/>'
             % (cx + r * 0.46, cy + r * 0.04, r * 0.08, -r * 0.12, color, r * 0.04))
    return "".join(s)


# ============================ 公章 ============================
def seal_content(title, bottom, code, size=440):
    """返回 <g> 内容（坐标 0..size），外部 defs 需提供 filter id="ink"。"""
    cx = cy = size / 2.0
    R = size * 0.41
    font = size * 0.070
    s = []
    s.append('<g filter="url(#ink)" fill="%s" opacity="0.93" transform="rotate(-2 %.1f %.1f)">' % (RED, cx, cy))
    s.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="none" stroke="%s" stroke-width="%.1f"/>' % (cx, cy, R, RED, size * 0.020))
    s.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="none" stroke="%s" stroke-width="%.1f"/>' % (cx, cy, R - size * 0.026, RED, size * 0.005))
    s.append('<polygon points="%s" fill="%s" stroke="%s" stroke-width="0.8"/>' % (star(cx, cy - size * 0.005, size * 0.098), RED, RED))
    s.append(arc_text(cx, cy, R - size * 0.072, title, -174, -6, int(font), RED, True))
    if bottom:
        s.append('<text x="%.1f" y="%.1f" font-size="%d" fill="%s" text-anchor="middle" font-weight="bold" letter-spacing="2">%s</text>'
                 % (cx, cy + size * 0.245, int(size * 0.050), RED, bottom))
    if code:
        s.append('<text x="%.1f" y="%.1f" font-size="%d" fill="%s" text-anchor="middle" letter-spacing="1">%s</text>'
                 % (cx, cy + size * 0.315, int(size * 0.028), RED, code))
    s.append('</g>')
    return "".join(s)


INK_DEF = """<filter id="ink" x="-8%" y="-8%" width="116%" height="116%">
  <feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="2" seed="7" result="n"/>
  <feDisplacementMap in="SourceGraphic" in2="n" scale="3.2" xChannelSelector="R" yChannelSelector="G"/>
</filter>"""


def seal_svg(title, bottom, code, size=440):
    s = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">' % (size, size, size, size)]
    s.append('<defs>%s</defs>' % INK_DEF)
    s.append(seal_content(title, bottom, code, size))
    s.append('</svg>')
    return "".join(s)


# ============================ 胸牌 ============================
def badge_svg(name="张承文", post="国务院办公厅主任", seg=None,
              grade="red", stars=4, grade_text="二 品",
              caption="中央 · 国务院 · 办公厅 · 第 1 号",
              seal_text="中华帝国中央组织部印制 · 继文十一年"):
    """金属胸牌 856x430（2:1）：姓名/职务/编号主角，编号为 19 个等宽单元。"""
    W, H = 856, 540
    if seg is None:
        seg = ["0", "0", "00", "00", "03", "01", "0001"]
    digits = "".join(seg)
    s = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" font-family="\'SimSun\',\'Songti SC\',serif">' % (W, H, W, H)]
    s.append("""<defs>
<linearGradient id="metal" x1="0" y1="0" x2="0.55" y2="1">
  <stop offset="0" stop-color="#2E3546"/><stop offset="0.45" stop-color="#1E2430"/>
  <stop offset="0.7" stop-color="#252C3B"/><stop offset="1" stop-color="#141922"/>
</linearGradient>
<linearGradient id="sheen" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0" stop-color="#FFFFFF" stop-opacity="0.16"/>
  <stop offset="0.28" stop-color="#FFFFFF" stop-opacity="0.02"/>
  <stop offset="0.5" stop-color="#FFFFFF" stop-opacity="0.10"/>
  <stop offset="0.75" stop-color="#FFFFFF" stop-opacity="0.00"/>
  <stop offset="1" stop-color="#FFFFFF" stop-opacity="0.06"/>
</linearGradient>
<linearGradient id="gold" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#F7E7B0"/><stop offset="0.42" stop-color="#D9B44A"/>
  <stop offset="0.72" stop-color="#C9A227"/><stop offset="1" stop-color="#8C6D1F"/>
</linearGradient>
<linearGradient id="redchip" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#E0263A"/><stop offset="0.45" stop-color="#C8102E"/><stop offset="1" stop-color="#8C0A1C"/>
</linearGradient>
<linearGradient id="goldchip" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#F5DF9A"/><stop offset="0.45" stop-color="#D9B44A"/><stop offset="1" stop-color="#99741E"/>
</linearGradient>
<linearGradient id="silverchip" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#E9ECF0"/><stop offset="0.45" stop-color="#BFC5CE"/><stop offset="1" stop-color="#868D99"/>
</linearGradient>
<linearGradient id="namefade" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#FFFFFF"/><stop offset="0.55" stop-color="#F2ECDC"/><stop offset="1" stop-color="#CFC6AE"/>
</linearGradient>
<pattern id="brush" width="9" height="3" patternUnits="userSpaceOnUse">
  <rect width="9" height="1" fill="#FFFFFF" opacity="0.035"/>
</pattern>
<filter id="engrave" x="-10%" y="-10%" width="120%" height="120%">
  <feDropShadow dx="0" dy="1.2" stdDeviation="0.4" flood-color="#000" flood-opacity="0.6"/>
</filter>
</defs>""")
    s.append('<rect width="%d" height="%d" rx="10" fill="url(#metal)"/>' % (W, H))
    s.append('<rect width="%d" height="%d" rx="10" fill="url(#brush)"/>' % (W, H))
    s.append('<rect width="%d" height="%d" rx="10" fill="url(#sheen)"/>' % (W, H))
    s.append('<rect x="14" y="14" width="%d" height="%d" rx="7" fill="none" stroke="url(#gold)" stroke-width="2.6"/>' % (W - 28, H - 28))
    s.append('<rect x="21" y="21" width="%d" height="%d" rx="5" fill="none" stroke="#C9A227" stroke-width="0.6" opacity="0.75"/>' % (W - 42, H - 42))
    # 挂绳孔
    s.append('<rect x="428" y="24" width="56" height="12" rx="6" fill="#0B0E14" stroke="#C9A227" stroke-width="1"/>')
    s.append('<rect x="431" y="27" width="50" height="6" rx="3" fill="#05070A"/>')
    # 顶栏
    s.append('<circle cx="70" cy="60" r="25" fill="#6E0A12" stroke="url(#gold)" stroke-width="1.5"/>')
    s.append(emblem_gold(70, 60, 23))
    s.append('<text x="110" y="55" font-size="19" letter-spacing="1.2" fill="url(#gold)" font-family="\'KaiTi\',\'STKaiti\',\'SimSun\',serif" font-weight="bold">中华帝国政府公职人员工作证</text>')
    s.append('<text x="112" y="73" font-size="8" letter-spacing="3" fill="#8A7A5A">GOVERNMENT SERVICE IDENTITY CARD</text>')
    s.append('<line x1="48" y1="92" x2="808" y2="92" stroke="url(#gold)" stroke-width="0.9" opacity="0.8"/>')
    # 姓名（主角）
    s.append('<text x="48" y="196" font-size="70" letter-spacing="10" fill="url(#namefade)" font-family="\'KaiTi\',\'STKaiti\',\'SimSun\',serif" filter="url(#engrave)">%s</text>' % name)
    # 职务
    s.append('<text x="52" y="250" font-size="31" letter-spacing="3" fill="#D6D0BE" filter="url(#engrave)">%s</text>' % post)
    # 编号：19 个等宽单元
    s.append('<text x="48" y="304" font-size="10.5" letter-spacing="3.5" fill="#B8A878">工 作 证 编 号</text>')
    cw, gap = 35.0, 3.2
    x0 = (W - (19 * cw + 18 * gap)) / 2.0
    y0 = 320.0
    for i in range(14):
        gx = x0 + i * (cw + gap)
        s.append('<text x="%.1f" y="%.1f" font-size="30" fill="#F6F1E6" text-anchor="middle" font-family="\'Consolas\',\'Courier New\',monospace" filter="url(#engrave)">%s</text>' % (gx + cw / 2, y0 + cw * 0.70, digits[i]))
    fills = {"red": "url(#redchip)", "gold": "url(#goldchip)", "silver": "url(#silverchip)"}
    star_colors = {"red": "#F7D060", "gold": "#E0263A", "silver": "#F7D060"}
    for i in range(5):
        gx = x0 + (14 + i) * (cw + gap)
        s.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="4" fill="%s" stroke="url(#gold)" stroke-width="1.6"/>' % (gx, y0, cw, cw, fills.get(grade, "url(#redchip)")))
        s.append('<path d="M%.1f %.1f L%.1f %.1f" stroke="#FFFFFF" stroke-width="0.8" opacity="0.24"/>' % (gx + 3.5, y0 + 3.5, gx + cw - 3.5, y0 + 3.5))
        if i >= 5 - stars:
            s.append('<polygon points="%s" fill="%s" stroke="#6B5210" stroke-width="0.5"/>' % (star(gx + cw / 2, y0 + cw / 2, 9.8), star_colors.get(grade, "#F7D060")))
    s.append('<text x="48" y="400" font-size="10.5" letter-spacing="2.5" fill="#8A7A5A">%s</text>' % caption)
    # 底部
    s.append('<line x1="48" y1="376" x2="808" y2="376" stroke="url(#gold)" stroke-width="0.8" opacity="0.7"/>')
    s.append('<text x="48" y="504" font-size="11.5" letter-spacing="1.8" fill="#8A7A5A">%s</text>' % seal_text)
    s.append('<text x="808" y="504" font-size="20" letter-spacing="4" fill="url(#gold)" text-anchor="end">%s</text>' % grade_text)
    s.append("</svg>")
    return "".join(s)


# ============================ 证书 ============================
def cert_svg():
    W, H = 720, 1080
    s = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" font-family="\'SimSun\',\'Songti SC\',serif">' % (W, H, W, H)]
    s.append('<defs>%s' % INK_DEF)
    s.append("""
<linearGradient id="gold" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#F7E7B0"/><stop offset="0.42" stop-color="#D9B44A"/>
  <stop offset="0.72" stop-color="#C9A227"/><stop offset="1" stop-color="#8C6D1F"/>
</linearGradient>
<linearGradient id="goldline" x1="0" y1="0" x2="1" y2="0">
  <stop offset="0" stop-color="#8C6D1F"/><stop offset="0.5" stop-color="#E8CE86"/><stop offset="1" stop-color="#8C6D1F"/>
</linearGradient>
<linearGradient id="redband" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#B5121F"/><stop offset="0.55" stop-color="#9A0E1A"/><stop offset="1" stop-color="#6E0A12"/>
</linearGradient>
<linearGradient id="redchip" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#E0263A"/><stop offset="0.45" stop-color="#C8102E"/><stop offset="1" stop-color="#8C0A1C"/>
</linearGradient>
<linearGradient id="cardbg" x1="0" y1="0" x2="0.3" y2="1">
  <stop offset="0" stop-color="#FBF7EC"/><stop offset="0.6" stop-color="#F5EFE0"/><stop offset="1" stop-color="#EDE4CE"/>
</linearGradient>
<pattern id="guilloche" width="14" height="14" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
  <path d="M0 7 H14" stroke="#C9A227" stroke-width="0.5" opacity="0.10"/>
</pattern>
<filter id="soft" x="-20%" y="-20%" width="140%" height="140%">
  <feDropShadow dx="0" dy="2" stdDeviation="3" flood-color="#000" flood-opacity="0.18"/>
</filter>
</defs>""")
    s.append('<rect width="%d" height="%d" fill="#DCD3BE"/>' % (W, H))
    s.append('<g filter="url(#soft)">')
    s.append('<rect x="50" y="50" width="620" height="980" rx="14" fill="url(#cardbg)" stroke="#B08D3C" stroke-width="2"/>')
    s.append('<rect x="50" y="50" width="620" height="980" rx="14" fill="url(#guilloche)"/>')
    s.append('<rect x="58" y="58" width="604" height="964" rx="10" fill="none" stroke="#C9A227" stroke-width="0.8"/>')
    s.append('</g>')
    # 顶部红带
    s.append('<path d="M50 64 A14 14 0 0 1 64 50 H656 A14 14 0 0 1 670 64 V260 H50 Z" fill="url(#redband)"/>')
    s.append('<path d="M50 64 A14 14 0 0 1 64 50 H656 A14 14 0 0 1 670 64 V260 H50 Z" fill="url(#guilloche)" opacity="0.5"/>')
    s.append('<line x1="70" y1="262" x2="650" y2="262" stroke="url(#goldline)" stroke-width="2.2"/>')
    # 国徽
    s.append(emblem_gold(360, 116, 37, "#E8CE86", 1.1))
    s.append('<text x="360" y="192" text-anchor="middle" font-size="24" letter-spacing="8" fill="#F3E3B0" font-family="\'KaiTi\',\'STKaiti\',\'SimSun\',serif">中华帝国</text>')
    s.append('<text x="360" y="236" text-anchor="middle" font-size="32" letter-spacing="2" fill="#F7E7B0" font-family="\'KaiTi\',\'STKaiti\',\'SimSun\',serif" font-weight="bold">政府公职人员工作证</text>')
    # 编号区
    s.append('<text x="90" y="306" font-size="13" letter-spacing="4" fill="#8A7A5A">工 作 证 编 号</text>')
    num_font, char_w, gap_seg = 30, 16.8, 8.0
    segs = ["0", "0", "00", "00", "03", "01", "0001"]
    chip_w, chip_gap = 27.0, 4.5
    total_num = sum(len(t) * char_w for t in segs) + gap_seg * (len(segs) - 1)
    total_chip = 5 * chip_w + 4 * chip_gap
    total = total_num + 10 + total_chip
    x0 = 50 + (620 - total) / 2.0
    ybase = 362
    x = x0
    for t in segs:
        s.append('<text x="%.1f" y="%d" font-size="%d" fill="#171717" font-family="\'Consolas\',\'Courier New\',monospace">%s</text>' % (x, ybase, num_font, t))
        x += len(t) * char_w + gap_seg
    cx0 = x - gap_seg + 10
    for i in range(5):
        gx = cx0 + i * (chip_w + chip_gap)
        gy = ybase - 20
        s.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="3" fill="url(#redchip)" stroke="#7A5C14" stroke-width="1"/>' % (gx, gy, chip_w, chip_w))
        s.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="3" fill="none" stroke="#F3E3B0" stroke-width="0.45" opacity="0.55"/>' % (gx + 1.4, gy + 1.4, chip_w - 2.8, chip_w - 2.8))
        if i >= 1:   # 二品：第 1 格纯红，后四格各一金星
            s.append('<polygon points="%s" fill="#F7D060" stroke="#8C6D1F" stroke-width="0.4"/>' % star(gx + chip_w / 2, gy + chip_w / 2, 6.4))
    s.append('<text x="360" y="404" text-anchor="middle" font-size="12.5" letter-spacing="2" fill="#8A7A5A">中央 · 国务院 · 办公厅 · 第 1 号　　（品级：二品）</text>')
    s.append('<line x1="90" y1="430" x2="630" y2="430" stroke="#C9A227" stroke-width="0.7" opacity="0.7"/>')
    # 姓名 / 职务 / 发证 / 有效期
    s.append('<text x="112" y="492" font-size="15" letter-spacing="6" fill="#8A7A5A">姓　名</text>')
    s.append('<text x="240" y="494" font-size="30" letter-spacing="6" fill="#171717" font-family="\'KaiTi\',\'STKaiti\',\'SimSun\',serif">张承文</text>')
    s.append('<text x="112" y="560" font-size="15" letter-spacing="6" fill="#8A7A5A">职　务</text>')
    s.append('<text x="240" y="562" font-size="26" fill="#171717">国务院办公厅主任</text>')
    s.append('<text x="112" y="626" font-size="15" letter-spacing="6" fill="#8A7A5A">发　证</text>')
    s.append('<text x="240" y="628" font-size="20" fill="#3A3A3A">继文十一年　十二月　一日</text>')
    s.append('<text x="112" y="674" font-size="15" letter-spacing="6" fill="#8A7A5A">有效期</text>')
    s.append('<text x="240" y="676" font-size="20" fill="#3A3A3A">至继文十六年　十二月　三十一日</text>')
    # 底部
    s.append('<line x1="90" y1="842" x2="630" y2="842" stroke="url(#goldline)" stroke-width="1.4"/>')
    s.append('<line x1="90" y1="846" x2="630" y2="846" stroke="#C9A227" stroke-width="0.6" opacity="0.6"/>')
    # 两章并排：政委会在前（左），中组部在后（右）
    s.append('<g transform="translate(276,906) scale(0.37) rotate(-8) translate(-220,-220)">')
    s.append(seal_content("中华帝国中央政治委员会", "", "政字第 001 号", 440))
    s.append('</g>')
    s.append('<g transform="translate(444,906) scale(0.37) rotate(-13) translate(-220,-220)">')
    s.append(seal_content("中华帝国中央组织部", "", "组字第 007 号", 440))
    s.append('</g>')
    s.append('<text x="360" y="1016" text-anchor="middle" font-size="18" letter-spacing="3" fill="#7A0E14" font-family="\'KaiTi\',\'STKaiti\',\'SimSun\',serif">中华帝国中央组织部印制</text>')
    # 四角
    for dx, dy, sx, sy in ((58, 58, 1, 1), (662, 58, -1, 1), (58, 1022, 1, -1), (662, 1022, -1, -1)):
        s.append('<path d="M%d %d h%d v%d" fill="none" stroke="#C9A227" stroke-width="1.6" opacity="0.9"/>' % (dx, dy, 26 * sx, 26 * sy))
    s.append("</svg>")
    return "".join(s)


# ============================ 持证须知 ============================
NOTICE_ITEMS = [
    "一、本证为公职人员身份凭证，限本人使用，不得转借。",
    "二、不得涂改、抵押、伪造、冒用，违者依律究办。",
    "三、调任、离岗、退休、开除，三十日内缴回本证。",
    "四、遗失即挂失登报作废，补发另收工本费。",
    "五、本证所载品级为待遇等位，不构成职权凭证。",
    "六、出入宫城、国家机关、军事要地，与身份证并用。",
    "七、有效期五年，期满前三个月换发。",
    "八、本须知与《公职人员证件管理办法》同效。",
]


def notice_content():
    s = []
    s.append('<rect x="20" y="20" width="680" height="1040" rx="10" fill="#FBF7EC" stroke="#B08D3C" stroke-width="1.6"/>')
    s.append('<rect x="34" y="34" width="652" height="1012" rx="6" fill="none" stroke="#C9A227" stroke-width="0.8"/>')
    s.append('<text x="360" y="176" font-size="46" letter-spacing="14" fill="#7A0E14" font-family="\'KaiTi\',\'STKaiti\',\'SimSun\',serif" text-anchor="middle">持 证 须 知</text>')
    s.append('<line x1="250" y1="204" x2="470" y2="204" stroke="#C9A227" stroke-width="1.2"/>')
    s.append('<polygon points="%s" fill="#C9A227"/>' % star(360, 204, 7))
    y = 300
    for item in NOTICE_ITEMS:
        s.append('<text x="104" y="%d" font-size="21" letter-spacing="1" fill="#2A2A2A">%s</text>' % (y, item))
        y += 76
    s.append('<line x1="104" y1="930" x2="616" y2="930" stroke="#C9A227" stroke-width="0.8" opacity="0.8"/>')
    s.append('<text x="360" y="984" font-size="17" letter-spacing="4" fill="#7A0E14" font-family="\'KaiTi\',\'STKaiti\',\'SimSun\',serif" text-anchor="middle">中华帝国中央组织部</text>')
    s.append('<text x="360" y="1012" font-size="11" letter-spacing="2" fill="#9A8A6A" text-anchor="middle">继文十一年十二月　核定</text>')
    return "".join(s)


def notice_svg():
    s = ['<svg xmlns="http://www.w3.org/2000/svg" width="720" height="1080" viewBox="0 0 720 1080" font-family="\'SimSun\',\'Songti SC\',serif">']
    s.append('<rect width="720" height="1080" fill="#DCD3BE"/>')
    s.append(notice_content())
    s.append('</svg>')
    return "".join(s)


def cover_spread_svg():
    W, H = 1440, 1080
    s = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" font-family="\'SimSun\',\'Songti SC\',serif">' % (W, H, W, H)]
    s.append("""<defs>
<linearGradient id="leather" x1="0" y1="0" x2="0.6" y2="1">
  <stop offset="0" stop-color="#8E1A1E"/><stop offset="0.45" stop-color="#7A1218"/>
  <stop offset="0.72" stop-color="#6A0E14"/><stop offset="1" stop-color="#4E080D"/>
</linearGradient>
<linearGradient id="gold" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#FBEDBE"/><stop offset="0.38" stop-color="#E3C05A"/>
  <stop offset="0.66" stop-color="#C9A227"/><stop offset="1" stop-color="#8C6D1F"/>
</linearGradient>
<pattern id="leathertex" width="7" height="7" patternUnits="userSpaceOnUse">
  <circle cx="2" cy="2.5" r="0.9" fill="#000000" opacity="0.10"/>
  <circle cx="5.5" cy="5" r="0.7" fill="#000000" opacity="0.08"/>
</pattern>
<filter id="emboss2" x="-15%" y="-15%" width="130%" height="130%">
  <feDropShadow dx="0" dy="2" stdDeviation="1" flood-color="#2A0508" flood-opacity="0.85"/>
</filter>
</defs>""")
    # 左页：封皮内侧
    s.append('<g>')
    s.append('<rect x="0" y="0" width="720" height="1080" fill="url(#leather)"/>')
    s.append('<rect x="0" y="0" width="720" height="1080" fill="url(#leathertex)"/>')
    s.append('<rect x="46" y="46" width="628" height="988" rx="3" fill="none" stroke="url(#gold)" stroke-width="2.4" filter="url(#emboss2)"/>')
    s.append('<rect x="56" y="56" width="608" height="968" rx="2" fill="none" stroke="#C9A227" stroke-width="0.8" opacity="0.8"/>')
    s.append(emblem_gold(360, 300, 86, "#E3C05A", 1.2))
    s.append('<text x="360" y="470" text-anchor="middle" font-size="40" letter-spacing="16" fill="url(#gold)" font-family="\'KaiTi\',\'STKaiti\',\'SimSun\',serif" filter="url(#emboss2)">中华帝国</text>')
    s.append('<text x="360" y="556" text-anchor="middle" font-size="46" letter-spacing="6" fill="url(#gold)" font-family="\'KaiTi\',\'STKaiti\',\'SimSun\',serif" font-weight="bold" filter="url(#emboss2)">政府公职人员工作证</text>')
    s.append('<line x1="250" y1="610" x2="470" y2="610" stroke="url(#gold)" stroke-width="1.2" opacity="0.9"/>')
    s.append('<polygon points="%s" fill="url(#gold)" filter="url(#emboss2)"/>' % star(360, 610, 8))
    s.append('<text x="360" y="960" text-anchor="middle" font-size="22" letter-spacing="7" fill="url(#gold)" font-family="\'KaiTi\',\'STKaiti\',\'SimSun\',serif" filter="url(#emboss2)">中央组织部制</text>')
    s.append('</g>')
    # 右页：须知
    s.append('<g transform="translate(720,0)">')
    s.append(notice_content())
    s.append('</g>')
    # 书脊
    s.append('<rect x="708" y="0" width="24" height="1080" fill="#000000" opacity="0.18"/>')
    s.append('<rect x="714" y="0" width="3" height="1080" fill="#000000" opacity="0.30"/>')
    s.append('</svg>')
    return "".join(s)


# ============================ 封皮 ============================
def cover_svg():
    W, H = 720, 1000
    s = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" font-family="\'SimSun\',\'Songti SC\',serif">' % (W, H, W, H)]
    s.append("""<defs>
<linearGradient id="leather" x1="0" y1="0" x2="0.6" y2="1">
  <stop offset="0" stop-color="#8E1A1E"/><stop offset="0.45" stop-color="#7A1218"/>
  <stop offset="0.72" stop-color="#6A0E14"/><stop offset="1" stop-color="#4E080D"/>
</linearGradient>
<linearGradient id="gold" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#FBEDBE"/><stop offset="0.38" stop-color="#E3C05A"/>
  <stop offset="0.66" stop-color="#C9A227"/><stop offset="1" stop-color="#8C6D1F"/>
</linearGradient>
<pattern id="leathertex" width="7" height="7" patternUnits="userSpaceOnUse">
  <circle cx="2" cy="2.5" r="0.9" fill="#000000" opacity="0.10"/>
  <circle cx="5.5" cy="5" r="0.7" fill="#000000" opacity="0.08"/>
  <circle cx="4" cy="1" r="0.5" fill="#FFFFFF" opacity="0.03"/>
</pattern>
<filter id="emboss" x="-15%" y="-15%" width="130%" height="130%">
  <feDropShadow dx="0" dy="2.2" stdDeviation="1.1" flood-color="#2A0508" flood-opacity="0.85"/>
</filter>
<filter id="glow" x="-20%" y="-20%" width="140%" height="140%">
  <feDropShadow dx="0" dy="0" stdDeviation="6" flood-color="#FFD873" flood-opacity="0.28"/>
</filter>
</defs>""")
    s.append('<rect width="%d" height="%d" rx="8" fill="url(#leather)"/>' % (W, H))
    s.append('<rect width="%d" height="%d" rx="8" fill="url(#leathertex)"/>' % (W, H))
    # 书脊阴影
    s.append('<rect x="0" y="0" width="34" height="%d" fill="#000000" opacity="0.22"/>' % H)
    s.append('<rect x="34" y="0" width="6" height="%d" fill="#000000" opacity="0.10"/>' % H)
    # 金框
    s.append('<rect x="52" y="52" width="616" height="896" rx="3" fill="none" stroke="url(#gold)" stroke-width="2.6" filter="url(#emboss)"/>')
    s.append('<rect x="62" y="62" width="596" height="876" rx="2" fill="none" stroke="#C9A227" stroke-width="0.8" opacity="0.8"/>')
    # 国徽
    s.append('<g filter="url(#emboss)">%s</g>' % emblem_gold(360, 236, 92, "#E3C05A", 1.25))
    # 标题
    s.append('<g filter="url(#glow)">')
    s.append('<text x="360" y="430" text-anchor="middle" font-size="46" letter-spacing="20" fill="url(#gold)" font-family="\'KaiTi\',\'STKaiti\',\'SimSun\',serif" filter="url(#emboss)">中华帝国</text>')
    s.append('<text x="360" y="536" text-anchor="middle" font-size="56" letter-spacing="6" fill="url(#gold)" font-family="\'KaiTi\',\'STKaiti\',\'SimSun\',serif" font-weight="bold" filter="url(#emboss)">政府公职人员</text>')
    s.append('<text x="360" y="646" text-anchor="middle" font-size="66" letter-spacing="16" fill="url(#gold)" font-family="\'KaiTi\',\'STKaiti\',\'SimSun\',serif" font-weight="bold" filter="url(#emboss)">工作证</text>')
    s.append('</g>')
    # 分隔线与底部
    s.append('<line x1="250" y1="706" x2="470" y2="706" stroke="url(#gold)" stroke-width="1.4" opacity="0.9"/>')
    s.append('<polygon points="%s" fill="url(#gold)" opacity="0.9" filter="url(#emboss)"/>' % star(360, 706, 9))
    s.append('<text x="360" y="906" text-anchor="middle" font-size="25" letter-spacing="8" fill="url(#gold)" font-family="\'KaiTi\',\'STKaiti\',\'SimSun\',serif" filter="url(#emboss)">中央组织部制</text>')
    # 四角饰
    for dx, dy, sx, sy in ((70, 70, 1, 1), (650, 70, -1, 1), (70, 930, 1, -1), (650, 930, -1, -1)):
        s.append('<path d="M%d %d h%d v%d" fill="none" stroke="url(#gold)" stroke-width="2" opacity="0.9"/>' % (dx, dy, 30 * sx, 30 * sy))
    s.append("</svg>")
    return "".join(s)


def cover_back_svg():
    """封底：与前封面配对，深红仿皮 + 金框 + 小国徽 + 「金瓯永固」。"""
    W, H = 720, 1000
    s = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" font-family="\'SimSun\',\'Songti SC\',serif">' % (W, H, W, H)]
    s.append("""<defs>
<linearGradient id="leather" x1="0" y1="0" x2="0.6" y2="1">
  <stop offset="0" stop-color="#8E1A1E"/><stop offset="0.45" stop-color="#7A1218"/>
  <stop offset="0.72" stop-color="#6A0E14"/><stop offset="1" stop-color="#4E080D"/>
</linearGradient>
<linearGradient id="gold" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#FBEDBE"/><stop offset="0.38" stop-color="#E3C05A"/>
  <stop offset="0.66" stop-color="#C9A227"/><stop offset="1" stop-color="#8C6D1F"/>
</linearGradient>
<pattern id="leathertex" width="7" height="7" patternUnits="userSpaceOnUse">
  <circle cx="2" cy="2.5" r="0.9" fill="#000000" opacity="0.10"/>
  <circle cx="5.5" cy="5" r="0.7" fill="#000000" opacity="0.08"/>
</pattern>
<filter id="emboss" x="-15%" y="-15%" width="130%" height="130%">
  <feDropShadow dx="0" dy="2.2" stdDeviation="1.1" flood-color="#2A0508" flood-opacity="0.85"/>
</filter>
</defs>""")
    s.append('<rect width="%d" height="%d" rx="8" fill="url(#leather)"/>' % (W, H))
    s.append('<rect width="%d" height="%d" rx="8" fill="url(#leathertex)"/>' % (W, H))
    s.append('<rect x="0" y="0" width="34" height="%d" fill="#000000" opacity="0.22"/>' % H)
    s.append('<rect x="34" y="0" width="6" height="%d" fill="#000000" opacity="0.10"/>' % H)
    s.append('<rect x="52" y="52" width="616" height="896" rx="3" fill="none" stroke="url(#gold)" stroke-width="2.6" filter="url(#emboss)"/>')
    s.append('<rect x="62" y="62" width="596" height="876" rx="2" fill="none" stroke="#C9A227" stroke-width="0.8" opacity="0.8"/>')
    # 小国徽
    s.append('<g filter="url(#emboss)">%s</g>' % emblem_gold(360, 330, 78, "#E3C05A", 1.2))
    # 金瓯永固
    s.append('<text x="360" y="520" text-anchor="middle" font-size="34" letter-spacing="16" fill="url(#gold)" font-family="\'KaiTi\',\'STKaiti\',\'SimSun\',serif" filter="url(#emboss)">金瓯永固</text>')
    s.append('<line x1="250" y1="560" x2="470" y2="560" stroke="url(#gold)" stroke-width="1" opacity="0.85"/>')
    s.append('<polygon points="%s" fill="url(#gold)" filter="url(#emboss)"/>' % star(360, 560, 8))
    # 底部
    s.append('<text x="360" y="906" text-anchor="middle" font-size="20" letter-spacing="6" fill="url(#gold)" font-family="\'KaiTi\',\'STKaiti\',\'SimSun\',serif" filter="url(#emboss)">中华帝国中央组织部制</text>')
    # 四角饰
    for dx, dy, sx, sy in ((70, 70, 1, 1), (650, 70, -1, 1), (70, 930, 1, -1), (650, 930, -1, -1)):
        s.append('<path d="M%d %d h%d v%d" fill="none" stroke="url(#gold)" stroke-width="2" opacity="0.9"/>' % (dx, dy, 30 * sx, 30 * sy))
    s.append("</svg>")
    return "".join(s)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    files = {
        "公章-中央政治委员会.svg": seal_svg("中华帝国中央政治委员会", "", "政字第 001 号"),
        "公章-中央组织部.svg": seal_svg("中华帝国中央组织部", "", "组字第 007 号"),
        "胸牌.svg": badge_svg(),
        "胸牌-潍坊市长.svg": badge_svg(name="李承业", post="潍坊市市长",
                                      seg=["5", "3", "02", "00", "01", "01", "0001"],
                                      grade="gold", stars=4, grade_text="七 品",
                                      caption="华北州 · 山东省 · 潍坊市 · 第 1 号"),
        "证书.svg": cert_svg(),
        "证书-须知.svg": notice_svg(),
        "封皮.svg": cover_svg(),
        "封皮-展开.svg": cover_spread_svg(),
        "封底.svg": cover_back_svg(),
    }
    for name, text in files.items():
        p = os.path.join(OUT_DIR, name)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
        print("written:", p)


if __name__ == "__main__":
    main()
