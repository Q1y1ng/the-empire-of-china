# -*- coding: utf-8 -*-
"""元帅礼服 v2（WIP：壳体/立领/驳领/真头可用，帽与驳领缝待修）：纸样化壳体（领窝/袖窿/前襟开 V 真切开）＋立领＋折叠驳领＋四件式大檐帽＋真头。

与 build_uniform.py 的区别：大衣不是闭合放样，而是**真开洞**的壳体——
领口是开口（领窝），袖窿按球域切掉，前襟按角度切 V，内襟退到里面。
这样驳头、领窝、肩颈才有真实的高差，不再靠贴片。

用法：
    blender -b --factory-startup -P build_v2.py -- [--res 1100] [--samples 32] \
        [--only 四分之三,正面] [--out DIR]
"""
from __future__ import annotations

import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import uniform_data as D  # noqa: E402

CAP2 = dict(band_bottom=1.762, band_top=1.790, band_a=0.094, band_b=0.112, cy=-0.050,
            crown_top=1.870, crown_a=0.131, crown_b=0.143,
            visor_out=0.064, visor_drop=0.022, visor_t=0.013,
            cord_z=1.7645, badge_z=1.779, tilt=-0.008)

sc = bpy.context.scene
col = sc.collection
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
col = sc.collection
sc.unit_settings.system = "METRIC"

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opts = {}
for i in range(0, len(argv) - 1, 2):
    opts[argv[i].lstrip("-")] = argv[i + 1]
RES = int(opts.get("res", 1100))
SAMPLES = int(opts.get("samples", 32))
OUT = opts.get("out", os.path.join(os.environ.get("TEMP", ROOT), "uniform_v2"))
ONLY = opts.get("only", "")
SILH = "--silhouette" in argv
NOCAP = "--no-cap" in argv  # 参考图不戴帽时用，保证剪影对齐
os.makedirs(OUT, exist_ok=True)

# ------------------------------------------------------------------ 材质
_M = {}


def M(key):
    if key in _M:
        return _M[key]
    spec = D.MATERIALS[key]
    c = D.srgb_lin(D.SRGB[spec["color"]])
    m = bpy.data.materials.new("MAT_" + key)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*c, 1.0)
    b.inputs["Roughness"].default_value = spec.get("rough", 0.8)
    b.inputs["Metallic"].default_value = spec.get("metal", 0.0)
    for k, name in (("sheen", "Sheen Weight"), ("coat", "Coat Weight")):
        if k in spec:
            try:
                b.inputs[name].default_value = spec[k]
            except KeyError:
                pass
    if key in ("coat", "wool", "trouser"):
        nt = m.node_tree
        tex = nt.nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = 1200.0
        tex.inputs["Detail"].default_value = 8.0
        bmp = nt.nodes.new("ShaderNodeBump")
        bmp.inputs["Strength"].default_value = 0.30
        bmp.inputs["Distance"].default_value = 0.0005
        nt.links.new(tex.outputs["Fac"], bmp.inputs["Height"])
        nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"])
    _M[key] = m
    return m


# ------------------------------------------------------------------ 网格工具
def obj(name, verts, faces, matkey, smooth=True, recalc=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([Vector(v) for v in verts], [], faces)
    me.validate()
    me.update()
    if recalc:
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bm.to_mesh(me)
        bm.free()
    ob = bpy.data.objects.new(name, me)
    ob.data.materials.append(M(matkey) if isinstance(matkey, str) else matkey)
    col.objects.link(ob)
    for p in me.polygons:
        p.use_smooth = smooth
    return ob


def add_grid(name, rings, matkey, closed=True, skip=None, smooth=True):
    n = len(rings[0])
    verts = [v for r in rings for v in r]
    faces = []
    for k in range(len(rings) - 1):
        for i in range(n if closed else n - 1):
            j = (i + 1) % n
            q = (k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i)
            if skip:
                c = (Vector(verts[q[0]]) + Vector(verts[q[1]]) +
                     Vector(verts[q[2]]) + Vector(verts[q[3]])) / 4.0
                if skip(c):
                    continue
            faces.append(q)
    return obj(name, verts, faces, matkey, smooth)


def ring(z, a, b, n=96, exp=2.0, cy=0.0):
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        c, s = math.cos(t), math.sin(t)
        x = a * math.copysign(abs(c) ** (2 / exp), c)
        y = b * math.copysign(abs(s) ** (2 / exp), s) + cy
        pts.append((x, y, z))
    return pts


def tube(name, path, radii, matkey, n=20, cap0=True, cap1=True):
    rings = []
    for k, (p, r) in enumerate(zip(path, radii)):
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
        v = u.cross(t).normalized()
        ring_pts = []
        for i in range(n):
            q = p + u * (r * math.cos(2 * math.pi * i / n)) + v * (r * math.sin(2 * math.pi * i / n))
            ring_pts.append((q.x, p.y + (q.y - p.y) * 0.84, q.z))
        rings.append(ring_pts)
    ob = add_grid(name, rings, matkey, closed=True)
    if cap0 or cap1:
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bm.verts.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        for flag, idx in ((cap0, 0), (cap1, len(rings) - 1)):
            if not flag:
                continue
            loop = [bm.verts[idx * n + i] for i in range(n)]
            try:
                bm.faces.new(loop)
            except ValueError:
                pass
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bm.to_mesh(ob.data)
        bm.free()
    return ob


def band(name, z0, z1, a0, b0, a1, b1, thick, matkey, n=64, exp=2.0, cy=0.0):
    o0 = ring(z0, a0, b0, n, exp, cy)
    o1 = ring(z1, a1, b1, n, exp, cy)
    i0 = ring(z0, a0 - thick, b0 - thick, n, exp, cy)
    i1 = ring(z1, a1 - thick, b1 - thick, n, exp, cy)
    verts = o0 + o1 + i0 + i1
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
        faces.append((2 * n + j, 2 * n + i, 3 * n + i, 3 * n + j))
        faces.append((n + i, n + j, 3 * n + j, 3 * n + i))
        faces.append((j, i, 2 * n + i, 2 * n + j))
    return obj(name, verts, faces, matkey)


def box(name, center, size, matkey, bevel=0.0):
    cx, cy, cz = center
    sx, sy, sz = (s / 2 for s in size)
    v = [(cx - sx, cy - sy, cz - sz), (cx + sx, cy - sy, cz - sz),
         (cx + sx, cy + sy, cz - sz), (cx - sx, cy + sy, cz - sz),
         (cx - sx, cy - sy, cz + sz), (cx + sx, cy - sy, cz + sz),
         (cx + sx, cy + sy, cz + sz), (cx - sx, cy + sy, cz + sz)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5),
         (2, 3, 7, 6), (3, 0, 4, 7)]
    ob = obj(name, v, f, matkey, smooth=False)
    if bevel:
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bv = ob.modifiers.new("bev", "BEVEL")
        bv.width = bevel
        bv.segments = 2
        bpy.ops.object.modifier_apply(modifier=bv.name)
        ob.select_set(False)
    return ob


def star(name, center, r, matkey, normal="-Y", depth=0.006, inner=0.40):
    cx, cy, cz = center
    verts, faces = [], []
    for i in range(10):
        a = math.radians(90 + i * 36)
        rr = r if i % 2 == 0 else r * inner
        verts.append((cx + rr * math.cos(a), cy, cz + rr * math.sin(a)))
    apex = (cx, cy - depth, cz)
    ai = len(verts)
    verts.append(apex)
    for i in range(10):
        faces.append((ai, i, (i + 1) % 10))
    return obj(name, verts, faces, matkey, smooth=False)


# ------------------------------------------------------------------ 大衣壳
PROF = D.COAT_PROFILE
N = 192
FRONT = -math.pi / 2


def v_half_angle(z):
    """前襟 V 的半角（弧度）；1.31 以下闭合。"""
    if z <= 1.31:
        return 0.0
    t = min(1.0, (z - 1.31) / (1.585 - 1.31))
    return math.radians(44.0) * t


def in_armhole(c):
    for sx in (1, -1):
        if (c - Vector((sx * 0.198, 0.004, 1.455))).length < 0.088:
            return True
    return False


def panel_rings(side, n=64):
    """左右两片前身：首点严格落在 V 切口上（θ = FRONT ± g），末点在背中缝。"""
    rings = []
    for z, a, b in PROF:
        g = v_half_angle(z)
        th0 = FRONT + side * g
        th1 = FRONT + side * math.pi
        pts = []
        for k in range(n + 1):
            th = th0 + (th1 - th0) * k / n
            pts.append((a * math.cos(th), b * math.sin(th), z))
        rings.append(pts)
    return rings


for _side, _nm in ((1, "R"), (-1, "L")):
    add_grid(f"大氅·身{_nm}", panel_rings(_side), "coat", closed=False, skip=in_armhole)
print("SHELL", sum(len(o.data.vertices) for o in bpy.data.objects if o.name.startswith("大氅·身")))


# 内襟：V 区内退 8 mm 的背板，挡住胸腔
def build_facing():
    zs = [1.585, 1.55, 1.50, 1.45, 1.40, 1.35, 1.31]
    rings = []
    for z in zs:
        a, b = D.coat_profile_at(z) if hasattr(D, "coat_profile_at") else (0.2, 0.14)
        g = v_half_angle(z) or math.radians(5)
        pts = []
        for k in range(17):
            ang = FRONT - g * 1.70 + 3.4 * g * k / 16
            aa, bb = a * 0.984, b * 0.984
            pts.append((aa * math.cos(ang), bb * math.sin(ang), z))
        rings.append(pts)
    add_grid("内襟", rings, "coat", closed=False)


build_facing()


def build_shirt():
    """V 口里的黑衬衫＋黑领带（参考照同款）：填掉两块「同材质背板」读成的空洞。

    内襟退到 0.984 当挡板，衬衫在 0.996（更靠前），领带再前 4 mm。
    """
    zs = [1.578, 1.545, 1.505, 1.465, 1.425, 1.385, 1.345, 1.305]
    rings = []
    for z in zs:
        a, b = D.coat_profile_at(z)
        g = max(v_half_angle(z), math.radians(7)) * 1.08
        pts = []
        for k in range(21):
            ang = FRONT - g + 2 * g * k / 20
            pts.append((a * 0.996 * math.cos(ang), b * 0.996 * math.sin(ang), z))
        rings.append(pts)
    add_grid("衬衫", rings, "shirt", closed=False)
    # 领带：三段中脊的窄条，从领口垂到驳点上方
    rows = [(1.545, 0.011), (1.500, 0.017), (1.450, 0.021), (1.400, 0.018), (1.362, 0.007)]
    verts, faces = [], []
    for z, half in rows:
        a, b = D.coat_profile_at(z)
        y = -b * 0.992
        verts += [(-half, y, z), (0.0, y - 0.005, z), (half, y, z)]
    for r in range(len(rows) - 1):
        base = r * 3
        for c in range(2):
            faces.append((base + c, base + c + 1, base + c + 4, base + c + 3))
    obj("领带", verts, faces, "tie")
    # 领结
    box("领结", (0.0, -0.078, 1.560), (0.030, 0.014, 0.026), "tie", bevel=0.004)


build_shirt()


def build_collar():
    """立领：贴颈建（颈圆心 y=−0.028，实测 z 1.59–1.61 中心 y −0.024~−0.033）。

    旧版建在 y=0、内径 0.064，而颈段实宽到 0.095 —— 脖子是从领子里穿出来的。
    """
    n = 48
    cy, r_in, r_out = -0.028, 0.076, 0.098
    th0, th1 = -40.0, 220.0
    verts = []
    for k in range(n + 1):
        th = math.radians(th0 + (th1 - th0) * k / n)
        u = k / n
        top = 1.596 + 0.052 * math.sin(math.pi * u) ** 0.7
        for rr in (r_out, r_in):
            verts.append((rr * math.cos(th), cy + rr * math.sin(th), 1.480))
            verts.append((rr * math.cos(th), cy + rr * math.sin(th), top))
    faces = []
    for k in range(n):
        b = k * 4
        faces.append((b, b + 4, b + 5, b + 1))          # 外壁
        faces.append((b + 2, b + 3, b + 7, b + 6))      # 内壁
        faces.append((b + 1, b + 5, b + 7, b + 3))      # 上口
        faces.append((b, b + 2, b + 6, b + 4))          # 下口
    obj("大氅·立领", verts, faces, "coat")


build_collar()


def build_lapels():
    """折叠驳领：内缘贴 V 切口，外缘前折 26 mm；上端接立领、下端收在驳点。"""
    rows = []
    for z in (1.560, 1.520, 1.470, 1.420, 1.370, 1.330, 1.310):
        a, b = D.coat_profile_at(z)
        g = max(v_half_angle(z), math.radians(4))
        xi = a * math.sin(g)
        yi = -b * math.cos(g) - 0.0006
        xo = min(a * math.sin(g) + 0.070 + 0.035 * (z - 1.33), a * 0.98)
        yo = -b * math.cos(g) - 0.026
        rows.append((z, xi, yi, xo, yo))
    ncol = 6
    for sx in (1, -1):
        verts, faces = [], []
        for z, xi, yi, xo, yo in rows:
            for j in range(ncol + 1):
                u = j / ncol
                x = sx * (xi + (xo - xi) * u)
                y = yi + (yo - yi) * (u ** 1.3)
                verts.append((x, y, z))
        m = len(verts)
        for v in list(verts):
            verts.append((v[0], v[1] + 0.007, v[2]))
        nr = len(rows)
        for r in range(nr - 1):
            for c in range(ncol):
                a_ = r * (ncol + 1) + c
                faces.append((a_, a_ + 1, a_ + ncol + 2, a_ + ncol + 1))
                b_ = m + a_
                faces.append((b_ + ncol + 1, b_ + ncol + 2, b_ + 1, b_))
        for r in range(nr - 1):
            for c in (0, ncol):
                a_ = r * (ncol + 1) + c
                b_ = a_ + ncol + 1
                faces.append((a_, b_, m + b_, m + a_))
        for c in range(ncol):
            a_ = c
            faces.append((a_, a_ + 1, m + a_ + 1, m + a_))
            a_ = (nr - 1) * (ncol + 1) + c
            faces.append((m + a_, m + a_ + 1, a_ + 1, a_))
        obj(f"驳领{sx}", verts, faces, "coat")


build_lapels()


def build_v_trim():
    """前襟 V 口金边：驳领内缘沿 V 切口走一道金绳（概念图同款，模型此前完全没有）。

    坐标直接取驳领内缘那条线（a·sin g, −b·cos g），外推 1.5 mm 免得埋进衣面。
    """
    zs = (1.584, 1.560, 1.520, 1.470, 1.420, 1.370, 1.330, 1.312)
    for sx in (1, -1):
        pts, radii = [], []
        for z in zs:
            a, b = D.coat_profile_at(z)
            g = v_half_angle(z)
            pts.append((sx * (a * math.sin(g) + 0.0015),
                        -b * math.cos(g) - 0.0022, z))
            radii.append(0.0034)
        tube(f"前襟金边{sx}", pts, radii, "gold_soft", n=8)


build_v_trim()


def build_sleeves():
    for sx in (1, -1):
        # 依据「礼服·大白底」剪影：袖子须垂放，不得外撇（旧值外缘 0.316，参考 0.262）
        path = [(sx * 0.152, 0.004, 1.505), (sx * 0.166, 0.010, 1.448),
                (sx * 0.186, 0.020, 1.330), (sx * 0.202, 0.032, 1.120),
                (sx * 0.208, 0.046, 0.905)]
        radii = [0.082, 0.078, 0.072, 0.064, 0.052]
        tube(f"大氅·袖{'L' if sx > 0 else 'R'}", path, radii, "coat", n=28)
        # 袖口金线三道（参考图：帅官袖口三杠）
        for _k, _z in enumerate((0.962, 0.938, 0.914)):
            bpy.ops.mesh.primitive_cylinder_add(radius=0.055, depth=0.007, location=(sx * 0.207, 0.044, _z))
            _o = bpy.context.object
            _o.data.materials.append(M("gold"))
            _o.name = f"袖口金线{sx}{_k}"


build_sleeves()


# ------------------------------------------------------------------ 头与躯干
def build_head():
    path = os.path.join(ROOT, "build", "uniform_body.blend")
    if not os.path.exists(path):
        print("HEAD missing")
        return
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.objects = ["BodyPosed"]
    ob = dst.objects[0]
    col.objects.link(ob)
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    dele = [v for v in bm.verts
            if v.co.z < 1.520 or (v.co.z < 1.625 and abs(v.co.x) > 0.074)]
    bmesh.ops.delete(bm, geom=dele, context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.materials.clear()
    ob.data.materials.append(M("skin"))
    ob.name = "人偶·头"
    print("HEAD", len(ob.data.vertices))


build_head()


# ------------------------------------------------------------------ 裤与靴
SHOE2 = [  # (y, 半宽, 顶高)：鞋跟 → 鞋尖，鞋尖在 -y
    (0.082, 0.034, 0.084),
    (0.052, 0.046, 0.092),
    (0.010, 0.053, 0.094),
    (-0.056, 0.055, 0.088),
    (-0.120, 0.050, 0.066),
    (-0.168, 0.038, 0.042),
    (-0.196, 0.022, 0.024),
]


def build_shoe(sx):
    """皮鞋：沿 y 放样的靴筒→鞋尖，底平、趾收窄（旧版是 112×290×85 的方块）。"""
    sole, n = 0.004, 24
    rings = []
    for y, rx, top in SHOE2:
        rz = top - sole
        pts = []
        for i in range(n):
            t = 2 * math.pi * i / n
            pts.append((sx * 0.080 + rx * math.cos(t), y,
                        sole + rz * max(0.0, math.sin(t)) ** 0.85))
        rings.append(pts)
    add_grid(f"皮鞋{'L' if sx > 0 else 'R'}", rings, "patent", closed=True)


def build_legs():
    # 两腿并拢（参考图两腿几乎相触），裤脚延伸入鞋，消除 5 cm 悬空
    for sx in (1, -1):
        path = [(sx * 0.070, 0.0, 0.980), (sx * 0.074, 0.0, 0.500), (sx * 0.080, 0.0, 0.055)]
        tube(f"西裤{'L' if sx > 0 else 'R'}", path, [0.090, 0.076, 0.052], "trouser", n=20)
        build_shoe(sx)


build_legs()


# ------------------------------------------------------------------ 腰带/扣/扣子
def build_belt():
    a, b = D.coat_profile_at(D.COAT["belt_z"])
    z = D.COAT["belt_z"]
    h = D.COAT["belt_h"]
    band("大氅·腰带", z - h / 2, z + h / 2, a + 0.006, b + 0.006,
         a + 0.006, b + 0.006, 0.008, "leather", n=64, exp=D.COAT["exp"])
    box("腰带·扣框", (0, -(b + 0.016), z), (0.108, 0.016, 0.072), "gold", bevel=0.008)
    box("腰带·扣芯", (0, -(b + 0.024), z), (0.086, 0.006, 0.052), "leather", bevel=0.004)
    star("腰带·帅星", (0, -(b + 0.030), z), 0.020, "gold", depth=0.005)
    # 双排扣 2×2
    for zi, zz in enumerate((1.320, 1.205)):
        aa, bb = D.coat_profile_at(zz)
        for sx in (1, -1):
            bpy.ops.mesh.primitive_cylinder_add(radius=0.0115, depth=0.008,
                                                location=(sx * 0.070, -bb - 0.002, zz),
                                                rotation=(math.pi / 2, 0, 0))
            ob = bpy.context.object
            ob.data.materials.append(M("gold"))
            ob.name = f"扣{zi}{sx}"


build_belt()


def build_boards():
    """肩章板：52×130 mm 黑底板 + 三道金杠 + 外端帅星，随肩坡外倾 26°。"""
    for sx in (1, -1):
        Mat = Matrix.Translation((sx * 0.150, 0.0, 1.556)) @ Matrix.Rotation(math.radians(sx * 28.5), 4, "Y")

        def cube(name, dims, loc, matkey):
            bpy.ops.mesh.primitive_cube_add(size=1)
            ob = bpy.context.object
            ob.scale = dims
            ob.name = name
            ob.data.materials.append(M(matkey))
            ob.matrix_world = Mat @ Matrix.Translation(loc) @ Matrix.Diagonal((*dims, 1.0))
            return ob

        cube(f"肩章·板{sx}", (0.130, 0.052, 0.006), (0, 0, 0), "coat")
        for k, (yy, ww) in enumerate(((-0.016, 0.0034), (0.0, 0.0054), (0.016, 0.0034))):
            cube(f"肩章·杠{sx}{k}", (0.126, ww, 0.0075), (0, yy, 0.0), "gold")
        # 外端帅星
        bpy.ops.mesh.primitive_cone_add(vertices=5, radius1=0.017, depth=0.004)
        st = bpy.context.object
        st.name = f"肩章·星{sx}"
        st.data.materials.append(M("gold"))
        st.matrix_world = Mat @ Matrix.Translation((sx * 0.045, 0, 0.008)) @ Matrix.Rotation(math.radians(-90), 4, "X")


build_boards()


# ------------------------------------------------------------------ 大檐帽（四件）
def build_cap():
    """大檐帽：红帽墙（眉上）＋ 黑冠（低冠微扩）＋ 斜平顶 ＋ 前檐 ＋ 金辫 ＋ 帽徽。

    头不在 y=0：眉高处头骨占 y −0.153..+0.054（`FIG.head_d=0.099` 只是半深，圆心还在 −0.05）。
    旧版把帽子建在 y=0、b=0.102，等于整只帽子前移 5 cm 缺口 —— 前额穿出冠、红墙只在两侧露出。
    现按实测头骨建：圆心 cy=−0.050、半宽 0.094（耳 0.090 + 4 mm）、半深 0.108（前 0.153 − cy）。
    """
    K = CAP2
    cy = K["cy"]

    def cring(z, a, b, tilt=0.0, n=72):
        pts = []
        for k in range(n):
            t = 2 * math.pi * k / n
            pts.append((a * math.cos(t), cy + b * math.sin(t), z + tilt * math.sin(t)))
        return pts

    # 帽墙＝帝国红（旧版把红箍做成墙下一条线，整只帽子是黑的，与参考图相反）
    band("帽·墙", K["band_bottom"], K["band_top"], K["band_a"], K["band_b"],
         K["band_a"], K["band_b"], 0.005, "imperial_red", n=72, exp=2.0, cy=cy)
    # 冠：解放军 07 式大檐帽的冠 —— 先近垂直、再明显外扩，顶盖是大平盘。
    # 宽 ≈ 帽墙 ×1.32（24.8 cm），整帽高 11.8 cm；比一战式高筒帽矮得多、宽得多。
    # 冠：解放军 07 式 —— 宽穹顶。帽顶下缘先挑出一圈硬檐，侧壁外鼓到最宽（≈帽墙 ×1.35），
    # 再**收进去圆成顶**。锥台＋平板顶会读成水桶，这是并排比对参照图后确认的差别。
    rings = [cring(K["band_top"] - 0.001, K["band_a"] + 0.014, K["band_b"] + 0.013, K["tilt"] * 0.15),
             cring(1.796, K["band_a"] + 0.024, K["band_b"] + 0.021, K["tilt"] * 0.35),
             cring(1.806, K["band_a"] + 0.031, K["band_b"] + 0.027, K["tilt"] * 0.55),
             cring(1.818, K["band_a"] + 0.035, K["band_b"] + 0.030, K["tilt"] * 0.70),
             cring(1.834, K["band_a"] + 0.037, K["band_b"] + 0.031, K["tilt"] * 0.85),
             cring(1.848, K["band_a"] + 0.036, K["band_b"] + 0.030, K["tilt"] * 0.93),
             cring(1.860, K["band_a"] + 0.030, K["band_b"] + 0.025, K["tilt"] * 0.97),
             cring(K["crown_top"], K["band_a"] + 0.014, K["band_b"] + 0.007, K["tilt"])]
    add_grid("帽·冠", rings, "coat", closed=True)
    # 顶盖：接最上一环（半宽 0.108/0.119）铺成扁平台面，中央微隆（半径须与末环一致，否则留缝）
    ta, tb = K["band_a"] + 0.014, K["band_b"] + 0.007
    top = cring(K["crown_top"], ta, tb, K["tilt"])
    verts = top + [(0.0, cy, K["crown_top"] + 0.005)]
    ci = len(verts) - 1
    faces = [(ci, i, (i + 1) % len(top)) for i in range(len(top))]
    obj("帽·顶", verts, faces, "coat", smooth=True, recalc=False)
    # 檐：前 124° 弧板，沿外法向外伸 66 mm、下垂 32 mm；外缘半宽 ≈ 111 mm
    n = 48
    th0, th1 = math.radians(-152), math.radians(-28)
    inner, outer = [], []
    for k in range(n + 1):
        th = th0 + (th1 - th0) * k / n
        ux, uy = K["band_a"] * math.cos(th), K["band_b"] * math.sin(th)
        f = max(0.0, -math.sin(th))                      # 正前（-y）权重
        p = K["visor_out"] * f ** 1.15
        inner.append((ux, cy + uy, K["band_bottom"] - 0.001))
        outer.append((ux + p * math.cos(th), cy + uy + p * math.sin(th),
                      K["band_bottom"] + 0.002 - K["visor_drop"] * f))
    m = n + 1
    verts = inner + outer
    verts += [(x, y, z - K["visor_t"]) for x, y, z in inner + outer]
    faces = []
    for k in range(n):
        faces.append((k, k + 1, m + k + 1, m + k))
        faces.append((2 * m + k, 2 * m + k + 1, 3 * m + k + 1, 3 * m + k))
        faces.append((m + k, m + k + 1, 3 * m + k + 1, 3 * m + k))
        faces.append((k, 2 * m + k, 2 * m + k + 1, k + 1))
    obj("帽·檐", verts, faces, "leather")
    # 帽风带：扁平金色织带（圆绳在正面读成一根横杆），两端各一颗金扣 —— 解放军 07 式做法。
    # 旧版把金绳放在墙冠交界，那是普鲁士/一战式的工艺，正是这轮要去掉的。
    th0, th1, n = math.radians(-142), math.radians(-38), 26
    strap = []
    for dz in (0.0, 0.0058):
        for k in range(n + 1):
            th = th0 + (th1 - th0) * k / n
            strap.append((0.0958 * math.cos(th), cy + 0.1138 * math.sin(th), K["cord_z"] + dz))
    obj("帽·风带", strap, [(k, k + 1, n + 2 + k, n + 1 + k) for k in range(n)],
        "gold_soft", smooth=False, recalc=False)
    for sx in (1, -1):
        th = math.radians(-38 if sx > 0 else -142)
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=16, ring_count=10, radius=0.0068,
            location=(0.0960 * math.cos(th), cy + 0.1140 * math.sin(th), K["cord_z"] + 0.004))
        _o = bpy.context.object
        _o.scale = (1.0, 1.0, 0.62)
        _o.data.materials.append(M("gold_soft"))
        _o.name = f"帽·风带扣{'L' if sx > 0 else 'R'}"
    star("帽徽·星", (0, cy - (K["band_b"] + 0.008), K["badge_z"]), 0.028, "gold_soft", depth=0.008)


if not NOCAP:
    build_cap()


# ------------------------------------------------------------------ 手套
def build_gloves():
    """白手套：从袖口内伸出的连指手形（旧版是 60×44×124 mm 的蛋）。"""
    for sx, tag in ((1, "L"), (-1, "R")):
        path = [(sx * 0.207, 0.044, 0.918), (sx * 0.208, 0.040, 0.876),
                (sx * 0.206, 0.036, 0.836), (sx * 0.202, 0.032, 0.796)]
        tube(f"手套{tag}", path, [0.026, 0.031, 0.030, 0.015], "glove", n=18)


build_gloves()


# ------------------------------------------------------------------ 灯/机位/渲染
def look_at(ob, target):
    d = (Vector(target) - ob.location).normalized()
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def setup():
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.clip_end = 100.0
    cam = bpy.data.objects.new("Cam", cam_data)
    col.objects.link(cam)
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
        col.objects.link(o)

    area("key", (-1.6, -2.6, 2.3), (math.radians(58), 0, math.radians(-28)), 1.4, 160, (1.0, 0.94, 0.86))
    area("fill", (2.2, -1.8, 1.4), (math.radians(78), 0, math.radians(52)), 2.2, 55, (0.78, 0.85, 1.0))
    area("rim", (0.4, 3.0, 2.2), (math.radians(-58), 0, math.radians(8)), 1.6, 90, (1.0, 0.90, 0.78))
    # 背景
    bpy.ops.mesh.primitive_plane_add(size=20, location=(0, 6, 3))
    p = bpy.context.object
    p.rotation_euler = (math.radians(90), 0, 0)
    pm = bpy.data.materials.new("bg")
    pm.use_nodes = True
    b = pm.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.006, 0.005, 0.005, 1)
    b.inputs["Roughness"].default_value = 0.95
    p.data.materials.append(pm)
    return cam


CAM = setup()
SHOTS = [
    ("四分之三", (2.45, -3.40, 1.90), (0, 0, 0.98), 72, 0.80),
    ("正面", (0, -6.0, 0.95), (0, 0, 0.95), 0, 0.72),
    ("侧面", (6.0, 0, 0.95), (0, 0, 0.95), 0, 0.72),
    ("背面", (0, 6.0, 0.95), (0, 0, 0.95), 0, 0.72),
    ("胸像", (0.62, -1.30, 1.52), (0, 0, 1.44), 90, 1.0),
]
if SILH:
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "FLAT"
    sc.display.shading.color_type = "SINGLE"
    sc.display.shading.single_color = (1, 1, 1)
    sc.render.film_transparent = True
    for _o in bpy.data.objects:
        if _o.name.startswith("Plane"):
            _o.hide_render = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"

for name, loc, tgt, lens, ar in SHOTS:
    if ONLY and name not in ONLY:
        continue
    CAM.location = loc
    if lens:
        CAM.data.type = "PERSP"
        CAM.data.lens = lens
    else:
        CAM.data.type = "ORTHO"
        CAM.data.ortho_scale = 2.06
    look_at(CAM, tgt)
    sc.render.resolution_x = RES
    sc.render.resolution_y = int(RES / ar)
    ext = "png" if SILH else "webp"
    path = os.path.join(OUT, f"军礼服(2026)·元帅·v2·{name}.{ext}")
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("RENDER", name, flush=True)

print("RESULT", len(bpy.data.objects))
