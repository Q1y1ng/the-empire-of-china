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

CAP2 = dict(band_bottom=1.766, band_top=1.806, band_a=0.098, band_b=0.110,
            crown_top=1.884, crown_a=0.104, crown_b=0.116,
            visor_out=0.070, visor_drop=0.026, visor_t=0.005,
            cord_z=1.782, bar_top=1.784, badge_z=1.792)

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
def obj(name, verts, faces, matkey, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([Vector(v) for v in verts], [], faces)
    me.validate()
    me.update()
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
        rings.append([tuple(p + u * (r * math.cos(2 * math.pi * i / n))
                            + v * (r * math.sin(2 * math.pi * i / n))) for i in range(n)])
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


def band(name, z0, z1, a0, b0, a1, b1, thick, matkey, n=64, exp=2.0):
    o0 = ring(z0, a0, b0, n, exp)
    o1 = ring(z1, a1, b1, n, exp)
    i0 = ring(z0, a0 - thick, b0 - thick, n, exp)
    i1 = ring(z1, a1 - thick, b1 - thick, n, exp)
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
SHELL_RINGS = [ring(z, a, b, N, D.COAT["exp"]) for z, a, b in PROF]
FRONT = -math.pi / 2  # 正前 = -Y


def v_half_angle(z):
    """前襟 V 的半角（弧度）；1.31 以下闭合。"""
    if z <= 1.31:
        return 0.0
    t = min(1.0, (z - 1.31) / (1.585 - 1.31))
    return math.radians(44.0) * t


def in_v(c):
    if c.z <= 1.31:
        return False
    ang = math.atan2(c.y, c.x) - FRONT
    while ang > math.pi:
        ang -= 2 * math.pi
    while ang < -math.pi:
        ang += 2 * math.pi
    return abs(ang) < v_half_angle(c.z)


def in_armhole(c):
    for sx in (1, -1):
        if (c - Vector((sx * 0.198, 0.004, 1.455))).length < 0.088:
            return True
    return False


def skip_shell(c):
    return in_v(c) or in_armhole(c)


shell = add_grid("大氅·身", SHELL_RINGS, "coat", closed=True, skip=skip_shell)
print("SHELL", len(shell.data.vertices), len(shell.data.polygons))


# 内襟：V 区内退 8 mm 的背板，挡住胸腔
def build_facing():
    zs = [1.585, 1.55, 1.50, 1.45, 1.40, 1.35, 1.31]
    rings = []
    for z in zs:
        a, b = D.coat_profile_at(z) if hasattr(D, "coat_profile_at") else (0.2, 0.14)
        g = v_half_angle(z) or math.radians(5)
        pts = []
        for k in range(17):
            ang = FRONT - g * 1.45 + 2.9 * g * k / 16
            aa, bb = a * 0.985, b * 0.985
            pts.append((aa * math.cos(ang), bb * math.sin(ang), z))
        rings.append(pts)
    add_grid("内襟", rings, "coat", closed=False)


build_facing()


def build_collar():
    """立领：底 1.50，后高 1.628、侧 1.60、前口 1.568；内半径贴颈 0.064。"""
    n = 48
    th0, th1 = -40.0, 220.0
    rings_o, rings_i = [], []
    for i in range(n + 1):
        th = math.radians(th0 + (th1 - th0) * i / n)
        u = (th0 + (th1 - th0) * i / n - th0) / (th1 - th0)
        top = 1.596 + 0.052 * math.sin(math.pi * u) ** 0.7
        ro, ri = 0.104, 0.074
        rings_o.append((ro * math.cos(th), ro * math.sin(th), top))
        rings_i.append((ri * math.cos(th), ri * math.sin(th), top))
    # 上口环带 + 内外壁
    verts = []
    for z, rr in ((1.480, 0.104), (None, None)):
        pass
    verts = []
    for k in range(n + 1):
        th = math.radians(th0 + (th1 - th0) * k / n)
        u = k / n
        top = 1.596 + 0.052 * math.sin(math.pi * u) ** 0.7
        for rr in (0.082, 0.064):
            verts.append((rr * math.cos(th), rr * math.sin(th), 1.480))
            verts.append((rr * math.cos(th), rr * math.sin(th), top))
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
        xi = a * math.sin(g) * 0.98
        yi = -b * math.cos(g) * 1.02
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


def build_sleeves():
    for sx in (1, -1):
        path = [(sx * 0.185, 0.006, 1.500), (sx * 0.222, 0.016, 1.330),
                (sx * 0.248, 0.030, 1.120), (sx * 0.262, 0.046, 0.905)]
        radii = [0.086, 0.076, 0.066, 0.054]
        tube(f"大氅·袖{'L' if sx > 0 else 'R'}", path, radii, "coat", n=28)
        # 肩头补球，盖住袖窿切边
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=1)
        ob = bpy.context.object
        ob.scale = (0.080, 0.086, 0.060)
        ob.location = (sx * 0.186, 0.004, 1.485)
        ob.data.materials.append(M("coat"))
        ob.name = f"大氅·肩头{'L' if sx > 0 else 'R'}"
        bpy.ops.object.shade_smooth()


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
            if v.co.z < 1.50 or (v.co.z < 1.60 and abs(v.co.x) > 0.095)]
    bmesh.ops.delete(bm, geom=dele, context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.materials.clear()
    ob.data.materials.append(M("skin"))
    ob.name = "人偶·头"
    print("HEAD", len(ob.data.vertices))


build_head()


# ------------------------------------------------------------------ 裤与靴
def build_legs():
    for sx in (1, -1):
        path = [(sx * 0.108, 0.0, 0.98), (sx * 0.108, 0.0, 0.55), (sx * 0.110, 0.0, 0.12)]
        tube(f"西裤{'L' if sx > 0 else 'R'}", path, [0.092, 0.078, 0.064], "trouser", n=20)
        box(f"皮鞋{'L' if sx > 0 else 'R'}", (sx * 0.110, -0.055, 0.035),
            (0.098, 0.290, 0.070), "patent", bevel=0.012)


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


# ------------------------------------------------------------------ 大檐帽（四件）
def build_cap():
    C = CAP2
    cap_objs = []
    # 帽墙
    cap_objs.append(band("帽·墙", C["band_bottom"], C["band_top"],
                         C["band_a"], C["band_b"], C["band_a"], C["band_b"], 0.006,
                         "coat", n=64, exp=2.0))
    # 红箍
    cap_objs.append(band("帽·红箍", C["band_bottom"] - 0.001, C["band_bottom"] + 0.014,
                         C["band_a"] + 0.001, C["band_b"] + 0.001,
                         C["band_a"] + 0.001, C["band_b"] + 0.001, 0.004,
                         "imperial_red", n=64, exp=2.0))
    # 冠：圆台，顶部略外扩
    crown = add_grid("帽·冠", [
        ring(C["band_top"] - 0.012, C["band_a"], C["band_b"], 64, 2.0),
        ring(C["band_top"] + 0.022, 0.102, 0.114, 64, 2.0),
        ring(C["crown_top"] - 0.002, 0.106, 0.118, 64, 2.0),
    ], "coat", closed=True)
    cap_objs.append(crown)
    # 平顶（单独一块，平直着色）
    top = ring(C["crown_top"], 0.106, 0.118, 64, 2.0)
    cap_objs.append(obj("帽·顶", top, [tuple(range(64))], "coat", smooth=False))
    # 檐：前 100° 弧板
    n = 40
    th0, th1 = -140.0, -40.0
    inner, outer = [], []
    for i in range(n + 1):
        th = math.radians(th0 + (th1 - th0) * i / n)
        inner.append((C["band_a"] * math.cos(th), C["band_b"] * math.sin(th),
                      C["band_bottom"]))
        outer.append(((C["band_a"] + C["visor_out"]) * math.cos(th),
                      (C["band_b"] + C["visor_out"]) * math.sin(th),
                      C["band_bottom"] - C["visor_drop"]))
    verts = inner + outer
    verts += [(x, y, z - C["visor_t"]) for x, y, z in inner + outer]
    m = n + 1
    faces = []
    for i in range(n):
        faces.append((i, i + 1, m + i + 1, m + i))
        faces.append((2 * m + i, 2 * m + i + 1, 3 * m + i + 1, 3 * m + i))
        faces.append((m + i, m + i + 1, 3 * m + i + 1, 3 * m + i))
        faces.append((i, 2 * m + i, 2 * m + i + 1, i + 1))
    cap_objs.append(obj("帽·檐", verts, faces, "leather"))
    # 金辫 + 帽徽
    pts = []
    for i in range(25):
        th = math.radians(-120 + 60 * i / 24)
        pts.append(((C["band_a"] + 0.005) * math.cos(th),
                    (C["band_b"] + 0.005) * math.sin(th), C["cord_z"]))
    tube("帽·金辫", pts, [0.0022] * 25, "gold", n=8)
    by = -(C["band_b"] + 0.004)
    star("帽徽·星", (0, by - 0.004, C["badge_z"]), 0.020, "gold", depth=0.006)
    # 整体前倾 6°
    pass


build_cap()


# ------------------------------------------------------------------ 手套
def build_gloves():
    for sx, tag in ((1, "L"), (-1, "R")):
        p = (sx * 0.264, 0.046, 0.84)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=1)
        ob = bpy.context.object
        ob.scale = (0.030, 0.022, 0.062)
        ob.location = p
        ob.data.materials.append(M("glove"))
        ob.name = f"手套{tag}"
        bpy.ops.object.shade_smooth()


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
    ("四分之三", (2.30, -3.20, 1.42), (0, 0, 1.02), 82, 0.80),
    ("正面", (0, -6.0, 0.95), (0, 0, 0.95), 0, 0.72),
    ("侧面", (6.0, 0, 0.95), (0, 0, 0.95), 0, 0.72),
    ("背面", (0, 6.0, 0.95), (0, 0, 0.95), 0, 0.72),
    ("胸像", (0.62, -1.30, 1.52), (0, 0, 1.44), 90, 1.0),
]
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
    path = os.path.join(OUT, f"军礼服(2026)·元帅·v2·{name}.webp")
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("RENDER", name, flush=True)

print("RESULT", len(bpy.data.objects))
