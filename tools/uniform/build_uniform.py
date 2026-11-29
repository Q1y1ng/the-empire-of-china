"""帝国陆军元帅礼服（2026）——Blender 5.x 无头构建。

只读 uniform_data.py 的尺寸与配色；本文件不定义任何尺寸常量。
第一轮：人偶头 + 白模/配色，重点在大氅轮廓、立领、袖口、腰带、帽、绶带、佩剑。
肩章为占位板，等 tools/insignia 的元帅肩章定稿后照抄/移植（作者 2026-11-29 指示）。

用法：
    blender -b --factory-startup -P build_uniform.py -- \\
        --out <输出目录> [--samples 32] [--res 1400] [--only 正面,四分之三] [--white]
产物：
    <out>/军礼服(2026)·元帅·白模|配色·<机位>.webp
    <out>/军礼服(2026)·元帅·白模|配色.glb
"""

import argparse
import json
import math
import os
import sys
import time

import bpy
import bmesh
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import uniform_data as D  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--out", default=os.path.join(HERE, "..", "..", "docs", "assets"))
ap.add_argument("--samples", type=int, default=32)
ap.add_argument("--res", type=int, default=1400)
ap.add_argument("--only", default="")
ap.add_argument("--white", action="store_true", help="白模（统一灰泥材质，看形）")
ap.add_argument("--no-glb", action="store_true")
ap.add_argument("--cpu", action="store_true")
ap.add_argument("--no-render", action="store_true")
ap.add_argument("--manifest", default="")
args = ap.parse_args(argv)
args.out = os.path.abspath(args.out)
os.makedirs(args.out, exist_ok=True)
WORK = os.path.join(os.environ.get("TEMP", HERE), "uniform")
os.makedirs(WORK, exist_ok=True)

WHITE = args.white
PREFIX = "白模" if WHITE else "配色"

# ------------------------------------------------------------------ 场景
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.unit_settings.system = "METRIC"
sc.unit_settings.scale_length = 1.0
col = sc.collection

_mats = {}


def M(key):
    """材质缓存。白模时全部换成同一种灰泥，仅保留金属感区分不大。"""
    if WHITE:
        if "clay" not in _mats:
            m = bpy.data.materials.new("白模·灰泥")
            m.use_nodes = True
            b = m.node_tree.nodes["Principled BSDF"]
            b.inputs["Base Color"].default_value = (0.42, 0.41, 0.39, 1)
            b.inputs["Roughness"].default_value = 0.72
            _mats["clay"] = m
        return _mats["clay"]
    if key in _mats:
        return _mats[key]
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
    _mats[key] = m
    return m


# ------------------------------------------------------------------ 网格工具
def _obj(name, verts, faces, matkey, group, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([Vector(v) for v in verts], [], faces)
    me.validate(verbose=False)
    me.update()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    ob.data.materials.append(M(matkey))
    ob["group"] = group
    col.objects.link(ob)
    return ob


def _ring(z, a, b, n=48, exp=2.4, yoff=0.0, cx=0.0, cy=0.0):
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        c, s = math.cos(t), math.sin(t)
        x = a * math.copysign(abs(c) ** (2.0 / exp), c)
        y = b * math.copysign(abs(s) ** (2.0 / exp), s)
        pts.append((cx + x, cy + y + yoff, z))
    return pts


def _loft_rings(name, rings, matkey, group, cap0=True, cap1=True, smooth=True,
                c0=None, c1=None):
    n = len(rings[0])
    verts = []
    for r in rings:
        verts.extend(r)
    faces = []
    for k in range(len(rings) - 1):
        for i in range(n):
            j = (i + 1) % n
            faces.append((k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i))
    if cap0:
        c = len(verts)
        if c0 is None:
            c0 = tuple(sum(p[i] for p in rings[0]) / n for i in range(3))
        verts.append(c0)
        for i in range(n):
            j = (i + 1) % n
            faces.append((c, j, i))
    if cap1:
        c = len(verts)
        if c1 is None:
            c1 = tuple(sum(p[i] for p in rings[-1]) / n for i in range(3))
        verts.append(c1)
        for i in range(n):
            j = (i + 1) % n
            faces.append((c, i, j))
    return _obj(name, verts, faces, matkey, group, smooth)


def loft(name, prof, matkey, group, n=48, exp=2.4, cap0=True, cap1=True,
         yoff=0.0, smooth=True, cx=0.0):
    """prof: [(z, a, b), ...]，按 z 升序。cx 为左右腿心。"""
    rings = [_ring(z, a, b, n, exp, yoff, cx=cx) for z, a, b in prof]
    return _loft_rings(name, rings, matkey, group, cap0, cap1, smooth)


def band(name, z0, z1, a0, b0, a1, b1, thick, matkey, group, n=48, exp=2.4,
         smooth=True, cx=0.0, cy=0.0):
    """空心环带（腰带/帽墙/袖口/靴筒口）：外壁 + 内壁 + 上下沿，封闭。"""
    o0 = _ring(z0, a0, b0, n, exp, cx=cx, cy=cy)
    o1 = _ring(z1, a1, b1, n, exp, cx=cx, cy=cy)
    i0 = _ring(z0, a0 - thick, b0 - thick, n, exp, cx=cx, cy=cy)
    i1 = _ring(z1, a1 - thick, b1 - thick, n, exp, cx=cx, cy=cy)
    verts = o0 + o1 + i0 + i1
    faces = []
    for k in range(2):
        base = k * n
        for i in range(n):
            j = (i + 1) % n
            faces.append((base + i, base + j, base + n + j, base + n + i))
    # 内壁（反向）+ 上下沿
    for i in range(n):
        j = (i + 1) % n
        faces.append((2 * n + j, 2 * n + i, 3 * n + i, 3 * n + j))
        faces.append((n + i, n + j, 3 * n + j, 3 * n + i))       # 上沿
        faces.append((j, i, 2 * n + i, 2 * n + j))               # 下沿
    return _obj(name, verts, faces, matkey, group, smooth)


def tube(name, pts, radii, matkey, group, n=16, cap0=True, cap1=True, smooth=True):
    pts = [Vector(p) for p in pts]
    rings = []
    for i, p in enumerate(pts):
        if len(pts) == 2:
            t = pts[1] - pts[0]
        elif i == 0:
            t = pts[1] - pts[0]
        elif i == len(pts) - 1:
            t = pts[-1] - pts[-2]
        else:
            t = pts[i + 1] - pts[i - 1]
        if t.length < 1e-8:
            t = Vector((0, 0, 1))
        t.normalize()
        ref = Vector((0, 1, 0))
        if abs(t.dot(ref)) > 0.9:
            ref = Vector((0, 0, 1))
        u = t.cross(ref).normalized()
        v = u.cross(t).normalized()
        r = radii[i] if isinstance(radii, (list, tuple)) else radii
        rings.append([p + u * (r * math.cos(2 * math.pi * k / n))
                      + v * (r * math.sin(2 * math.pi * k / n)) for k in range(n)])
    c0 = pts[0] if cap0 else None
    c1 = pts[-1] if cap1 else None
    return _loft_rings(name, rings, matkey, group, cap0, cap1, smooth, c0, c1)


def box(name, center, size, matkey, group, bevel=0.0, smooth=False):
    cx, cy, cz = center
    sx, sy, sz = (s / 2 for s in size)
    v = [(cx - sx, cy - sy, cz - sz), (cx + sx, cy - sy, cz - sz),
         (cx + sx, cy + sy, cz - sz), (cx - sx, cy + sy, cz - sz),
         (cx - sx, cy - sy, cz + sz), (cx + sx, cy - sy, cz + sz),
         (cx + sx, cy + sy, cz + sz), (cx - sx, cy + sy, cz + sz)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
         (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    if bevel > 0:
        bm = bmesh.new()
        vs = [bm.verts.new(p) for p in v]
        for face in f:
            bm.faces.new([vs[i] for i in face])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2,
                        profile=0.5, affect="EDGES")
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        if smooth:
            for p in me.polygons:
                p.use_smooth = True
        ob = bpy.data.objects.new(name, me)
        ob.data.materials.append(M(matkey))
        ob["group"] = group
        col.objects.link(ob)
        return ob
    return _obj(name, v, f, matkey, group, smooth)


def cyl(name, center, r, depth, matkey, group, axis="Z", n=32, bevel=0.0):
    cx, cy, cz = center
    if axis == "Z":
        rings = [[(cx + r * math.cos(2 * math.pi * i / n),
                   cy + r * math.sin(2 * math.pi * i / n), cz - depth / 2) for i in range(n)],
                 [(cx + r * math.cos(2 * math.pi * i / n),
                   cy + r * math.sin(2 * math.pi * i / n), cz + depth / 2) for i in range(n)]]
    elif axis == "Y":
        rings = [[(cx + r * math.cos(2 * math.pi * i / n), cy - depth / 2,
                   cz + r * math.sin(2 * math.pi * i / n)) for i in range(n)],
                 [(cx + r * math.cos(2 * math.pi * i / n), cy + depth / 2,
                   cz + r * math.sin(2 * math.pi * i / n)) for i in range(n)]]
    else:
        rings = [[(cx - depth / 2, cy + r * math.cos(2 * math.pi * i / n),
                   cz + r * math.sin(2 * math.pi * i / n)) for i in range(n)],
                 [(cx + depth / 2, cy + r * math.cos(2 * math.pi * i / n),
                   cz + r * math.sin(2 * math.pi * i / n)) for i in range(n)]]
    return _loft_rings(name, rings, matkey, group, True, True, True)


def sphere(name, center, scale, matkey, group, smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=18, radius=1.0)
    for v in bm.verts:
        v.co.x = v.co.x * scale[0] + center[0]
        v.co.y = v.co.y * scale[1] + center[1]
        v.co.z = v.co.z * scale[2] + center[2]
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    ob.data.materials.append(M(matkey))
    ob["group"] = group
    col.objects.link(ob)
    return ob


def star(name, center, r, matkey, group, normal="Z", depth=0.004, inner=0.44,
         matrix=None, points=5):
    """五角星（含棱面）。normal='Z' 朝上；'-Y' 朝前。matrix 给局部变换。"""
    pts = []
    n = points * 2
    for i in range(n):
        ang = math.pi / 2 + i * math.pi / points
        rr = r if i % 2 == 0 else r * inner
        pts.append((rr * math.cos(ang), rr * math.sin(ang), 0.0))
    pts.append((0, 0, depth))
    pts.append((0, 0, -depth))
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n))
        faces.append((j, i, n + 1))
    if normal == "Z":
        verts = [(x + center[0], y + center[1], z + center[2]) for x, y, z in pts]
    else:  # 朝 -Y
        verts = [(x + center[0], -z + center[1], y + center[2]) for x, y, z in pts]
    if matrix is not None:
        verts = [(matrix @ Vector(v))[:] for v in verts]
    return _obj(name, verts, faces, matkey, group, False)


def arc(name, center, R, r, a0, a1, matkey, group, plane="XY", n_arc=48, n_tube=10):
    pts = []
    for i in range(n_arc + 1):
        t = math.radians(a0 + (a1 - a0) * i / n_arc)
        if plane == "XY":
            pts.append((center[0] + R * math.cos(t), center[1] + R * math.sin(t), center[2]))
        else:  # XZ
            pts.append((center[0] + R * math.cos(t), center[1], center[2] + R * math.sin(t)))
    return tube(name, pts, r, matkey, group, n=n_tube, cap0=False, cap1=False)


# ------------------------------------------------------------------ 人偶
def build_mannequin():
    # 躯干（藏在大氅里，只作体积兜底）
    prof = [(z, a, b) for z, a, b in D.BODY]
    loft("人偶·躯干", prof, "wool", "mannequin", n=40, exp=2.2)
    # 颈
    tube("人偶·颈", [(0, 0.004, 1.520), (0, 0.002, 1.640)], [0.058, 0.055],
         "mannequin", "mannequin", n=24)
    # 头（无面部特征的人偶头：光滑蛋形，只有耳）
    rings = [_ring(z, a, b, 40, 2.0, yoff) for z, a, b, yoff in D.HEAD]
    _loft_rings("人偶·头", rings, "mannequin", "mannequin", False, True, True,
                None, (0, -0.004, 1.865))
    # 耳
    for sx in (1, -1):
        sphere("人偶·耳" + ("L" if sx > 0 else "R"),
               (sx * 0.086, 0.004, 1.716), (0.011, 0.020, 0.028),
               "mannequin", "mannequin")


# ------------------------------------------------------------------ 裤与靴
def _interp_b(prof, z):
    for (z0, a0, b0), (z1, a1, b1) in zip(prof, prof[1:]):
        if z1 <= z <= z0:
            t = (z - z0) / (z1 - z0)
            return b0 + (b1 - b0) * t
    return prof[-1][2]


def build_legs():
    for sx, tag in ((1, "L"), (-1, "R")):
        prof = [(0.070, 0.062, 0.068), (0.200, 0.067, 0.073),
                (0.380, 0.073, 0.079), (0.560, 0.079, 0.085),
                (0.760, 0.085, 0.091), (0.980, 0.088, 0.094)]
        rings = []
        for z, a_, b_ in reversed(prof):
            cx = sx * (0.106 + (0.112 - 0.106) * (0.980 - z) / 0.910)
            rings.append(_ring(z, a_, b_, 32, 2.1, cx=cx))
        _loft_rings("西裤·" + tag, rings, "trouser", "legs", False, False, True)
        # 前中折线
        pts = []
        for z in (0.10, 0.22, 0.34, 0.46, 0.49):
            cx = sx * (0.106 + (0.112 - 0.106) * (0.980 - z) / 0.910)
            pts.append((cx, -_interp_b(prof, z) - 0.001, z))
        tube("西裤·折线" + tag, pts, 0.0016, "silk", "legs", n=5)
        # 皮鞋
        piv = Vector((sx * 0.110, 0.0, 0.06))
        Mshoe = (Matrix.Translation(piv)
                 @ Matrix.Rotation(sx * math.radians(8), 4, "Z")
                 @ Matrix.Translation(-piv))
        sprof = [(0.088, 0.042, 0.030, 0.050), (0.030, 0.050, 0.032, 0.048),
                 (-0.030, 0.052, 0.030, 0.046), (-0.100, 0.050, 0.026, 0.043),
                 (-0.165, 0.042, 0.020, 0.039), (-0.205, 0.028, 0.014, 0.037)]
        srings = []
        for y, a_, b_, zc in sprof:
            ring = []
            for i in range(20):
                t = 2 * math.pi * i / 20
                c_, s_ = math.cos(t), math.sin(t)
                ring.append((sx * 0.110 + a_ * math.copysign(abs(c_) ** (2 / 2.6), c_),
                             y, zc + b_ * math.copysign(abs(s_) ** (2 / 2.6), s_)))
            srings.append(ring)
        shoe = _loft_rings("皮鞋·" + tag, srings, "shoe", "shoes", True, True, True,
                           (sx * 0.110, sprof[0][0], sprof[0][3]),
                           (sx * 0.110, sprof[-1][0], sprof[-1][3]))
        shoe.matrix_world = Mshoe
        sole = box("鞋底·" + tag, (sx * 0.110, -0.055, 0.012),
                   (0.100, 0.300, 0.024), "shoe", "shoes", bevel=0.006)
        sole.matrix_world = Mshoe
        heel = box("鞋跟·" + tag, (sx * 0.110, 0.058, 0.020),
                   (0.076, 0.060, 0.040), "shoe", "shoes", bevel=0.006)
        heel.matrix_world = Mshoe


# ------------------------------------------------------------------ 大氅
def arc_band(name, z0, z1, a, b, thick, th0, th1, matkey, group, n=28, exp=2.2):
    """半圈空心领带（后领）。th 单位度，90° 为背后。"""
    def ring_at(z, a_, b_):
        pts = []
        for i in range(n + 1):
            t = math.radians(th0 + (th1 - th0) * i / n)
            c_, s_ = math.cos(t), math.sin(t)
            pts.append((a_ * math.copysign(abs(c_) ** (2 / exp), c_),
                        b_ * math.copysign(abs(s_) ** (2 / exp), s_), z))
        return pts
    o0, o1 = ring_at(z0, a, b), ring_at(z1, a, b)
    i0, i1 = ring_at(z0, a - thick, b - thick), ring_at(z1, a - thick, b - thick)
    verts = o0 + o1 + i0 + i1
    faces = []
    for i in range(n):
        j = i + 1
        faces.append((i, j, n + 1 + j, n + 1 + i))
        faces.append((2 * (n + 1) + j, 2 * (n + 1) + i,
                      3 * (n + 1) + i, 3 * (n + 1) + j))
        faces.append((n + 1 + i, n + 1 + j, 3 * (n + 1) + j, 3 * (n + 1) + i))
        faces.append((j, i, 2 * (n + 1) + i, 2 * (n + 1) + j))
    faces.append((0, n + 1, 3 * (n + 1), 2 * (n + 1)))
    faces.append((n, 2 * (n + 1) + n, 3 * (n + 1) + n, n + 1 + n))
    return _obj(name, verts, faces, matkey, group, True)


def build_shirt_tie():
    S = D.SHIRT
    # 三角衬衫：上宽下窄，贴胸
    zs = [S["z1"], 1.480, 1.430, 1.380, S["z0"]]
    verts = []
    for z in zs:
        hw = S["x"] * (z - S["z0"]) / (S["z1"] - S["z0"])
        y = _coat_y(0.0, z, S["out"])
        verts.append((-hw, y, z))
        verts.append((0.0, y, z))
        verts.append((hw, y, z))
    faces = []
    for r in range(len(zs) - 1):
        for c in range(2):
            faces.append((r * 3 + c, r * 3 + c + 1,
                          (r + 1) * 3 + c + 1, (r + 1) * 3 + c))
    _obj("衬衫", verts, faces, "shirt", "shirt", True)
    # 衬衫领（绕颈）
    band("衬衫·领", 1.520, 1.572, 0.070, 0.068, 0.068, 0.066, 0.005,
         "shirt", "shirt", n=32, exp=2.0)
    # 领带（薄片）
    ty = _coat_y(0.0, 1.41, S["out"] + 0.004)
    box("领带", (0, ty - 0.002, 1.410), (D.TIE["w"], 0.006,
                                        D.TIE["z1"] - D.TIE["z0"]),
        "tie", "shirt", bevel=0.002)
    box("领带·结", (0, ty - 0.004, 1.512), (0.030, 0.012, 0.024),
        "tie", "shirt", bevel=0.004)


def build_lapels():
    L = D.LAPEL
    for sx in (1, -1):
        rows = []
        for z, xi, xo in L["edge"]:
            y_in = _coat_y(sx * xi, z, L["out"])
            y_out = _coat_y(sx * xo, z, L["out"] + 0.004)
            rows.append(((sx * xi, y_in, z), (sx * xo, y_out, z)))
        # 每个 z 一行两列，前后两层
        n = len(rows)
        front = []
        for a, b in rows:
            front.extend([a, b])
        verts = front + [(x, y + L["thick"], z) for x, y, z in front]
        faces = []
        for r in range(n - 1):
            for c in range(1):
                i = r * 2 + c
                faces.append((i, i + 1, i + 3, i + 2))
                faces.append((2 * n + i, 2 * n + i + 2, 2 * n + i + 3, 2 * n + i + 1))
        for r in range(n - 1):
            faces.append((2 * r, 2 * r + 2, 2 * n + 2 * r + 2, 2 * n + 2 * r))
            faces.append((2 * r + 1, 2 * n + 2 * r + 1, 2 * n + 2 * r + 3, 2 * r + 3))
        faces.append((0, 2 * n, 2 * n + 1, 1))
        faces.append((2 * n - 2, 2 * n - 1, 4 * n - 1, 4 * n - 2))
        _obj(f"驳领{sx}", verts, faces, "coat", "lapel", True)
        # 金色滚边只走外缘
        path = [(x, y - 0.0015, z) for x, y, z in [b for a, b in rows]]
        tube(f"驳领·金边{sx}", path, 0.0016, "gold", "lapel", n=6)


def build_coat():
    prof = [(z, a, b) for z, a, b in D.COAT_PROFILE]
    loft("大氅·身", prof, "coat", "coat", n=64, exp=D.COAT["exp"])
    # 后领（只做后半圈；前襟交给驳领）
    arc_band("大氅·后领", 1.520, 1.572, 0.106, 0.100, 0.006, -30, 210,
             "coat", "coat", n=30, exp=2.2)
    build_shirt_tie()
    build_lapels()
    # 下摆内衬（赤色里子露出一线）
    z = D.COAT["hem"]
    a, b = D.coat_profile_at(z)
    band("大氅·摆衬", z + 0.001, z + 0.020, a - 0.004, b - 0.004,
         a - 0.006, b - 0.006, 0.004, "lining", "coat", n=64, exp=D.COAT["exp"])
    # 双排扣
    for zi, zz in enumerate(D.COAT["buttons_z"]):
        a, b = D.coat_profile_at(zz)
        for sx in (1, -1):
            cyl(f"大氅·扣{zi}{'L' if sx > 0 else 'R'}",
                (sx * D.COAT["button_x"], -b + 0.002, zz),
                D.COAT["button_r"], 0.010, "gold", "coat", axis="Y", n=24)
            arc(f"大氅·扣圈{zi}{'L' if sx > 0 else 'R'}",
                (sx * D.COAT["button_x"], -b - 0.003, zz),
                D.COAT["button_r"] * 0.78, 0.0018, 0, 360,
                "gold", "coat", plane="XZ", n_arc=24, n_tube=6)
    # 前襟叠门暗线（双排扣的搭门边）
    pts = []
    for z in [D.COAT["collar_bottom"] - 0.01, 1.48, 1.38, 1.28, 1.16,
              D.COAT["belt_z"], 0.98, 0.88, 0.74, 0.60, D.COAT["hem"] + 0.01]:
        a, b = D.coat_profile_at(z)
        pts.append((D.COAT["overlap_x"], -b * 0.985, z))
    tube("大氅·搭门线", pts, 0.0035, "silk", "coat", n=8)
    # 后开衩
    pts = []
    for z in [D.COAT["vent_top"], 0.80, 0.70, 0.60, 0.50, D.COAT["hem"] + 0.005]:
        a, b = D.coat_profile_at(z)
        pts.append((0.0, b - 0.001, z))
    tube("大氅·后开衩", pts, 0.0035, "silk", "coat", n=8)
    box("大氅·衩口", (0, D.coat_profile_at(D.COAT["vent_top"])[1] - 0.002,
                     D.COAT["vent_top"]), (0.040, 0.006, 0.008),
        "silk", "coat", bevel=0.002)
    # 腰带 + 金扣
    za = D.COAT["belt_z"] - D.COAT["belt_h"] / 2
    zb = D.COAT["belt_z"] + D.COAT["belt_h"] / 2
    a, b = D.coat_profile_at(D.COAT["belt_z"])
    band("大氅·腰带", za, zb, a + 0.008, b + 0.008, a + 0.006, b + 0.006,
         0.006, "leather", "coat", n=64, exp=D.COAT["exp"])
    box("腰带·扣框", (0, -(b + 0.020), D.COAT["belt_z"]), (0.104, 0.014, 0.070),
        "gold", "coat", bevel=0.008)
    box("腰带·扣芯", (0, -(b + 0.026), D.COAT["belt_z"]), (0.082, 0.006, 0.050),
        "leather", "coat", bevel=0.004)
    star("腰带·帅星", (0, -(b + 0.030), D.COAT["belt_z"]), 0.021, "gold", "coat",
         normal="-Y", depth=0.005)
    # 背后半腰带
    ab, bb = D.coat_profile_at(1.120)
    box("大氅·半腰带", (0, bb + 0.006, 1.120), (0.240, 0.012, 0.048),
        "coat", "coat", bevel=0.004)
    for sx in (1, -1):
        cyl(f"半腰带·扣{'L' if sx>0 else 'R'}", (sx * 0.085, bb + 0.014, 1.120),
            0.011, 0.008, "gold", "coat", axis="Y", n=20)
    # 腋下补块
    for sx in (1, -1):
        sphere("大氅·腋下" + ("L" if sx > 0 else "R"),
               (sx * 0.186, 0.006, 1.470), (0.062, 0.064, 0.062),
               "coat", "sleeves")
    # 袖
    for tag in ("left", "right"):
        A = D.ARMS[tag]
        tube("大氅·袖" + tag, A["path"], A["radii"], "coat", "sleeves", n=28)
        # 袖口
        wrist = Vector(A["path"][-1])
        elbow = Vector(A["path"][-2])
        t = (wrist - elbow).normalized()
        for k in range(2):
            zz = wrist.z + 0.022 + k * 0.020
            band(f"袖口·金线{tag}{k}", zz, zz + 0.009,
                 A["radii"][-1] + 0.003, A["radii"][-1] + 0.003,
                 A["radii"][-1] + 0.003, A["radii"][-1] + 0.003,
                 0.003, "gold", "sleeves", n=24, exp=2.0,
                 cx=wrist.x, cy=wrist.y)
        # 手套腕口
        band("手套·腕口" + tag, wrist.z - 0.030, wrist.z - 0.004,
             0.050, 0.050, 0.048, 0.048, 0.004, "glove", "hands", n=24, exp=2.0,
             )
    # 手（白手套：扁平手型 + 拇指 + 指缝）
    for tag, w_ in (("left", D.ARMS["left"]["path"][-1]),
                    ("right", D.ARMS["right"]["path"][-1])):
        px, py, pz = w_
        prof = [(pz - 0.020, 0.030, 0.019), (pz - 0.060, 0.034, 0.020),
                (pz - 0.100, 0.033, 0.018), (pz - 0.140, 0.026, 0.014)]
        rings = []
        for zz, a_, b_ in prof:
            rings.append([(px + a_ * math.cos(2 * math.pi * i / 20),
                           py + 0.004 + b_ * math.sin(2 * math.pi * i / 20) * 0.7,
                           zz) for i in range(20)])
        _loft_rings("手套·" + tag, rings, "glove", "hands", True, True, True,
                    (px, py + 0.004, prof[0][0]), (px, py + 0.004, prof[-1][0]))
        sphere("手套·拇指" + tag, (px + (0.032 if tag == "right" else -0.032),
                                   py + 0.002, pz - 0.070),
               (0.011, 0.014, 0.030), "glove", "hands")
        for k in range(3):
            xx = px + (k - 1) * 0.013
            tube(f"手套·缝{tag}{k}", [(xx, py + 0.018, pz - 0.060),
                                       (xx, py + 0.018, pz - 0.135)],
                 0.0010, "eye", "hands", n=4)

    # 斜袋缝线（贴面细线，避免平板袋盖穿出弧面）
    for sx in (1, -1):
        pts = []
        for k in range(5):
            x = sx * (0.085 + 0.022 * k)
            z = 0.920 - 0.022 * k
            pts.append((x, _coat_y(x, z, 0.003), z))
        tube(f"大氅·袋线{sx}", pts, 0.0035, "silk", "coat", n=6)



# ------------------------------------------------------------------ 帽
def build_cap():
    C = D.CAP
    # 帽墙（黑）＋赤色帽箍
    band("帽·墙", C["band_bottom"], C["band_top"], C["band_a"], C["band_b"],
         C["band_a"] * 0.99, C["band_b"] * 0.99, 0.006, "coat", "cap", n=56, exp=2.2)
    band("帽·红箍", C["band_bottom"] + 0.002, C["band_bottom"] + 0.010,
         C["band_a"] + 0.0012, C["band_b"] + 0.0012,
         C["band_a"] + 0.0012, C["band_b"] + 0.0012, 0.003,
         D.RANK["cap_band"], "cap", n=56, exp=2.2)
    # 帽顶（前高后低、顶缘收圆的现代帽冠）
    def crown_ring(z, a, b, yo, tilt):
        pts = []
        for i in range(56):
            t = 2 * math.pi * i / 56
            c_, s_ = math.cos(t), math.sin(t)
            xx = a * math.copysign(abs(c_) ** (2 / 2.1), c_)
            yy = b * math.copysign(abs(s_) ** (2 / 2.1), s_) + yo
            pts.append((xx, yy, z + tilt * (-s_)))
        return pts

    rings = [crown_ring(C["band_top"], C["band_a"], C["band_b"], 0.0, 0.0),
             crown_ring(1.802, 0.102, 0.114, -0.002, 0.004),
             crown_ring(1.820, 0.108, 0.120, -0.004, 0.006),
             crown_ring(1.834, 0.112, 0.124, -0.005, 0.008),
             crown_ring(C["crown_top"], 0.110, 0.122, -0.005, 0.008)]
    _loft_rings("帽·顶", rings, "coat", "cap", False, True, True,
                None, (0, -0.008, C["crown_top"] + 0.006))
    # 帽檐（前段弧板，弧度收窄）
    n = 44
    th0, th1 = -118.0, -62.0
    inner, outer = [], []
    for i in range(n + 1):
        t = math.radians(th0 + (th1 - th0) * i / n)
        inner.append((C["band_a"] * math.cos(t), C["band_b"] * math.sin(t),
                      C["band_bottom"]))
        outer.append(((C["band_a"] + C["visor_out"]) * math.cos(t),
                      (C["band_b"] + C["visor_out"]) * math.sin(t),
                      C["band_bottom"] - C["visor_drop"]))
    t_ = C["visor_t"]
    verts = []
    verts += [(x, y, z) for x, y, z in inner]
    verts += [(x, y, z) for x, y, z in outer]
    verts += [(x, y, z - t_) for x, y, z in inner]
    verts += [(x, y, z - t_) for x, y, z in outer]
    m = n + 1
    faces = []
    for i in range(n):
        faces.append((i, i + 1, m + i + 1, m + i))                 # 上表面
        faces.append((2 * m + i, 2 * m + i + 1, 3 * m + i + 1, 3 * m + i))  # 下表面
        faces.append((m + i, m + i + 1, 3 * m + i + 1, 3 * m + i))  # 外缘
        faces.append((i, 2 * m + i, 2 * m + i + 1, i + 1))         # 内缘
    faces.append((0, m, 3 * m, 2 * m))
    faces.append((n, 2 * m + n, 3 * m + n, m + n))
    _obj("帽·檐", verts, faces, "leather", "cap", True)
    # 帽檐金线
    pts = [(x, y, C["band_bottom"] - C["visor_drop"] + 0.001)
           for x, y, _ in outer]
    tube("帽·檐金线", pts, 0.0032, "gold", "cap", n=6)
    # 帽绳：一道绷紧的金辫 + 两端扣（现代大檐帽做法）
    pts = []
    for i in range(29):
        t = math.radians(-118 + 56 * i / 28)
        sag = 0.0015 * math.sin(math.pi * i / 28)
        pts.append(((C["band_a"] + 0.004) * math.cos(t),
                    (C["band_b"] + 0.004) * math.sin(t),
                    C["cord_z"] - sag))
    tube("帽·金辫", pts, 0.0020, "gold", "cap", n=8)
    for sx in (1, -1):
        t = math.radians(-118 if sx > 0 else -62)
        sphere(f"帽·辫扣{sx}", ((C["band_a"] + 0.004) * math.cos(t),
                                (C["band_b"] + 0.004) * math.sin(t),
                                C["cord_z"]), (0.006, 0.006, 0.006), "gold", "cap")
    # 帽徽：麦穗环 + 大帅星 + 城墙座
    by = -(C["band_b"] + 0.004)
    arc("帽徽·穗", (0, by, C["badge_z"]), 0.028, 0.0021, 18, 342,
        "gold", "cap", plane="XZ", n_arc=40, n_tube=6)
    star("帽徽·帅星", (0, by - 0.004, C["badge_z"]), 0.019, "gold", "cap",
         normal="-Y", depth=0.005)
    pass
    # 帽顶金线（贴顶缘）
    arc("帽·顶线", (0, 0, C["crown_top"] - 0.004), C["crown_a"] * 0.985, 0.0020,
        0, 360, "gold", "cap", plane="XY", n_arc=64, n_tube=6)


# ------------------------------------------------------------------ 肩章（占位，待移植）
def build_boards():
    B = D.BOARD
    for sx, tag in ((1, "L"), (-1, "R")):
        M_ = (Matrix.Translation((sx * B["x"], 0.0, B["z"]))
              @ Matrix.Rotation(math.radians(sx * B["tilt_deg"]), 4, "Y"))
        # 板基（玄黑，圆头）
        prof = [(B["y_in"], 0.022, 0.004), (B["y_in"] + 0.012, 0.030, 0.0062),
                (B["y_out"] - 0.012, 0.030, 0.0062), (B["y_out"], 0.021, 0.004)]
        rings = []
        for y, a, b in prof:
            rings.append([(a * math.cos(2 * math.pi * i / 24),
                           y, b * math.sin(2 * math.pi * i / 24)) for i in range(24)])
        verts = []
        for r in rings:
            verts.extend([(M_ @ Vector(v))[:] for v in r])
        n = 24
        faces = []
        for k in range(len(rings) - 1):
            for i in range(n):
                j = (i + 1) % n
                faces.append((k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i))
        # 端盖
        verts.append((M_ @ Vector((0, B["y_in"], 0)))[:])
        c0 = len(verts) - 1
        verts.append((M_ @ Vector((0, B["y_out"], 0)))[:])
        c1 = len(verts) - 1
        for i in range(n):
            j = (i + 1) % n
            faces.append((c0, j, i))
            faces.append((c1, (len(rings) - 1) * n + i, (len(rings) - 1) * n + j))
        _obj("肩章·基" + tag, verts, faces, "coat", "boards", True)
        # 金边：沿板缘一圈（真环，不是斜线）
        outline = [(-0.022, B["y_in"]), (-0.030, B["y_in"] + 0.012),
                   (-0.030, B["y_out"] - 0.012), (-0.021, B["y_out"]),
                   (0.021, B["y_out"]), (0.030, B["y_out"] - 0.012),
                   (0.030, B["y_in"] + 0.012), (0.022, B["y_in"]),
                   (-0.022, B["y_in"])]
        rim = [(M_ @ Vector((xx, yy, 0.0062)))[:] for xx, yy in outline]
        tube("肩章·金缘" + tag, rim, 0.0020, "gold", "boards", n=6)
        # 三道金杠（横过板宽）
        for k in range(D.RANK["bars"]):
            ob = box(f"肩章·杠{tag}{k}", (0, 0, 0), (0.058, 0.007, 0.0045),
                     "gold", "boards", bevel=0.001)
            ob.matrix_world = M_ @ Matrix.Translation((0, 0.006 + k * 0.020, 0.0072))
        # 大帅星 + 麦穗环（局部坐标，随板倾斜）
        star(f"肩章·帅星{tag}", (0, 0.064, 0.0088), D.BOARD["star_r"], "gold",
             "boards", normal="Z", depth=0.005, matrix=M_)
        a0, a1 = D.RANK["wreath"]
        R = D.BOARD["crown_r"]
        pts = []
        for i in range(49):
            t = math.radians(a0 + (a1 - a0) * i / 48)
            pts.append((M_ @ Vector((R * math.cos(t), R * math.sin(t), 0.0072)))[:])
        tube(f"肩章·麦穗{tag}", pts, 0.0020, "gold", "boards", n=6)
        # 内端扣
        ob = cyl(f"肩章·扣{tag}", (0, 0, 0), 0.007, 0.006, "gold",
                 "boards", axis="Z", n=16)
        ob.matrix_world = M_ @ Matrix.Translation((0, B["y_in"] + 0.010, 0.009))


# ------------------------------------------------------------------ 绶带
def _coat_y(x, z, out=0.0):
    """大氅正面表面上一点（给定 x、z）的 y 坐标。"""
    a, b = D.coat_profile_at(z)
    k = max(0.0, 1.0 - (abs(x) / a) ** D.COAT["exp"])
    return -b * k ** (1.0 / D.COAT["exp"]) - out


def build_aiguillette():
    """参谋绶带（右肩）：金编绳 + 肩环 + 两枚铜坠。"""
    A = D.AIGUILLETTE
    r = A["cord_r"]
    for k, off in enumerate((-0.0016, 0.0016)):
        pts = [(p[0] + off, p[1], p[2]) for p in A["path"]]
        tube(f"绶带·绞线{k}", pts, r, "gold", "aiguillette", n=8, cap1=False)
    tube("绶带·肩环", A["loop"], r, "gold", "aiguillette", n=8)
    sphere("绶带·肩结", A["loop"][0], (0.013, 0.013, 0.010), "gold", "aiguillette")
    end = A["path"][-1]
    for k in range(A["tips"]):
        x = end[0] + (k - (A["tips"] - 1) / 2) * 0.014
        tube(f"绶带·坠{k}", [(x, end[1], end[2]),
                             (x, end[1] + 0.002, end[2] - 0.034)],
             0.0045, "gold", "aiguillette", n=8)
        sphere(f"绶带·坠头{k}", (x, end[1] + 0.002, end[2] - 0.038),
               (0.005, 0.005, 0.007), "gold", "aiguillette")


def build_ribbons():
    """左胸级别资历章：每枚是一条绶带（底条 + 2 道竖纹）。"""
    R = D.RIBBONS
    base = ["deep_red", "steel", "gold", "imperial_red", "silver",
            "deep_red", "gold", "steel", "imperial_red"]
    for rr in range(R["rows"]):
        for cc in range(R["cols"]):
            x = R["x0"] + cc * R["dx"]
            z = R["z0"] + rr * R["dz"]
            y = _coat_y(x, z)
            box(f"资历章{rr}{cc}", (x, y - 0.004, z),
                (R["w"], 0.006, R["h"]), base[(rr * R["cols"] + cc) % len(base)],
                "ribbons", bevel=0.001)
            for s_, col in ((-0.008, "gold"), (0.0, "silver"), (0.008, "imperial_red")):
                box(f"资历章纹{rr}{cc}{s_}", (x + s_, y - 0.007, z),
                    (0.004, 0.002, R["h"] - 0.002), col, "ribbons")
    # 整排金框
    W = (R["cols"] - 1) * R["dx"] + R["w"] + 0.006
    H = (R["rows"] - 1) * R["dz"] + R["h"] + 0.006
    xc = R["x0"] + (R["cols"] - 1) * R["dx"] / 2
    zc = R["z0"] + (R["rows"] - 1) * R["dz"] / 2
    box("资历章·底框", (xc, _coat_y(xc, zc) + 0.001, zc), (W, 0.004, H),
        "gold", "ribbons", bevel=0.001)


def build_nameplate():
    N = D.NAMEPLATE
    y = _coat_y(N["x"], N["z"])
    box("姓名牌·座", (N["x"], y - 0.001, N["z"]),
        (N["w"], 0.006, N["h"]), "gold", "ribbons", bevel=0.001)
    box("姓名牌·面", (N["x"], y - 0.004, N["z"]),
        (N["w"] - 0.007, 0.002, N["h"] - 0.004), "silk", "ribbons", bevel=0.001)


def build_breast_star():
    """左胸大星章（八芒，红心）。"""
    B = D.BREAST_STAR
    y = _coat_y(B["x"], B["z"])
    star("胸星·芒", (B["x"], y - 0.014, B["z"]), B["r"], "gold", "ribbons",
         normal="-Y", depth=0.006, inner=0.50, points=8)
    cyl("胸星·盘", (B["x"], y - 0.017, B["z"]), 0.020, 0.006, "imperial_red",
        "ribbons", axis="Y", n=24)
    star("胸星·心", (B["x"], y - 0.021, B["z"]), 0.012, "gold", "ribbons",
         normal="-Y", depth=0.004)


# ------------------------------------------------------------------ 佩剑
def build_saber():
    S = D.SABER
    rx = math.radians(-S["tilt_x_deg"])
    ry = math.radians(S["tilt_y_deg"])
    Mx = (Matrix.Translation(S["top"]) @ Matrix.Rotation(rx, 4, "X")
          @ Matrix.Rotation(ry, 4, "Y"))

    def L(name, verts, faces, matkey, smooth=True):
        return _obj(name, [(Mx @ Vector(v))[:] for v in verts], faces,
                    matkey, "saber", smooth)

    # 剑鞘（沿 -Z，微弯）
    rings = []
    Ln = S["length"]
    for i in range(15):
        s = i / 14
        z = -Ln * s
        w = S["blade_w"] / 2 * (1 - 0.35 * s)
        t = S["blade_t"] / 2 * (1 - 0.35 * s)
        yo = 0.016 * s * s
        rings.append([(w * math.cos(2 * math.pi * k / 20),
                       yo + t * math.sin(2 * math.pi * k / 20), z) for k in range(20)])
    verts = [v for r in rings for v in r]
    faces = []
    for k in range(len(rings) - 1):
        for i in range(20):
            j = (i + 1) % 20
            faces.append((k * 20 + i, k * 20 + j, (k + 1) * 20 + j, (k + 1) * 20 + i))
    verts.append((0, 0, 0))
    c0 = len(verts) - 1
    verts.append((0, 0.016, -Ln))
    c1 = len(verts) - 1
    for i in range(20):
        j = (i + 1) % 20
        faces.append((c0, j, i))
        faces.append((c1, (len(rings) - 1) * 20 + i, (len(rings) - 1) * 20 + j))
    L("佩剑·鞘", verts, faces, "leather")
    # 鞘口/鞘箍（金）
    for s, w in ((0.0, 0.020), (0.30, 0.018), (0.66, 0.017)):
        z = -Ln * s
        ring2 = [[(w * math.cos(2 * math.pi * k / 20),
                   0.016 * s * s + w * 0.55 * math.sin(2 * math.pi * k / 20), z - 0.006)
                  for k in range(20)],
                 [(w * math.cos(2 * math.pi * k / 20),
                   0.016 * s * s + w * 0.55 * math.sin(2 * math.pi * k / 20), z + 0.006)
                  for k in range(20)]]
        vv = [v for r in ring2 for v in r]
        ff = []
        for i in range(20):
            j = (i + 1) % 20
            ff.append((i, j, 20 + j, 20 + i))
        vv.append((0, 0, z - 0.006))
        vv.append((0, 0, z + 0.006))
        c0 = len(vv) - 2
        c1 = len(vv) - 1
        for i in range(20):
            j = (i + 1) % 20
            ff.append((c0, j, i))
            ff.append((c1, 20 + i, 20 + j))
        L("佩剑·箍", vv, ff, "gold")
    # 剑柄（局部坐标 → Mx 落位）
    grip = cyl("佩剑·柄", (0, 0, 0.055), 0.0125, 0.095, "leather", "saber",
               axis="Z", n=18)
    grip.matrix_world = Mx
    for k in range(5):
        ob = arc(f"佩剑·缠丝{k}", (0, 0, 0.020 + k * 0.018), 0.0135, 0.0015,
                 0, 360, "gold", "saber", plane="XY", n_arc=20, n_tube=5)
        ob.matrix_world = Mx
    # 护手弓（指关节护弓，从鞘口弧到柄头）
    pts = []
    for i in range(17):
        t = i / 16.0
        pts.append((0.050 * math.cos(t * math.pi / 2), 0.0,
                    0.008 + 0.098 * math.sin(t * math.pi / 2)))
    tube("佩剑·护手", [(Mx @ Vector(p))[:] for p in pts], 0.0042, "gold",
         "saber", n=8)
    guard = arc("佩剑·护手盘", (0, 0, 0.010), 0.030, 0.0035,
                0, 360, "gold", "saber", plane="XY", n_arc=24, n_tube=5)
    guard.matrix_world = Mx
    sphere("佩剑·柄头", (Mx @ Vector((0, 0, 0.108)))[:], (0.017, 0.017, 0.012),
           "gold", "saber")
    # 剑穗（银）
    knot = Mx @ Vector((0.045, 0.0, 0.020))
    sphere("佩剑·穗球", knot[:], (0.010, 0.010, 0.010), "silver", "saber")
    for k in range(7):
        off = (k / 6 - 0.5) * 0.014
        p0 = knot + Vector((off, 0.0, -0.006))
        tube(f"佩剑·穗{k}", [p0[:], (p0 + Vector((0.004, 0.0, -0.065)))[:]],
             0.0022, "silver", "saber", n=5)
    # 挂环
    for z in (0.0, -0.12):
        ob = arc(f"佩剑·挂环{int(-z*100)}", (0, 0, z), 0.020, 0.003, 0, 360,
                 "gold", "saber", plane="XZ", n_arc=20, n_tube=5)
        ob.matrix_world = Mx
    # 腰带吊带
    box("佩剑·吊带A", (0.262, 0.030, 1.020), (0.012, 0.050, 0.006),
        "leather", "saber", bevel=0.002)
    box("佩剑·吊带B", (0.258, 0.070, 0.980), (0.012, 0.006, 0.060),
        "leather", "saber", bevel=0.002)


# ------------------------------------------------------------------ 勋章／领章
def build_kit():
    # 驳领星已在 build_lapels 里生成；此处保留接口
    pass


# ------------------------------------------------------------------ 布景／灯／机位
def build_stage():
    if not WHITE:
        floor = box("台面", (0, 0, -0.012), (12, 12, 0.024), "backdrop", "stage")
        floor.data.materials.clear()
        m = bpy.data.materials.new("台面黑玻")
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (0.010, 0.011, 0.013, 1)
        b.inputs["Roughness"].default_value = 0.32
        floor.data.materials.append(m)
        backdrop = box("背景", (0, 2.6, 2.2), (12, 0.02, 5.2), "backdrop", "stage")
        backdrop.data.materials.clear()
        m2 = bpy.data.materials.new("背景炭黑")
        m2.use_nodes = True
        b = m2.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (0.018, 0.019, 0.022, 1)
        b.inputs["Roughness"].default_value = 0.9
        backdrop.data.materials.append(m2)
    else:
        box("台面", (0, 0, -0.012), (12, 12, 0.024), "backdrop", "stage")
        box("背景", (0, 2.6, 2.2), (12, 0.02, 5.2), "backdrop", "stage")


def add_light(name, loc, target, energy, size, color, shape="SQUARE"):
    d = bpy.data.lights.new(name, "AREA")
    d.energy = energy
    d.shape = shape
    d.size = size
    d.color = color
    ob = bpy.data.objects.new(name, d)
    ob.location = loc
    col.objects.link(ob)
    direction = Vector(target) - Vector(loc)
    ob.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return ob


def build_lights():
    # 正面大面积柔光为主：手臂不再在衣身上打出“方板”硬影
    add_light("主光", (0.0, -4.2, 2.2), (0, 0, 1.10), 70, 4.0, (1.0, 0.96, 0.91))
    add_light("左补", (3.0, -2.6, 1.6), (0, 0, 1.05), 20, 3.0, (0.90, 0.94, 1.0))
    add_light("右补", (-3.0, -2.6, 1.6), (0, 0, 1.05), 18, 3.0, (1.0, 0.95, 0.92))
    add_light("顶光", (0, -0.8, 3.8), (0, 0, 1.35), 22, 1.8, (1.0, 0.97, 0.94))
    add_light("侧逆", (2.0, 2.8, 2.2), (0, 0, 1.25), 70, 2.0, (0.82, 0.88, 1.0))
    add_light("红逆", (-2.3, 2.5, 1.4), (0, 0, 1.05), 36, 1.4, (1.0, 0.16, 0.20))


def look_at(ob, target):
    d = Vector(target) - ob.location
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def setup_render():
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.clip_start = 0.05
    cam_data.clip_end = 100.0
    cam = bpy.data.objects.new("Cam", cam_data)
    col.objects.link(cam)
    sc.camera = cam
    sc.render.engine = "CYCLES"
    if args.cpu:
        raise SystemExit("GPU ONLY: --cpu 被禁用（作者要求一律 GPU 渲染）")
    pre = bpy.context.preferences.addons["cycles"].preferences
    picked = None
    for backend in ("OPTIX", "CUDA"):
        try:
            pre.compute_device_type = backend
            pre.get_devices()
            devs = [d for d in pre.devices if d.type == backend]
            if not devs:
                continue
            for d in pre.devices:
                d.use = (d.type == backend)
            sc.cycles.device = "GPU"
            sc.cycles.denoiser = "OPTIX" if backend == "OPTIX" else "OPENIMAGEDENOISE"
            picked = (backend, [d.name for d in devs])
            print("DEVICE", backend, picked[1], flush=True)
            break
        except Exception as exc:
            print("GPU probe failed", backend, exc, flush=True)
    if picked is None:
        raise SystemExit("GPU REQUIRED: 未找到 OptiX/CUDA 设备，拒绝 CPU 渲染")
    sc.cycles.samples = args.samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6
    sc.render.image_settings.file_format = "WEBP"
    sc.render.image_settings.quality = 92
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = 0.15
    return cam


SHOTS = [
    ("四分之三", dict(loc=(2.30, -3.20, 1.42), target=(0, 0, 1.02), lens=82, ar=0.80)),
    ("正面", dict(loc=(0, -6.0, 0.95), target=(0, 0, 0.95), ortho=2.06, ar=0.72)),
    ("侧面", dict(loc=(6.0, 0, 0.95), target=(0, 0, 0.95), ortho=2.06, ar=0.72)),
    ("背面", dict(loc=(0, 6.0, 0.95), target=(0, 0, 0.95), ortho=2.06, ar=0.72)),
    ("胸像", dict(loc=(0.62, -1.30, 1.52), target=(0, 0, 1.44), lens=90, ar=1.0)),
    ("帽徽", dict(loc=(0.12, -0.66, 1.80), target=(0, 0, 1.80), lens=110, ar=1.0)),
    ("肩章", dict(loc=(0.55, -0.42, 1.58), target=(0.225, 0.005, 1.515), lens=100, ar=1.0)),
    ("佩剑", dict(loc=(0.66, -0.54, 0.98), target=(0.30, 0.06, 0.86), lens=100, ar=1.0)),
    ("靴", dict(loc=(0.48, -0.95, 0.30), target=(0.12, -0.05, 0.24), lens=100, ar=1.0)),
]


def dump_manifest(path):
    items = []
    for o in col.objects:
        if o.type != "MESH":
            continue
        me = o.data
        me.calc_loop_triangles()
        pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
        mn = [round(min(p[i] for p in pts), 3) for i in range(3)]
        mx = [round(max(p[i] for p in pts), 3) for i in range(3)]
        items.append({"name": o.name, "group": o.get("group", ""),
                      "tris": len(me.loop_triangles), "min": mn, "max": mx})
    doc = {"mode": "white" if WHITE else "color", "objects": len(items),
           "triangles": sum(x["tris"] for x in items),
           "checks": [{"name": n, "pass": bool(ok), "note": note}
                      for n, ok, note in D.checks()],
           "items": sorted(items, key=lambda x: x["name"])}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    print("MANIFEST", path, doc["objects"], doc["triangles"], flush=True)


# ------------------------------------------------------------------ 主流程
print("BUILD uniform", "white" if WHITE else "color", flush=True)
t0 = time.time()
build_mannequin()
build_legs()
build_coat()
build_cap()
build_boards()
build_kit()
build_stage()
build_lights()
print("BUILD DONE", round(time.time() - t0, 1), "s", flush=True)

if args.manifest:
    dump_manifest(args.manifest)
    for name, ok, note in D.checks():
        print(("PASS " if ok else "FAIL ") + name + " " + note, flush=True)

cam = setup_render()
results = {}
for name, s in SHOTS:
    if args.no_render:
        break
    if args.only and not any(k and k in name for k in args.only.split(",")):
        continue
    cam.location = s["loc"]
    if s.get("ortho"):
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = s["ortho"]
    else:
        cam.data.type = "PERSP"
        cam.data.lens = s["lens"]
    look_at(cam, s["target"])
    ar = s.get("ar", 0.8)
    sc.render.resolution_x = args.res
    sc.render.resolution_y = int(args.res / ar)
    path = os.path.join(args.out, f"军礼服(2026)·元帅·{PREFIX}·{name}.webp")
    sc.render.filepath = path
    t1 = time.time()
    bpy.ops.render.render(write_still=True)
    results[name] = round(time.time() - t1, 1)
    print("RENDER", name, results[name], flush=True)

blend = os.path.join(WORK, f"uniform_{'white' if WHITE else 'color'}.blend")
bpy.ops.wm.save_as_mainfile(filepath=blend)

tris = sum(len(o.data.loop_triangles) for o in col.objects
           if o.type == "MESH" and (o.data.calc_loop_triangles() or True))
glb = os.path.join(args.out, f"军礼服(2026)·元帅·{PREFIX}.glb")
if not args.no_glb:
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", export_apply=True)
print("RESULT " + json.dumps({
    "renders": results, "objects": len([o for o in col.objects if o.type == "MESH"]),
    "triangles": tris, "blend": blend, "glb": glb if not args.no_glb else None,
    "glb_mb": round(os.path.getsize(glb) / 1e6, 2) if (not args.no_glb and os.path.exists(glb)) else None,
}, ensure_ascii=False))
