# -*- coding: utf-8 -*-
"""把 MPFB 的双排扣西装上衣改成及小腿大衣，并按军礼服配色出图。

前提：先跑 `build_mpfb_char.py` 生成 `$TEMP/mpfb_char_186.blend`（1.86 m 男 + 双排扣西装）。

    blender -b "$TEMP/mpfb_char_186.blend" -P tools/uniform/build_mpfb_coat.py -- --out DIR

做法：上衣下摆是一圈开放边界边（实测 z≈0.967、半宽 0.170）。沿这圈向下逐环挤出到 0.455，
每环按比例外扩到半宽 0.222（= 参考照量得的摆围），保留全部原西装细节（驳头、领、袖山、扣位），
只把材质换成玄黑呢料。裤子保持在衣服内层。
"""
from __future__ import annotations

import bmesh
import bpy
import math
import os
import sys

from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import uniform_data as D  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opts = {}
for i in range(0, len(argv) - 1, 2):
    opts[argv[i].lstrip("-")] = argv[i + 1]
OUT = opts.get("out", os.path.join(os.environ.get("TEMP", ROOT), "coat_v1"))
SAMPLES = int(opts.get("samples", 64))
RES = int(opts.get("res", 1200))
os.makedirs(OUT, exist_ok=True)

HEM_Z = 0.967        # 西装上衣下摆（实测）
HEM_HALF = 0.170     # 实测半宽
COAT_HEM = D.COAT["hem"]          # 0.455
COAT_HEM_HALF = 0.222             # 参考照量得的摆围半宽
STEPS = 10

sc = bpy.context.scene


def objects_of(kind):
    from bl_ext.user_default.mpfb.entities.objectproperties import GeneralObjectProperties
    return [o for o in bpy.data.objects
            if o.type == "MESH" and GeneralObjectProperties.get_value("object_type", entity_reference=o) == kind]


suit = [o for o in bpy.data.objects if o.type == "MESH" and "suit" in o.name.lower()]
if not suit:
    raise SystemExit("找不到西装对象，先跑 build_mpfb_char.py")
suit = suit[0]
print("SUIT", suit.name, len(suit.data.vertices))

bm = bmesh.new()
bm.from_mesh(suit.data)
bnd = [e for e in bm.edges if len(e.link_faces) == 1]
hem = [e for e in bnd if all(v.co.z < HEM_Z + 0.013 for v in e.verts)]
print("HEM edges(参考，不再挤出)", len(hem))
bm.free()

# 上衣保留原样（驳头/领/扣位都是真结构）。下摆另建：从一个「身体椭圆」放样出去，
# 顶端塞进上衣下摆内侧、被上衣盖住接缝。
# 试过直接挤上衣下摆边界：该边界是双层（外片＋内衬）且与前襟竖边连通，挤出来是两片帘子。
SKIRT = [  # (z, 半宽)
    (0.955, 0.166),
    (0.900, 0.176),
    (0.800, 0.183),
    (0.700, 0.193),
    (0.600, 0.205),
    (0.520, 0.215),
    (COAT_HEM, COAT_HEM_HALF),
]
SKIRT_CY = -0.010
SKIRT_BDEPTH = 0.82      # 半深 / 半宽


def skirt_arc(z, a, t0, t1, n=96, exp=2.1, rs=1.0):
    """超椭圆弧环。t 用角度制，0°=+X（左腰），270°=−Y（正前方）。"""
    pts = []
    for i in range(n + 1):
        t = math.radians(t0 + (t1 - t0) * i / n)
        c, s = math.cos(t), math.sin(t)
        x = a * rs * math.copysign(abs(c) ** (2 / exp), c)
        y = a * rs * SKIRT_BDEPTH * math.copysign(abs(s) ** (2 / exp), s) + SKIRT_CY
        pts.append((x, y, z))
    return pts


def make_skirt_piece(name, t0, t1, rs=1.0, n=96):
    """一片下摆（开口弧）：顶点沿弧排，正面两端是**真实自由边**，solidify 出厚度。"""
    rings = [skirt_arc(z, a, t0, t1, n, rs=rs) for z, a in SKIRT]
    m = len(rings[0])
    verts = [p for r in rings for p in r]
    faces = []
    for r in range(len(rings) - 1):
        for i in range(m - 1):
            faces.append((r * m + i, r * m + i + 1, (r + 1) * m + i + 1, (r + 1) * m + i))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.validate()
    me.update()
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    # 先按程序噪声位移出垂坠的褶（±5 mm，不改剪影），再 solidify 出厚度
    if FOLDS:
        tex = bpy.data.textures.new(name + ".fold", type="CLOUDS")
        tex.noise_scale = 0.11
        tex.noise_depth = 2
        tex.noise_basis = "BLENDER_ORIGINAL"
        dsp = ob.modifiers.new("folds", "DISPLACE")
        dsp.texture = tex
        dsp.strength = FOLD_AMP
        dsp.mid_level = 0.5
        dsp.direction = "NORMAL"
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.object.modifier_apply(modifier=dsp.name)
        ob.select_set(False)
    sol = ob.modifiers.new("sol", "SOLIDIFY")
    sol.thickness = 0.005
    sol.offset = -1.0
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.modifier_apply(modifier=sol.name)
    ob.select_set(False)
    return ob, rings


# 前开襟：以 270° 为正面中线，挖掉 ±6° 的缝；再叠一片门襟压住缝口（压过对侧 8°）。
# 门襟自由边落在 x≈−0.043，和上衣前襟金边（靠近中线）只差 3 cm，视觉上是一条连续的门襟线。
FOLDS = int(opts.get("folds", 1))
FOLD_AMP = float(opts.get("foldamp", 0.010))
FRONT_GAP = 6.0
skirt, SK_RINGS = make_skirt_piece("大氅·下摆", 270 + FRONT_GAP, 270 + 360 - FRONT_GAP)
flap, FLAP_RINGS = make_skirt_piece("大氅·门襟", 270 + FRONT_GAP, 270 - FRONT_GAP - 8, rs=1.010)
print("SKIRT verts", len(skirt.data.vertices), "z %.3f..%.3f"
      % (min(v.co.z for v in skirt.data.vertices), max(v.co.z for v in skirt.data.vertices)))
print("FLAP  verts", len(flap.data.vertices), "x %.3f..%.3f"
      % (min(v.co.x for v in flap.data.vertices), max(v.co.x for v in flap.data.vertices)))

bb = [suit.matrix_world @ Vector(c) for c in suit.bound_box]
print("SUIT bbox z %.3f..%.3f  x %.3f..%.3f" % (min(v.z for v in bb), max(v.z for v in bb),
                                                min(v.x for v in bb), max(v.x for v in bb)))

# ---------------------------------------------------------------- 材质：玄黑呢料
# 旧做法是单色 + Noise(scale 900) bump：周期 ≈1 mm，1200 px 全身图上只有 1 px，等于没有，
# 所以整套衣服读成「塑料」。这套西装资产自带 2048² 的 diffuse / normal / specular 织纹，
# 只有 material_type=MAKEHUMAN 才带得过来；这里把颜色压成玄黑、保留织纹。
from bl_ext.user_default.mpfb.services import LocationService  # noqa: E402

UD = LocationService.get_user_data()
TEXDIR = os.path.join(UD, "clothes", "toigo_male_double-breasted_suit")


def _bsdf(m):
    return [n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"][0]


def _img(nt, path, noncolor=False):
    n = nt.nodes.new("ShaderNodeTexImage")
    n.image = bpy.data.images.load(path, check_existing=True)
    if noncolor:
        n.image.colorspace_settings.name = "Non-Color"
    return n


def _ramp(nt, stops):
    """把贴图亮度映射到目标范围（比 MixRGB 稳，不受色彩空间转换影响）。"""
    r = nt.nodes.new("ShaderNodeValToRGB")
    el = r.color_ramp.elements
    while len(el) > 1:
        el.remove(el[-1])
    el[0].position, el[0].color = stops[0][0], (*stops[0][1], 1.0)
    for pos, rgb in stops[1:]:
        e = el.new(pos)
        e.color = (*rgb, 1.0)
    return r


def wool_tex(name):
    """有 UV 的网格（西装本体/裤）：用资产贴图当织纹。"""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = _bsdf(m)
    # 基色：织纹亮度 → 玄黑梯度（线性反照率 0.010~0.055，黑呢料实测范围）
    t = _img(nt, os.path.join(TEXDIR, "DB-suit.png"))
    nt.links.new(t.outputs["Color"], _ramp(nt, [
        (0.02, (0.008, 0.008, 0.009)),
        (0.35, (0.024, 0.023, 0.023)),
        (0.90, (0.052, 0.049, 0.047)),
    ]).inputs["Fac"])
    nt.links.new([n for n in nt.nodes if n.type == "VALTORGB"][-1].outputs["Color"],
                 p.inputs["Base Color"])
    # 粗糙度：specular 贴图 → 0.70~0.93（呢面几乎全漫反射，只有折痕处亮一点）
    s = _img(nt, os.path.join(TEXDIR, "DB-suit-spec.png"), noncolor=True)
    r = _ramp(nt, [(0.0, (0.93, 0.93, 0.93)), (0.55, (0.70, 0.70, 0.70))])
    nt.links.new(s.outputs["Color"], r.inputs["Fac"])
    nt.links.new(r.outputs["Color"], p.inputs["Roughness"])
    # 法线：织纹 + 褶
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 0.55
    nt.links.new(_img(nt, os.path.join(TEXDIR, "DB-suit-norm.png"), True).outputs["Color"],
                 nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], p.inputs["Normal"])
    p.inputs["Sheen Weight"].default_value = 0.10
    p.inputs["Sheen Roughness"].default_value = 0.35
    p.inputs["Specular IOR Level"].default_value = 0.20
    return m


def wool_proc(name):
    """无 UV 的自建件（裙摆/肩章/帽冠）：程序化粗呢，只求大尺度不反光 + 边缘毛感。"""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = _bsdf(m)
    c = D.srgb_lin(D.SRGB[D.MATERIALS["coat"]["color"]])
    p.inputs["Base Color"].default_value = (*c, 1.0)
    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 38.0      # ≈2.6 cm 大起伏
    n1.inputs["Detail"].default_value = 4.0
    n2 = nt.nodes.new("ShaderNodeTexNoise")
    n2.inputs["Scale"].default_value = 340.0     # ≈3 mm 细毛
    n2.inputs["Detail"].default_value = 8.0
    b1 = nt.nodes.new("ShaderNodeBump")
    b1.inputs["Strength"].default_value = 0.32
    b1.inputs["Distance"].default_value = 0.008
    nt.links.new(n1.outputs["Fac"], b1.inputs["Height"])
    b2 = nt.nodes.new("ShaderNodeBump")
    b2.inputs["Strength"].default_value = 0.30
    b2.inputs["Distance"].default_value = 0.0005
    nt.links.new(n2.outputs["Fac"], b2.inputs["Height"])
    nt.links.new(b1.outputs["Normal"], b2.inputs["Normal"])
    nt.links.new(b2.outputs["Normal"], p.inputs["Normal"])
    p.inputs["Roughness"].default_value = 0.86
    p.inputs["Sheen Weight"].default_value = 0.14
    p.inputs["Sheen Roughness"].default_value = 0.60
    p.inputs["Specular IOR Level"].default_value = 0.14
    return m


mat = wool_tex("COAT_XUAN_TEX")
PROC_MAT = wool_proc("COAT_XUAN_PROC")
suit.data.materials.clear()
suit.data.materials.append(mat)
skirt.data.materials.clear()
skirt.data.materials.append(PROC_MAT)
flap.data.materials.clear()
flap.data.materials.append(PROC_MAT)

# 裤子压暗（西装对象含裤，材质已整体替换；若裤子是独立槽则单独处理）
for o in bpy.data.objects:
    if o.type == "MESH" and o is not suit and "suit" in o.name.lower():
        o.data.materials.clear()
        o.data.materials.append(mat)

# ---------------------------------------------------------------- 通用建网格工具
def mkobj(name, verts, faces, matkey, smooth=True, recalc=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.validate()
    me.update()
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    if recalc:
        import bmesh as _bm
        b = _bm.new()
        b.from_mesh(me)
        _bm.ops.recalc_face_normals(b, faces=b.faces[:])
        b.to_mesh(me)
        b.free()
    me.materials.append(COAT_MAT)
    for p in me.polygons:
        p.use_smooth = smooth
    return ob


def add_grid(name, rings, closed=True, cap_ends=False):
    n = len(rings[0])
    verts = [p for r in rings for p in r]
    faces = []
    for r in range(len(rings) - 1):
        m = n if closed else n - 1
        for i in range(m):
            j = (i + 1) % n
            faces.append((r * n + i, r * n + j, (r + 1) * n + j, (r + 1) * n + i))
    if cap_ends:   # 封住两端（否则鞋是前后通口的筒，脚趾会从鞋头露出来）
        faces.append(tuple(range(n)))
        faces.append(tuple(range((len(rings) - 1) * n, len(rings) * n)))
    return mkobj(name, verts, faces, None)


def cring(z, a, b, cy=0.0, tilt=0.0, n=72):
    return [(a * math.cos(2 * math.pi * k / n),
             cy + b * math.sin(2 * math.pi * k / n),
             z + tilt * math.sin(2 * math.pi * k / n)) for k in range(n)]


def box(name, center, size, bevel=0.0):
    cx, cy0, cz = center
    sx, sy, sz = (s / 2 for s in size)
    v = [(cx - sx, cy0 - sy, cz - sz), (cx + sx, cy0 - sy, cz - sz),
         (cx + sx, cy0 + sy, cz - sz), (cx - sx, cy0 + sy, cz - sz),
         (cx - sx, cy0 - sy, cz + sz), (cx + sx, cy0 - sy, cz + sz),
         (cx + sx, cy0 + sy, cz + sz), (cx - sx, cy0 + sy, cz + sz)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5),
         (2, 3, 7, 6), (3, 0, 4, 7)]
    ob = mkobj(name, v, f, None, smooth=False)
    if bevel:
        bv = ob.modifiers.new("bv", "BEVEL")
        bv.width = bevel
        bv.segments = 2
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.object.modifier_apply(modifier=bv.name)
        ob.select_set(False)
    return ob


def star(name, center, r, depth=0.006, inner=0.40):
    cx, cy0, cz = center
    verts, faces = [], []
    for i in range(10):
        a = math.radians(90 + i * 36)
        rr = r if i % 2 == 0 else r * inner
        verts.append((cx + rr * math.cos(a), cy0, cz + rr * math.sin(a)))
    ai = len(verts)
    verts.append((cx, cy0 - depth, cz))
    for i in range(10):
        faces.append((ai, i, (i + 1) % 10))
    return mkobj(name, verts, faces, None, smooth=False)


def tube(name, path, r, mat, n=8):
    """沿折线铺圆管（前襟金边／门襟摆边／帽徽环共用）。"""
    rings = []
    for k, p in enumerate(path):
        p = Vector(p)
        if k == 0:
            t = (Vector(path[1]) - p).normalized()
        elif k == len(path) - 1:
            t = (p - Vector(path[-2])).normalized()
        else:
            t = (Vector(path[k + 1]) - Vector(path[k - 1])).normalized()
        ref = Vector((0, 1, 0))
        if abs(t.dot(ref)) > 0.9:
            ref = Vector((0, 0, 1))
        u = t.cross(ref).normalized()
        w = u.cross(t).normalized()
        rings.append([tuple(p + u * (r * math.cos(2 * math.pi * i / n))
                            + w * (r * math.sin(2 * math.pi * i / n))) for i in range(n)])
    ob = add_grid(name, rings, closed=True, cap_ends=True)
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    return ob


GOLD_MAT = None


# ---------------------------------------------------------------- 皮鞋
def foot_center_x():
    """从评估后的身体网格量出脚中心 x（摆过姿势后会变，不能写死）。"""
    base = [o for o in bpy.data.objects
            if o.type == "MESH" and o.name.startswith("Human") and "suit" not in o.name.lower()][0]
    dg = bpy.context.evaluated_depsgraph_get()
    ev = base.evaluated_get(dg)
    me = ev.to_mesh()
    xs = [(base.matrix_world @ v.co).x for v in me.vertices if (base.matrix_world @ v.co).z < 0.12]
    ev.to_mesh_clear()
    pos = [x for x in xs if x > 0]
    return (min(pos) + max(pos)) / 2 if pos else 0.195


def build_shoes():
    """沿 y 放样的皮鞋，套在实测脚型上（y −0.204..+0.074、z 0..0.128；x 由 foot_center_x 现算）。"""
    prof = [  # (y, 半宽, 顶高)
        (0.078, 0.042, 0.094),
        (0.040, 0.052, 0.102),
        (0.000, 0.057, 0.104),
        (-0.060, 0.058, 0.098),
        (-0.120, 0.054, 0.082),
        (-0.170, 0.055, 0.072),
        (-0.205, 0.052, 0.062),
        (-0.240, 0.044, 0.050),
    ]
    sole, n = -0.002, 24   # 鞋底略低于脚底（原 +0.004 使脚从鞋底穿出来）
    for sx in (1, -1):
        rings = []
        for y, rx, top in prof:
            rz = top - sole
            pts = []
            for i in range(n):
                t = 2 * math.pi * i / n
                pts.append((sx * SHOE_X + rx * math.cos(t), y,
                            sole + rz * max(0.0, math.sin(t)) ** 0.85))
            rings.append(pts)
        ob = add_grid(f"皮鞋{'L' if sx > 0 else 'R'}", rings, closed=True, cap_ends=True)
        ob.name = f"皮鞋{'L' if sx > 0 else 'R'}"


# ---------------------------------------------------------------- 大檐帽（07 式）
def cap_params():
    """帽子参数**从头骨现算**，不再手填——头部一改（头身比调整）帽子自动跟上。

    量三样：帽墙高度的头半宽 / 前后缘分界（圆心）/ 头顶；帽墙底取「头顶下 116 mm」（约眉上）。
    """
    base = [o for o in bpy.data.objects
            if o.type == "MESH" and o.name.startswith("Human") and "suit" not in o.name.lower()][0]
    dg = bpy.context.evaluated_depsgraph_get()
    ev = base.evaluated_get(dg)
    me = ev.to_mesh()
    W = [base.matrix_world @ v.co for v in me.vertices]
    ev.to_mesh_clear()
    top = max(v.z for v in W)
    # 帽墙底要在**眉上**：旧值 top−0.112 让帽檐正好切在眼睛高度，渲染出来整张脸从鼻梁往下才看得见。
    # 现在抬到 top−0.090，帽檐前缘落在 1.81 左右，眼睛露出来。
    bz = top - 0.090
    # 但头围要按**眉线附近的颅宽**量（在 bz 处量会偏窄，帽子会夹头），
    # 所以取 bz−30 mm..bz+5 mm 这一段的最宽值。
    sel = [v for v in W if bz - 0.030 < v.z < bz + 0.005 and abs(v.x) < 0.18]
    a = (max(v.x for v in sel) - min(v.x for v in sel)) / 2 + 0.006
    y0, y1 = min(v.y for v in sel), max(v.y for v in sel)
    b = (y1 - y0) / 2 + 0.006
    cy = (y0 + y1) / 2
    print("CAPFIT top=%.3f band_z=%.3f a=%.3f b=%.3f cy=%.3f" % (top, bz, a, b, cy))
    return dict(band_bottom=bz, band_top=bz + 0.030, band_a=a, band_b=b, cy=cy,
                crown_top=top + 0.006, visor_out=0.058, visor_drop=0.008, visor_t=0.011,
                cord_z=bz + 0.006, badge_z=bz + 0.030 + 0.020, tilt=0.0)


CAP2 = None


def build_cap():
    """解放军 07 式大檐帽：红帽墙 + 宽扁穹顶（挑檐 14 mm）+ 扁平金风带 + 前檐 + 帅徽。

    尺寸按本项目实测头骨：z 1.760 处半宽 0.086、前缘 y −0.149、后缘 +0.056（圆心 −0.046）。
    """
    K = CAP2
    cy = K["cy"]
    band("帽·墙", K["band_bottom"], K["band_top"], K["band_a"], K["band_b"],
         K["band_a"], K["band_b"], 0.005, "imperial_red", n=72, cy=cy)
    def cring_u(u, da, db):
        z = K["band_top"] + (K["crown_top"] - K["band_top"]) * u
        return cring(z, K["band_a"] + da, K["band_b"] + db, cy, K["tilt"])

    # 07 式的冠是「上宽下窄的平顶盘」：最宽处在顶面附近。按 band_top→crown_top 的
    # 归一化高度插值，帽墙一改（这次为露出眼睛整体抬高了 22 mm）剖面自动跟着缩放。
    rings = [cring_u(0.00, 0.004, 0.004),
             cring_u(0.12, 0.015, 0.013),
             cring_u(0.33, 0.027, 0.022),
             cring_u(0.60, 0.035, 0.028),
             cring_u(0.85, 0.039, 0.031),
             cring_u(0.96, 0.040, 0.032),
             cring_u(1.00, 0.037, 0.030)]
    add_grid("帽·冠", rings, closed=True)
    ta, tb = K["band_a"] + 0.037, K["band_b"] + 0.030
    top = cring(K["crown_top"], ta, tb, cy, K["tilt"])
    verts = top + [(0.0, cy, K["crown_top"] + 0.005)]
    ci = len(verts) - 1
    mkobj("帽·顶", verts, [(ci, i, (i + 1) % len(top)) for i in range(len(top))], None, recalc=False)
    # 檐
    n = 48
    th0, th1 = math.radians(-152), math.radians(-28)
    inner, outer = [], []
    for k in range(n + 1):
        th = th0 + (th1 - th0) * k / n
        ux, uy = K["band_a"] * math.cos(th), K["band_b"] * math.sin(th)
        f = max(0.0, -math.sin(th))
        p = K["visor_out"] * f ** 1.15
        inner.append((ux, cy + uy, K["band_bottom"] - 0.001))
        outer.append((ux + p * math.cos(th), cy + uy + p * math.sin(th),
                      K["band_bottom"] - 0.001 - K["visor_drop"] * f))
    m = n + 1
    vv = inner + outer + [(x, y, z - K["visor_t"]) for x, y, z in inner + outer]
    ff = []
    for k in range(n):
        ff.append((k, k + 1, m + k + 1, m + k))
        ff.append((2 * m + k, 2 * m + k + 1, 3 * m + k + 1, 3 * m + k))
        ff.append((m + k, m + k + 1, 3 * m + k + 1, 3 * m + k))
        ff.append((k, 2 * m + k, 2 * m + k + 1, k + 1))
    leather = bpy.data.materials.new("CAP_LEATHER")
    leather.use_nodes = True
    lb = [x for x in leather.node_tree.nodes if x.type == "BSDF_PRINCIPLED"][0]
    lb.inputs["Base Color"].default_value = (0.012, 0.012, 0.014, 1)
    lb.inputs["Roughness"].default_value = 0.32
    visor = mkobj("帽·檐", vv, ff, None)
    visor.data.materials.clear()
    visor.data.materials.append(leather)
    # 风带（扁平织带）+ 两端金扣 + 帅徽
    th0, th1, nn = math.radians(-142), math.radians(-38), 26
    strap = []
    for dz in (0.0, 0.0026):
        for k in range(nn + 1):
            th = th0 + (th1 - th0) * k / nn
            strap.append(((K["band_a"] + 0.004) * math.cos(th), cy + (K["band_b"] + 0.004) * math.sin(th), K["cord_z"] + dz))
    ob = mkobj("帽·风带", strap, [(k, k + 1, nn + 2 + k, nn + 1 + k) for k in range(nn)],
               None, smooth=False, recalc=False)
    ob.data.materials.clear()
    ob.data.materials.append(GOLD_MAT)
    for sx in (1, -1):
        th = math.radians(-38 if sx > 0 else -142)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=0.0046,
                                             location=((K["band_a"] + 0.005) * math.cos(th),
                                                       cy + (K["band_b"] + 0.005) * math.sin(th), K["cord_z"] + 0.004))
        o2 = bpy.context.object
        o2.scale = (1.0, 1.0, 0.62)
        o2.data.materials.append(GOLD_MAT)
        o2.name = f"帽·风带扣{'L' if sx > 0 else 'R'}"
    # 帽徽要**贴在冠面上**：冠在徽章高度处的半径已经比帽墙大 ~22 mm，还按旧值就整块陷进去了。
    # 冠面往上还要再外扩，所以徽章平面按 0.45 的斜率跟着后仰，否则外圈上半截会被冠吃掉（读成「C」）。
    TILT_K = 0.45

    def badge_y(dz):
        return cy - (K["band_b"] + 0.0225 + TILT_K * dz)

    star_v, star_f = [], []
    zc = K["badge_z"]
    for i in range(10):
        a_ = math.radians(90 + i * 36)
        rr = 0.013 if i % 2 == 0 else 0.0052
        dz = rr * math.sin(a_)
        star_v.append((rr * math.cos(a_), badge_y(dz) - 0.003, zc + dz))
    star_v.append((0.0, badge_y(0.0) - 0.010, zc))
    for i in range(10):
        star_f.append((10, i, (i + 1) % 10))
    bs = mkobj("帽徽·星", star_v, star_f, None, smooth=False)
    bs.data.materials.clear()
    bs.data.materials.append(GOLD_MAT)
    # 帽徽外圈（07 式是星在麦穗环里；环用一圈细管近似）
    ringp = []
    for k in range(29):
        t = 2 * math.pi * k / 28
        dz = 0.018 * math.sin(t)
        ringp.append((0.018 * math.cos(t), badge_y(dz) + 0.001, zc + dz))
    ring = tube("帽徽·环", ringp, 0.0020, GOLD_MAT, n=6)


def band(name, z0, z1, a0, b0, a1, b1, thick, matkey, n=64, cy=0.0):
    o0 = cring(z0, a0, b0, cy, 0.0, n)
    o1 = cring(z1, a1, b1, cy, 0.0, n)
    i0 = cring(z0, a0 - thick, b0 - thick, cy, 0.0, n)
    i1 = cring(z1, a1 - thick, b1 - thick, cy, 0.0, n)
    verts = o0 + o1 + i0 + i1
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
        faces.append((2 * n + j, 2 * n + i, 3 * n + i, 3 * n + j))
        faces.append((n + i, n + j, 3 * n + j, 3 * n + i))
        faces.append((j, i, 2 * n + i, 2 * n + j))
    ob = mkobj(name, verts, faces, None)
    if matkey == "imperial_red":
        ob.data.materials.clear()
        ob.data.materials.append(RED_MAT)
    return ob


# ---------------------------------------------------------------- 配色材质 + 装鞋/帽
SHOES = opts.get("shoes", "asset")   # asset = 用 build_mpfb_char 装好的 shoes04；loft = 自建旧款
COAT_MAT = PROC_MAT


def _mat(name, hexstr, rough, metal=0.0):
    m2 = bpy.data.materials.new(name)
    m2.use_nodes = True
    pb2 = [x for x in m2.node_tree.nodes if x.type == "BSDF_PRINCIPLED"][0]
    c2 = D.srgb_lin(hexstr)
    pb2.inputs["Base Color"].default_value = (*c2, 1.0)
    pb2.inputs["Roughness"].default_value = rough
    pb2.inputs["Metallic"].default_value = metal
    return m2


GOLD_MAT = _mat("GOLD", D.SRGB["gold_light"], 0.30, 0.72)
# metallic 0.95 时金只靠镜面反射，背光面（3 盏灯只覆盖正面）会渲染成近黑，
# 于是肩章/扣子有时看得见有时看不见。降到 0.72 留一点漫反射，各角度都能读成金色。
RED_MAT = _mat("IMPERIAL_RED", D.SRGB["imperial_red"], 0.60)
CAP2 = cap_params()
SHOE_X = foot_center_x()
print("SHOE_X %.4f" % SHOE_X)
if SHOES == "loft":
    build_shoes()
else:
    _sh = [o for o in bpy.data.objects if o.type == "MESH" and o.name.lower().startswith("human.shoes")]
    print("SHOES asset ->", [o.name for o in _sh] or "缺失，退回 loft")
    if not _sh:
        build_shoes()
build_cap()
print("SHOES+CAP built")

# ---------------------------------------------------------------- 腰带 + 肩章
def coat_half_at(z, tol=0.008):
    """量穿衣后某高度的半宽（评估后网格），用于腰带/肩章贴面。"""
    dg = bpy.context.evaluated_depsgraph_get()
    xs = []
    for ob in bpy.data.objects:
        if ob.type != "MESH" or not (ob.name.startswith("Human") or ob.name.startswith("大氅")):
            continue
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        for v in me.vertices:
            w = ob.matrix_world @ v.co
            if abs(w.z - z) < tol:
                xs.append((w.x, w.y))
        ev.to_mesh_clear()
    if not xs:
        return 0.16, -0.01
    return max(abs(x) for x, _ in xs), (min(y for _, y in xs) + max(y for _, y in xs)) / 2


def build_belt():
    """腰带 + 方形金扣 + 帅星（参考照的核心识别件，西装本身没有）。"""
    z = 1.075
    # 断面现量：旧值 0.176/0.140 是手填的，比躯干实际宽 → 腰带像呼啦圈套在体外，
    # 正面会横穿过手腕（3/4 视图能看到）。现在从躯干断面推，只加 8 mm 皮革厚。
    a0, b0, cy = coat_girth(z)
    a, b = a0 + 0.012, b0 + 0.012
    print("BELTFIT a=%.4f b=%.4f cy=%.4f" % (a, b, cy))
    h = 0.058
    band = bpy.data.materials.new("BELT_PATENT")
    band.use_nodes = True
    bp = [x for x in band.node_tree.nodes if x.type == "BSDF_PRINCIPLED"][0]
    bp.inputs["Base Color"].default_value = (0.010, 0.010, 0.011, 1.0)
    bp.inputs["Roughness"].default_value = 0.16      # 漆皮：玄黑大衣上要靠这圈高光才看得见
    bp.inputs["Specular IOR Level"].default_value = 0.62
    ob = band_mesh("大氅·腰带", z - h / 2, z + h / 2, a, b, a, b, 0.010, 72, cy)
    ob.data.materials.clear()
    ob.data.materials.append(band)
    # 金扣：外框 + 中间帅星（整块实心板读成一块金砖，看不出是腰带扣）
    yb = cy - b - 0.008
    for (dx, dz, sx_, sz_) in ((0.0, 0.031, 0.104, 0.010), (0.0, -0.031, 0.104, 0.010),
                               (-0.047, 0.0, 0.010, 0.052), (0.047, 0.0, 0.010, 0.052)):
        f = box("腰带·金扣框", (dx, yb, z + dz), (sx_, 0.014, sz_), bevel=0.003)
        f.data.materials.clear()
        f.data.materials.append(GOLD_MAT)
    bk = box("腰带·扣芯", (0.0, yb + 0.003, z), (0.084, 0.008, 0.042), bevel=0.002)
    bk.data.materials.clear()
    bk.data.materials.append(band)
    st = star("腰带·帅星", (0.0, yb - 0.006, z), 0.024, 0.005)
    st.data.materials.clear()
    st.data.materials.append(GOLD_MAT)


def band_mesh(name, z0, z1, a0, b0, a1, b1, thick, n, cy):
    o0 = cring(z0, a0, b0, cy, 0.0, n)
    o1 = cring(z1, a1, b1, cy, 0.0, n)
    i0 = cring(z0, a0 - thick, b0 - thick, cy, 0.0, n)
    i1 = cring(z1, a1 - thick, b1 - thick, cy, 0.0, n)
    verts = o0 + o1 + i0 + i1
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
        faces.append((2 * n + j, 2 * n + i, 3 * n + i, 3 * n + j))
        faces.append((n + i, n + j, 3 * n + j, 3 * n + i))
        faces.append((j, i, 2 * n + i, 2 * n + j))
    return mkobj(name, verts, faces, None)


def surface_z(x, y, z_from=1.66):
    """从肩上方垂直向下量表面高度。起点必须 1.66 左右：从 2.5 m 落下会先打到帽子/头。"""
    dg = bpy.context.evaluated_depsgraph_get()
    ok, loc, _n, _i, _ob, _m = sc.ray_cast(dg, Vector((x, y, z_from)), Vector((0, 0, -1)))
    if ok and 1.40 < loc.z < 1.66:
        return loc.z
    return None


def build_boards():
    """肩章：按 (x,y) 网格逐点量肩面高度，整块板**贴合肩坡**（不是一条水平带子）。

    诊断数据（本模型实测）：肩顶 x=0.07 处 z=1.618，x=0.19 处 z=1.571，坡度约 4.7 cm。
    """
    X0, X1, N = 0.085, 0.196, 10
    Y_IN, Y_OUT = -0.062, 0.006
    THK = 0.016
    for sx in (1, -1):
        rows = []
        for k in range(N):
            x = (X0 + (X1 - X0) * k / (N - 1)) * sx
            za, zb = surface_z(x, Y_IN), surface_z(x, Y_OUT)
            if za is None or zb is None:
                continue
            rows.append((x, za, zb))
        if len(rows) < 4:
            print("肩面采样失败", sx, len(rows))
            continue
        print("BOARDS%d n=%d  z %.3f..%.3f" % (sx, len(rows), rows[-1][1], rows[0][1]))
        LIFT = 0.002
        verts, faces = [], []
        for x, za, zb in rows:                      # 底面 0..2n-1
            verts.append((x, Y_IN, za + LIFT))
            verts.append((x, Y_OUT, zb + LIFT))
        m = len(verts)
        for x, za, zb in rows:                      # 顶面
            verts.append((x, Y_IN, za + LIFT + THK))
            verts.append((x, Y_OUT, zb + LIFT + THK))
        for k in range(len(rows) - 1):
            a, b = 2 * k, 2 * k + 1
            faces.append((a, b, b + 2, a + 2))                      # 底
            faces.append((m + a + 2, m + b + 2, m + b, m + a))      # 顶
            faces.append((a, a + 2, m + a + 2, m + a))              # 内侧壁
            faces.append((b, m + b, m + b + 2, b + 2))              # 外侧壁
        last = 2 * (len(rows) - 1)
        faces.append((0, m, m + 1, 1))                              # 内端
        faces.append((last, last + 1, m + last + 1, m + last))      # 外端
        ob = mkobj(f"肩章{sx}", verts, faces, None, smooth=False)
        ob.data.materials.clear()
        ob.data.materials.append(COAT_MAT)
        # 金走边：两条长边各一根细管，正面只靠这一圈金色显形
        e_in = [(x, Y_IN + 0.003, za + LIFT + THK + 0.001) for x, za, _ in rows]
        e_out = [(x, Y_OUT - 0.003, zb + LIFT + THK + 0.001) for x, _, zb in rows]
        tube(f"肩章边内{sx}", e_in, 0.0028, GOLD_MAT, n=6)
        tube(f"肩章边外{sx}", e_out, 0.0028, GOLD_MAT, n=6)
        # 外端帅星
        x, za, zb = rows[-1]
        s2 = star(f"肩章帅星{sx}", (x - 0.016 * sx, (Y_IN + Y_OUT) / 2,
                                   (za + zb) / 2 + LIFT + THK + 0.002), 0.017, 0.005)
        s2.data.materials.clear()
        s2.data.materials.append(GOLD_MAT)


# 腰带 / 肩章放在文件末尾统一建：build_belt 要用下面才定义的断面测量函数
print("BELT+BOARDS 延后到末尾")

def build_front_trim():
    """前襟金边：直接沿西装**真实的边界顶点链**铺管（不自己编曲线）。

    西装最大的边界环（159 点）是「后领口 → 左驳头边 → 下摆 → 右前襟边 → 回到领口」。
    实测：i≈16–50 是左驳头边（z 1.581→1.216），i≈112–148 是右前襟边（z 1.09→1.55）。
    沿每条边取顶点、按相邻面法线外推 2.5 mm 铺一根 3.2 mm 金管。
    """
    import bmesh
    from mathutils import Vector as V

    suit = [o for o in bpy.data.objects if o.type == "MESH" and "suit" in o.name.lower()][0]
    bm = bmesh.new()
    bm.from_mesh(suit.data)
    bnd = [e for e in bm.edges if len(e.link_faces) == 1]
    seen = set()
    loops = []
    for e in bnd:
        if e in seen:
            continue
        stack = [e]
        comp = []
        while stack:
            x = stack.pop()
            if x in seen:
                continue
            seen.add(x)
            comp.append(x)
            for v in x.verts:
                for e2 in v.link_edges:
                    if e2 in bnd and e2 not in seen:
                        stack.append(e2)
        loops.append(comp)
    loop = max(loops, key=len)
    face_n = {}
    for e in loop:
        if e.link_faces:
            face_n[e] = e.link_faces[0].normal.copy()
    adj = {}
    for e in loop:
        a, b = e.verts
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)
    start = next(iter(adj))
    seq = [start]
    prev, cur = None, start
    while True:
        nxts = [v for v in adj[cur] if v is not prev]
        if not nxts:
            break
        nxt = nxts[0]
        if nxt is start:
            break
        seq.append(nxt)
        prev, cur = cur, nxt
    print("前襟金边：边界环 %d 点" % len(seq))

    for lo, hi in ((16, 50), (112, 148)):
        sub = [v for v in seq[lo:hi] if v.co.z < 1.575]
        # 上端截在领座以下：边界环会绕过后领，不截就会沿领口画出一条「项链」
        if len(sub) < 4:
            continue
        path, radii = [], []
        for v in sub:
            n = V((0, 0, 0))
            for e in v.link_edges:
                if e in face_n:
                    n += face_n[e]
            if n.length < 1e-6:
                n = V((0, -1, 0))
            n.normalize()
            path.append(tuple(v.co + n * 0.0025))
            radii.append(0.0032)
        # 铺管（与 build_v2 同法：沿路径建环，y 压 0.84 无所谓，这里用全圆）
        n = 8
        rings = []
        for k, p in enumerate(path):
            p = V(p)
            if k == 0:
                t = (V(path[1]) - p).normalized()
            elif k == len(path) - 1:
                t = (p - V(path[-2])).normalized()
            else:
                t = (V(path[k + 1]) - V(path[k - 1])).normalized()
            ref = V((0, 1, 0))
            if abs(t.dot(ref)) > 0.9:
                ref = V((0, 0, 1))
            u = t.cross(ref).normalized()
            w = u.cross(t).normalized()
            r = radii[k]
            rings.append([tuple(p + u * (r * math.cos(2 * math.pi * i / n))
                                + w * (r * math.sin(2 * math.pi * i / n))) for i in range(n)])
        ob = add_grid(f"前襟金边{lo}", rings, closed=True, cap_ends=True)
        ob.data.materials.clear()
        ob.data.materials.append(GOLD_MAT)
    bm.free()


build_front_trim()
print("TRIM built")


# ---------------------------------------------------------------- 表面查询（不手填 y，全部射线打到衣服上）
def coat_front(x, z, y_from=-1.2):
    dg = bpy.context.evaluated_depsgraph_get()
    hit, loc, _nor, _i, _ob, _m = sc.ray_cast(dg, Vector((x, y_from, z)), Vector((0, 1, 0)))
    return loc if hit else None


def coat_side(y, z, x_from=1.2):
    dg = bpy.context.evaluated_depsgraph_get()
    hit, loc, _nor, _i, _ob, _m = sc.ray_cast(dg, Vector((x_from, y, z)), Vector((-1, 0, 0)))
    return loc if hit else None


def suit_points():
    dg = bpy.context.evaluated_depsgraph_get()
    ev = suit.evaluated_get(dg)
    me = ev.to_mesh()
    pts = [suit.matrix_world @ v.co for v in me.vertices]
    ev.to_mesh_clear()
    return pts


def coat_girth(z):
    """腰部躯干断面：从体腔内一点向外打四条射线。

    旧做法取「|x| 最大值」或「从 0 往上爬」都被袖子/顶点稀疏坑过：
    前者把垂在手边的袖子算进来（腰带成了呼啦圈、正面横穿手腕）；
    后者在 z=1.075 只找到 4 个顶点，空隙判据提前收尾，腰带缩到 a=0.112 缩进衣服里。
    从体内往外打，第一次命中就是躯干表面。
    """
    dg = bpy.context.evaluated_depsgraph_get()
    o = Vector((0.0, -0.005, z))
    hit = {}
    for k, d in (("xp", (1, 0, 0)), ("xn", (-1, 0, 0)), ("yb", (0, 1, 0)), ("yf", (0, -1, 0))):
        ok, loc, _n, _i, _ob, _m = sc.ray_cast(dg, o, Vector(d))
        hit[k] = loc.copy() if ok else None
    if not all(hit.values()):
        print("GIRTH 射线没打全，退回 0.166", {k: (v is not None) for k, v in hit.items()})
        return 0.166, 0.140, -0.010
    a = min(abs(hit["xp"].x), abs(hit["xn"].x))
    y0, y1 = hit["yf"].y, hit["yb"].y
    a, b, cy = a, (y1 - y0) / 2, (y0 + y1) / 2
    if not (0.12 <= a <= 0.22):
        print("GIRTH 越界 a=%.4f，退回 0.166" % a)
        return 0.166, 0.140, -0.010
    return a, b, cy


def build_flap_trim():
    """门襟自由边压金条：直接取门襟第一列顶点（真实的边），不是另编曲线。"""
    path = []
    for r in FLAP_RINGS:
        x, y, z = r[-1]        # 门襟整片只有这一列是**外露自由边**（r[0] 那列压在缝口上）
        d = Vector((x, y - SKIRT_CY, 0.0))
        d = d.normalized() if d.length > 1e-6 else Vector((0, -1, 0))
        path.append((x + d.x * 0.003, y + d.y * 0.003, z))
    path.reverse()   # 从下往上，管端的切线才顺
    tube("前襟·门襟金条", path, 0.0032, GOLD_MAT)
    print("FLAPTRIM %d 点  x %.3f" % (len(path), path[0][0]))


def build_buttons():
    """胸前双排金扣：y 由射线投射到衣服正面，不手填。"""
    made = 0
    for z in (1.245, 1.155):
        for x in (-0.060, 0.060):
            loc = coat_front(x, z)
            if loc is None:
                print("扣投射失败", x, z)
                continue
            y = loc.y - 0.0035
            r, d, n = 0.0095, 0.0035, 16
            verts, faces = [], []
            for k in range(n):
                t = 2 * math.pi * k / n
                verts.append((x + r * math.cos(t), y, z + r * math.sin(t)))
            for k in range(n):
                t = 2 * math.pi * k / n
                verts.append((x + r * math.cos(t), y - d, z + r * math.sin(t)))
            ci = len(verts)
            verts.append((x, y - d - 0.0022, z))     # 球顶
            for k in range(n):
                j = (k + 1) % n
                faces.append((k, j, n + j, n + k))
                faces.append((n + k, n + j, ci))
            ob = mkobj("金扣%d" % made, verts, faces, None, smooth=True)
            ob.data.materials.clear()
            ob.data.materials.append(GOLD_MAT)
            made += 1
    print("BUTTONS %d" % made)


build_flap_trim()
build_buttons()
build_belt()
build_boards()
print("BELT+BOARDS built")


# ---------------------------------------------------------------- 相机/灯/渲染


def look_at(ob, target):
    d = (Vector(target) - ob.location).normalized()
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


cam_data = bpy.data.cameras.new("Cam")
cam_data.clip_end = 100.0
cam = bpy.data.objects.new("Cam", cam_data)
sc.collection.objects.link(cam)
sc.camera = cam

sc.render.engine = "CYCLES"
pre = bpy.context.preferences.addons["cycles"].preferences
for backend in ("OPTIX", "CUDA"):
    try:
        pre.compute_device_type = backend
        pre.get_devices()
        if not [d for d in pre.devices if d.type == backend]:
            continue
        for d in pre.devices:
            d.use = (d.type == backend)
        sc.cycles.device = "GPU"
        break
    except Exception:
        continue
sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = True
sc.render.image_settings.file_format = "WEBP"
sc.render.image_settings.quality = 92
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Punchy"
sc.view_settings.exposure = -0.1


def area(name, loc, rot, size, power, color):
    d = bpy.data.lights.new(name, "AREA")
    d.size = size
    d.energy = power
    d.color = color
    o = bpy.data.objects.new(name, d)
    o.location = loc
    o.rotation_euler = rot
    sc.collection.objects.link(o)


area("key", (-1.6, -2.6, 2.3), (math.radians(58), 0, math.radians(-28)), 1.4, 160, (1.0, 0.94, 0.86))
area("fill", (2.2, -1.8, 1.4), (math.radians(78), 0, math.radians(52)), 2.2, 55, (0.78, 0.85, 1.0))
area("rim", (0.4, 3.0, 2.2), (math.radians(-58), 0, math.radians(8)), 1.6, 90, (1.0, 0.90, 0.78))

SHOTS = [
    ("四分之三", (2.45, -3.40, 1.90), (0, 0, 0.98), 72, 0.80),
    ("正面", (0, -6.0, 0.95), (0, 0, 0.95), 0, 0.72),
    ("侧面", (6.0, 0, 0.95), (0, 0, 0.95), 0, 0.72),
]
for name, loc, tgt, lens, ar in SHOTS:
    cam.location = loc
    if lens:
        cam_data.type = "PERSP"
        cam_data.lens = lens
    else:
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = 2.06
    look_at(cam, tgt)
    sc.render.resolution_x = RES
    sc.render.resolution_y = int(RES / ar)
    sc.render.filepath = os.path.join(OUT, f"军礼服·MPFB底·{name}.webp")
    bpy.ops.render.render(write_still=True)
    print("RENDER", name, flush=True)

save = os.path.join(os.environ.get("TEMP", ROOT), "mpfb_coat.blend")
bpy.ops.wm.save_as_mainfile(filepath=save)
print("SAVED", save)
