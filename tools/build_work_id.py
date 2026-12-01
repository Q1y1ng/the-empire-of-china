#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""中华帝国政府公职人员工作证 · 示例胸牌 SVG 生成器（纯标准库）。

用法：py -3 tools/build_work_id.py
输出：研究/工作证示例.svg
"""

import math
import os

W, H = 720, 1080
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "研究", "工作证示例.svg")


def star(cx, cy, R, rot=-90.0, ratio=0.382):
    r = R * ratio
    pts = []
    for i in range(10):
        a = math.radians(rot + i * 36.0)
        rad = R if i % 2 == 0 else r
        pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    return " ".join("%.2f,%.2f" % (x, y) for x, y in pts)


def gear(cx, cy, R, teeth=8, tooth_h=3.2):
    """简化齿轮：圆盘 + 8 个方齿。"""
    out = []
    out.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="url(#gold)" stroke="#7A5C14" stroke-width="0.8"/>' % (cx, cy, R))
    for i in range(teeth):
        a = math.radians(i * 360.0 / teeth)
        x = cx + (R + tooth_h / 2) * math.cos(a)
        y = cy + (R + tooth_h / 2) * math.sin(a)
        out.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="0.6" fill="url(#gold)" stroke="#7A5C14" stroke-width="0.5" transform="rotate(%.1f %.2f %.2f)"/>'
                   % (x - 2.0, y - tooth_h / 2, 4.0, tooth_h, math.degrees(a), x, y))
    out.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="#F3E3B0" stroke="#7A5C14" stroke-width="0.6"/>' % (cx, cy, R * 0.45))
    return "".join(out)


def svg():
    s = []
    s.append('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" font-family="\'SimSun\',\'Songti SC\',serif">' % (W, H, W, H))

    # ---------------- defs ----------------
    s.append("""<defs>
<linearGradient id="gold" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#F7E7B0"/><stop offset="0.42" stop-color="#D9B44A"/>
  <stop offset="0.72" stop-color="#C9A227"/><stop offset="1" stop-color="#8C6D1F"/>
</linearGradient>
<linearGradient id="goldline" x1="0" y1="0" x2="1" y2="0">
  <stop offset="0" stop-color="#8C6D1F"/><stop offset="0.5" stop-color="#E8CE86"/>
  <stop offset="1" stop-color="#8C6D1F"/>
</linearGradient>
<linearGradient id="redband" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#B5121F"/><stop offset="0.55" stop-color="#9A0E1A"/>
  <stop offset="1" stop-color="#6E0A12"/>
</linearGradient>
<linearGradient id="redchip" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#E0263A"/><stop offset="0.45" stop-color="#C8102E"/>
  <stop offset="1" stop-color="#8C0A1C"/>
</linearGradient>
<linearGradient id="cardbg" x1="0" y1="0" x2="0.3" y2="1">
  <stop offset="0" stop-color="#FBF7EC"/><stop offset="0.6" stop-color="#F5EFE0"/>
  <stop offset="1" stop-color="#EDE4CE"/>
</linearGradient>
<pattern id="guilloche" width="14" height="14" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
  <path d="M0 7 H14" stroke="#C9A227" stroke-width="0.5" opacity="0.10"/>
</pattern>
<filter id="soft" x="-20%" y="-20%" width="140%" height="140%">
  <feDropShadow dx="0" dy="2" stdDeviation="3" flood-color="#000" flood-opacity="0.18"/>
</filter>
</defs>""")

    # ---------------- 背景 ----------------
    s.append('<rect width="%d" height="%d" fill="#DCD3BE"/>' % (W, H))

    # ---------------- 卡面 ----------------
    s.append('<g filter="url(#soft)">')
    s.append('<rect x="50" y="50" width="620" height="980" rx="14" fill="url(#cardbg)" stroke="#B08D3C" stroke-width="2"/>')
    s.append('<rect x="50" y="50" width="620" height="980" rx="14" fill="url(#guilloche)"/>')
    s.append('<rect x="58" y="58" width="604" height="964" rx="10" fill="none" stroke="#C9A227" stroke-width="0.8"/>')
    s.append('</g>')

    # ---------------- 顶部红带 ----------------
    s.append('<path d="M50 64 A14 14 0 0 1 64 50 H656 A14 14 0 0 1 670 64 V260 H50 Z" fill="url(#redband)"/>')
    s.append('<path d="M50 64 A14 14 0 0 1 64 50 H656 A14 14 0 0 1 670 64 V260 H50 Z" fill="url(#guilloche)" opacity="0.5"/>')
    s.append('<line x1="70" y1="262" x2="650" y2="262" stroke="url(#goldline)" stroke-width="2.2"/>')

    # 国徽（简化：金环红底 + 城墙 + 齿轮 + 抽象龙纹）
    cx, cy, R = 360, 116, 37
    s.append('<circle cx="%d" cy="%d" r="%d" fill="#7A0E14" stroke="url(#gold)" stroke-width="2.8"/>' % (cx, cy, R))
    s.append('<circle cx="%d" cy="%d" r="%d" fill="none" stroke="#F3E3B0" stroke-width="0.8" opacity="0.7"/>' % (cx, cy, R - 4.5))
    # 城墙（垛口 + 墙体）
    s.append('<rect x="%d" y="%d" width="40" height="14" fill="url(#gold)" stroke="#7A5C14" stroke-width="0.7"/>' % (cx - 20, cy + 8))
    for i in range(4):
        s.append('<rect x="%d" y="%d" width="6" height="5" fill="url(#gold)" stroke="#7A5C14" stroke-width="0.5"/>' % (cx - 20 + i * 10, cy + 3))
    # 城门
    s.append('<rect x="%d" y="%d" width="8" height="8" rx="1" fill="#7A0E14" stroke="#F3E3B0" stroke-width="0.6"/>' % (cx - 4, cy + 14))
    # 齿轮
    s.append(gear(cx, cy + 26, 5.6, 8, 2.6))
    # 抽象龙纹：S 形金线 + 头
    s.append('<path d="M%d %d C%d %d, %d %d, %d %d S%d %d, %d %d" fill="none" stroke="url(#gold)" stroke-width="4.0" stroke-linecap="round"/>'
             % (cx - 14, cy + 6, cx - 18, cy - 12, cx - 2, cy - 21, cx + 7, cy - 13, cx + 18, cy - 2, cx + 13, cy + 6))
    s.append('<path d="M%d %d l7 -3.5 l-1 7 z" fill="url(#gold)" stroke="#7A5C14" stroke-width="0.4"/>' % (cx + 12, cy - 9))

    # 标题
    s.append('<text x="360" y="192" text-anchor="middle" font-size="24" letter-spacing="8" fill="#F3E3B0" font-family="\'KaiTi\',\'STKaiti\',\'SimSun\',serif">中华帝国</text>')
    s.append('<text x="360" y="236" text-anchor="middle" font-size="32" letter-spacing="2" fill="#F7E7B0" font-family="\'KaiTi\',\'STKaiti\',\'SimSun\',serif" font-weight="bold">政府公职人员工作证</text>')

    # ---------------- 编号区 ----------------
    s.append('<text x="90" y="306" font-size="13" letter-spacing="4" fill="#8A7A5A">工 作 证 编 号</text>')

    # 19 位：14 位数字 + 5 位品级牌
    num_font = 30
    char_w = 16.8          # Consolas 30px 近似字宽
    gap_seg = 8.0
    segs = ["0", "0", "00", "00", "03", "01", "0001"]   # 州1+省1+市2+区2+单位2+部门2+个人4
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

    # 品级牌：二品 = 四格红底 + 一格红底四金星
    cx0 = x - gap_seg + 10
    for i in range(5):
        gx = cx0 + i * (chip_w + chip_gap)
        gy = ybase - 20
        s.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="3" fill="url(#redchip)" stroke="#7A5C14" stroke-width="1"/>' % (gx, gy, chip_w, chip_w))
        s.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="3" fill="none" stroke="#F3E3B0" stroke-width="0.45" opacity="0.55"/>' % (gx + 1.4, gy + 1.4, chip_w - 2.8, chip_w - 2.8))
        s.append('<path d="M%.1f %.1f L%.1f %.1f" stroke="#FFFFFF" stroke-width="0.6" opacity="0.28"/>' % (gx + 3, gy + 3, gx + chip_w - 3, gy + 3))
    # 第 5 格四金星（2x2）
    lx = cx0 + 4 * (chip_w + chip_gap)
    ly = ybase - 20
    for dx, dy in ((6.9, 6.9), (20.1, 6.9), (6.9, 20.1), (20.1, 20.1)):
        s.append('<polygon points="%s" fill="#F7D060" stroke="#8C6D1F" stroke-width="0.4"/>' % star(lx + dx, ly + dy, 5.0))

    # 分段说明
    s.append('<text x="360" y="404" text-anchor="middle" font-size="12.5" letter-spacing="2" fill="#8A7A5A">中央 · 国务院 · 办公厅 · 第 1 号　　（品级：二品）</text>')

    # ---------------- 姓名 / 职务 ----------------
    s.append('<line x1="90" y1="430" x2="630" y2="430" stroke="#C9A227" stroke-width="0.7" opacity="0.7"/>')

    s.append('<text x="112" y="492" font-size="15" letter-spacing="6" fill="#8A7A5A">姓　名</text>')
    s.append('<text x="240" y="494" font-size="30" letter-spacing="6" fill="#171717" font-family="\'KaiTi\',\'STKaiti\',\'SimSun\',serif">张承文</text>')

    s.append('<text x="112" y="560" font-size="15" letter-spacing="6" fill="#8A7A5A">职　务</text>')
    s.append('<text x="240" y="562" font-size="26" fill="#171717">国务院办公厅主任</text>')

    s.append('<text x="112" y="626" font-size="15" letter-spacing="6" fill="#8A7A5A">发　证</text>')
    s.append('<text x="240" y="628" font-size="20" fill="#3A3A3A">继文十一年　十二月　一日</text>')

    s.append('<text x="112" y="674" font-size="15" letter-spacing="6" fill="#8A7A5A">有效期</text>')
    s.append('<text x="240" y="676" font-size="20" fill="#3A3A3A">至继文十六年　十二月　三十一日</text>')

    # ---------------- 底部 ----------------
    s.append('<line x1="90" y1="852" x2="630" y2="852" stroke="url(#goldline)" stroke-width="1.4"/>')
    s.append('<line x1="90" y1="856" x2="630" y2="856" stroke="#C9A227" stroke-width="0.6" opacity="0.6"/>')

    # 条码
    bx, by, bw, bh = 96, 880, 200, 26
    s.append('<rect x="%d" y="%d" width="%d" height="%d" fill="#FFFFFF" stroke="#B9B9B9" stroke-width="0.5"/>' % (bx, by, bw, bh))
    bars = [2,1,1,3,1,2,1,1,4,1,2,2,1,1,3,2,1,1,2,3,1,1,2,1,3,1,2,1,1,3]
    px = bx + 4
    for i, wbar in enumerate(bars):
        if px + wbar > bx + bw - 4:
            break
        s.append('<rect x="%.1f" y="%d" width="%.1f" height="%d" fill="#171717"/>' % (px, by + 3, wbar, bh - 6))
        px += wbar + 2
    s.append('<text x="%d" y="%d" font-size="10" letter-spacing="2" fill="#8A7A5A">NO. 0000 0003 0100 01</text>' % (bx, by + 40))

    # 印制单位
    s.append('<text x="360" y="962" text-anchor="middle" font-size="21" letter-spacing="3" fill="#7A0E14" font-family="\'KaiTi\',\'STKaiti\',\'SimSun\',serif">中华帝国中央组织部印制</text>')
    s.append('<text x="360" y="986" text-anchor="middle" font-size="10.5" letter-spacing="2" fill="#9A8A6A">本证为公职人员身份凭证，不得转借、涂改；离岗即缴</text>')

    # ---------------- 印章 ----------------
    scx, scy, sr = 572, 930, 50
    s.append('<g transform="rotate(-12 %d %d)" opacity="0.88">' % (scx, scy))
    s.append('<circle cx="%d" cy="%d" r="%d" fill="none" stroke="#B22222" stroke-width="3.2"/>' % (scx, scy, sr))
    s.append('<circle cx="%d" cy="%d" r="%d" fill="none" stroke="#B22222" stroke-width="0.9"/>' % (scx, scy, sr - 5))
    s.append('<path id="arcTop" d="M %d 906 A 50 50 0 0 1 %d 906" fill="none"/>' % (scx - 30, scx + 30))
    s.append('<path id="arcBot" d="M %d 948 A 40 40 0 0 0 %d 948" fill="none"/>' % (scx - 30, scx + 30))
    s.append('<text font-size="12" fill="#B22222" letter-spacing="1.2"><textPath href="#arcTop" startOffset="50%" text-anchor="middle">中华帝国</textPath></text>')
    s.append('<text font-size="12" fill="#B22222" letter-spacing="1.2"><textPath href="#arcBot" startOffset="50%" text-anchor="middle">中央组织部</textPath></text>')
    s.append('<polygon points="%s" fill="#B22222"/>' % star(scx, scy + 2, 12))
    s.append('<circle cx="%d" cy="%d" r="6.5" fill="none" stroke="#B22222" stroke-width="1.2"/>' % (scx, scy + 2))
    s.append('</g>')

    # ---------------- 四角装饰 ----------------
    for dx, dy, sx, sy in ((58, 58, 1, 1), (662, 58, -1, 1), (58, 1022, 1, -1), (662, 1022, -1, -1)):
        s.append('<path d="M%d %d h%d v%d" fill="none" stroke="#C9A227" stroke-width="1.6" opacity="0.9"/>' % (dx, dy, 26 * sx, 26 * sy))

    s.append("</svg>")
    return "".join(s)


def main():
    svg_text = svg()
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(svg_text)
    print("written:", OUT, len(svg_text), "bytes")


if __name__ == "__main__":
    main()
