"""帝国陆军元帅礼服（2026）——尺寸、配色、衔级参数（单一来源）。

纯 Python，不 import bpy：构建脚本、断言与 2D 草图共用同一份数。
坐标约定：人物面朝 -Y，+X 为人物**左侧**，+Z 向上，脚底 z=0，单位米。

依据：
  - 《国家象征物(2026)》  帝国红 #C8102E / 金 #C9A227 / 金瓯永固 / 城墙·蟠龙·稻穗·齿轮
  - 《市井与物价(2026)》  文官典礼礼服「立领＋金线（三品上）/银线（四品下）」；军衔在肩
  - 《总设定·附录二》     帅官三级，元帅一品（军委主席／常务副主席）
  - tools/insignia        帅官三等肩章：玄黑缎地、金银丝竖杠、大帅星、麦穗环（336°/上口 24°）
  - 作者 2026-11-29 裁决   立姿元帅、1930s 黑大氅式、全套仪典（佩剑＋勋章＋白手套＋绶带）
"""

import math

# ------------------------------------------------------------------ 配色（sRGB）
SRGB = {
    "xuan_black": "#0E1014",    # 玄黑：大氅呢料主色（秦以黑为尊）
    "black_wool": "#15171C",    # 呢料受光面
    "black_silk": "#0A0B0D",    # 内衬／深缝
    "imperial_red": "#C8102E",  # 帝国红：里衬、帽墙、绶带、裤线
    "deep_red": "#8E0C21",      # 赤色暗部
    "gold": "#C9A227",          # 金：元帅衔饰
    "gold_light": "#E3C05A",    # 金高光
    "silver": "#C9CDD2",        # 银（备用／次级衔）
    "patent": "#08090B",        # 漆皮长靴
    "glove": "#E9E5DA",         # 白手套
    "skin": "#7C5C46",          # 肤色（原 #4A423C「面部压暗」把五官压没了；按 PLAN §4 的 #8A6A55 折中压一档）
    "steel": "#7A8086",         # 剑身
    "leather": "#121316",       # 腰带／剑鞘皮
    "eye": "#050506",           # 眼窝
    "mannequin": "#7C776E",     # 人偶头（无面部表情）
    "shirt": "#1E2229",         # 黑衬衫（比大氅略亮一档）
    "tie": "#121418",           # 黑领带
    "shoe": "#0A0B0D",          # 黑皮鞋
}


def srgb_lin(hexstr):
    """sRGB 十六进制 → 线性 RGB（Blender 用线性色）。"""
    h = hexstr.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


# 材质表：色名 / 粗糙度 / 金属度 / 备注
MATERIALS = {
    "coat":      dict(color="xuan_black", rough=0.90, metal=0.0, sheen=0.10),
    "wool":      dict(color="black_wool", rough=0.88, metal=0.0, sheen=0.30),
    "silk":      dict(color="black_silk", rough=0.45, metal=0.0),
    "lining":    dict(color="imperial_red", rough=0.52, metal=0.0),   # 赤色里衬
    "sash":      dict(color="imperial_red", rough=0.55, metal=0.0),   # 绶带
    "gold":      dict(color="gold", rough=0.26, metal=1.0),
    "gold_soft": dict(color="gold_light", rough=0.34, metal=0.95),
    "silver":    dict(color="silver", rough=0.22, metal=1.0),
    "patent":    dict(color="patent", rough=0.45, metal=0.0, coat=0.05),
    "glove":     dict(color="glove", rough=0.72, metal=0.0),
    "skin":      dict(color="skin", rough=0.62, metal=0.0),
    "steel":     dict(color="steel", rough=0.18, metal=1.0),
    "leather":   dict(color="leather", rough=0.38, metal=0.0),
    "eye":       dict(color="eye", rough=0.35, metal=0.0),
    "trouser":   dict(color="xuan_black", rough=0.90, metal=0.0, sheen=0.08),
    "backdrop":  dict(color="black_wool", rough=0.95, metal=0.0),
    "mannequin": dict(color="mannequin", rough=0.52, metal=0.0),
    "imperial_red": dict(color="imperial_red", rough=0.60, metal=0.0),
    "deep_red":  dict(color="deep_red", rough=0.60, metal=0.0),
    "shirt":     dict(color="shirt", rough=0.78, metal=0.0),
    "tie":       dict(color="tie", rough=0.72, metal=0.0),
    "shoe":      dict(color="shoe", rough=0.24, metal=0.0, coat=0.35),
}

# ------------------------------------------------------------------ 人体（米）
FIG = dict(
    height=1.860,      # 头顶（不含帽）
    chin=1.625,
    brow=1.744,
    shoulder=1.505,
    chest=1.380,
    waist=1.075,
    hip=0.950,
    knee=0.520,
    ankle=0.090,
    sole=0.000,
    head_w=0.083,      # 头半宽
    head_d=0.099,      # 头半深
    neck_r=0.058,
    shoulder_half=0.245,
    hip_half=0.125,    # 单腿髋心距
)

# 躯干剖面（z, 半宽, 半深）——呢料内的人体／内衣，被大氅遮住
BODY = [
    (1.545, 0.175, 0.100),
    (1.505, 0.210, 0.118),
    (1.400, 0.200, 0.120),
    (1.280, 0.185, 0.113),
    (1.160, 0.170, 0.104),
    (1.075, 0.160, 0.098),
    (0.950, 0.185, 0.108),
]

# 头部剖面（z, 半宽, 半深, y 偏移）——下颌到颅顶
HEAD = [
    (1.618, 0.034, 0.046, 0.014),
    (1.632, 0.052, 0.064, 0.010),
    (1.650, 0.068, 0.082, 0.006),
    (1.672, 0.080, 0.094, 0.003),
    (1.700, 0.086, 0.101, 0.001),
    (1.730, 0.088, 0.105, 0.000),
    (1.765, 0.088, 0.105, 0.000),
    (1.800, 0.080, 0.094, -0.002),
    (1.818, 0.066, 0.078, -0.003),
    (1.828, 0.046, 0.055, -0.004),
    (1.833, 0.020, 0.026, -0.004),
]

# ------------------------------------------------------------------ 大氅（外层）
COAT = dict(
    hem=0.455,          # 下摆（及小腿，参考图 24.5% 身高处）
    collar_bottom=1.545,
    collar_top=1.622,   # ≈ 下颌
    vent_top=0.900,     # 后开衩起点
    overlap_x=-0.050,   # 双排扣搭门边线（人物右前）
    buttons_z=[1.330, 1.210, 1.090],
    button_x=0.072,
    button_r=0.0125,
    belt_z=1.075,
    belt_h=0.058,
    exp=2.1,            # 超椭圆指数：接近椭圆，避免“平板侧片”明暗断层
)

# 大氅剖面（z, 半宽, 半深）——从领口经肩到下摆
COAT_PROFILE = [
    (1.562, 0.112, 0.100),   # 领口（藏于立领内）
    (1.545, 0.148, 0.112),   # 肩坡
    (1.530, 0.190, 0.134),   # 肩坡过渡（旧版此处两环跳 90 mm，硬三角）
    (1.516, 0.222, 0.149),
    (1.510, 0.238, 0.155),   # 肩线
    (1.440, 0.234, 0.165),
    (1.380, 0.230, 0.172),
    (1.280, 0.210, 0.158),
    (1.160, 0.195, 0.145),
    (1.075, 0.188, 0.138),   # 收腰（腰带处）
    (0.980, 0.202, 0.150),
    (0.860, 0.208, 0.162),
    (0.720, 0.214, 0.172),
    (0.580, 0.220, 0.180),
    (0.455, 0.222, 0.190),   # 及小腿（参考图下摆在高 24.5% 处；原 0.500 为及膝，偏高 4.5 cm）
]

# 袖（肩点 → 肘 → 腕），左袖屈肘按剑，右袖垂放
ARMS = {
    "left":  dict(path=[(0.160, 0.004, 1.532), (0.254, 0.020, 1.140), (0.270, 0.040, 0.858)],
                  radii=[0.070, 0.051, 0.043]),
    "right": dict(path=[(-0.160, 0.004, 1.532), (-0.254, 0.020, 1.140), (-0.270, 0.045, 0.858)],
                  radii=[0.070, 0.051, 0.043]),
}

# ------------------------------------------------------------------ 帽（大檐帽）
CAP = dict(
    band_bottom=1.750,
    band_top=1.788,
    band_a=0.096, band_b=0.108,       # 帽墙椭圆半轴（人偶头 0.088/0.105）
    crown_top=1.842,                  # 现代大檐帽：低冠、微扩口
    crown_a=0.118, crown_b=0.130,
    visor_out=0.064,                  # 帽檐短而窄
    visor_drop=0.030,
    visor_t=0.005,
    cord_z=1.766,                     # 绷紧的一道金辫（不是垂绳）
    bar_top=1.754,                    # 帽箍（帝国红）
    badge_z=1.778,
)

# ------------------------------------------------------------------ 肩章（帅官）
BOARD = dict(
    length=0.162, width=0.062, thick=0.013,
    y_in=-0.078, y_out=0.088,
    x=0.202, z=1.524, tilt_deg=11.0,   # 外低内高
    crown_r=0.0172,                    # 麦穗环半径
    star_r=0.0150,                     # 大帅星半径
)

RANK = dict(
    name="元帅", grade="一品",
    bars=3, bar_metal="gold",
    wreath=(12.0, 348.0),   # 336°，上口 24°（缺口朝领口）
    star_metal="gold",
    cuff_bars=3,
    trouser_stripes=2,      # 将官以上双红线
    cap_cords="gold",
    cap_band="imperial_red",
    sash="imperial_red",
    saber="gold",
)

# ------------------------------------------------------------------ 仪典配件
# 绶带：右肩前 → 左胯前，斜挎前胸；上端收在肩章下，下端垂穗
AIGUILLETTE = dict(
    cord_r=0.0032,
    path=[(-0.196, -0.056, 1.505), (-0.190, -0.112, 1.458),
          (-0.164, -0.148, 1.400), (-0.122, -0.160, 1.340),
          (-0.078, -0.160, 1.298), (-0.058, -0.158, 1.258)],
    loop=[(-0.196, -0.056, 1.505), (-0.214, 0.000, 1.518),
          (-0.200, 0.058, 1.492), (-0.170, 0.096, 1.440)],
    tips=2,
)

RIBBONS = dict(rows=3, cols=3, x0=0.052, dx=0.030, z0=1.336, dz=0.018,
               w=0.026, h=0.013)

NAMEPLATE = dict(x=-0.072, z=1.386, w=0.072, h=0.014)

BREAST_STAR = dict(x=0.092, z=1.258, r=0.048)

POCKET = dict(z=0.900, x=0.150, w=0.112, h=0.016, tilt_deg=16.0)

# 驳领（notch，右襟；左襟镜像）：(x, z) 外轮廓
LAPEL = dict(
    thick=0.010, out=0.012,
    # (z, 内缘 x, 外缘 x)；外缘在 1.455 处收一个 notch
    edge=[(1.515, 0.050, 0.112), (1.470, 0.047, 0.108),
          (1.455, 0.045, 0.090), (1.430, 0.043, 0.104),
          (1.380, 0.039, 0.096), (1.320, 0.034, 0.082)],
)
SHIRT = dict(x=0.050, z0=1.320, z1=1.520, out=0.008)
TIE = dict(w=0.024, z0=1.320, z1=1.505)
SHOE = dict(length=0.285, width=0.100, height=0.085)

SABER = dict(
    top=(0.255, 0.060, 0.990),   # 鞘口（左胯侧，贴左手指节）
    length=0.730,
    tilt_x_deg=-8.0,             # 刀尖向后
    tilt_y_deg=4.0,              # 刀尖略外
    blade_w=0.037, blade_t=0.017,
    guard_w=0.115, grip_l=0.095,
)

MEDALS = [
    dict(name="金瓯勋章", z=1.372, x=0.062, metal="gold", ribbon="imperial_red", disc_r=0.0170),
    dict(name="龙纹勋章", z=1.372, x=0.100, metal="silver", ribbon="deep_red", disc_r=0.0160),
    dict(name="城垣勋章", z=1.372, x=0.136, metal="steel", ribbon="silver", disc_r=0.0150),
]

COLLAR_TAB = dict(z=1.586, x=0.048, w=0.030, h=0.050, metal="gold")

CUFF = dict(bars=3, z0=0.858, dz=0.020, r=0.0032)

# ------------------------------------------------------------------ 靴／裤
BOOTS = dict(
    shaft_top=0.451, shaft_bottom=0.105,
    cuff_h=0.022,
    toe=-0.205, heel=0.072,
)
TROUSER = dict(
    top=0.980, knee_z=0.520,
    top_r=(0.092, 0.098), knee_r=(0.074, 0.080),
    stripe_w=0.010, stripe_gap=0.016,
)

# ------------------------------------------------------------------ 推导量／自检
def coat_profile_at(z):
    """大氅剖面在任意高度的半宽／半深（线性插值，供绶带贴面用）。"""
    pts = COAT_PROFILE
    if z >= pts[0][0]:
        return pts[0][1], pts[0][2]
    if z <= pts[-1][0]:
        return pts[-1][1], pts[-1][2]
    for (z0, a0, b0), (z1, a1, b1) in zip(pts, pts[1:]):
        if z1 <= z <= z0:
            t = (z - z1) / (z0 - z1)
            return a1 + (a0 - a1) * t, b1 + (b0 - b1) * t
    return pts[-1][1], pts[-1][2]


def point_on_coat(z, theta_deg, out=0.0):
    """大氅表面上一点：θ 从 +X 起算，270°＝正前。out 为沿外法线的额外偏移。"""
    a, b = coat_profile_at(z)
    th = math.radians(theta_deg)
    x = (a + out) * math.cos(th)
    y = (b + out) * math.sin(th)
    return (x, y, z)


def checks():
    """返回 [(名称, 是否通过, 说明)]；构建脚本与 check_uniform.py 共用。"""
    out = []
    out.append(("下摆在小腿", COAT["hem"] < FIG["knee"] and COAT["hem"] > 0.30,
                f"hem={COAT['hem']:.3f} < knee={FIG['knee']:.3f}"))
    out.append(("立领到下颌", abs(COAT["collar_top"] - FIG["chin"]) <= 0.012,
                f"collar_top={COAT['collar_top']:.3f} chin={FIG['chin']:.3f}"))
    out.append(("靴筒收于摆下", BOOTS["shaft_top"] <= COAT["hem"] - 0.004,
                f"boot_top={BOOTS['shaft_top']:.3f} hem={COAT['hem']:.3f}"))
    ca = coat_profile_at(FIG["chest"])[0]
    ba = 0.200
    out.append(("大氅胸围余量", ca > ba + 0.02, f"coat={ca:.3f} body={ba:.3f}"))
    out.append(("帽墙高于眉", CAP["band_bottom"] > FIG["brow"] - 0.002,
                f"band={CAP['band_bottom']:.3f} brow={FIG['brow']:.3f}"))
    ratio = BOARD["length"] / BOARD["width"]
    out.append(("肩章长宽比", 2.2 <= ratio <= 3.0, f"{ratio:.2f}"))
    out.append(("肩宽达标", 2 * FIG["shoulder_half"] >= 0.48,
                f"{2 * FIG['shoulder_half']:.3f}"))
    out.append(("绶带在摆上", max(p[2] for p in AIGUILLETTE["path"]) < COAT["collar_top"] and
                min(p[2] for p in AIGUILLETTE["path"]) > COAT["hem"],
                f"min_z={min(p[2] for p in AIGUILLETTE['path']):.3f}"))
    return out


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    bad = 0
    for name, ok, note in checks():
        print(("PASS " if ok else "FAIL ") + name + "  " + note)
        bad += 0 if ok else 1
    print("RESULT", "OK" if bad == 0 else f"{bad} FAIL")
