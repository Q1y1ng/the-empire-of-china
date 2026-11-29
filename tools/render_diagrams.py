#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""中华帝国设定集 · 四张图表资产生成器（纯标准库，无第三方依赖）。

用法（在仓库根目录执行）：
    py -3 tools/render_diagrams.py           # 生成 4 个 SVG 到 docs/assets/
    py -3 tools/render_diagrams.py --check   # 只自检：解析 XML、查重叠/溢出/字号，不写文件

输出（文件名固定：中文名＋半角括号＋年份）：
    docs/assets/图表·皇室家系图(2026).svg
    docs/assets/图表·中央机构树(2026).svg
    docs/assets/图表·军政编制图(2026).svg
    docs/assets/图表·帝国时间轴(2026).svg

设计约束：
    · 字符串拼 SVG，不依赖 matplotlib / graphviz；同输入重复运行输出逐字节一致（幂等）。
    · 单文件离线可开：不引用外部字体、图片、CSS、网络资源，文字用简体中文。
    · 每个 <text> 内联 font-family="Source Han Sans SC, Microsoft YaHei, SimHei, sans-serif"。
    · 画布 1600×1000 起，字号 ≥14，配色为深浅灰阶＋单一强调色（#8c2f2f）。

数据来源（所有名称与数字均回读原文，注释中标出）：
    设定/总设定·第四编·皇室与皇位继承.md
    设定/总设定·第六编·中央国家机构.md
    设定/总设定·第九编·军事体系.md
    设定/总设定·附录一·机构品级总表.md
    设定/总设定·附录二·军队层级与军衔表.md
    设定/帝国主数据表(2026).md（G-01～G-07、A-05、F-05）
    设定/中华帝国编年史1700-2026.md（附三·世系年表）
    设定/全国军事编制设定(2026).md（第三编·陆军编制）
    设定/全国官员名录·卷四十·皇室成员与皇室机构(2026).md
    设定/人物志·名人与皇陵(2026).md（十帝庙号·谥号·陵寝）
"""

import os
import re
import sys
import xml.etree.ElementTree as ET

# ---------------------------------------------------------------- 基础常量

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "docs", "assets")

FONT = "Source Han Sans SC, Microsoft YaHei, SimHei, sans-serif"

INK = "#1f2328"      # 主文字
MUTED = "#5b6169"    # 次文字
FAINT = "#8a9099"    # 三级文字 / 连线
BORDER = "#c3c8ce"   # 节点描边
FILL0 = "#2f3439"    # 深底节点
FILL1 = "#eef0f2"    # 一级浅底
FILL2 = "#f7f8f9"    # 二级浅底
PANEL = "#fbfbfc"    # 容器底
ACCENT = "#8c2f2f"   # 唯一强调色
ACCENT_FILL = "#f6ecea"

TITLE_SIZE = 30
SUB_SIZE = 16


def esc(s):
    """XML 转义。"""
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def est_w(s, fs):
    """估算文字宽度：CJK 按 1em，ASCII 按 0.55em。"""
    n = 0.0
    for ch in s:
        n += fs if ord(ch) > 0x2E7F else fs * 0.55
    return n


def wrap(s, per_line):
    """按固定字数折行（仅用于纯中文长串）。"""
    if len(s) <= per_line:
        return [s]
    return [s[i:i + per_line] for i in range(0, len(s), per_line)]


class Canvas:
    """极简 SVG 画布：矩形节点 + 连线 + 文字，并登记节点框用于自检。"""

    def __init__(self, w, h, title, subtitle):
        self.w, self.h = w, h
        self.title, self.subtitle = title, subtitle
        self.els = []
        self.nodes = []          # (x, y, w, h, label) 参与重叠自检
        self.sizes = []          # 所有字号，自检 ≥14
        self.overflows = []      # 文字超宽
        self.bounds = []         # 文字出界

    # -- 基础图元 ------------------------------------------------------
    def add(self, s):
        self.els.append(s)

    def text(self, x, y, s, size=16, weight=400, color=INK, anchor="start"):
        self.sizes.append(size)
        tw = est_w(s, size)
        if anchor == "middle":
            left, right = x - tw / 2, x + tw / 2
        elif anchor == "end":
            left, right = x - tw, x
        else:
            left, right = x, x + tw
        if left < 8 or right > self.w - 8 or y > self.h - 8 or y - size < 2:
            self.bounds.append((s[:20], int(left), int(right)))
        self.add(
            f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FONT}" '
            f'font-size="{size}" font-weight="{weight}" fill="{color}" '
            f'text-anchor="{anchor}">{esc(s)}</text>'
        )

    def poly(self, pts, color=FAINT, width=1.6, dash=None, arrow=False):
        d = " ".join(f"{px:.1f},{py:.1f}" for px, py in pts)
        extra = ' marker-end="url(#arw)"' if arrow else ""
        if dash:
            extra += f' stroke-dasharray="{dash}"'
        self.add(
            f'<polyline points="{d}" fill="none" stroke="{color}" '
            f'stroke-width="{width}" stroke-linejoin="round" '
            f'stroke-linecap="round"{extra}/>'
        )

    # -- 节点 ----------------------------------------------------------
    def node(self, x, y, w, h, lines, fill=FILL1, stroke=BORDER, rx=6,
             track=True, name=None, pad=14, stroke_w=1.5, align="middle"):
        self.add(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{stroke_w}"/>'
        )
        norm = []
        for ln in lines:
            if isinstance(ln, str):
                norm.append((ln, 16, 400, INK))
            else:
                s, sz = ln[0], ln[1]
                wt = ln[2] if len(ln) > 2 else 400
                col = ln[3] if len(ln) > 3 else INK
                norm.append((s, sz, wt, col))
        lh = [sz * 1.34 for _, sz, _, _ in norm]
        total = sum(lh)
        ty = y + (h - total) / 2.0 + lh[0] * 0.66
        cx = x + w / 2.0 if align == "middle" else x + pad
        anchor = "middle" if align == "middle" else "start"
        for i, (s, sz, wt, col) in enumerate(norm):
            if est_w(s, sz) > w - 2 * pad:
                self.overflows.append((s[:24], int(est_w(s, sz)), w - 2 * pad))
            self.text(cx if align == "middle" else x + pad, ty, s, sz, wt, col, anchor)
            ty += lh[i]
        if track:
            label = name or (norm[0][0] if norm else "?")
            self.nodes.append((x, y, w, h, label))

    def panel(self, x, y, w, h, title=None, fill=PANEL, stroke="#dfe2e6",
              dash="5 4", title_size=17):
        self.add(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="1.2" '
            f'stroke-dasharray="{dash}"/>'
        )
        if title:
            self.text(x + 16, y + 30, title, title_size, 700, INK)

    def items(self, x, y, items, pitch=27, size=14, color=MUTED, bullet=True):
        """容器内逐行条目（左对齐），返回下一行基线。"""
        cy = y
        for it in items:
            if bullet:
                self.add(f'<circle cx="{x + 3}" cy="{cy - 5}" r="2.4" fill="{FAINT}"/>')
            self.text(x + 14, cy, it, size, 400, color)
            cy += pitch
        return cy

    # -- 输出 ----------------------------------------------------------
    def svg(self):
        head = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
            f'viewBox="0 0 {self.w} {self.h}" role="img" '
            f'aria-label="{esc(self.title)}">',
            f'<title>{esc(self.title)}</title>',
            f'<desc>{esc(self.subtitle)}</desc>',
            '<defs>',
            '<marker id="arw" viewBox="0 0 10 10" refX="9" refY="5" '
            'markerWidth="7" markerHeight="7" orient="auto-start-reverse">',
            f'<path d="M0,0 L10,5 L0,10 z" fill="{FAINT}"/>',
            '</marker>',
            '</defs>',
            f'<rect x="0" y="0" width="{self.w}" height="{self.h}" fill="#ffffff"/>',
        ]
        self.sizes.append(TITLE_SIZE)
        self.sizes.append(SUB_SIZE)
        head.append(
            f'<text x="60" y="64" font-family="{FONT}" font-size="{TITLE_SIZE}" '
            f'font-weight="700" fill="{INK}">{esc(self.title)}</text>'
        )
        head.append(
            f'<text x="60" y="96" font-family="{FONT}" font-size="{SUB_SIZE}" '
            f'font-weight="400" fill="{MUTED}">{esc(self.subtitle)}</text>'
        )
        head.append(
            f'<rect x="60" y="112" width="96" height="4" rx="2" fill="{ACCENT}"/>'
        )
        return "\n".join(head + self.els + ["</svg>", ""])


# ---------------------------------------------------------------- 一、皇室家系图

# 十帝：庙号·姓名｜年号·在位·陵名（《人物志》二·十帝庙号谥号陵寝；
# 《编年史》附三·总表；年号一览）
EMPERORS = [
    ("太祖 朱承乾", "开统 1700—1742 · 泰陵"),
    ("太宗 朱承祐", "绍统 1742—1771 · 裕陵"),
    ("世宗 朱载文", "格致 1771—1805 · 康陵"),
    ("仁宗 朱载安", "咸熙 1805—1836 · 定陵"),
    ("宪宗 朱翊武", "靖远 1836—1868 · 昭陵"),
    ("宣宗 朱翊明", "承平 1868—1902 · 景陵"),
    ("恭宗 朱弘基", "维新 1902—1930 · 和陵"),
    ("肃宗 朱弘宪", "革鼎 1930—1981 · 鼎陵"),
    ("穆宗 朱弘远", "承宪 1981—2015 · 宪陵"),
    ("今上 朱昭文", "继文 2015— · 崇陵（寿陵）"),
]

# 与前帝关系（《编年史》附三·总表「与前帝关系」栏）
RELATIONS = ["", "第三子", "孙", "弟", "子", "子", "孙", "从弟", "长子", "长子"]


def build_family():
    c = Canvas(
        1600, 1260,
        "中华帝国皇室家系图（2026）",
        "十帝一系：太祖朱承乾至今上朱昭文｜据《总设定·第四编》《编年史·附三》《名录·卷四十》《人物志》",
    )
    c.text(1540, 96, "庙号·姓名·年号·在位·陵名", 14, 400, FAINT, "end")

    x, w, h, pitch, y0 = 430, 330, 76, 106, 130
    for i, (name, meta) in enumerate(EMPERORS):
        y = y0 + i * pitch
        first = i == 0
        last = i == len(EMPERORS) - 1
        if first:
            c.node(x, y, w, h,
                   [(name, 20, 700, "#ffffff"), (meta, 14, 400, "#e6e8ea")],
                   fill=FILL0, stroke=FILL0, name=name)
        elif last:
            c.node(x, y, w, h,
                   [(name, 20, 700, ACCENT), (meta, 14, 400, MUTED)],
                   fill=ACCENT_FILL, stroke=ACCENT, stroke_w=2.0, name=name)
        else:
            c.node(x, y, w, h, [(name, 20, 700), (meta, 14, 400, MUTED)], name=name)
        if i:
            c.poly([(x + w / 2, y - 30), (x + w / 2, y)], arrow=True)
            c.text(x + w / 2 + 14, y - 10, RELATIONS[i], 14, 400, MUTED, "start")

    # 皇族制度四则（《总设定·第四编》三·皇族制度／爵位制度）
    c.panel(840, 130, 720, 240, "皇族制度四则")
    c.items(860, 180, [
        "字辈：承 → 载 → 翊 → 弘 → 昭 → 启（今上为昭字辈，皇子用启字辈）",
        "爵位：亲王 · 郡王 · 国公 · 县公；皇储不封爵，储位与爵位两事",
        "承袭：嫡长子袭降一等，余子降二等（1718《推恩封令》；1872 停封地，推恩落爵级）",
        "机构：皇族委员会（中央办公厅下属·三品）掌名籍、封爵、待遇、宗族档案",
    ], pitch=42, size=15)

    # 今上直系（《名录·卷四十》一·皇帝直系）
    c.panel(840, 968, 720, 170, "今上直系（继文十一年）")
    family = [
        ("皇后", "沈氏", "江南沈氏"),
        ("皇太子", "朱启德", "储君"),
        ("皇子·次", "朱启业", "郡王衔"),
        ("皇子·三", "朱启烈", "郡王衔"),
        ("长公主", "朱启婉", "品位比郡王"),
    ]
    for i, (role, name, note) in enumerate(family):
        c.node(860 + i * 139, 1012, 124, 100,
               [(role, 14, 400, MUTED), (name, 18, 700), (note, 14, 400, MUTED)],
               fill=FILL2, stroke=BORDER, name=name)
    c.poly([(760, 1096), (820, 1096), (820, 1062), (838, 1062)], dash="4 4")

    # 近支亲王（《名录·卷四十》二）
    c.panel(30, 968, 380, 240, "近支亲王（兄弟·叔伯）")
    kin = [
        ("朱昭衍", "庄亲王", "掌宗庙祭祀"),
        ("朱昭衡", "恪亲王", "皇族委副主任"),
        ("朱昭序", "端亲王", "皇族委副主任"),
        ("朱昭广", "广郡王", "堂叔"),
    ]
    for i, (name, title, note) in enumerate(kin):
        kx = 46 + (i % 2) * 170
        ky = 1008 + (i // 2) * 96
        c.node(kx, ky, 154, 84,
               [(name, 17, 700), (title, 15, 700, ACCENT), (note, 14, 400, MUTED)],
               fill=FILL2, stroke=BORDER, name=name)

    c.text(430, 1230,
           "注：世系依《编年史》附三「世系简图」；皇储不封爵，储位与爵位两事（《总设定·第四编》三·爵位制度）。",
           14, 400, FAINT)
    return c


# ---------------------------------------------------------------- 二、中央机构树

# 中央政治口机构（《总设定·第六编》六·2026 确认版，10 个）
POLITICAL = [
    "中央办公厅", "政治局秘书处", "中央组织委员会", "中央宣传部",
    "中央民族与宗教委员会", "中央政法委员会", "中央财政经济委员会",
    "中央外事委员会", "中央网信与人工智能委员会", "中央巡视委员会",
]

# 议会九个专门委员会（《总设定·第六编》七；G-07）
COMMITTEES = [
    "财政经济委员会", "宪法与法律委员会", "监察与司法委员会",
    "科技教育文化委员会", "社会民生委员会", "外事委员会",
    "国防与安全委员会", "民族事务委员会", "资源环境与基建委员会",
]

# 国务院七大系统（《总设定·第六编》八·七大系统 2026 确认版；G-06 20 部＋2 委）
SYSTEMS = [
    ("1. 政务行政系统", "民政部、自然资源部",
     "中央政府办公厅、国家档案局、国家公务员管理总署"),
    ("2. 经济财政系统", "财政部、国家发展改革委员会、商务部",
     "税务总局、统计局、中央银行等 8 家直属机构"),
    ("3. 社会民生系统", "教育部、卫生健康委员会、人力资源和社会保障部",
     "住房与城乡建设部、文化和旅游部、农业农村部"),
    ("4. 国防军事系统", "国防部、退役军人事务部",
     "国防科技工业总局、国家军工管理总局、国家国防动员委员会"),
    ("5. 外交国际系统", "外交部",
     "国际发展合作署、海外事务总局、移民与出入境管理局、外交人员管理局"),
    ("6. 科技与基建系统", "科学技术部、工业和信息化部、交通运输部",
     "水利部、生态环境部；铁路、航天、能源等 7 家直属机构"),
    ("7. 政法与公共安全系统", "公安部、司法部、应急管理部",
     "国家市场监督管理总局、国家消防救援总局等 6 家直属机构"),
]


def build_institutions():
    c = Canvas(
        2200, 1320,
        "中华帝国中央国家机构树（2026）",
        "皇帝 → 中央政治委员会 → 政治局／议会／国务院／军委／监督司法｜"
        "据《总设定·第六编》《帝国主数据表》G-01～G-07《附录一》",
    )

    # 皇帝与中央政治委员会
    c.node(910, 128, 380, 56,
           [("皇帝", 22, 700, "#ffffff"), ("国家最高政治领导人", 14, 400, "#e6e8ea")],
           fill=FILL0, stroke=FILL0, name="皇帝")
    c.poly([(1100, 184), (1100, 204)], arrow=True)
    c.node(860, 204, 480, 58,
           [("中央政治委员会（79 人）", 18, 700),
            ("皇帝任主席；三品以上主官全体会议", 14, 400, MUTED)],
           fill=ACCENT_FILL, stroke=ACCENT, stroke_w=2.0, name="政委会")

    heads = [
        ("中央政治局", "27 人（9 常委＋18 委员）", 80, 360),
        ("国家议会", "720 席（第九届）", 470, 360),
        ("国务院", "22 个组成部门（20 部＋2 委）", 860, 560),
        ("中央军事委员会", "皇帝兼主席", 1450, 330),
        ("监督·司法·安全", "纪委·监委·两院·宪法法院·审计院", 1810, 340),
    ]
    c.poly([(1100, 262), (1100, 274)])
    c.poly([(1100, 274), (260, 274), (260, 286)])
    c.poly([(1100, 274), (650, 274), (650, 286)])
    c.poly([(1140, 274), (1140, 286)])
    c.poly([(1100, 274), (1615, 274), (1615, 286)])
    c.poly([(1100, 274), (1980, 274), (1980, 286)])
    for name, sub, hx, hw in heads:
        c.node(hx, 286, hw, 64, [(name, 19, 700), (sub, 14, 400, MUTED)],
               fill=FILL2, stroke=BORDER, stroke_w=2.0, name=name)

    # 政治局 → 常委会 → 政治口机构 → 皇族委员会
    c.poly([(260, 350), (260, 380)], arrow=True)
    c.node(80, 380, 360, 58, [("中央政治局常务委员会", 18, 700), ("9 人", 15, 400, MUTED)],
           name="常委会")
    c.poly([(260, 438), (260, 468)], arrow=True)
    c.panel(80, 468, 360, 300, "中央政治口机构（10 个）")
    c.items(96, 530, POLITICAL, pitch=24, size=14)
    c.poly([(260, 768), (260, 788)], arrow=True)
    c.node(80, 788, 360, 54, [("中央办公厅 → 皇族委员会（三品）", 15, 700)],
           fill=FILL1, stroke=ACCENT, name="皇族委员会")

    # 议会 → 常委会 → 九专委
    c.poly([(650, 350), (650, 380)], arrow=True)
    c.node(470, 380, 360, 58, [("国家议会常务委员会", 18, 700), ("第九届 61 席", 15, 400, MUTED)],
           name="议会常委会")
    c.poly([(650, 438), (650, 468)], arrow=True)
    c.panel(470, 468, 360, 300, "九个专门委员会")
    c.items(486, 530, COMMITTEES, pitch=26, size=14)

    # 国务院 → 七大系统 → 22 个组成部门
    c.poly([(1140, 350), (1140, 366), (846, 366), (846, 1094)])
    for i, (sys_name, depts, sub) in enumerate(SYSTEMS):
        y = 376 + i * 112
        c.poly([(846, y + 46), (858, y + 46)])
        c.node(860, y, 560, 104,
               [(sys_name, 16, 700), (depts, 14, 400, INK), (sub, 14, 400, MUTED)],
               fill=FILL2 if i % 2 == 0 else "#ffffff", stroke=BORDER,
               align="left", name=sys_name)

    # 军委 → 四支部队与警卫局
    c.poly([(1615, 350), (1615, 366), (1440, 366), (1440, 671)])
    forces = ["陆军八大军区", "海军三大舰队", "空军八军区空军",
              "战略力量（火箭军）", "中央警卫局（直属）"]
    for i, f in enumerate(forces):
        y = 380 + i * 66
        c.poly([(1440, y + 27), (1458, y + 27)])
        c.node(1460, y, 330, 54, [(f, 16, 700)], fill=FILL2, stroke=BORDER,
               name=f)

    # 监督与司法线
    c.poly([(1980, 350), (1980, 366), (1800, 366), (1800, 803)])
    watch = ["中央纪律检查委员会", "国家监察委员会", "最高人民法院",
             "最高人民检察院", "帝国宪法法院", "帝国审计院", "国家安全委员会"]
    for i, wname in enumerate(watch):
        y = 380 + i * 66
        c.poly([(1800, y + 27), (1818, y + 27)])
        c.node(1820, y, 330, 54, [(wname, 16, 700)], fill=FILL2, stroke=BORDER,
               name=wname)

    # 皇帝的三重宪制身份（《总设定·第四编》一·皇帝的地位）
    c.panel(80, 880, 750, 210, "皇帝的三重宪制身份")
    c.items(100, 930, [
        "中央政治委员会主席：召集并主持政治局常委会，议程由皇帝确定",
        "国家议会常务委员会主席：皇权与民意机关的宪制联结",
        "中央军委主席：国家最高统帅，军队宣誓对象为帝国",
        "皇权冻结程序：中央政治委员会过 80% 同意可冻结或罢免皇帝",
    ], pitch=40, size=15)

    c.text(60, 1250,
           "注：机构级别见《附录一·机构品级总表》——一级一品（政委会／议会／军委），二级二品（政治局、国务院、两院、纪委、监委、审计院等），"
           "三级三品（22 个组成部门、皇族委员会）。",
           14, 400, FAINT)
    c.text(60, 1278,
           "政委会 79 人、政治局 27 人、常委会 9 人、议会 720 席、常委会 61 席、专委 9 个均为 2026.12 口径（G-01～G-07）。",
           14, 400, FAINT)
    return c


# ---------------------------------------------------------------- 三、军政编制图

ARMY = [
    ("军区", "约 2 个军", "约 305,000 人", "司令＝准帅（三品）"),
    ("军", "10 个旅", "约 152,500 人", "军长＝中将（五品）"),
    ("旅", "10 个营", "标准满编 15,250 人", "旅长＝大校（七品）"),
    ("营", "10 个连", "1,500 人", "营长＝中校（九品）"),
    ("连", "10 个班", "150 人", "连长＝上尉（吏一）"),
    ("班", "标准班 15 人", "最小战斗单元", "班长＝少尉（吏三）"),
]

NAVY = [
    ("舰队", "6 个支队", "三大舰队合计约 720 艘", "司令＝中将（五品）"),
    ("支队", "40 艘主力舰", "护卫 28＋驱逐 4＋巡洋 8", "每舰队 6 个支队"),
    ("舰艇", "护卫舰 45 人", "驱逐舰 75 人", "巡洋舰 150 人"),
    ("连（舰内）", "3 个班", "水兵班 5 人", "舰内编成"),
    ("班（舰内）", "5 人", "连＝3 个班", "舰内最小编成"),
]

AIR = [
    ("空军军", "4 个旅", "1,200 架作战机", "军长＝中将"),
    ("旅", "5 个大队", "300 架", "旅长＝大校"),
    ("大队", "4 个中队", "60 架", "每旅 5 个大队"),
    ("中队", "3 个小队", "15 架", "每大队 4 个中队"),
    ("小队", "5 架／15 人", "每中队 3 个小队", "空军末端编成"),
]

# 八大军区（F-05：京畿、东北、蒙古、西北、华北、江南、云贵、青藏）
MILITARY_REGIONS = ["京畿军区", "东北军区", "蒙古军区", "西北军区",
                    "华北军区", "江南军区", "云贵军区", "青藏军区"]


def _chain(c, y, nodes, box_w, gap, start):
    xs = [start + i * (box_w + gap) for i in range(len(nodes))]
    for i, (title, l2, l3, l4) in enumerate(nodes):
        c.node(xs[i], y, box_w, 126,
               [(title, 20, 700), (l2, 15, 400, INK), (l3, 15, 400, INK),
                (l4, 14, 400, MUTED)],
               fill=FILL2, stroke=BORDER, stroke_w=1.8, name=title)
        if i:
            cx = xs[i] - gap / 2.0
            c.poly([(cx - 12, y + 63), (cx + 12, y + 63)], width=2.0, arrow=True)


def build_military():
    c = Canvas(
        2300, 1480,
        "中华帝国军政层级与编制图（2026）",
        "军委 → 军种 → 军区／军／旅／营／连／班｜据《总设定·第九编》《全国军事编制设定(2026)》《附录二》",
    )

    c.node(920, 128, 460, 56,
           [("皇帝", 22, 700, "#ffffff"), ("国家最高统帅 · 中央军委主席", 14, 400, "#e6e8ea")],
           fill=FILL0, stroke=FILL0, name="皇帝")
    c.poly([(1150, 184), (1150, 206)], arrow=True)
    c.node(890, 206, 520, 58,
           [("中央军事委员会", 20, 700), ("副主席＝中帅／常务副主席＝元帅", 14, 400, MUTED)],
           fill=ACCENT_FILL, stroke=ACCENT, stroke_w=2.0, name="中央军委")

    services = [("陆军", "八大军区（对应八州）", 80), ("海军", "北海／东海／南海舰队", 600),
                ("空军", "八军区空军（各 1 个军）", 1120),
                ("战略力量", "火箭军 · 直属军委", 1640)]
    c.poly([(1150, 264), (1150, 278), (330, 278), (330, 292)])
    c.poly([(1150, 278), (850, 278), (850, 292)])
    c.poly([(1150, 278), (1370, 278), (1370, 292)])
    c.poly([(1150, 278), (1890, 278), (1890, 292)])
    for i, (name, sub, sx) in enumerate(services):
        c.node(sx, 292, 500, 56, [(name, 19, 700), (sub, 14, 400, MUTED)],
               fill=FILL2, stroke=BORDER, stroke_w=1.8, name=name)

    # 一、陆军
    c.text(60, 392, "一、陆军编制链：军委 → 军区 → 军 → 旅 → 营 → 连 → 班", 19, 700, INK)
    _chain(c, 412, ARMY, 330, 44, 45)
    c.text(60, 556, "陆军八大军区（对应八州）· 每军区约 2 个军，野战合计 16 个军", 15, 400, MUTED)
    for i, region in enumerate(MILITARY_REGIONS):
        c.node(38 + i * 280, 570, 264, 52,
               [(region, 16, 700), ("约 2 个军", 14, 400, MUTED)],
               fill="#ffffff", stroke=BORDER, name=region)

    # 二、海军
    c.text(60, 672, "二、海军编制链：军委 → 舰队 → 支队 → 舰艇 → 连（舰内） → 班（舰内）",
           19, 700, INK)
    _chain(c, 692, NAVY, 400, 40, 70)
    c.text(70, 852,
           "三大舰队：北海／东海／南海，各 6 个支队、合计约 720 艘主力舰、航母 9 艘；"
           "另有护航舰队 600 艘（高速巡洋舰 120＋驱逐舰 480）",
           15, 400, MUTED)

    # 三、空军
    c.text(60, 920, "三、空军编制链：军委 → 军 → 旅 → 大队 → 中队 → 小队", 19, 700, INK)
    _chain(c, 940, AIR, 400, 40, 70)
    c.text(70, 1100,
           "八军区空军（每军区 1 个空军军，共 8 个军）；全军作战机约 12,800 架"
           "（8×1,200＋直属 3,200），空勤约 38,400 人",
           15, 400, MUTED)

    # 四、直属军委
    c.text(60, 1148, "四、直属军委的力量与院校科研联勤", 19, 700, INK)
    c.node(45, 1162, 2210, 62,
           [("战略力量（火箭军·二次打击·防御性威慑）／太空与网络力量／院校·科研·联勤保障体系／中央警卫局",
             16, 400, INK)],
           fill=FILL2, stroke=BORDER, name="直属力量")

    # 兵力口径
    stats = [("陆军", "约 300 万人", "八大军区 16 个军＋边海防等"),
             ("空军", "12,800 架", "作战机；空勤 38,400 人"),
             ("海军", "720 艘", "主力舰；航母 9 艘"),
             ("护航舰队", "600 艘", "高速巡洋舰 120＋驱逐舰 480")]
    for i, (label, big, note) in enumerate(stats):
        c.node(45 + i * 565, 1258, 520, 108,
               [(label, 15, 400, MUTED), (big, 26, 700, ACCENT), (note, 14, 400, MUTED)],
               fill="#ffffff", stroke=BORDER, stroke_w=1.8, name=label)

    c.text(60, 1412,
           "注：旅满编 15,250 人（含旅部及直属 400 人）；军区≈2 个军、军＝10 旅、旅＝10 营、营＝10 连、连＝10 班、班＝15 人。",
           14, 400, FAINT)
    return c


# ---------------------------------------------------------------- 四、帝国时间轴

# （公元，主事件，副注，时代序号）
# 时代：1 建国与制度奠基 1700—1741｜2 帝制运行 1742—1930｜3 大革命与宪制 1930—1986｜4 当代 1986—2026
TIMELINE = [
    (1700, "太祖朱承乾登基，国号中华帝国，定都长安",
     "后世定为「制度元年」；1 月 1 日为国庆节", 1),
    (1718, "《推恩封令》：爵位与行政权切割",
     "封地推恩，嫡长袭降一等、余子降二等", 1),
    (1720, "《国政六策》：爵位不入官序",
     "任官以考选；监察、检察、司法分立", 1),
    (1742, "太宗朱承祐继位，改元绍统",
     "行政去人格化，七州运转成熟", 2),
    (1771, "世宗朱载文继位，改元格致",
     "年号取「格物致知」，工业化启动", 2),
    (1805, "帝国史上第一次制度化皇位交接",
     "皇储经政治学院→基层→地方→省→州→中央部门考核后继位", 2),
    (1836, "宪宗朱翊武继位，改元靖远",
     "边疆军府改省；「州管行政，军权归中央」入典", 2),
    (1868, "宣宗朱翊明继位，改元承平",
     "全国铁路电报网贯通；世界第一工业强国", 2),
    (1872, "《停封地令》：封地改年金",
     "贵族免税与地税并轨；边疆改省同批推行", 2),
    (1902, "恭宗朱弘基继位，改元维新",
     "一战武装中立；帝国黄金时代（1919—1930）", 2),
    (1930, "肃宗朱弘宪继位，改元革鼎",
     "恭宗从弟；前半生五次改革被消解", 2),
    (1978, "肃宗宣布「帝国进入非常时期」",
     "革鼎四十八年，全国制度大革命爆发", 3),
    (1981, "肃宗驾崩；穆宗朱弘远继位，改元承宪",
     "遗训「朕不能替后世决定改革的终点」", 3),
    (1986, "《中华帝国宪法》颁布，大革命结束",
     "议会 720 席；首届八州州代会；宪法日入法定纪念日", 3),
    (1990, "中发〔1990〕7 号：查贪查腐专项斗争",
     "承宪九年，大革命后第一次全国性执刀体检", 4),
    (2015, "穆宗崩；今上朱昭文于凝命殿即位",
     "宪法法院院长监誓；次年元旦改元继文", 4),
    (2016, "皇室事务委员会改称皇族委员会",
     "列中央办公厅下属机构，三品州部级", 4),
    (2020, "开国三百二十周年阅兵",
     "国家广场；皇帝检阅", 4),
    (2025, "胜利八十周年阅兵",
     "9 月 2 日，国家广场", 4),
    (2026, "继文改制收官",
     "九常委、二十七名政治局委员、45 个省级单位（43 省＋2 市）", 4),
]

ERA_NAMES = [
    (1, "建国与制度奠基 1700—1741"),
    (2, "帝制运行 1742—1930"),
    (3, "大革命与宪制 1930—1986"),
    (4, "当代 1986—2026"),
]
ERA_COLOR = {1: ACCENT, 2: "#6b7280", 3: ACCENT, 4: "#9aa1a9"}


def build_timeline():
    c = Canvas(
        1700, 1760,
        "中华帝国编年主轴（1700—2026）",
        "制度元年 → 十帝更替 → 1978 大革命 → 1986 宪制定型 → 2026 继文改制｜"
        "据《中华帝国编年史 1700—2026》附一、附三",
    )
    for i, (era, label) in enumerate(ERA_NAMES):
        bx = 60 + i * 410
        c.add(f'<rect x="{bx}" y="126" width="14" height="14" rx="3" fill="{ERA_COLOR[era]}"/>')
        c.text(bx + 22, 139, label, 15, 400, MUTED)

    pitch, card_h, x0 = 78, 58, 170
    last_y = x0 + (len(TIMELINE) - 1) * pitch + card_h
    c.add(f'<line x1="300" y1="150" x2="300" y2="{last_y + 8}" '
          f'stroke="#d7dade" stroke-width="2"/>')
    for i, (year, title, note, era) in enumerate(TIMELINE):
        y = x0 + i * pitch
        c.add(f'<rect x="350" y="{y}" width="1250" height="{card_h}" rx="6" '
              f'fill="{FILL2}" stroke="#e3e5e8" stroke-width="1"/>')
        c.add(f'<rect x="350" y="{y}" width="7" height="{card_h}" rx="3" '
              f'fill="{ERA_COLOR[era]}"/>')
        c.text(250, y + 25, str(year), 25, 700, INK, "end")
        c.add(f'<circle cx="300" cy="{y + 29}" r="6" fill="{ERA_COLOR[era]}"/>')
        c.add(f'<circle cx="300" cy="{y + 29}" r="11" fill="none" '
              f'stroke="{ERA_COLOR[era]}" stroke-width="1.2" opacity="0.45"/>')
        c.text(374, y + 27, title, 17, 700, INK)
        c.text(374, y + 49, note, 14, 400, MUTED)
        c.nodes.append((350, y, 1250, card_h, f"{year}"))

    c.text(60, 1732,
           "注：年号为「逾年改元」，登基当年称即位年、次年为元年（《编年史》附三·换算规则）；"
           "1978—1986 为大革命全程，1986.03 宪法颁布即大革命结束。",
           14, 400, FAINT)
    return c


# ---------------------------------------------------------------- 自检与输出

SPECS = [
    ("图表·皇室家系图(2026).svg", build_family),
    ("图表·中央机构树(2026).svg", build_institutions),
    ("图表·军政编制图(2026).svg", build_military),
    ("图表·帝国时间轴(2026).svg", build_timeline),
]


def audit(c, svg, name, gap=12):
    """几何自检：节点越界 / 节点间距 <gap / 文字溢出 / 字号 <14 / 外部引用。"""
    bad = []
    for i, (x, y, w, h, label) in enumerate(c.nodes):
        if x < 0 or y < 0 or x + w > c.w or y + h > c.h:
            bad.append(f"越界：{label}")
        for j in range(i + 1, len(c.nodes)):
            x2, y2, w2, h2, label2 = c.nodes[j]
            if (x < x2 + w2 + gap / 2 and x2 < x + w + gap / 2
                    and y < y2 + h2 + gap / 2 and y2 < y + h + gap / 2):
                bad.append(f"重叠/过近：{label} ↔ {label2}")
    for el in c.bounds:
        bad.append(f"文字出界：{el[0]}")
    for el in c.overflows:
        bad.append(f"文字超宽：{el[0]}（估 {el[1]}px > 可用 {el[2]}px）")
    if any(sz < 14 for sz in c.sizes):
        bad.append(f"字号小于 14：{sorted(set(s for s in c.sizes if s < 14))}")
    if "href" in svg or "url(http" in svg or "@import" in svg:
        bad.append("存在外部引用（href / url(http / @import）")
    for m in re.finditer(r'font-family="([^"]+)"', svg):
        if m.group(1) != FONT:
            bad.append(f"font-family 不合规：{m.group(1)}")
            break
    try:
        root = ET.fromstring(svg)
        if not root.tag.endswith("svg"):
            bad.append(f"根元素异常：{root.tag}")
    except ET.ParseError as exc:
        bad.append(f"XML 非法：{exc}")
    return bad


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    unknown = [a for a in argv if a != "--check"]
    if unknown:
        print("用法：py -3 tools/render_diagrams.py [--check]")
        return 2
    check_only = "--check" in argv
    if not os.path.isdir(ASSETS):
        print(f"缺少目录：{ASSETS}")
        return 2

    failures = 0
    for fname, builder in SPECS:
        path = os.path.join(ASSETS, fname)
        canvas = builder()
        svg = canvas.svg()
        problems = audit(canvas, svg, fname)
        rel = os.path.relpath(path, ROOT).replace(os.sep, "/")

        if check_only:
            if not os.path.exists(path):
                print(f"[缺失] {rel}")
                failures += 1
                continue
            try:
                ET.parse(path)
                xml_ok = "XML 合法"
            except ET.ParseError as exc:
                xml_ok = f"XML 非法：{exc}"
                failures += 1
        else:
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(svg)
            try:
                ET.parse(path)
                xml_ok = "XML 合法"
            except ET.ParseError as exc:
                xml_ok = f"XML 非法：{exc}"
                failures += 1

        if problems:
            failures += 1
            print(f"[问题] {rel}  节点 {len(canvas.nodes)}")
            for p in problems[:10]:
                print(f"        · {p}")
        else:
            verb = "自检" if check_only else "生成"
            print(f"[{verb}] {rel}  节点 {len(canvas.nodes)}  {xml_ok}  "
                  f"重叠 0  越界 0  溢出 0  字号 ≥14")

    print("全部通过（4/4）。" if failures == 0 else f"存在 {failures} 处问题。")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
