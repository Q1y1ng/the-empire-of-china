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
BOARD_W, BOARD_H, BOARD_T = 52.0, 129.6, 3.0   # 2026-11-30：长 110 → 129.6（参考图宽高比 0.4011）
BOARD_R = 6.0
STAR_R = 17.0             # 0.327 板宽（参考星尖顶到叶环内缘）（参考图 R≈0.29–0.31W；旧 18.0 = 0.346W 偏大）
RING_R = 17.4             # 月桂环心半径：叶带内缘贴帅星尖，外缘≈0.66 板宽
BAR_DX = 11.75             # 杠心偏离板心（ref_spec 实测：参考 22.6% 间距 → 11.75；旧 11.1 只 21.35%）
BAR_W_NARROW = 3.35        # 两侧杠宽（参考图 10 px / 156 px）
BAR_W_WIDE = 5.35          # 中间杠宽（参考图 16 px，明显比两侧宽）
BAR_LEN = 119.6            # 杠长：上下各留 5 mm 黑边（随板长同步）
BAR_RISE = 0.70            # 旧扁织带高度，搓绳杠不再使用
EMBLEM_Z = 0.0        # 板心在原点：板 z ∈ [-64.8, +64.8]
EMBLEM_Y = -1.45      # 帅星离板面（mm）：在搓绳杠(-1.00)、叶层(-1.35)之前
WREATH_Y = -1.35      # 穗带中心：位于杠前(-1.00)与帅星立边(-1.80)之间

GRAIN_L, GRAIN_W, GRAIN_DR = 36 * PX, 23 * PX, 4.4 * PX
GOLD = (0.720, 0.420, 0.100, 1.0)   # 压暗压绿：参考图金均值 (143,103,56)，旧值 G 偏高
SILV = (0.700, 0.735, 0.775, 1.0)

RANKS = [
    dict(key="准帅", order="三品", bars=("silver", "silver", "silver"),
         border="silver", wreath=None, deg="0%"),
    dict(key="中帅", order="二品", bars=("silver", "gold", "silver"),
         border="gold", wreath=(130.0, 230.0), deg="40%"),
    dict(key="元帅", order="一品", bars=("gold", "gold", "gold"),
         border="gold", wreath=(55.0, 305.0), deg="100%"),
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
        sc.view_settings.look = "AgX - Punchy"
    except Exception:
        sc.view_settings.view_transform = "Standard"
    sc.view_settings.exposure = -0.15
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


def mat_satin(wmap=None, name="satin"):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.0045, 0.0043, 0.0040, 1)
    b.inputs["Roughness"].default_value = 0.66
    b.inputs["Metallic"].default_value = 0.0
    if "Sheen Weight" in b.inputs:
        b.inputs["Sheen Weight"].default_value = 0.22
        b.inputs["Sheen Roughness"].default_value = 0.30
    if "Specular IOR Level" in b.inputs:
        b.inputs["Specular IOR Level"].default_value = 0.14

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

    if wmap is not None:
        # 编织区：人字纹法线贴图接管表面（平面 UV 投影）
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = wmap
        tex.interpolation = "Cubic"
        uvn = nt.nodes.new("ShaderNodeUVMap")
        uvn.uv_map = "UVMap"
        nt.links.new(uvn.outputs["UV"], tex.inputs["Vector"])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 1.0
        nt.links.new(tex.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])

    ramp = nt.nodes.new("ShaderNodeMapRange")
    ramp.inputs["To Min"].default_value = 0.52
    ramp.inputs["To Max"].default_value = 0.72
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Value"])
    nt.links.new(ramp.outputs["Result"], b.inputs["Roughness"])
    return m


def mat_gold():
    return _base_mat("gold", GOLD, 1.0, 0.36, aniso=0.6,
                     weave=("warp", 1300.0, 0.0), weave_strength=0.35,
                     tex_scale=1400.0)


def mat_silver():
    return _base_mat("silver", SILV, 1.0, 0.24, aniso=0.9,
                     weave=("warp", 1300.0, 0.0), weave_strength=0.55,
                     tex_scale=1400.0)


def mat_star():
    m = _base_mat("gold_star", GOLD, 1.0, 0.32, aniso=0.5,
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
    bmp.inputs["Strength"].default_value = 0.18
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
                 BOARD_T, 0.0, mat, bevel_mm=0.20)


def _mesh_obj(name, verts, faces, mat, uv=None, smooth=True):
    """verts 单位为 mm。uv 为与 verts 等长的 (u, v) 列表。"""
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x * MM, y * MM, z * MM) for (x, y, z) in verts], [], faces)
    me.validate()
    if uv:
        lay = me.uv_layers.new(name="UVMap")
        for poly in me.polygons:
            for li in poly.loop_indices:
                lay.data[li].uv = uv[me.loops[li].vertex_index]
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    ob.data.materials.append(mat)
    bpy.context.collection.objects.link(ob)
    return ob


def braid_bar(name, width, z_bot, z_top, mat, x0=0.0, rise=BAR_RISE, pitch=2.05):
    """扁织带竖杠：正面人字纹脊 + 两侧圆珠压边 + 中脊，顶部齐切、底部收圆。"""
    hw = width * 0.5
    length = z_top - z_bot
    nz = max(48, int(length / 0.32))
    nx = max(14, int(width / 0.17))
    A = rise

    def height(u, v):
        crown = 1.0 - 0.62 * abs(u) ** 4.2
        ph = (v * length / pitch) + 0.55 * abs(u)
        t = ph - math.floor(ph)
        rib = (0.5 + 0.5 * math.cos(2.0 * math.pi * t)) ** 0.80
        bead = 0.34 * math.exp(-((abs(u) - 0.88) / 0.085) ** 2)
        spine = 0.20 * math.exp(-(u / 0.20) ** 2)
        k = 0.74 * crown + 0.13 * rib + 0.07 * bead + 0.06 * spine
        e = 0.030                                    # 下端收圆
        if v > 1.0 - e:
            q = (v - (1.0 - e)) / e
            k *= 0.10 + 0.90 * math.sqrt(max(0.0, 1.0 - q * q))
        if v < 0.008:                                # 顶端齐切，只留一点圆边
            k *= 0.90 + 0.10 * (v / 0.008)
        return A * k

    verts = []
    for i in range(nz + 1):
        v = i / nz
        for j in range(nx + 1):
            u = -1.0 + 2.0 * j / nx
            verts.append((x0 + u * hw, -height(u, v), z_bot + length * v))
    off = len(verts)
    for i in range(nz + 1):
        for j in range(nx + 1):
            x, _, z = verts[i * (nx + 1) + j]
            verts.append((x, 0.35, z))               # 底面沉进板内

    def idx(i, j):
        return i * (nx + 1) + j

    faces = []
    for i in range(nz):
        for j in range(nx):
            faces.append((idx(i, j), idx(i, j + 1), idx(i + 1, j + 1), idx(i + 1, j)))
            faces.append((off + idx(i + 1, j), off + idx(i + 1, j + 1),
                          off + idx(i, j + 1), off + idx(i, j)))
    for i in range(nz):
        for j in (0, nx):
            faces.append((idx(i, j), idx(i + 1, j), off + idx(i + 1, j), off + idx(i, j)))
    for j in range(nx):
        for i in (0, nz):
            faces.append((idx(i, j), idx(i, j + 1), off + idx(i, j + 1), off + idx(i, j)))
    return _mesh_obj(name, verts, faces, mat)


def weave_nmap(name="weave_nmap", w=1024, h=2560, cw=1.15, pitch=0.36, amp=0.030, gain=0.42):
    """人字纹织物切空间法线贴图（覆盖整板 52×110 mm）。"""
    import numpy as np
    xs = (np.arange(w) + 0.5) / w * BOARD_W
    zs = (np.arange(h) + 0.5) / h * BOARD_H
    X, Z = np.meshgrid(xs, zs)
    tri = np.abs(((X / cw) % 1.0) - 0.5) * 2.0
    ph = Z / pitch + tri * 2.2
    t = ph - np.floor(ph)
    rib = (0.5 + 0.5 * np.cos(2.0 * np.pi * t)) ** 0.85
    fib = (0.5 + 0.5 * np.sin(X * 13.0 + Z * 21.0) * np.sin(X * 5.0 - Z * 8.0))
    Hh = amp * (0.74 * rib + 0.26 * fib)
    gy, gx = np.gradient(Hh, BOARD_H / h, BOARD_W / w)
    nx_, nz_ = -gx * gain, -gy * gain
    ln = np.sqrt(nx_ * nx_ + nz_ * nz_ + 1.0)
    rgba = np.empty((h, w, 4), dtype=np.float32)
    rgba[..., 0] = nx_ / ln * 0.5 + 0.5
    rgba[..., 1] = nz_ / ln * 0.5 + 0.5
    rgba[..., 2] = 1.0 / ln * 0.5 + 0.5
    rgba[..., 3] = 1.0
    img = bpy.data.images.new(name, w, h, alpha=False, float_buffer=False)
    img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(rgba.ravel())
    img.pack()
    return img


def _row_span(poly, z):
    xs = []
    n = len(poly)
    for i in range(n):
        x0, z0 = poly[i]
        x1, z1 = poly[(i + 1) % n]
        if abs(z1 - z0) > 1e-9 and (z0 - z) * (z1 - z) <= 0.0:
            xs.append(x0 + (x1 - x0) * (z - z0) / (z1 - z0))
    return (min(xs), max(xs)) if len(xs) >= 2 else None


def field_panel(mat, inset=3.25, rows=156, cols=16, lift=0.10):
    """板面编织区：逐行贴合轮廓的网格，平面 UV 供法线贴图取样。"""
    poly = inset_pts(board_outline(BOARD_W, BOARD_H, BOARD_R, 9.0, 14.0, 12), inset)
    zs = [z for _, z in poly]
    z0, z1 = min(zs), max(zs)
    rows_p = []
    for i in range(rows + 1):
        z = z0 + (z1 - z0) * i / rows
        sp = _row_span(poly, min(max(z, z0 + 1e-3), z1 - 1e-3))
        if sp is None:
            continue
        xl, xr = sp
        if xr - xl < 0.25:
            cx = (xl + xr) * 0.5
            xl, xr = cx - 0.125, cx + 0.125
        rows_p.append((z, xl, xr))
    verts, uvs, faces = [], [], []
    for (z, xl, xr) in rows_p:
        for j in range(cols + 1):
            x = xl + (xr - xl) * j / cols
            f = min(1.0, (x - xl) / 0.7, (xr - x) / 0.7,
                    (z - rows_p[0][0]) / 0.7, (rows_p[-1][0] - z) / 0.7)
            verts.append((x, -lift * max(0.0, f), z))
            uvs.append(((x + BOARD_W * 0.5) / BOARD_W, (z + BOARD_H * 0.5) / BOARD_H))
    for i in range(len(rows_p) - 1):
        for j in range(cols):
            a = i * (cols + 1) + j
            faces.append((a, a + 1, a + cols + 2, a + cols + 1))
    return _mesh_obj("field", verts, faces, mat, uv=uvs)


def weave_band(mat, width, z_bot, z_top, x0=0.0):
    """（备用）单纯平面织带，纹理由法线贴图提供。"""
    verts = [(x0 - width / 2, -0.10, z_bot), (x0 + width / 2, -0.10, z_bot),
             (x0 + width / 2, -0.10, z_top), (x0 - width / 2, -0.10, z_top)]
    uvs = [((v[0] + BOARD_W * 0.5) / BOARD_W, (v[2] + BOARD_H * 0.5) / BOARD_H) for v in verts]
    return _mesh_obj("band", verts, [(0, 1, 2, 3)], mat, uv=uvs)



def faceted_star(R, height, name="star", rim=0.35):
    """压铸帅星：0.45 mm 立边 + 中心起尖的 10 个三角刻面 + 背面平盖。"""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    Rm, hm, rm = R * MM, height * MM, rim * MM
    front, back = [], []
    for i in range(5):
        a = math.radians(90 + i * 72)
        fr, br = (Rm * math.cos(a), Rm * math.sin(a)), None
        front.append(bm.verts.new((fr[0], -rm, fr[1])))
        back.append(bm.verts.new((fr[0], 0.0, fr[1])))
        b = math.radians(90 + i * 72 + 36)
        ir = Rm * 0.32
        front.append(bm.verts.new((ir * math.cos(b), -rm, ir * math.sin(b))))
        back.append(bm.verts.new((ir * math.cos(b), 0.0, ir * math.sin(b))))
    n = len(front)
    apex = bm.verts.new((0, -rm - hm, 0))
    for i in range(n):
        bm.faces.new((apex, front[i], front[(i + 1) % n]))
        bm.faces.new((front[i], back[i], back[(i + 1) % n], front[(i + 1) % n]))
    center = bm.verts.new((0, 0.0, 0))
    for i in range(n):
        bm.faces.new((center, back[(i + 1) % n], back[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.shade_flat()
    bev = ob.modifiers.new("bev", "BEVEL")
    bev.width = 0.04 * MM
    bev.segments = 2
    bev.limit_method = "ANGLE"
    bev.angle_limit = math.radians(35.0)
    bpy.ops.object.modifier_apply(modifier=bev.name)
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


def _leaf_base(name, L, Wd, T, mat, nu=4, nv=8):
    """单片月桂叶：上下两片叠成透镜，中肋起棱、两侧微凹、两端收尖。"""
    verts, faces = [], []
    for sheet in (0, 1):
        base = len(verts)
        for i in range(nu + 1):
            u = i / nu
            fu = math.sin(math.pi * u) ** 0.85
            for j in range(nv + 1):
                v = -1.0 + 2.0 * j / nv
                rr = (1.0 - v * v) ** 0.40
                if sheet == 0:      # 正面：中肋高、两翼低
                    y = -T * fu ** 0.30 * rr * (0.78 + 0.30 * math.exp(-(v / 0.24) ** 2))
                else:               # 背面
                    y = 0.55 * T * fu ** 0.30 * rr
                verts.append(((u - 0.5) * L, y, v * fu * Wd * 0.5))
        for i in range(nu):
            for j in range(nv):
                a = base + i * (nv + 1) + j
                if sheet == 0:
                    faces.append((a, a + 1, a + nv + 2, a + nv + 1))
                else:
                    faces.append((a + nv + 1, a + nv + 2, a + 1, a))
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x * MM, y * MM, z * MM) for (x, y, z) in verts], [], faces)
    me.validate()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def _branch(a_tip, sdir, base_obj, mats, R, leaf_y, leaf_l, leaf_w, rows, pitch,
            tail=4.6, y_off=0.0, r_off=0.0):
    """一枝月桂：从枝尖沿弧绕到底，叶尖一律朝枝尖；枝底转为直杆穿过中线交叉。"""
    from mathutils import Matrix

    s_leaf = -sdir                       # 叶尖朝向枝尖
    a_end = 180.0 + 6.0 * sdir           # 叶列越过正下方一点
    a_k = 180.0 - 14.0 * sdir            # 枝轴在正下方前 14° 转成直杆
    arc = R * abs(math.radians(a_end - a_tip))
    n = max(6, int(arc / pitch))

    for row, (dr, splay, tilt, roll) in enumerate(rows):
        for i in range(n + 1):
            t = (i + 0.5 * row) / n
            if t > 1.0:
                continue
            a = a_tip + (a_end - a_tip) * t
            curl = max(0.0, (0.04 - t) / 0.04)          # 枝尖 4% 外卷（旧 13% 会勾成钩）
            hh = ((i * 7919 + row * 104729) % 1000) / 1000.0
            r = R + dr + r_off + 1.05 * curl * curl + (hh - 0.5) * 0.24
            sp = splay + 12.0 * curl
            ar = math.radians(a)
            cx, cz = r * math.sin(ar), r * math.cos(ar)
            theta = (a if s_leaf > 0 else a + 180.0) - s_leaf * sp
            sc = 0.86 + 0.22 * (((i * 5 + row * 3) % 7) / 6.0)
            m = (Matrix.Translation((cx * MM, (leaf_y + y_off + (hh - 0.5) * 0.10) * MM,
                                     (cz + EMBLEM_Z) * MM))
                 @ Matrix.Rotation(math.radians(theta), 4, "Y")
                 @ Matrix.Rotation(math.radians(tilt), 4, "Z")
                 @ Matrix.Rotation(math.radians(roll), 4, "Y")
                 @ Matrix.Scale(sc, 4))
            g = base_obj.copy()
            g.data = base_obj.data
            g.name = f"leaf_{int(a_tip)}_{row}_{i}"
            bpy.context.collection.objects.link(g)
            g.matrix_world = m

    # 枝轴：弧段 + 枝底直杆
    pts = []
    mseg = max(6, int(R * abs(math.radians(a_k - a_tip)) / 0.8))
    for i in range(mseg + 1):
        a = a_tip + (a_k - a_tip) * i / mseg
        ar = math.radians(a)
        pts.append(((R + r_off) * math.sin(ar), (R + r_off) * math.cos(ar)))
    x0, z0 = pts[-1]
    ex, ez = -sdir * tail, -(R + 3.9)          # 直杆终点：越过中线并低于叶带
    for f in (0.45, 1.0):
        pts.append((x0 + (ex - x0) * f, z0 + (ez - z0) * f))
    cu = bpy.data.curves.new(f"rachis{int(a_tip)}", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 0.17 * MM
    cu.use_fill_caps = True
    sp_ = cu.splines.new("POLY")
    sp_.points.add(len(pts) - 1)
    for i, (px, pz) in enumerate(pts):
        sp_.points[i].co = (px * MM, (leaf_y + y_off + 0.12) * MM,
                            (pz + EMBLEM_Z) * MM, 1)
    ob = bpy.data.objects.new(f"rachis{int(a_tip)}", cu)
    ob.data.materials.append(mats["gold"])
    bpy.context.collection.objects.link(ob)


def make_laurel(a0, a1, mats, R=RING_R, pitch=2.3, leaf_l=3.60, leaf_w=2.40,
                leaf_t=0.20, leaf_y=-1.35, tail=4.6):
    """两根月桂枝拼成：各自从底端绕到自己的枝尖，底部两枝的光杆交叉成 X。"""
    rows = ((1.70, 68.0, -10.0, -7.0), (-1.70, 45.0, -7.0, 6.0))
    base = _leaf_base("leaf_base", leaf_l, leaf_w, leaf_t, mats["gold"])
    base.location = (0.0, 0.0, -0.5)
    _branch(a0, 1.0, base, mats, R, leaf_y, leaf_l, leaf_w, rows, pitch,
            tail=tail, y_off=0.0, r_off=0.06)
    _branch(a1, -1.0, base, mats, R, leaf_y, leaf_l, leaf_w, rows, pitch,
            tail=tail, y_off=-0.17, r_off=-0.06)
    bpy.data.objects.remove(base, do_unlink=True)


def build_rank(rank, mats, offset_x):
    """建一块板，所有物体统一平移 offset_x。"""
    before = set(bpy.data.objects.keys())
    make_board(mats["satin"])
    field_panel(mats["field"])
    outline = inset_pts(board_outline(BOARD_W, BOARD_H, BOARD_R, 9.0, 14.0, 12), 1.9)
    rope("piping", outline + [outline[0]],
         0.70, 0.45, 3.0, mats["satin"], y=0.0, per_turn=8, flat=0.60, thick=0.70)
    for k, which in enumerate(rank["bars"]):
        bx = (k - 1) * BAR_DX
        w = BAR_W_WIDE if k == 1 else BAR_W_NARROW
        z_top = BOARD_H * 0.5 - 3.0 - 0.346 * abs(bx)   # 端头压进滚条下面，不露圆头
        z_bot = -BOARD_H * 0.5 + 3.0
        # 三股搓绳：股半径按杠宽 1/6.7，绳心半径 = 半宽 - 股半径；压扁到正面出挑 1 mm
        sr = w / 4.6
        rad = w * 0.5 - sr
        flat = 0.38
        depth = rad * flat + sr
        rope(f"bar{k}", [(bx, z_bot), (bx, z_top)], rad, sr, 3.0,
             mats[which], y=-(0.65 - depth), per_turn=14, flat=flat)
    st = faceted_star(STAR_R, 0.70)
    st.data.materials.append(mats["star"])
    st.location = (0, EMBLEM_Y * MM, EMBLEM_Z * MM)
    if rank["wreath"]:
        make_laurel(rank["wreath"][0], rank["wreath"][1], mats)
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
         0.12, 5.0, (1.0, 0.92, 0.80))
    area("fill", (0.17, -0.14, 0.00), (math.radians(90), 0, math.radians(52)),
         0.26, 0.85, (0.74, 0.83, 1.0))
    area("rim", (0.01, 0.09, 0.16), (math.radians(-62), 0, math.radians(8)),
         0.12, 2.0, (1.0, 0.88, 0.72))
    area("top", (0.0, -0.02, 0.22), (math.radians(6), 0, 0),
         0.30, 0.75, (0.92, 0.93, 1.0))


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
    mats = dict(satin=mat_satin(),
                field=mat_satin(weave_nmap(), name="field"),
                gold=mat_gold(), silver=mat_silver(), star=mat_star())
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
        setup_camera("front", ortho=0.080, cx=(0.0 if only else 0.072), cz=0.0)
    elif view == "hero":
        setup_camera("hero", cx=(0.0 if only else 0.072))
    else:
        setup_camera("front", ortho=0.280)
    if view == "hero":
        aspect = 1.34
    render(os.path.join(out, view + ".png"), res=res, samples=samples, aspect=aspect)


if __name__ == "__main__":
    main()
