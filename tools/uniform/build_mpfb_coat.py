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


def skirt_ring(z, a, n=96, exp=2.1):
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        c, s = math.cos(t), math.sin(t)
        x = a * math.copysign(abs(c) ** (2 / exp), c)
        y = a * SKIRT_BDEPTH * math.copysign(abs(s) ** (2 / exp), s) + SKIRT_CY
        pts.append((x, y, z))
    return pts


rings = [skirt_ring(z, a) for z, a in SKIRT]
n = len(rings[0])
verts = [p for r in rings for p in r]
faces = []
for r in range(len(rings) - 1):
    for i in range(n):
        j = (i + 1) % n
        faces.append((r * n + i, r * n + j, (r + 1) * n + j, (r + 1) * n + i))
me = bpy.data.meshes.new("COAT_SKIRT")
me.from_pydata(verts, [], faces)
me.update()
skirt = bpy.data.objects.new("大氅·下摆", me)
sc.collection.objects.link(skirt)
# 加 4 mm 厚度，摆口才有实体边（单面片会读成纸）
sol = skirt.modifiers.new("sol", "SOLIDIFY")
sol.thickness = 0.005
sol.offset = -1.0
bpy.context.view_layer.objects.active = skirt
skirt.select_set(True)
bpy.ops.object.modifier_apply(modifier=sol.name)
skirt.select_set(False)
print("SKIRT verts", len(skirt.data.vertices), "z %.3f..%.3f" % (min(v.co.z for v in skirt.data.vertices),
                                                                 max(v.co.z for v in skirt.data.vertices)))

bb = [suit.matrix_world @ Vector(c) for c in suit.bound_box]
print("SUIT bbox z %.3f..%.3f  x %.3f..%.3f" % (min(v.z for v in bb), max(v.z for v in bb),
                                                min(v.x for v in bb), max(v.x for v in bb)))

# ---------------------------------------------------------------- 材质：玄黑呢料
spec = D.MATERIALS["coat"]
c = D.srgb_lin(D.SRGB[spec["color"]])
mat = bpy.data.materials.new("COAT_XUAN")
mat.use_nodes = True
pb = [n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"][0]
pb.inputs["Base Color"].default_value = (*c, 1.0)
pb.inputs["Roughness"].default_value = spec.get("rough", 0.9)
pb.inputs["Sheen Weight"].default_value = spec.get("sheen", 0.1)
nt = mat.node_tree
tex = nt.nodes.new("ShaderNodeTexNoise")
tex.inputs["Scale"].default_value = 900.0
tex.inputs["Detail"].default_value = 8.0
bmp = nt.nodes.new("ShaderNodeBump")
bmp.inputs["Strength"].default_value = 0.25
bmp.inputs["Distance"].default_value = 0.0004
nt.links.new(tex.outputs["Fac"], bmp.inputs["Height"])
nt.links.new(bmp.outputs["Normal"], pb.inputs["Normal"])
suit.data.materials.clear()
suit.data.materials.append(mat)
skirt.data.materials.clear()
skirt.data.materials.append(mat)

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
    bz = top - 0.116   # 帽墙落在眉上；试过 0.105 想把帽压矮，但抬高帽墙只会让冠变窄、总高不变，已回退
    sel = [v for v in W if abs(v.z - bz) < 0.010 and abs(v.x) < 0.18]
    a = (max(v.x for v in sel) - min(v.x for v in sel)) / 2 + 0.006
    y0, y1 = min(v.y for v in sel), max(v.y for v in sel)
    b = (y1 - y0) / 2 + 0.006
    cy = (y0 + y1) / 2
    print("CAPFIT top=%.3f band_z=%.3f a=%.3f b=%.3f cy=%.3f" % (top, bz, a, b, cy))
    return dict(band_bottom=bz, band_top=bz + 0.034, band_a=a, band_b=b, cy=cy,
                crown_top=top + 0.010, visor_out=0.064, visor_drop=0.022, visor_t=0.013,
                cord_z=bz + 0.006, badge_z=bz + 0.023, tilt=0.0)


CAP2 = None


def build_cap():
    """解放军 07 式大檐帽：红帽墙 + 宽扁穹顶（挑檐 14 mm）+ 扁平金风带 + 前檐 + 帅徽。

    尺寸按本项目实测头骨：z 1.760 处半宽 0.086、前缘 y −0.149、后缘 +0.056（圆心 −0.046）。
    """
    K = CAP2
    cy = K["cy"]
    band("帽·墙", K["band_bottom"], K["band_top"], K["band_a"], K["band_b"],
         K["band_a"], K["band_b"], 0.005, "imperial_red", n=72, cy=cy)
    rings = [cring(K["band_top"] - 0.001, K["band_a"] + 0.003, K["band_b"] + 0.003, cy, K["tilt"]),
             cring(K["band_top"] + 0.010, K["band_a"] + 0.006, K["band_b"] + 0.006, cy, K["tilt"]),
             cring(K["band_top"] + 0.022, K["band_a"] + 0.022, K["band_b"] + 0.019, cy, K["tilt"]),
             cring(K["band_top"] + 0.034, K["band_a"] + 0.032, K["band_b"] + 0.028, cy, K["tilt"]),
             cring(K["band_top"] + 0.048, K["band_a"] + 0.037, K["band_b"] + 0.031, cy, K["tilt"]),
             cring(K["band_top"] + 0.062, K["band_a"] + 0.036, K["band_b"] + 0.030, cy, K["tilt"]),
             cring(K["band_top"] + 0.072, K["band_a"] + 0.029, K["band_b"] + 0.024, cy, K["tilt"]),
             cring(K["crown_top"], K["band_a"] + 0.014, K["band_b"] + 0.007, cy, K["tilt"])]
    add_grid("帽·冠", rings, closed=True)
    ta, tb = K["band_a"] + 0.014, K["band_b"] + 0.007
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
    for dz in (0.0, 0.0058):
        for k in range(nn + 1):
            th = th0 + (th1 - th0) * k / nn
            strap.append(((K["band_a"] + 0.004) * math.cos(th), cy + (K["band_b"] + 0.004) * math.sin(th), K["cord_z"] + dz))
    ob = mkobj("帽·风带", strap, [(k, k + 1, nn + 2 + k, nn + 1 + k) for k in range(nn)],
               None, smooth=False, recalc=False)
    ob.data.materials.clear()
    ob.data.materials.append(GOLD_MAT)
    for sx in (1, -1):
        th = math.radians(-38 if sx > 0 else -142)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=0.0068,
                                             location=((K["band_a"] + 0.005) * math.cos(th),
                                                       cy + (K["band_b"] + 0.005) * math.sin(th), K["cord_z"] + 0.004))
        o2 = bpy.context.object
        o2.scale = (1.0, 1.0, 0.62)
        o2.data.materials.append(GOLD_MAT)
        o2.name = f"帽·风带扣{'L' if sx > 0 else 'R'}"
    bs = star("帽徽·星", (0, cy - (K["band_b"] + 0.008), K["badge_z"]), 0.028, 0.008)
    bs.data.materials.clear()
    bs.data.materials.append(GOLD_MAT)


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
COAT_MAT = mat


def _mat(name, hexstr, rough, metal=0.0):
    m2 = bpy.data.materials.new(name)
    m2.use_nodes = True
    pb2 = [x for x in m2.node_tree.nodes if x.type == "BSDF_PRINCIPLED"][0]
    c2 = D.srgb_lin(hexstr)
    pb2.inputs["Base Color"].default_value = (*c2, 1.0)
    pb2.inputs["Roughness"].default_value = rough
    pb2.inputs["Metallic"].default_value = metal
    return m2


GOLD_MAT = _mat("GOLD", D.SRGB["gold_light"], 0.34, 0.95)
RED_MAT = _mat("IMPERIAL_RED", D.SRGB["imperial_red"], 0.60)
CAP2 = cap_params()
SHOE_X = foot_center_x()
print("SHOE_X %.4f" % SHOE_X)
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
    # 实测：腰部躯干半宽 ≈0.17（coat_half_at 会把垂下来的袖子算进来，故直接给量好的值）
    a, b, cy = 0.176, 0.140, -0.015
    h = 0.058
    band = bpy.data.materials.new("BELT_PATENT")
    band.use_nodes = True
    bp = [x for x in band.node_tree.nodes if x.type == "BSDF_PRINCIPLED"][0]
    bp.inputs["Base Color"].default_value = (*D.srgb_lin(D.SRGB["patent"]), 1.0)
    bp.inputs["Roughness"].default_value = 0.30
    ob = band_mesh("大氅·腰带", z - h / 2, z + h / 2, a, b, a, b, 0.008, 72, cy)
    ob.data.materials.clear()
    ob.data.materials.append(band)
    # 金扣
    plate = box("腰带·金扣", (0.0, cy - b - 0.006, z), (0.104, 0.014, 0.070), bevel=0.004)
    plate.data.materials.clear()
    plate.data.materials.append(GOLD_MAT)
    st = star("腰带·帅星", (0.0, cy - b - 0.014, z), 0.026, 0.006)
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


def shoulder_surface(sx, x_from=0.070, x_to=0.184, n=7, y_lo=-0.085, y_hi=-0.005):
    """沿肩坡采样西装上表面：给定 x 区间，返回 [(x, z_top)]（y 限定在肩面附近，避开领子与袖子）。"""
    dg = bpy.context.evaluated_depsgraph_get()
    suit = [o for o in bpy.data.objects if o.type == "MESH" and "suit" in o.name.lower()][0]
    ev = suit.evaluated_get(dg)
    me = ev.to_mesh()
    pts = [suit.matrix_world @ v.co for v in me.vertices]
    ev.to_mesh_clear()
    out = []
    for k in range(n):
        x = x_from + (x_to - x_from) * k / (n - 1)
        band = [p for p in pts if abs(abs(p.x) - x) < 0.012 and y_lo < p.y < y_hi]
        if band:
            out.append((x, max(p.z for p in band)))
    return out


def build_boards():
    """肩章：沿实测肩面放样（不再用固定斜线，之前整块埋在西装肩里没露出来）。"""
    WID, THK = 0.052, 0.010
    for sx in (1, -1):
        surf = shoulder_surface(sx)
        if len(surf) < 3:
            print("肩面采样失败", sx)
            continue
        # 内端缩进 8 mm，外端收在肩头
        pts = [(x * sx, z) for x, z in surf]
        verts, faces = [], []
        for x, z in pts:
            verts.append((x, -0.052, z + 0.002))
            verts.append((x, 0.002, z + 0.002))
        for k in range(len(pts) - 1):
            faces.append((2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2))
        # 加厚成板
        m = len(verts)
        for x, z in pts:
            verts.append((x, -0.052, z + 0.002 + THK))
            verts.append((x, 0.002, z + 0.002 + THK))
        for k in range(len(pts) - 1):
            faces.append((m + 2 * k + 2, m + 2 * k + 3, m + 2 * k + 1, m + 2 * k))
        for k in range(len(pts) - 1):
            faces.append((2 * k, 2 * k + 2, m + 2 * k + 2, m + 2 * k))
            faces.append((2 * k + 1, m + 2 * k + 1, m + 2 * k + 3, 2 * k + 3))
        faces.append((0, m, m + 1, 1))
        last = 2 * (len(pts) - 1)
        faces.append((last, last + 1, m + last + 1, m + last))
        ob = mkobj(f"肩章{sx}", verts, faces, None, smooth=False)
        ob.data.materials.clear()
        ob.data.materials.append(COAT_MAT)   # 玄黑板（红线是走边，不是整块）
        # 三道金杠
        for k, u in enumerate((0.26, 0.52, 0.78)):
            idx = int(round(u * (len(pts) - 1)))
            x, z = pts[idx]
            zz = z + 0.002 + THK + 0.0015
            q = [(x - 0.006, -0.050, zz), (x + 0.006, -0.050, zz),
                 (x + 0.006, 0.000, zz), (x - 0.006, 0.000, zz)]
            bar = mkobj(f"肩章金杠{sx}{k}", q, [(0, 1, 2, 3)], None, smooth=False, recalc=False)
            bar.data.materials.clear()
            bar.data.materials.append(GOLD_MAT)
        # 外端帅星
        x, z = pts[-1]
        s2 = star(f"肩章帅星{sx}", (x * 0.94, -0.025, z + 0.002 + THK + 0.002), 0.016, 0.005)
        s2.data.materials.clear()
        s2.data.materials.append(GOLD_MAT)


build_belt()
build_boards()
print("BELT+BOARDS built")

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
        sub = seq[lo:hi]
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
