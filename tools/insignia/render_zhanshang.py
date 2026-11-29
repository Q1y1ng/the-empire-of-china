# -*- coding: utf-8 -*-
"""帅官三等肩章 · 配色草图程序化渲染（v2）。

口径（与《全国军事编制设定(2026)》第二编一致）：
    元帅（一品） / 中帅（二品） / 准帅（三品）

配色：玄黑缎地 + 金丝 / 银丝 / 黑丝平绣起凸。
    三道竖杠：准帅三银、中帅银·金·银、元帅三金。
    中央一颗大帅星，金色麦穗包裹：准帅 0%、中帅 40%、元帅 340°。

用法： python render_zhanshang.py [输出路径]
"""
from __future__ import annotations

import math
import os
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

# ---------------------------------------------------------------- 基本参数
SS = 2
OUT_W, OUT_H = 1560, 1130

BW, BH = 320, 680
BXS = [100, 620, 1140]
BY = 244

BAR_W, BAR_DX = 19, 50
STAR_R = 84
RING_R = 103
EMBLEM_CY = 0.505 * BH

GOLD = dict(
    deep=np.array([74, 47, 10], np.float32),
    mid=np.array([203, 160, 56], np.float32),
    light=np.array([245, 220, 146], np.float32),
    spec=np.array([255, 248, 220], np.float32),
)
SILV = dict(
    deep=np.array([50, 55, 64], np.float32),
    mid=np.array([134, 145, 158], np.float32),
    light=np.array([206, 217, 229], np.float32),
    spec=np.array([252, 254, 255], np.float32),
)
BLACK = dict(
    deep=np.array([8, 8, 10], np.float32),
    mid=np.array([17, 17, 21], np.float32),
    light=np.array([34, 34, 40], np.float32),
)

F_SERIF = "C:/Windows/Fonts/Source Han Serif SC Heavy (TrueType).ttf"
F_SANS_B = "C:/Windows/Fonts/msyhbd.ttc"
F_SANS = "C:/Windows/Fonts/msyh.ttc"
F_MONO = "C:/Windows/Fonts/Deng.ttf"

RANKS = [
    dict(name="准帅", order="三品", duty="军区司令 · 军种副司令 · 军种参谋长",
         bars=("silver", "silver", "silver"), border="silver", wreath=None, cross=False,
         note="三道银杠　｜　素面　｜　麦穗 0%",
         note2="银丝平绣，杠面平过；星自成一枚，环外留空"),
    dict(name="中帅", order="二品", duty="军委副主席 · 军种司令 · 总政治部主任",
         bars=("silver", "gold", "silver"), border="gold",
         wreath=(108.0, 252.0), cross=False,
         note="银 · 金 · 银　｜　麦穗 40%",
         note2="中杠金丝起凸半针；穗自下方环抱，上口敞开"),
    dict(name="元帅", order="一品", duty="军委主席 · 军委常务副主席",
         bars=("gold", "gold", "gold"), border="gold",
         wreath=(58.0, 302.0), cross=True,
         note="三道金杠　｜　麦穗 244°",
         note2="金丝双股缠杠；两茎自下方交成叉，上口开 116°"),
]


# ---------------------------------------------------------------- 小工具
_SPRITE_CACHE = {}


def px(v):
    return int(round(v * SS))


def _smooth1d(a, k):
    a = np.asarray(a, np.float32)
    if k <= 1:
        return a
    return np.convolve(a, np.ones(k, np.float32) / k, mode="same")


def box_blur(a, r):
    if r <= 0:
        return a
    r = int(round(r))
    k = 2 * r + 1
    pad = np.pad(a, ((0, 0), (r, r)), mode="edge")
    cs = np.cumsum(pad, axis=1, dtype=np.float32)
    cs = np.concatenate([np.zeros((a.shape[0], 1), np.float32), cs], axis=1)
    a = (cs[:, k:] - cs[:, :-k]) / k
    pad = np.pad(a, ((r, r), (0, 0)), mode="edge")
    cs = np.cumsum(pad, axis=0, dtype=np.float32)
    cs = np.concatenate([np.zeros((1, a.shape[1]), np.float32), cs], axis=0)
    return (cs[k:, :] - cs[:-k, :]) / k


def rgba(rgb, alpha):
    rgb = np.clip(rgb, 0, 255).astype(np.uint8)
    a = np.asarray(alpha, np.float32)
    if a.ndim == 0:
        a = np.full(rgb.shape[:2], float(a), np.float32)
    return Image.fromarray(np.dstack([rgb, np.clip(a, 0, 255).astype(np.uint8)]), "RGBA")


def rounded_mask(w, h, r_top, r_bot):
    m = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(m)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=r_bot, fill=255,
                        corners=(False, False, True, True))
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=r_top, fill=255,
                        corners=(True, True, False, False))
    d.rectangle([0, r_top, w - 1, h - 1 - r_bot], fill=255)
    return m


def erode(mask, r):
    r = int(round(r))
    return mask if r <= 0 else mask.filter(ImageFilter.MinFilter(2 * r + 1))


def drop_shadow(layer, blur, offset, opacity=0.55, color=(0, 0, 0)):
    a = layer.split()[3].filter(ImageFilter.GaussianBlur(blur))
    a = a.point(lambda v: int(v * opacity))
    sh = Image.new("RGBA", layer.size, color + (0,))
    sh.putalpha(a)
    return ImageChops.offset(sh, offset[0], offset[1])


def put(canvas, layer, pos):
    big = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    big.paste(layer, pos)
    return Image.alpha_composite(canvas, big)


def over(canvas, layer):
    return Image.alpha_composite(canvas, layer)


def gradient_rgb(size, c0, c1, p0, p1):
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    vx, vy = p1[0] - p0[0], p1[1] - p0[1]
    den = vx * vx + vy * vy or 1.0
    u = np.clip(((xx - p0[0]) * vx + (yy - p0[1]) * vy) / den, 0, 1)[..., None]
    return np.array(c0, np.float32) * (1 - u) + np.array(c1, np.float32) * u


# ---------------------------------------------------------------- 板身
def build_board(idx, rank, rng):
    W, H = px(BW), px(BH)
    mask = rounded_mask(W, H, px(9), px(30))

    # ---- 玄黑缎地：只做乘性明暗，保证是"黑" -------------------------
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    warp = _smooth1d(rng.normal(0, 1, W), 3)[None, :]
    weft = _smooth1d(rng.normal(0, 1, H), 3)[:, None]
    fine = box_blur(rng.normal(0, 1, (H, W)).astype(np.float32), 1)
    tex = 0.55 * warp + 0.22 * weft + 0.23 * fine
    field = np.array([15.0, 13.2, 12.6], np.float32)[None, None, :] * \
        (1.0 + 0.26 * tex)[..., None]

    # 缎面斜光
    band = np.exp(-(((xx * 0.80 + yy * 0.60) - 0.30 * (W + H)) / (0.20 * (W + H))) ** 2)
    field = field + 7.0 * band[..., None]
    # 上下微亮，模拟弧形受光
    field = field * (0.94 + 0.12 * np.exp(-((yy - H * 0.18) / (H * 0.55)) ** 2))[..., None]
    # 贴边压暗
    edge = np.clip(np.minimum(np.minimum(xx, W - 1 - xx) / 22.0,
                              np.minimum(yy, H - 1 - yy) / 22.0), 0, 1)
    field *= (0.45 + 0.55 * edge)[..., None]
    canvas = rgba(field, np.array(mask, np.float32))

    # ---- 三道竖杠 ---------------------------------------------------
    bar_len = px(0.925 * BH - 0.072 * BH)
    bar_y = px(0.072 * BH)
    for k, mat in enumerate(rank["bars"]):
        cx = px(BW / 2 + (k - 1) * BAR_DX)
        bw = px(BAR_W)
        layer = make_bar(bar_len, bw, GOLD if mat == "gold" else SILV, rng)
        x0 = cx - bw // 2
        canvas = put(canvas, drop_shadow(layer, px(2.4), (px(1.4), px(2.0)), 0.55), (x0, bar_y))
        canvas = put(canvas, layer, (x0, bar_y))

    # ---- 徽章底衬：星穗之前做一圈柔和压暗，把徽章从三道杠里"托"出来 ----
    d0 = np.hypot(xx - px(BW / 2), yy - px(EMBLEM_CY))
    halo = 1.0 - 0.40 * np.exp(-(d0 / (px(STAR_R) * 1.30)) ** 2.4)
    arr = np.array(canvas, np.float32)
    arr[..., :3] *= halo[..., None]
    canvas = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")

    # ---- 大帅星 -----------------------------------------------------
    star = make_star(px(STAR_R), STAR_R and GOLD, seed=7 + idx, rng=rng)
    scx, scy = px(BW / 2), px(EMBLEM_CY)
    spos = (scx - star.size[0] // 2, scy - star.size[1] // 2)
    glow = star.split()[3].filter(ImageFilter.GaussianBlur(px(20))).point(lambda v: int(v * 0.22))
    g = Image.new("RGBA", star.size, tuple(int(c) for c in GOLD["light"]) + (0,))
    g.putalpha(glow)
    canvas = put(canvas, g, spos)
    canvas = put(canvas, drop_shadow(star, px(7), (px(3), px(4)), 0.60), spos)
    canvas = put(canvas, star, spos)

    # ---- 麦穗 -------------------------------------------------------
    if rank["wreath"]:
        wreath = make_wreath(px(RING_R), rank["wreath"][0], rank["wreath"][1],
                             GOLD, np.random.default_rng(300 + idx),
                             cross=rank.get("cross", False))
        wpos = (scx - wreath.size[0] // 2, scy - wreath.size[1] // 2)
        canvas = put(canvas, drop_shadow(wreath, px(5), (px(2), px(3)), 0.45), wpos)
        canvas = put(canvas, wreath, wpos)

    # ---- 滚条 -------------------------------------------------------
    canvas = over(canvas, make_border(mask, rank))

    # ---- 全局编织叠层（乘性）+ 内缘起凸 -------------------------------
    twill = np.sin((xx + yy * 0.72) * (2 * np.pi / 2.4))
    arr = np.array(canvas, np.float32)
    arr[..., :3] *= (1.0 + 0.035 * twill)[..., None]
    canvas = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")

    bevel = ImageChops.subtract(mask, erode(mask, px(2.2)))
    a = np.array(bevel.filter(ImageFilter.GaussianBlur(px(1.0))), np.float32) / 255.0
    add = np.array([255, 243, 214], np.float32)[None, None, :] * (a[..., None] * 0.28)
    arr = np.array(canvas, np.float32)
    arr[..., :3] = arr[..., :3] + add * (arr[..., 3:4] / 255.0)
    canvas = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    return canvas


def make_bar(length, width, pal, rng):
    """刺绣织带：细密经线 + 纬向压线 + 两肋收暗，两端收针。"""
    u1 = np.linspace(0.0, 1.0, width, dtype=np.float32)[None, :]      # (1,w)
    uc = u1[0]                                                          # (w,)
    yy = np.arange(length, dtype=np.float32)[:, None]                   # (l,1)

    # 经线：约 1.7 逻辑像素一股
    phase = rng.uniform(0, 2 * np.pi)
    period = max(2.0, px(1.7))
    threads = np.sin(uc * 2 * np.pi * width / period + phase)[None, :]
    tb = _smooth1d(rng.normal(0, 1, width), 1)
    tb = (tb / (np.abs(tb).max() + 1e-9))[None, :]
    col = 1.0 + 0.075 * threads + 0.10 * tb

    # 股线松紧的纵向起伏
    streak = _smooth1d(rng.normal(0, 1, length), 9)[:, None]
    along = 1.0 + 0.07 * (streak / (np.abs(streak).max() + 1e-9))

    # 纬向压线
    weft_p = px(3.6)
    weft = 1.0 + 0.022 * np.sin(np.linspace(0, 2 * np.pi * length / weft_p, length,
                                            dtype=np.float32))[:, None]

    # 缎面：平过为主，仅两肋微收；斜纹（绫）是编织感的关键
    prof = 0.90 + 0.10 * np.exp(-((u1 - 0.44) / 0.34) ** 2)             # (1,w)
    edge = np.clip(np.minimum(u1, 1 - u1) / 0.09, 0, 1) ** 0.6
    prof = prof * (0.52 + 0.48 * edge)
    twill_p = px(6.5)
    twill = 1.0 + 0.055 * np.sin((u1 * width * 1.5 + yy * 1.9) * 2 * np.pi / twill_p)
    rgb = pal["mid"] * 0.90 * (prof * col * along * weft * twill)[..., None]

    soft = np.exp(-((u1 - 0.42) / 0.30) ** 2)
    rgb = rgb + pal["light"] * (soft * 0.07)[..., None]

    # 两端收针
    cap = np.clip(np.minimum(yy, length - 1 - yy) / px(4.0), 0, 1)
    rgb = rgb * (0.62 + 0.38 * cap)[..., None]

    alpha = np.array(rounded_mask(width, length, px(2.5), px(2.5)), np.float32)
    inner = np.array(erode(rounded_mask(width, length, px(2.5), px(2.5)), px(1.0)), np.float32)
    rim = (np.clip(alpha - inner, 0, 255) / 255.0)[..., None]
    rgb = rgb * (1 - 0.45 * rim) + pal["deep"] * (0.45 * rim)
    return rgba(rgb, alpha)


def make_star(R, pal, seed=0, rot=-90.0, rng=None):
    pad = int(R * 0.24)
    size = int(2 * (R + pad))
    cx = cy = size / 2.0
    outer, inner = [], []
    for i in range(5):
        a = math.radians(rot + i * 72)
        outer.append((cx + R * math.cos(a), cy + R * math.sin(a)))
        b = math.radians(rot + i * 72 + 36)
        inner.append((cx + R * 0.382 * math.cos(b), cy + R * 0.382 * math.sin(b)))

    rgb = np.zeros((size, size, 3), np.float32)
    alpha = np.zeros((size, size), np.float32)
    light = np.array([-0.60, -0.80], np.float32)

    for i in range(5):
        for side in (0, 1):
            if side == 0:
                tri = ((cx, cy), outer[i], inner[i])
            else:
                tri = ((cx, cy), inner[i], outer[(i + 1) % 5])
            m = Image.new("L", (size, size), 0)
            ImageDraw.Draw(m).polygon(tri, fill=255)
            ma = np.array(m, np.float32) / 255.0
            ys, xs = np.nonzero(ma > 0.5)
            if len(xs) == 0:
                continue
            proj = xs * light[0] + ys * light[1]
            u = (proj - proj.min()) / (proj.max() - proj.min() + 1e-6)
            u = 0.14 + 0.86 * u
            # 明暗交替成"风车"棱面
            if side == 1:
                c0, c1 = pal["mid"] * 1.02, pal["light"] * 1.04
            else:
                c0, c1 = pal["mid"] * 0.58, pal["mid"] * 0.92
            col = c0[None, :] * (1 - u[:, None]) + c1[None, :] * u[:, None]
            rgb[ys, xs] = col
            alpha = np.maximum(alpha, ma * 255.0)

    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    d = np.hypot(xx - cx, yy - cy) / R
    # 金属球面高光
    hx, hy = cx - R * 0.30, cy - R * 0.34
    spec = np.exp(-(((xx - hx) ** 2 + (yy - hy) ** 2) / (R * 0.42) ** 2))
    rgb = rgb + pal["spec"][None, None, :] * (spec * 0.16)[..., None]
    # 中心略压暗，棱脊更亮
    rgb *= (0.90 + 0.18 * np.clip(d, 0, 1) ** 0.5)[..., None]
    img = rgba(np.clip(rgb, 0, 255), alpha)

    d_ = ImageDraw.Draw(img)
    pts = []
    for i in range(5):
        pts += [outer[i], inner[i]]
    d_.line(pts + [pts[0]], fill=tuple(int(c) for c in pal["deep"] * 0.85) + (255,),
            width=max(2, int(R * 0.030)), joint="curve")
    # 棱脊高光
    for i in range(5):
        d_.line([(cx, cy), outer[i]], fill=tuple(int(c) for c in pal["spec"]) + (120,),
                width=max(1, int(R * 0.020)))
        j = (i + 1) % 5
        d_.line([(cx, cy), inner[i]], fill=tuple(int(c) for c in pal["mid"]) + (55,),
                width=max(1, int(R * 0.012)))
    # 外缘内亮线
    d_.line(pts + [pts[0]], fill=tuple(int(c) for c in pal["light"]) + (90,),
            width=max(1, int(R * 0.010)))
    return img


def grain_sprite(pal, rng, length, width):
    """一枚麦粒：尖端朝 +x。"""
    w, h = int(length), int(width)
    pad = 3
    img = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    top, bot = [], []
    for i in range(33):
        t = i / 32.0
        x = pad + t * (w - 1)
        y = (h / 2.0) * (math.sin(math.pi * t ** 0.86) ** 0.86)
        top.append((x, pad + h / 2.0 - y))
        bot.append((x, pad + h / 2.0 + y))
    d.polygon(top + bot[::-1], fill=tuple(int(c) for c in pal["mid"]))
    arr = np.array(img, np.float32)
    yy, xx = np.mgrid[0:img.size[1], 0:img.size[0]].astype(np.float32)
    u = np.clip((xx - pad) / max(w - 1, 1), 0, 1)
    col = pal["mid"] * 0.80 * (1 - u[..., None]) + pal["light"][None, None, :] * (u[..., None] ** 1.2)
    inside = arr[..., 3] > 8
    arr[..., :3] = np.where(inside[..., None], col, 0.0)
    # 腹沟暗线
    m = Image.new("L", img.size, 0)
    ImageDraw.Draw(m).line([(pad + w * 0.10, pad + h * 0.5), (pad + w * 0.98, pad + h * 0.5)],
                           fill=1, width=1)
    marr = np.array(m, np.float32) * inside
    arr[..., :3] = arr[..., :3] * (1 - 0.55 * marr[..., None]) + pal["deep"][None, None, :] * (0.55 * marr[..., None])
    # 上缘反光
    hl = Image.new("L", img.size, 0)
    ImageDraw.Draw(hl).line([(pad + w * 0.16, pad + h * 0.26), (pad + w * 0.86, pad + h * 0.34)],
                            fill=1, width=max(1, int(h * 0.10)))
    harr = np.array(hl, np.float32) * inside
    arr[..., :3] = arr[..., :3] * (1 - 0.5 * harr[..., None]) + pal["spec"][None, None, :] * (0.5 * harr[..., None])
    # 轮廓暗边：把相邻麦粒分开，免得糊成一根绳
    a_img = Image.fromarray((np.where(inside, 255, 0)).astype(np.uint8), "L")
    er = np.array(a_img.filter(ImageFilter.MinFilter(max(3, int(h * 0.16) * 2 + 1))), np.float32)
    edge = np.clip(np.array(a_img, np.float32) - er, 0, 255) / 255.0
    arr[..., :3] = arr[..., :3] * (1 - 0.55 * edge[..., None]) + \
        pal["deep"][None, None, :] * (0.55 * edge[..., None])
    arr[..., 3] = np.where(inside, 255, 0)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")


def make_wreath(R, a0, a1, pal, rng, cross=False):
    """麦穗环：一股穗轴 + 两列交错麦粒（外列外张、内列内收）+ 细芒。"""
    pad = int(R * 0.52)
    size = int(2 * (R + pad))
    cx = cy = size / 2.0
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    span = a1 - a0
    n = max(8, int(abs(span) / 10.6))
    step = span / n
    gold_line = tuple(int(c) for c in pal["mid"] * 0.55) + (255,)
    awn_col = tuple(int(c) for c in pal["light"]) + (150,)

    def at(a, rad):
        ar = math.radians(a)
        return (cx + rad * math.sin(ar), cy - rad * math.cos(ar))

    # 穗轴：一根细股，压在麦粒下面
    for off in (-px(1.3), px(1.3)):
        path = [at(a0 + step * i, R + off) for i in range(n + 1)]
        d.line(path, fill=gold_line, width=max(1, px(1.3)), joint="curve")

    for i in range(n + 1):
        t = (i + 0.5) / (n + 1)
        taper = 0.42 + 0.58 * math.sin(math.pi * min(max(t, 0.0), 1.0))
        for row, (dr, tilt, ln, wd) in enumerate((
                (px(7.0), 56.0, 34.0, 10.6),
                (-px(3.4), 26.0, 27.0, 9.6),)):
            a = a0 + step * i + (0.5 * step if row == 0 else 0.0)
            ar = math.radians(a)
            sgn = -1.0 if (a % 360.0) < 180.0 else 1.0
            base = math.atan2(sgn * math.sin(ar), sgn * math.cos(ar))
            outw = (math.sin(ar), -math.cos(ar))
            crs = math.cos(base) * outw[1] - math.sin(base) * outw[0]
            osign = 1.0 if crs > 0 else -1.0
            ang = base + osign * math.radians(tilt)
            L = px(ln * taper * (1.0 + 0.04 * math.sin(i * 1.7 + row)))
            W = px(wd * (0.90 + 0.10 * taper))
            key = (round(L), round(W))
            if key not in _SPRITE_CACHE:
                _SPRITE_CACHE[key] = grain_sprite(pal, rng, L, W)
            sp = _SPRITE_CACHE[key]
            gx, gy = at(a, R + dr)
            gx += math.cos(ang) * L * 0.26
            gy += math.sin(ang) * L * 0.26
            rot = sp.rotate(-math.degrees(ang), expand=True, resample=Image.BICUBIC)
            img.alpha_composite(rot, (int(gx - rot.size[0] / 2), int(gy - rot.size[1] / 2)))
            # 芒：每粒一支，短而外扫
            tipx = gx + math.cos(ang) * L * 0.54
            tipy = gy + math.sin(ang) * L * 0.54
            a2 = ang + osign * math.radians(9 + 7 * rng.random())
            ln2 = px(8 + 5 * rng.random()) * (0.7 + 0.3 * taper)
            ex, ey = tipx + math.cos(a2) * ln2, tipy + math.sin(a2) * ln2
            d.line([(tipx, tipy), (ex, ey)], fill=awn_col, width=1)

    # 两茎下交成叉（草图里的 X）
    if cross:
        cxr, cyr = at(180.0, R * 1.17)
        for k in (-1, 1):
            p_in = at(180.0 + 11.0 * k, R * 1.02)
            p_out = at(180.0 - 11.0 * k, R * 1.32)
            d.line([p_in, p_out], fill=gold_line, width=max(1, px(1.8)))
            d.line([p_in, p_out], fill=tuple(int(c) for c in pal["mid"]) + (255,),
                   width=1)

    # 穗尖三芒
    for end_a, sgn in ((a0, 1), (a1, -1)):
        ar = math.radians(end_a)
        tan = (math.cos(ar) * sgn, math.sin(ar) * sgn)
        outw = (math.sin(ar), -math.cos(ar))
        bx, by = at(end_a, R)
        for k in (-1, 1):
            ang = math.atan2(tan[1], tan[0]) + math.radians(12 * k)
            vx, vy = math.cos(ang) + outw[0] * 0.38, math.sin(ang) + outw[1] * 0.38
            nn = math.hypot(vx, vy) or 1
            d.line([(bx, by), (bx + vx / nn * px(13), by + vy / nn * px(13))],
                   fill=tuple(int(c) for c in pal["light"]) + (135,), width=1)
    return img


def make_border(mask, rank):
    kind = rank["border"]
    pal = GOLD if kind == "gold" else SILV
    w = px(5.6 if kind == "gold" else 4.8)
    if rank["name"] == "元帅":
        w = px(6.4)
    W, H = mask.size
    ring = ImageChops.subtract(mask, erode(mask, w))
    grad = gradient_rgb((W, H), pal["light"] * 1.04, pal["mid"] * 0.90, (0, 0), (W * 0.7, H))
    layer = rgba(grad, np.array(ring, np.float32))
    # 滚条内暗线
    inner = ImageChops.subtract(erode(mask, w), erode(mask, w + px(1.1)))
    dark = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dark.putalpha(Image.eval(inner, lambda v: int(v * 0.55)))
    layer = Image.alpha_composite(layer, dark)
    # 内细框
    inset = px(15)
    hair = ImageChops.subtract(erode(mask, inset), erode(mask, inset + px(1.0)))
    lay2 = rgba(gradient_rgb((W, H), pal["mid"], pal["deep"] * 1.5, (0, 0), (W, H)),
                Image.eval(hair, lambda v: int(v * (0.55 if rank["name"] != "元帅" else 0.75))))
    layer = Image.alpha_composite(layer, lay2)
    return layer


# ---------------------------------------------------------------- 版式
def make_backdrop():
    canvas = Image.new("RGBA", (px(OUT_W), px(OUT_H)), (0, 0, 0, 255))
    W, H = canvas.size
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.hypot((xx - W * 0.5) / (0.75 * W), (yy - H * 0.40) / (0.62 * H))
    glow = np.exp(-(r ** 1.8) * 2.4)
    base = np.array([13, 12, 11], np.float32)[None, None, :] + \
        glow[..., None] * np.array([24, 20, 14], np.float32)[None, None, :]
    grain = box_blur(np.random.default_rng(5).normal(0, 1, (H, W)).astype(np.float32), 1)
    base = base * (1 + 0.010 * grain)[..., None]
    return rgba(np.clip(base, 0, 255), 255)


def font(path, size):
    return ImageFont.truetype(path, px(size))


def text_c(d, xy, s, f, fill, tracking=0.0):
    w = sum(d.textlength(ch, font=f) for ch in s) + tracking * max(len(s) - 1, 0)
    x = xy[0] - w / 2
    for ch in s:
        d.text((x, xy[1]), ch, font=f, fill=fill)
        x += d.textlength(ch, font=f) + tracking


def draw_type(canvas):
    W, H = canvas.size
    d = ImageDraw.Draw(canvas)
    cream = (238, 231, 212, 255)
    dim = (140, 130, 108, 255)
    dim2 = (104, 96, 80, 255)

    f_eye = font(F_SANS, 14)
    f_title = font(F_SERIF, 42)
    f_sub = font(F_SANS, 14)
    f_tag = font(F_SANS, 13)

    d.text((px(100), px(54)), "中华帝国 · 军衔体系 · 肩章", font=f_eye, fill=dim)
    d.text((px(100), px(80)), "帅官三等　肩章配色草稿", font=f_title, fill=cream)
    for i, s in enumerate(["玄黑缎地（秦制尚黑 · 水德）", "金丝 · 银丝 · 黑丝　平绣起凸"]):
        tw = sum(d.textlength(c, font=f_tag) for c in s)
        d.text((W - px(100) - tw, px(58 + i * 22)), s, font=f_tag, fill=dim2)

    d.line([(px(100), px(176)), (W - px(100), px(176))], fill=(112, 96, 64, 110), width=1)
    d.line([(px(100), px(176)), (px(100) + px(160), px(176))], fill=(194, 160, 88, 210), width=px(1.6))

    f_name = font(F_SERIF, 31)
    f_order = font(F_SANS, 12)
    f_note = font(F_SANS, 15)
    f_note2 = font(F_SANS, 12)
    for i, rank in enumerate(RANKS):
        cx = px(BXS[i] + BW / 2)
        text_c(d, (cx - px(18), px(190)), rank["name"], f_name, cream)
        label = rank["order"]
        tw = sum(d.textlength(c, font=f_order) for c in label)
        x0 = cx + px(44)
        y0 = px(200)
        d.rounded_rectangle([x0, y0, x0 + tw + px(16), y0 + px(20)], radius=px(2),
                            outline=(168, 140, 82, 150), width=1)
        d.text((x0 + px(8), y0 + px(3)), label, font=f_order, fill=(198, 176, 132, 255))

        text_c(d, (cx, px(948)), rank["note"], f_note, (206, 196, 176, 255))
        text_c(d, (cx, px(976)), rank["note2"], f_note2, dim2)
        text_c(d, (cx, px(1000)), rank["duty"], f_note2, (108, 100, 86, 255))

    f_lab = font(F_SANS, 12)
    f_hex = font(F_MONO, 11)
    chips = [("玄黑 · 缎地", "#0D0D11", (13, 13, 17)),
             ("金丝", "#C49834", (196, 152, 52)),
             ("银丝", "#90 9B A8".replace(" ", ""), (144, 155, 168))]
    x, y = px(100), px(1052)
    d.line([(px(100), px(1038)), (W - px(100), px(1038))], fill=(88, 78, 60, 100), width=1)
    for name, hx, col in chips:
        d.rounded_rectangle([x, y, x + px(44), y + px(18)], radius=px(2), fill=col + (255,),
                            outline=(88, 80, 62, 190), width=1)
        d.text((x + px(54), y - px(2)), name, font=f_lab, fill=(172, 164, 144, 255))
        d.text((x + px(54), y + px(13)), hx, font=f_hex, fill=(108, 100, 86, 255))
        x += px(158)
    right = "草图 v1　2026-11-29"
    tw = sum(d.textlength(c, font=f_lab) for c in right)
    d.text((W - px(100) - tw, y + px(4)), right, font=f_lab, fill=(94, 88, 76, 255))


# ---------------------------------------------------------------- 主流程
def main(out_path):
    canvas = make_backdrop()
    for i, rank in enumerate(RANKS):
        board = build_board(i, rank, np.random.default_rng(11 + i))
        canvas = put(canvas, drop_shadow(board, px(18), (0, px(14)), 0.66), (px(BXS[i]), px(BY)))
        canvas = put(canvas, board, (px(BXS[i]), px(BY)))
    draw_type(canvas)
    out = canvas.convert("RGB").resize((int(OUT_W * 1.5), int(OUT_H * 1.5)), Image.LANCZOS)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    out.save(out_path, quality=96)
    print("saved", out_path, out.size)


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
        "docs", "assets", "军衔肩章(2026)·帅官三等·配色草图.png")
    main(path)
