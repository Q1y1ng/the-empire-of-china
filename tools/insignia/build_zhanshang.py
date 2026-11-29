# -*- coding: utf-8 -*-
"""帅官三等肩章 · 3D 建模与出图（Blender 5.x 命令行）。

    blender -b --factory-startup -P build_zhanshang.py -- --res 900 --samples 32 \
        --view front --out "$TEMP/insignia"

口径与 `docs/assets/军衔肩章(2026)·帅官三等·配色草图.png` 一致；
二维稿以 320×680 px 记，本文件按 1 px = 0.1625 mm 换算（板 52×110×3 mm）。
"""
from __future__ import annotations

import json
import math
import os
import sys

import bmesh
import bpy

MM = 0.001
PX = 52.0 / 320.0          # 1 设计像素 = 0.1625 mm

# ---------------------------------------------------------------- 尺寸（mm）
BOARD_W, BOARD_H, BOARD_T = 52.0, 110.0, 3.0
BOARD_R = 6.0
STAR_R = 18.0
RING_R = 22.1
BAR_DX, BAR_W, BAR_H = 8.45, 2.8, 0.45
EMBLEM_Z = 0.0        # 板心在原点：板 z ∈ [-55, +55]
EMBLEM_Y = -0.96      # 帅星离板面（mm）：压在杠（0.50）、穗带、叶层之上
WREATH_Y = -0.70      # 穗带中心：位于杠顶(-0.50)与叶层(-0.82)之间

GRAIN_L, GRAIN_W, GRAIN_DR = 36 * PX, 23 * PX, 4.4 * PX
GOLD = (0.830, 0.575, 0.150, 1.0)
SILV = (0.700, 0.735, 0.775, 1.0)

RANKS = [
    dict(key="准帅", order="三品", bars=("silver", "silver", "silver"),
         border="silver", wreath=None, deg="0%"),
    dict(key="中帅", order="二品", bars=("silver", "gold", "silver"),
         border="gold", wreath=(108.0, 252.0), deg="40%"),
    dict(key="元帅", order="一品", bars=("gold", "gold", "gold"),
         border="gold", wreath=(12.0, 348.0), deg="336°"),
]


# ---------------------------------------------------------------- 场景
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    # ---- 强制 GPU：Cycles 偏好里必须真的启用 GPU 设备，否则 device="GPU" 会静默回落 CPU
    prefs = bpy.context.preferences.addons["cycles"].preferences
    chosen = None
    for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.get_devices()
        gpus = [d for d in prefs.devices if d.type != "CPU"]
        if gpus:
            chosen = kind
            for d in prefs.devices:
                d.use = (d.type != "CPU")
            break
    if chosen is None:
        raise RuntimeError("没有可用的 GPU 设备：本脚本禁止 CPU 渲染")
    sc.cycles.device = "GPU"
    sc.cycles.denoising_use_gpu = True
    sc.cycles.use_denoising = True
    try:
        sc.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass
    print(f"[gpu] compute={chosen} devices=" +
          ", ".join(f"{d.name}({'GPU' if d.use and d.type != 'CPU' else 'cpu'})"
                    for d in prefs.devices))
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    try:
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("W")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.004, 0.004, 0.005, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 1.0


def build_backdrop():
    bpy.ops.mesh.primitive_plane_add(size=4.0, location=(0, 0.22, 0))
    p = bpy.context.object
    p.rotation_euler = (math.radians(90), 0, 0)
    p.visible_shadow = False
    m = bpy.data.materials.new("backdrop")
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emi = nt.nodes.new("ShaderNodeEmission")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.0020, 0.0020, 0.0022, 1)
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[1].color = (0.017, 0.0155, 0.013, 1)
    grad = nt.nodes.new("ShaderNodeTexGradient")
    grad.gradient_type = "SPHERICAL"
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.55, 0.42, 1.0)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], grad.inputs["Vector"])
    nt.links.new(grad.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], emi.inputs["Color"])
    nt.links.new(emi.outputs["Emission"], out.inputs["Surface"])
    p.data.materials.append(m)


# ---------------------------------------------------------------- 材质
def _weave_height(nt, kind="twill", scale=2400.0, angle=45.0, distort=1.6, detail=2.0):
    """返回一个高度场输出口：twill = 两向斜纹相乘；warp = 单向纵纹。"""
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(angle))
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    def wave(direction):
        w = nt.nodes.new("ShaderNodeTexWave")
        w.wave_type = "BANDS"
        w.bands_direction = direction
        w.wave_profile = "SIN"
        w.inputs["Scale"].default_value = scale
        w.inputs["Distortion"].default_value = distort
        w.inputs["Detail"].default_value = detail
        w.inputs["Detail Scale"].default_value = 1.2
        nt.links.new(mp.outputs["Vector"], w.inputs["Vector"])
        return w

    if kind == "diag":
        w = bpy.data.node_groups  # noqa: F841  (占位，保持结构清晰)
        wd = nt.nodes.new("ShaderNodeTexWave")
        wd.wave_type = "BANDS"
        wd.bands_direction = "DIAGONAL"
        wd.wave_profile = "SAW"
        wd.inputs["Scale"].default_value = scale
        wd.inputs["Distortion"].default_value = distort
        wd.inputs["Detail"].default_value = detail
        nt.links.new(mp.outputs["Vector"], wd.inputs["Vector"])
        return wd.outputs["Fac"]

    w1 = wave("X")
    if kind == "warp":
        return w1.outputs["Fac"]
    w2 = wave("Y")
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    madd = nt.nodes.new("ShaderNodeMath")
    madd.operation = "MULTIPLY_ADD"
    madd.inputs[1].default_value = 1.0
    nt.links.new(w1.outputs["Fac"], mul.inputs[0])
    nt.links.new(w2.outputs["Fac"], mul.inputs[1])
    return mul.outputs["Value"]


def _base_mat(name, color, metal, rough, aniso=0.0, sheen=0.0,
              weave=("twill", 2200.0, 45.0), weave_strength=0.45,
              thread_scale=0.0, tex_scale=1500.0, bump=0.2, weave_distance=0.00022):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = color
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    if "Anisotropic" in b.inputs and aniso:
        b.inputs["Anisotropic"].default_value = aniso
    if "Sheen Weight" in b.inputs and sheen:
        b.inputs["Sheen Weight"].default_value = sheen
        b.inputs["Sheen Roughness"].default_value = 0.3

    kind, wscale, wangle = weave
    h = _weave_height(nt, kind, wscale, wangle, 0.0, 0.0)
    bmp = nt.nodes.new("ShaderNodeBump")
    bmp.inputs["Strength"].default_value = weave_strength
    bmp.inputs["Distance"].default_value = weave_distance
    nt.links.new(h, bmp.inputs["Height"])
    nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"])

    # 粗糙度微扰
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = tex_scale
    noise.inputs["Detail"].default_value = 6.0
    nt.links.new(h, noise.inputs["Vector"]) if False else None
    rmap = nt.nodes.new("ShaderNodeMapRange")
    rmap.inputs["To Min"].default_value = max(0.02, rough - 0.06)
    rmap.inputs["To Max"].default_value = rough + 0.06
    nt.links.new(noise.outputs["Fac"], rmap.inputs["Value"])
    nt.links.new(rmap.outputs["Result"], b.inputs["Roughness"])
    return m


def mat_satin():
    m = bpy.data.materials.new("satin")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.0045, 0.0045, 0.0050, 1)
    b.inputs["Roughness"].default_value = 0.62
    b.inputs["Metallic"].default_value = 0.0
    if "Sheen Weight" in b.inputs:
        b.inputs["Sheen Weight"].default_value = 0.85
        b.inputs["Sheen Roughness"].default_value = 0.30
    if "Specular IOR Level" in b.inputs:
        b.inputs["Specular IOR Level"].default_value = 0.22

    tc = nt.nodes.new("ShaderNodeTexCoord")
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "DIAGONAL"
    wave.wave_profile = "SIN"
    wave.inputs["Scale"].default_value = 115.0
    wave.inputs["Distortion"].default_value = 0.6
    wave.inputs["Detail"].default_value = 1.0
    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])

    bmp = nt.nodes.new("ShaderNodeBump")
    bmp.inputs["Strength"].default_value = 0.7
    bmp.inputs["Distance"].default_value = 0.00022
    nt.links.new(wave.outputs["Fac"], bmp.inputs["Height"])
    nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"])

    ramp = nt.nodes.new("ShaderNodeMapRange")
    ramp.inputs["To Min"].default_value = 0.52
    ramp.inputs["To Max"].default_value = 0.72
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Value"])
    nt.links.new(ramp.outputs["Result"], b.inputs["Roughness"])
    return m


def mat_gold():
    return _base_mat("gold", GOLD, 1.0, 0.26, aniso=0.9,
                     weave=("warp", 1300.0, 0.0), weave_strength=0.55,
                     tex_scale=1400.0)


def mat_silver():
    return _base_mat("silver", SILV, 1.0, 0.24, aniso=0.9,
                     weave=("warp", 1300.0, 0.0), weave_strength=0.55,
                     tex_scale=1400.0)


def mat_star():
    m = _base_mat("gold_star", GOLD, 1.0, 0.20, aniso=0.9,
                  weave=("warp", 7000.0, 0.0), weave_strength=0.10,
                  tex_scale=1800.0)
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = 110.0
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 900.0
    noise.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    mix = nt.nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "ADD"
    mix.inputs["Fac"].default_value = 0.35
    nt.links.new(vor.outputs["Distance"], mix.inputs["Color1"])
    nt.links.new(noise.outputs["Fac"], mix.inputs["Color2"])
    bmp = nt.nodes.new("ShaderNodeBump")
    bmp.inputs["Strength"].default_value = 0.55
    bmp.inputs["Distance"].default_value = 0.00022
    nt.links.new(mix.outputs["Color"], bmp.inputs["Height"])
    nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"])
    return m


# ---------------------------------------------------------------- 几何
def board_outline(w, h, r=6.0, apex=9.0, flat=14.0, seg=10):
    """山形头肩章轮廓：下两角圆角，上部收成一顶尖冠（顶宽 flat）。"""
    pts = []
    # 下边 + 两下角
    for i in range(seg + 1):
        a = math.radians(180 + 90 * i / seg)
        pts.append((-(w / 2 - r) + r * math.cos(a), -(h / 2 - r) + r * math.sin(a)))
    for i in range(seg + 1):
        a = math.radians(270 + 90 * i / seg)
        pts.append(((w / 2 - r) + r * math.cos(a), -(h / 2 - r) + r * math.sin(a)))
    # 右侧直边 → 右肩 → 冠顶 → 左肩 → 左侧直边
    z_shoulder = h / 2 - apex
    pts.append((w / 2, z_shoulder))
    pts.append((flat / 2, h / 2))
    pts.append((-flat / 2, h / 2))
    pts.append((-w / 2, z_shoulder))
    return pts


def inset_pts(pts, d):
    """多边形逐点内缩：按相邻两边法线的角平分线内移 d。"""
    n = len(pts)
    out = []
    for i in range(n):
        x0, z0 = pts[(i - 1) % n]
        x1, z1 = pts[i]
        x2, z2 = pts[(i + 1) % n]
        e1 = (x1 - x0, z1 - z0)
        e2 = (x2 - x1, z2 - z1)
        n1 = math.hypot(*e1) or 1
        n2 = math.hypot(*e2) or 1
        # 内法线（顺时针多边形取左手）
        n1 = (-e1[1] / n1, e1[0] / n1)
        n2 = (-e2[1] / n2, e2[0] / n2)
        bx, bz = n1[0] + n2[0], n1[1] + n2[1]
        bn = math.hypot(bx, bz) or 1
        bx, bz = bx / bn, bz / bn
        cosh = max(0.35, abs(bx * n1[0] + bz * n1[1]))
        out.append((x1 + bx * d / cosh, z1 + bz * d / cosh))
    return out


def rounded_rect_pts(w, h, r, seg=10):
    pts = []
    corners = [(w / 2 - r, h / 2 - r, 0.0), (-(w / 2 - r), h / 2 - r, 90.0),
               (-(w / 2 - r), -(h / 2 - r), 180.0), (w / 2 - r, -(h / 2 - r), 270.0)]
    for cx, cz, a0 in corners:
        for i in range(seg + 1):
            a = math.radians(a0 + 90.0 * i / seg)
            pts.append((cx + r * math.cos(a), cz + r * math.sin(a)))
    return pts


def poly_curve(name, pts, depth=0.0, extrude=0.0, mat=None, y=0.0):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.fill_mode = "FULL"
    cu.bevel_depth = depth
    cu.bevel_resolution = 3
    cu.extrude = extrude
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for i, (x, z) in enumerate(pts):
        sp.points[i].co = (x * MM, y, z * MM, 1)
    sp.use_cyclic_u = True
    ob = bpy.data.objects.new(name, cu)
    ob.data.materials.append(mat)
    bpy.context.collection.objects.link(ob)
    return ob


def prism(name, pts, t_mm, y0_mm, mat, bevel_mm=0.2):
    """把 2D 圆角矩形挤出成有厚度的实体。"""
    bm = bmesh.new()
    vs = [bm.verts.new((x * MM, y0_mm * MM, z * MM)) for x, z in pts]
    face = bm.faces.new(vs)
    res = bmesh.ops.extrude_face_region(bm, geom=[face])
    nv = [e for e in res["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=nv, vec=(0, t_mm * MM, 0))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    ob.data.materials.append(mat)
    bpy.context.collection.objects.link(ob)
    if bevel_mm:
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bev = ob.modifiers.new("bev", "BEVEL")
        bev.width = bevel_mm * MM
        bev.segments = 3
        bpy.ops.object.modifier_apply(modifier=bev.name)
        ob.select_set(False)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.shade_smooth()
    ob.select_set(False)
    return ob


def rope(name, pts, radius, strand_r, pitch, mat, y=-0.25, strands=3, per_turn=10, flat=1.0, thick=None):
    """三股搓绳：沿折线路径绕出 3 条螺旋，用作竖杠与滚条。"""
    # 弧长
    cum = [0.0]
    for i in range(1, len(pts)):
        dx = pts[i][0] - pts[i - 1][0]
        dz = pts[i][1] - pts[i - 1][1]
        cum.append(cum[-1] + math.hypot(dx, dz))
    total = cum[-1]
    turns = total / pitch
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = strand_r * MM
    cu.bevel_resolution = 3
    cu.use_fill_caps = True
    nseg = max(12, int(turns * per_turn))
    for k in range(strands):
        sp = cu.splines.new("POLY")
        sp.points.add(nseg)
        phase = 2 * math.pi * k / strands
        for j in range(nseg + 1):
            s_ = total * j / nseg
            # 定位路径点
            idx = 0
            while idx < len(cum) - 2 and cum[idx + 1] < s_:
                idx += 1
            seg = max(1e-6, cum[idx + 1] - cum[idx])
            f = (s_ - cum[idx]) / seg
            px = pts[idx][0] + (pts[idx + 1][0] - pts[idx][0]) * f
            pz = pts[idx][1] + (pts[idx + 1][1] - pts[idx][1]) * f
            tx = (pts[idx + 1][0] - pts[idx][0]) / seg
            tz = (pts[idx + 1][1] - pts[idx][1]) / seg
            nx, nz = -tz, tx                      # 平面内法向
            ang = 2 * math.pi * turns * (s_ / total) + phase
            ox = radius * (math.cos(ang) * nx)
            oz = radius * (math.cos(ang) * nz)
            oy = radius * math.sin(ang) * flat
            sp.points[j].co = ((px + ox) * MM, (y + oy) * MM, (pz + oz) * MM, 1)
    if thick:
        half = (radius * flat + strand_r) * MM
        cu_scale = (thick * 0.5 * MM) / half
        ob = bpy.data.objects.new(name, cu)
        ob.data.materials.append(mat)
        bpy.context.collection.objects.link(ob)
        ob.scale = (1.0, cu_scale, 1.0)
        ob.location.y = -thick * 0.5 * MM
        return ob
    ob = bpy.data.objects.new(name, cu)
    ob.data.materials.append(mat)
    bpy.context.collection.objects.link(ob)
    return ob


def make_board(mat):
    return prism("board", board_outline(BOARD_W, BOARD_H, BOARD_R, 9.0, 14.0, 12),
                 BOARD_T, 0.0, mat, bevel_mm=0.35)


def make_bar(length, width, height, mat, name):
    pts = rounded_rect_pts(width, length, width * 0.30, 6)
    return prism(name, pts, height, -height * 0.82, mat, bevel_mm=0.06)


def faceted_star(R, height, name="star"):
    """刻面帅星：中心起尖，顶点/内点交替的 10 个三角面 + 背面平盖。"""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    Rm, hm = R * MM, height * MM
    ring = []
    for i in range(5):
        a = math.radians(90 + i * 72)
        ring.append(bm.verts.new((Rm * math.cos(a), 0, Rm * math.sin(a))))
        b = math.radians(90 + i * 72 + 36)
        ring.append(bm.verts.new((Rm * 0.382 * math.cos(b), 0, Rm * 0.382 * math.sin(b))))
    apex = bm.verts.new((0, -hm, 0))
    n = len(ring)
    for i in range(n):
        bm.faces.new((apex, ring[i], ring[(i + 1) % n]))
    back = bm.verts.new((0, 0.0, 0))
    for i in range(n):
        bm.faces.new((back, ring[(i + 1) % n], ring[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.shade_flat()
    ob.select_set(False)
    return ob


def grain_base(mat):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=0.5)
    ob = bpy.context.object
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    for v in bm.verts:
        t = max(0.0, min(1.0, v.co.x + 0.5))
        f = math.sin(math.pi * t) ** 0.38
        v.co.x = v.co.x * GRAIN_L * MM
        v.co.y = v.co.y * f * GRAIN_W * MM * 0.36
        v.co.z = v.co.z * f * GRAIN_W * MM * 0.52
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.materials.append(mat)
    ob.name = "grain_base"
    bpy.ops.object.shade_smooth()
    return ob


def wheat_band(a0, a1, R, width, thick, mat, name="wheat_band", y0=None):
    """麦穗带：沿弧的实体带（椭圆截面），两端收细。国徽那种"整条"就靠它。"""
    span = a1 - a0
    N, K = 320, 14
    verts, faces = [], []
    bm = bmesh.new()
    rings = []
    for i in range(N + 1):
        t = i / N
        a = math.radians(a0 + span * t)
        hw = width * (0.52 + 0.48 * math.sin(math.pi * (0.14 + 0.86 * t)) ** 0.7)
        hw *= (1.0 - 0.55 * max(0.0, min(1.0, (t - 0.93) / 0.07)) ** 2)
        ng = max(10, int(round(abs(span) / 8.0)))
        tooth = math.cos(2 * math.pi * ng * t)
        ring = []
        for k in range(K):
            ang = 2 * math.pi * k / K
            mod = 1.0 + (0.10 * tooth if math.sin(ang) > 0 else 0.06 * tooth)
            rr = R + math.sin(ang) * hw * mod
            yy = -math.cos(ang) * thick * 0.5 + (EMBLEM_Y if y0 is None else y0)
            ring.append(bm.verts.new((rr * MM * math.sin(a) , yy * MM, rr * MM * math.cos(a))))
        rings.append(ring)
    for i in range(N):
        for k in range(K):
            k2 = (k + 1) % K
            bm.faces.new((rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    ob.data.materials.append(mat)
    bpy.context.collection.objects.link(ob)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.shade_smooth()
    ob.select_set(False)
    return ob


def make_wheat(a0, a1, mats, cross=False):
    span = a1 - a0
    half = abs(span) / 2.0
    n = max(12, int(abs(span) / 7.4))
    step = span / n
    base = grain_base(mats["gold"])
    base.location = (0, 0, -0.5)          # 模板藏到板后

    def pos(a, rad):
        ar = math.radians(a)
        return (rad * math.sin(ar), rad * math.cos(ar))

    for i in range(n + 1):    # 麦粒浮雕（平贴）
        a = a0 + step * i
        dth = abs(((a - 180.0 + 180.0) % 360.0) - 180.0)
        t_ear = min(dth / half, 1.0)
        sgn = -1.0 if (a % 360.0) < 180.0 else 1.0
        ar = math.radians(a)
        # 沿弧指向穗尖的切向
        tx, tz = sgn * math.cos(ar), -sgn * math.sin(ar)
        if abs(span) < 250.0:
            taper = 1.0                      # 局部弧：叶列等大，端头齐切
        else:
            taper = (0.88 + 0.12 * math.sin(math.pi * t_ear)
                     - 0.30 * max(0.0, min(1.0, (t_ear - 0.80) / 0.20)) ** 2)
        for row in (0, 1):
            if t_ear > 0.90 and row == 1:
                continue
            ang = math.atan2(tz, tx) + math.radians(22.0) * (1 if row == 0 else -1)
            dr = GRAIN_DR if row == 0 else -GRAIN_DR
            x, z = pos(a, RING_R + dr)
            g = base.copy()
            g.data = base.data
            g.name = f"grain_{i}_{row}"
            bpy.context.collection.objects.link(g)
            dx, dz = math.cos(ang), math.sin(ang)
            g.rotation_mode = "XYZ"
            g.rotation_euler = (0.0, math.atan2(-dz, dx), 0.0)
            s = max(0.26, taper)
            g.scale = (s, s * 0.20, s)
            g.scale = (s, s, s)
            g.location = (x * MM, (WREATH_Y - 0.34) * MM, (z + EMBLEM_Z) * MM)
            # 轻微随机
    bpy.data.objects.remove(base, do_unlink=True)

    # 穗轴（细管）
    cu = bpy.data.curves.new("rachis", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 0.10 * MM
    sp = cu.splines.new("POLY")
    sp.points.add(n)
    for i in range(n + 1):
        a = a0 + step * i
        x, z = pos(a, RING_R)
        sp.points[i].co = (x * MM, (WREATH_Y - 0.04) * MM, (z + EMBLEM_Z) * MM, 1)
    ob = bpy.data.objects.new("rachis", cu)
    ob.data.materials.append(mats["gold"])
    bpy.context.collection.objects.link(ob)

    # 穗尖芒
    cu2 = bpy.data.curves.new("awns", "CURVE")
    cu2.dimensions = "3D"
    cu2.bevel_depth = 0.032 * MM
    for end_a, sgn in ((a0, -1.0), (a1, 1.0)):
        ar = math.radians(end_a)
        tx, tz = math.cos(ar) * sgn, -math.sin(ar) * sgn
        ox, oz = math.sin(ar), math.cos(ar)
        bx, bz = pos(end_a, RING_R)
        for k in ():
            ang = math.atan2(tz, tx) + math.radians(5.0 * k)
            vx, vz = math.cos(ang) + ox * 0.26, math.sin(ang) + oz * 0.26
            nn = math.hypot(vx, vz) or 1
            ln = (7.0 + 3.0 * abs(k)) * PX
            sp = cu2.splines.new("POLY")
            sp.points.add(1)
            sp.points[0].co = (bx * MM, (WREATH_Y - 0.12) * MM, (bz + EMBLEM_Z) * MM, 1)
            sp.points[1].co = ((bx + vx / nn * ln) * MM, (WREATH_Y - 0.12) * MM,
                               (bz + vz / nn * ln + EMBLEM_Z) * MM, 1)
    ob2 = bpy.data.objects.new("awns", cu2)
    ob2.data.materials.append(mats["gold"])
    bpy.context.collection.objects.link(ob2)

    if cross:
        cu3 = bpy.data.curves.new("cross", "CURVE")
        cu3.dimensions = "3D"
        cu3.bevel_depth = 0.26 * MM
        for k in (-1, 1):
            sp = cu3.splines.new("POLY")
            sp.points.add(2)
            pts3 = (pos(180.0 + 10.0 * k, RING_R - 1.0),
                    pos(180.0 + 2.0 * k, RING_R + 3.0),
                    pos(180.0 - 13.0 * k, RING_R + 7.0))
            for j, (px_, pz_) in enumerate(pts3):
                sp.points[j].co = (px_ * MM, (WREATH_Y - 0.55) * MM,
                                   (pz_ + EMBLEM_Z) * MM, 1)
        ob3 = bpy.data.objects.new("cross", cu3)
        ob3.data.materials.append(mats["gold"])
        bpy.context.collection.objects.link(ob3)
        # 交叉处扎带
        cu4 = bpy.data.curves.new("tie", "CURVE")
        cu4.dimensions = "3D"
        cu4.bevel_depth = 0.30 * MM
        sp = cu4.splines.new("POLY")
        sp.points.add(1)
        a0 = pos(175.0, RING_R + 3.2)
        a1 = pos(185.0, RING_R + 3.2)
        sp.points[0].co = (a0[0] * MM, (WREATH_Y - 0.60) * MM, (a0[1] + EMBLEM_Z) * MM, 1)
        sp.points[1].co = (a1[0] * MM, (WREATH_Y - 0.60) * MM, (a1[1] + EMBLEM_Z) * MM, 1)
        ob4 = bpy.data.objects.new("tie", cu4)
        ob4.data.materials.append(mats["gold"])
        bpy.context.collection.objects.link(ob4)


def build_rank(rank, mats, offset_x):
    """建一块板，所有物体统一平移 offset_x。"""
    before = set(bpy.data.objects.keys())
    make_board(mats["satin"])
    outline = board_outline(BOARD_W, BOARD_H, BOARD_R, 9.0, 14.0, 12)
    outline = inset_pts(outline, 1.7)
    rope("piping", outline + [outline[0]],
         0.55, 0.38, 4.2, mats[rank["border"]], y=0.0, per_turn=8, flat=0.60, thick=0.72)
    pass
    for k, which in enumerate(rank["bars"]):
        bx = (k - 1) * BAR_DX
        under = prism(f"bar_base{k}", rounded_rect_pts(BAR_W - 0.5, 96.0, 0.55, 4),
                      0.16, -0.16, mats[which], bevel_mm=0.04)
        under.location.x += bx
        rope(f"bar{k}", [(bx, -48.0), (bx, 48.0)], 0.86, 0.50, 3.3, mats[which],
             y=0.0, per_turn=9, thick=0.50)
        # 曲线转网格后原点在世界原点，这里直接平移
    st = faceted_star(STAR_R, 4.2)
    st.data.materials.append(mats["star"])
    st.location = (0, EMBLEM_Y * MM, EMBLEM_Z * MM)
    if rank["wreath"]:
        make_wheat(rank["wreath"][0], rank["wreath"][1], mats,
                   cross=(rank["key"] == "元帅"))
    for name in set(bpy.data.objects.keys()) - before:
        bpy.data.objects[name].location.x += offset_x


# ---------------------------------------------------------------- 灯光/相机
def setup_lights():
    def area(name, loc, rot, size, power, color=(1, 1, 1)):
        d = bpy.data.lights.new(name, "AREA")
        d.size = size
        d.energy = power
        d.color = color
        o = bpy.data.objects.new(name, d)
        o.location = loc
        o.rotation_euler = rot
        bpy.context.collection.objects.link(o)

    area("key", (-0.13, -0.16, 0.15), (math.radians(48), 0, math.radians(-38)),
         0.12, 4.2, (1.0, 0.93, 0.82))
    area("fill", (0.17, -0.14, 0.00), (math.radians(90), 0, math.radians(52)),
         0.26, 0.40, (0.74, 0.83, 1.0))
    area("rim", (0.01, 0.09, 0.16), (math.radians(-62), 0, math.radians(8)),
         0.12, 2.0, (1.0, 0.88, 0.72))
    area("top", (0.0, -0.02, 0.22), (math.radians(6), 0, 0),
         0.30, 0.45, (0.92, 0.93, 1.0))


def setup_camera(view="front", ortho=0.30, cx=0.0, cz=0.0):
    cam_data = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cam_data)
    bpy.context.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    if view == "front":
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = ortho
        cam.location = (cx, -0.4, cz)
        cam.rotation_euler = (math.radians(90), 0, 0)
    elif view == "hero":
        from mathutils import Vector
        cam_data.type = "PERSP"
        cam_data.lens = 85
        loc = Vector((cx - 0.125, -0.315, 0.014))
        cam.location = loc
        d = (Vector((cx, 0.0, 0.002)) - loc).normalized()
        cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    else:
        cam_data.type = "PERSP"
        cam_data.lens = 100
        cam.location = (cx - 0.05, -0.15, 0.012)
        cam.rotation_euler = (math.radians(80), 0, math.radians(-18))
    return cam


def render(path, res=900, samples=48, aspect=0.66):
    sc = bpy.context.scene
    sc.render.resolution_x = res
    sc.render.resolution_y = int(res * aspect)
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.02
    sc.render.filepath = path
    prefs = bpy.context.preferences.addons["cycles"].preferences
    active = [d for d in prefs.devices if d.use and d.type != "CPU"]
    if bpy.context.scene.cycles.device != "GPU" or not active:
        raise RuntimeError("渲染没有走 GPU")
    print(f"[render] GPU={active[0].name} ({prefs.compute_device_type}) -> {path}")
    bpy.ops.render.render(write_still=True)


def diagnose():
    """真实三角面相交：报告各对物体的 overlap 面数。"""
    from mathutils.bvhtree import BVHTree
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()

    def tree(ob):
        me = ob.evaluated_get(deps).to_mesh()
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.transform(ob.matrix_world)
        t = BVHTree.FromBMesh(bm)
        bm.free()
        return t

    groups = {"board": [], "bar": [], "star": [], "wreath": [], "leaf": []}
    for ob in bpy.data.objects:
        if ob.type != "MESH":
            continue
        n = ob.name
        if n.startswith("board"):
            groups["board"].append(ob)
        elif n.startswith(("bar", "bar_base")):
            groups["bar"].append(ob)
        elif n.startswith("star"):
            groups["star"].append(ob)
        elif n.startswith(("wheat_band", "rachis", "cross")):
            groups["wreath"].append(ob)
        elif n.startswith(("grain", "leaf")):
            groups["leaf"].append(ob)
    cache = {g: [tree(o) for o in obs] for g, obs in groups.items()}
    pairs = [("star", "bar"), ("star", "wreath"), ("star", "leaf"), ("wreath", "bar"),
             ("leaf", "bar"), ("leaf", "wreath"), ("bar", "bar")]
    for a, b in pairs:
        total = 0
        for ta in cache[a]:
            for tb in cache[b]:
                if ta is tb:
                    continue
                total += len(ta.overlap(tb))
        print(f"[diag] {a} x {b}: {total} 面相交")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opts = {}
    for i in range(0, len(argv) - 1, 2):
        opts[argv[i].lstrip("-")] = argv[i + 1]
    res = int(opts.get("res", 900))
    samples = int(opts.get("samples", 48))
    out = opts.get("out", os.path.join(os.path.expanduser("~"), "insignia"))
    os.makedirs(out, exist_ok=True)

    reset_scene()
    build_backdrop()
    mats = dict(satin=mat_satin(), gold=mat_gold(), silver=mat_silver(), star=mat_star())
    setup_lights()

    only = opts.get("only", "")
    pairs = list(zip(RANKS, [-0.072, 0.0, 0.072]))
    if only:
        pairs = [(r, 0.0) for r in RANKS if r["key"] == only]
        if not pairs:
            raise SystemExit(f"没有这个军衔：{only}")
    for rank, x in pairs:
        build_rank(rank, mats, offset_x=x)

    view = opts.get("view", "front")
    aspect = 0.66
    if "--diagnose" in argv:
        diagnose()
        return
    if view == "macro":
        setup_camera("front", ortho=0.062, cx=0.072, cz=0.0)
    elif view == "hero":
        setup_camera("hero", cx=(0.0 if only else 0.072))
    else:
        setup_camera("front", ortho=0.235)
    if view == "hero":
        aspect = 1.34
    render(os.path.join(out, view + ".png"), res=res, samples=samples, aspect=aspect)


if __name__ == "__main__":
    main()
