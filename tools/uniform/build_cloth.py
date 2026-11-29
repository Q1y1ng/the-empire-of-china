"""在 MPFB 人体上做布料大衣：纸样壳 → 固定点 → 与身体碰撞 → 模拟 → 冻结。

用法：
    blender -b --factory-startup -P build_cloth.py -- [--frames 80] [--preview]
读：build/uniform_body.blend / build/uniform_body.json
出：build/uniform_coat.blend（含 Body / CoatBaked / SleeveBaked）
"""
import bpy
import json
import math
import os
import sys
import time
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
BUILD = os.path.join(ROOT, "build")
sys.stdout.reconfigure(encoding="utf-8")

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
FRAMES = 80
PREVIEW = "--preview" in argv
for i, a in enumerate(argv):
    if a == "--frames":
        FRAMES = int(argv[i + 1])

bpy.ops.wm.open_mainfile(filepath=os.path.join(BUILD, "uniform_body.blend"))
sc = bpy.context.scene
body = bpy.data.objects["BodyPosed"]
with open(os.path.join(BUILD, "uniform_body.json"), encoding="utf-8") as f:
    DATA = json.load(f)
LV = {float(k): v for k, v in DATA["levels"].items()}
ZS = sorted(LV.keys())


def sample(z):
    """按高度插值 (a, front, back)。"""
    if z <= ZS[0]:
        v = LV[ZS[0]]
        return v["a"], v["front"], v["back"]
    if z >= ZS[-1]:
        v = LV[ZS[-1]]
        return v["a"], v["front"], v["back"]
    for z0, z1 in zip(ZS, ZS[1:]):
        if z0 <= z <= z1:
            t = (z - z0) / (z1 - z0)
            v0, v1 = LV[z0], LV[z1]
            return (v0["a"] + (v1["a"] - v0["a"]) * t,
                    v0["front"] + (v1["front"] - v0["front"]) * t,
                    v0["back"] + (v1["back"] - v0["back"]) * t)
    v = LV[ZS[-1]]
    return v["a"], v["front"], v["back"]


def ease_at(z):
    if z < 0.75:
        return 0.050
    if z < 1.00:
        return 0.028
    if 1.030 <= z <= 1.110:
        return 0.012
    if z < 1.30:
        return 0.024
    return 0.032


def coat_ring(z, n=64, exp=2.2, ease=None):
    a, fr, bk = sample(min(z, 1.50))
    cy = (fr + bk) / 2.0
    b = (bk - fr) / 2.0
    # 肩以上收成领口
    if z > 1.52:
        t = min(1.0, (z - 1.52) / 0.08)
        a = a * (1 - t) + 0.098 * t
        b = b * (1 - t) + 0.090 * t
        cy = cy * (1 - t)
    if ease is None:
        ease = ease_at(z)
    a += ease
    b += ease
    pts = []
    for i in range(n):
        th = 2 * math.pi * i / n
        c, s = math.cos(th), math.sin(th)
        x = a * math.copysign(abs(c) ** (2 / exp), c)
        y = b * math.copysign(abs(s) ** (2 / exp), s) + cy
        pts.append((x, y, z))
    return pts


def build_mesh(name, rings, close_bottom=False, close_top=False):
    n = len(rings[0])
    verts = [v for r in rings for v in r]
    faces = []
    for k in range(len(rings) - 1):
        for i in range(n):
            j = (i + 1) % n
            faces.append((k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.validate()
    me.update()
    import bmesh as _bm
    _b = _bm.new()
    _b.from_mesh(me)
    _bm.ops.recalc_face_normals(_b, faces=_b.faces)
    _b.to_mesh(me)
    _b.free()
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    return ob


# ---------------------------------------------------------------- 大衣壳
ZS_COAT = [0.50 + 0.025 * i for i in range(43)]      # 0.50 → 1.55
rings = [coat_ring(z) for z in ZS_COAT]
coat = build_mesh("Coat", rings)

# 开前襟 V：删掉 z>1.28 且位于正面夹角内的面
me = coat.data
drop = []
for poly in me.polygons:
    c = poly.center
    if c.z <= 1.28 or c.y >= 0:
        continue
    g = 0.0 if c.z <= 1.28 else (c.z - 1.28) / (1.55 - 1.28) * math.radians(42)
    ang = math.atan2(c.x, -c.y)
    if abs(ang) < g:
        drop.append(poly.index)
if drop:
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in drop], context="FACES")
    bm.to_mesh(me)
    bm.free()
# 开袖窿（让手臂穿出，袖子单独覆盖）
drop2 = []
for poly in me.polygons:
    c = poly.center
    for sx in (1, -1):
        if (c - Vector((sx * 0.198, 0.0, 1.400))).length < 0.105:
            drop2.append(poly.index)
            break
if drop2:
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in drop2], context="FACES")
    bm.to_mesh(me)
    bm.free()
print("COAT verts", len(me.vertices), "faces", len(me.polygons))

# ---------------------------------------------------------------- 袖
def arm_path(sgn):
    return [Vector((sgn * 0.198, 0.010, 1.470)),
            Vector((sgn * 0.238, 0.025, 1.180)),
            Vector((sgn * 0.252, 0.045, 0.905))]


def sleeve(sgn, n=20, seg=14):
    path = arm_path(sgn)
    radii = [0.092, 0.074, 0.058]
    rings = []
    for k in range(seg + 1):
        t = k / seg
        # 分段线性
        if t <= 0.5:
            u = t / 0.5
            p = path[0].lerp(path[1], u)
            r = radii[0] + (radii[1] - radii[0]) * u
        else:
            u = (t - 0.5) / 0.5
            p = path[1].lerp(path[2], u)
            r = radii[1] + (radii[2] - radii[1]) * u
        tangent = (path[1] - path[0] if t < 0.5 else path[2] - path[1]).normalized()
        ref = Vector((0, 1, 0))
        if abs(tangent.dot(ref)) > 0.9:
            ref = Vector((0, 0, 1))
        u_ = tangent.cross(ref).normalized()
        v_ = u_.cross(tangent).normalized()
        ring = [p + u_ * (r * math.cos(2 * math.pi * i / n))
                + v_ * (r * math.sin(2 * math.pi * i / n)) for i in range(n)]
        rings.append([tuple(x) for x in ring])
    return build_mesh("Sleeve", rings)


sleeves = [sleeve(1), sleeve(-1)]

# ---------------------------------------------------------------- 碰撞与布料
body.modifiers.new("Collision", "COLLISION")
body.collision.thickness_outer = 0.006
body.collision.thickness_inner = 0.003
body.collision.cloth_friction = 5


def add_pin(ob, indices):
    vg = ob.vertex_groups.new(name="PIN")
    vg.add(indices, 1.0, "REPLACE")
    return vg


def cloth(ob, pin_idx, mass=0.45):
    add_pin(ob, pin_idx)
    m = ob.modifiers.new("Cloth", "CLOTH")
    s = m.settings
    s.quality = 10
    s.mass = mass
    s.air_damping = 1.0
    s.tension_stiffness = 10
    s.compression_stiffness = 10
    s.shear_stiffness = 4
    s.bending_stiffness = 1.5
    s.tension_damping = 6
    s.bending_damping = 0.6
    s.vertex_group_mass = "PIN"
    m.collision_settings.collision_quality = 4
    m.collision_settings.distance_min = 0.006
    m.collision_settings.use_self_collision = False
    m.point_cache.frame_start = 1
    m.point_cache.frame_end = FRAMES
    return m


# 大衣：领口/肩部 + 腰部两圈固定（腰带位置）
coat_pin = [v.index for v in coat.data.vertices
            if v.co.z > 1.50 or (1.030 < v.co.z < 1.110)]
cloth(coat, coat_pin)

for sl in sleeves:
    pin = [v.index for v in sl.data.vertices if v.co.z > 1.44]
    cloth(sl, pin, mass=0.35)

# ---------------------------------------------------------------- 模拟
sc.frame_start = 1
sc.frame_end = FRAMES
t0 = time.time()
for f in range(1, FRAMES + 1):
    sc.frame_set(f)
print("SIM", round(time.time() - t0, 1), "s")

# 冻结
dg = bpy.context.evaluated_depsgraph_get()
out = []
for ob in [coat] + sleeves:
    ev = ob.evaluated_get(dg)
    me2 = bpy.data.meshes.new_from_object(ev)
    nb = bpy.data.objects.new(ob.name + "Baked", me2)
    sc.collection.objects.link(nb)
    nb.matrix_world = ob.matrix_world.copy()
    out.append(nb)
    ob.hide_render = True

# 清理布料对象
for ob in [coat] + sleeves:
    bpy.data.objects.remove(ob, do_unlink=True)

# 预览：Workbench 正/侧
if PREVIEW:
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "STUDIO"
    sc.display.shading.color_type = "SINGLE"
    sc.display.shading.show_cavity = True
    cam = bpy.data.objects.get("Cam")
    if not cam:
        cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
        sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 2.1
    for name, loc in (("front", (0, -5, 0.95)), ("side", (5, 0, 0.95))):
        cam.location = loc
        cam.rotation_euler = (Vector((0, 0, 0.95)) - Vector(loc)).to_track_quat(
            "-Z", "Y").to_euler()
        sc.render.resolution_x = 700
        sc.render.resolution_y = 1000
        sc.render.image_settings.file_format = "PNG"
        sc.render.filepath = os.path.join(os.environ.get("TEMP", BUILD),
                                          f"cloth_preview_{name}.png")
        bpy.ops.render.render(write_still=True)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(BUILD, "uniform_coat.blend"))
print("RESULT", [o.name for o in out],
      [len(o.data.vertices) for o in out])
