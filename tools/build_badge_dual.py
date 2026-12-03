#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""兼任胸牌草图：主号（大字）+ 兼号（小字）+ 单一品级牌。

用法：py -3 tools/build_badge_dual.py
输出：研究/工作证/胸牌-兼任.svg
"""

import math
import os

OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "研究", "工作证")


def star(cx, cy, R, rot=-90.0, ratio=0.382):
    r = R * ratio
    pts = []
    for i in range(10):
        a = math.radians(rot + i * 36.0)
        rad = R if i % 2 == 0 else r
        pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    return " ".join("%.2f,%.2f" % (x, y) for x, y in pts)


def emblem_gold(cx, cy, r, color="#D9B44A"):
    s = []
    s.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="none" stroke="%s" stroke-width="%.1f"/>' % (cx, cy, r, color, r * 0.10))
    s.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="none" stroke="%s" stroke-width="0.8" opacity="0.8"/>' % (cx, cy, r * 0.86, color))
    w = r * 0.95
    s.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="none" stroke="%s" stroke-width="%.1f"/>' % (cx - w / 2, cy + r * 0.20, w, r * 0.40, color, r * 0.07))
    for i in range(4):
        s.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s"/>' % (cx - w / 2 + i * w / 4 + w * 0.06, cy + r * 0.06, w * 0.16, r * 0.16, color))
    s.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="none" stroke="%s" stroke-width="%.1f"/>' % (cx, cy + r * 0.66, r * 0.14, color, r * 0.06))
    s.append('<path d="M%.1f %.1f C%.1f %.1f, %.1f %.1f, %.1f %.1f S%.1f %.1f, %.1f %.1f" fill="none" stroke="%s" stroke-width="%.1f" stroke-linecap="round"/>'
             % (cx - r * 0.40, cy + r * 0.12, cx - r * 0.52, cy - r * 0.34, cx - r * 0.06, cy - r * 0.62, cx + r * 0.22, cy - r * 0.36,
                cx + r * 0.54, cy - r * 0.08, cx + r * 0.36, cy + r * 0.14, color, r * 0.14))
    return "".join(s)


def badge_dual_svg(name="陈秉衡", post="中央政治局常委 · 国务院总理",
                    main_seg="0 0 00 00 01 01 0001",
                    dual_seg="0 0 00 00 03 00 0001",
                    stars=5, grade_text="一 品"):
    W, H = 856, 470
    s = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" font-family="SimSun, Songti SC, serif">' % (W, H, W, H)]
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
    s.append('<text x="110" y="55" font-size="19" letter-spacing="1.2" fill="url(#gold)" font-family="KaiTi, STKaiti, SimSun, serif" font-weight="bold">中华帝国政府公职人员工作证</text>')
    s.append('<text x="112" y="73" font-size="8" letter-spacing="3" fill="#8A7A5A">GOVERNMENT SERVICE IDENTITY CARD</text>')
    s.append('<line x1="48" y1="92" x2="808" y2="92" stroke="url(#gold)" stroke-width="0.9" opacity="0.8"/>')
    # 姓名
    s.append('<text x="48" y="158" font-size="58" letter-spacing="10" fill="url(#namefade)" font-family="KaiTi, STKaiti, SimSun, serif" filter="url(#engrave)">%s</text>' % name)
    # 职务（主 + 兼）
    s.append('<text x="52" y="200" font-size="24" letter-spacing="2" fill="#D6D0BE" filter="url(#engrave)">%s</text>' % post)
    # 主编号：19 单元
    s.append('<text x="48" y="244" font-size="10" letter-spacing="3.5" fill="#B8A878">主 编 号</text>')
    cw, gap = 26.0, 3.0
    x0 = (W - (19 * cw + 18 * gap)) / 2.0
    y0 = 256.0
    main = main_seg.replace(" ", "")
    for i in range(14):
        gx = x0 + i * (cw + gap)
        s.append('<text x="%.1f" y="%.1f" font-size="27" fill="#F6F1E6" text-anchor="middle" font-family="Consolas, Courier New, monospace" filter="url(#engrave)">%s</text>' % (gx + cw / 2, y0 + cw * 0.70, main[i]))
    for i in range(5):
        gx = x0 + (14 + i) * (cw + gap)
        s.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="4" fill="url(#redchip)" stroke="url(#gold)" stroke-width="1.5"/>' % (gx, y0, cw, cw, ))
        s.append('<path d="M%.1f %.1f L%.1f %.1f" stroke="#FFFFFF" stroke-width="0.8" opacity="0.24"/>' % (gx + 3.5, y0 + 3.5, gx + cw - 3.5, y0 + 3.5))
        if i >= 5 - stars:
            s.append('<polygon points="%s" fill="#F7D060" stroke="#8C6D1F" stroke-width="0.5"/>' % star(gx + cw / 2, y0 + cw / 2, 9.0))
    # 兼号（小字）
    s.append('<text x="48" y="330" font-size="10" letter-spacing="3" fill="#B8A878">兼 任</text>')
    s.append('<text x="118" y="330" font-size="15" letter-spacing="0.5" fill="#CFC9B8" font-family="Consolas, Courier New, monospace">%s</text>' % dual_seg)
    s.append('<text x="352" y="330" font-size="10.5" letter-spacing="1" fill="#8A7A5A">国务院总理（一岗一号，档案列全）</text>')
    # 底部
    s.append('<line x1="48" y1="404" x2="808" y2="404" stroke="url(#gold)" stroke-width="0.8" opacity="0.7"/>')
    s.append('<text x="48" y="402" font-size="11" letter-spacing="1.8" fill="#8A7A5A">中华帝国中央组织部印制 · 继文十一年</text>')
    s.append('<text x="808" y="402" font-size="20" letter-spacing="4" fill="url(#gold)" text-anchor="end">%s</text>' % grade_text)
    s.append('</svg>')
    return "".join(s)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    p = os.path.join(OUT_DIR, "胸牌-兼任.svg")
    with open(p, "w", encoding="utf-8") as f:
        f.write(badge_dual_svg())
    print("written:", p)


if __name__ == "__main__":
    main()


def badge_stack_svg(name="陈秉衡", post="中央政治局常委 · 国务院总理",
                     rows=None, stars=5, grade_text="一 品"):
    """并列版：多行 14 位岗位号竖排，品级牌右侧垂直居中，不压字号。"""
    W, H = 560, 345
    if rows is None:
        rows = [
            ("00000001010001", "主岗 · 政治局常委会"),
            ("00000003000001", "兼一 · 国务院"),
            ("00000002010001", "兼二 · 议会常委会"),
        ]
    s = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" font-family="SimSun, Songti SC, serif">' % (W, H, W, H)]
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
    # 顶栏
    s.append('<circle cx="62" cy="59" r="14" fill="#6E0A12" stroke="url(#gold)" stroke-width="1.5"/>')
    s.append(emblem_gold(62, 59, 12))
    s.append('<text x="88" y="53" font-size="14" letter-spacing="2" fill="url(#gold)" font-family="KaiTi, STKaiti, SimSun, serif" font-weight="bold">中华帝国政府公职人员工作证</text>')
    s.append('<text x="90" y="67" font-size="6" letter-spacing="3" fill="#8A7A5A">GOVERNMENT SERVICE IDENTITY CARD</text>')
    s.append('<line x1="45" y1="78" x2="515" y2="78" stroke="url(#gold)" stroke-width="0.9" opacity="0.8"/>')
    # 姓名 / 职务
    s.append('<text x="45" y="124" font-size="40" letter-spacing="8" fill="url(#namefade)" font-family="KaiTi, STKaiti, SimSun, serif" filter="url(#engrave)">%s</text>' % name)
    s.append('<text x="45" y="150" font-size="18" letter-spacing="1.5" fill="#D6D0BE" filter="url(#engrave)">%s</text>' % post)
    # 编号块：多行 14 位
    _cap = "岗 位 编 号（按品级降序）" if len(rows) > 1 else "岗 位 编 号"
    s.append('<text x="45" y="164" font-size="8.5" letter-spacing="3" fill="#B8A878">%s</text>' % _cap)
    y = 192
    for seg, label in rows:
        x = 45
        # 七段
        widths = [1, 1, 2, 2, 2, 2, 4]
        idx = 0
        for w in widths:
            part = seg[idx:idx + w]
            idx += w
            _fs = 24
            s.append('<text x="%.1f" y="%d" font-size="%d" fill="#F6F1E6" font-family="Consolas, Courier New, monospace" filter="url(#engrave)">%s</text>' % (x, y, _fs, part))
            x += w * 16.6 + 5
        if len(rows) > 1:
            s.append('<text x="%.1f" y="%d" font-size="11" fill="#9A8A6A">%s</text>' % (x + 6, y, label))
        y += 32
    # 品级牌（右侧竖排，自上而下）
    cw, gap = 26.0, 3.0
    px = 487
    py = 128.0
    for i in range(5):
        gy = py + i * (cw + gap)
        s.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="4" fill="url(#redchip)" stroke="url(#gold)" stroke-width="1.6"/>' % (px, gy, cw, cw))
        s.append('<path d="M%.1f %.1f L%.1f %.1f" stroke="#FFFFFF" stroke-width="0.8" opacity="0.24"/>' % (px + 4, gy + 4, px + cw - 4, gy + 4))
        if i >= 5 - stars:
            s.append('<polygon points="%s" fill="#F7D060" stroke="#8C6D1F" stroke-width="0.5"/>' % star(px + cw / 2, gy + cw / 2, 10.5))
    # 底部
    s.append('<line x1="45" y1="272" x2="515" y2="272" stroke="url(#gold)" stroke-width="0.8" opacity="0.7"/>')
    s.append('<text x="45" y="272" font-size="11" letter-spacing="1.8" fill="#8A7A5A">中华帝国中央组织部印制 · 继文十一年</text>')
    s.append('<text x="515" y="300" font-size="18" letter-spacing="4" fill="url(#gold)" text-anchor="end">%s</text>' % grade_text)
    s.append('</svg>')
    return "".join(s)


def main_stack():
    os.makedirs(OUT_DIR, exist_ok=True)
    p = os.path.join(OUT_DIR, "胸牌-兼任-并列.svg")
    with open(p, "w", encoding="utf-8") as f:
        f.write(badge_stack_svg())
    print("written:", p)
    # 标准版：单行岗位号 + 右侧竖排品级牌（与兼任版同一设计语言）
    p2 = os.path.join(OUT_DIR, "胸牌.svg")
    with open(p2, "w", encoding="utf-8") as f:
        f.write(badge_stack_svg(name="张承文", post="国务院办公厅主任",
                                rows=[("00000003010001", "中央 · 国务院 · 办公厅 · 第 1 号")],
                                stars=4, grade_text="二 品"))
    print("written:", p2)


if __name__ == "__main__":
    main()
    main_stack()


def emperor_svg():
    """皇帝胸牌：四行岗位号 + 右侧竖排五块红底金龙徽标。"""
    W, H = 560, 380
    s = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" font-family="SimSun, Songti SC, serif">' % (W, H, W, H)]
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
    # 顶栏
    s.append('<circle cx="62" cy="59" r="14" fill="#6E0A12" stroke="url(#gold)" stroke-width="1.5"/>')
    s.append('<text x="62" y="65" font-size="14" fill="#F7D060" text-anchor="middle" font-family="KaiTi, STKaiti, SimSun, serif">龍</text>')
    s.append('<text x="88" y="53" font-size="14" letter-spacing="2" fill="url(#gold)" font-family="KaiTi, STKaiti, SimSun, serif" font-weight="bold">中华帝国皇帝御证</text>')
    s.append('<text x="90" y="67" font-size="6" letter-spacing="3" fill="#8A7A5A">IMPERIAL IDENTITY CARD</text>')
    s.append('<line x1="45" y1="78" x2="515" y2="78" stroke="url(#gold)" stroke-width="0.9" opacity="0.8"/>')
    # 姓名 / 职务
    s.append('<text x="45" y="124" font-size="40" letter-spacing="8" fill="url(#namefade)" font-family="KaiTi, STKaiti, SimSun, serif" filter="url(#engrave)">朱昭文</text>')
    s.append('<text x="45" y="150" font-size="18" letter-spacing="1.5" fill="#D6D0BE" filter="url(#engrave)">中华帝国皇帝</text>')
    # 四行编号
    s.append('<text x="45" y="174" font-size="8.5" letter-spacing="3" fill="#B8A878">御 极 与 兼 职</text>')
    rows = [("00000000000001", "皇帝（御极）"),
            ("00000001000001", "政委会主席"),
            ("00000002000001", "议会常委会主席"),
            ("00000010000001", "军委常委会主席")]
    y = 200
    for seg, label in rows:
        x = 45
        widths = [1, 1, 2, 2, 2, 2, 4]
        idx = 0
        for w in widths:
            part = seg[idx:idx + w]
            idx += w
            s.append('<text x="%.1f" y="%d" font-size="22" fill="#F6F1E6" font-family="Consolas, Courier New, monospace" filter="url(#engrave)">%s</text>' % (x, y, part))
            x += w * 15.2 + 4
        s.append('<text x="%.1f" y="%d" font-size="10" fill="#9A8A6A">%s</text>' % (x + 5, y, label))
        y += 34
    # 右侧五块红底金龙
    cw, gap = 28.0, 3.0
    px = 478
    py = 100.0
    for i in range(5):
        gy = py + i * (cw + gap)
        s.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="4" fill="url(#redchip)" stroke="url(#gold)" stroke-width="1.6"/>' % (px, gy, cw, cw))
        s.append('<path d="M%.1f %.1f L%.1f %.1f" stroke="#FFFFFF" stroke-width="0.8" opacity="0.24"/>' % (px + 4, gy + 4, px + cw - 4, gy + 4))
        s.append('<text x="%.1f" y="%.1f" font-size="17" fill="#F7D060" text-anchor="middle" font-family="KaiTi, STKaiti, SimSun, serif">龍</text>' % (px + cw / 2, gy + cw * 0.70))
    # 底部
    s.append('<line x1="45" y1="330" x2="515" y2="330" stroke="url(#gold)" stroke-width="0.8" opacity="0.7"/>')
    s.append('<text x="45" y="358" font-size="11" letter-spacing="1.8" fill="#8A7A5A">中华帝国中央组织部印制 · 继文十一年</text>')
    s.append('<text x="515" y="358" font-size="16" letter-spacing="3" fill="url(#gold)" text-anchor="end">御 极</text>')
    s.append('</svg>')
    return "".join(s)
