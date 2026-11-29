"""最终稿：德军用大衣底模缩到 1.64（领口=下颌），接人台头＋大檐帽＋肩章，出图。

比例要点：模型包围盒 1.258 是“靴底→领口”，不是全身；若按 1.86 缩放，领口会到
1.86 把头顶住。正确是领口≈下颌（1.64），头/帽按标准高度接上去。
"""
import bpy
import json
import math
import os
import sys
from mathutils import Matrix, Vector

sys.stdout.reconfigure(encoding="utf-8")
ROOT = r"E:/AI/帝国"
REF = os.path.join(ROOT, "refs", "models", "german-great-coat")
sys.path.insert(0, os.path.join(ROOT, "tools", "uniform"))
import uniform_data as D  # noqa: E402

OUT = os.path.join(ROOT, "docs", "assets")
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
col = sc.collection
bpy.ops.import_scene.gltf(filepath=os.path.join(REF, "source",
                                                "German great coat uniform.glb"))
for name in ("Icosphere", "Shovel_1.smd", "Shovel_2.smd"):
    o = bpy.data.objects.get(name)
    if o:
        bpy.data.objects.remove(o, do_unlink=True)

arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
meshes = [o for o in bpy.data.objects if o.type == "MESH"]

# ---- 缩放到领口 1.64 ----
bpy.context.view_layer.update()
pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
mn = Vector((min(p[i] for p in pts) for i in range(3)))
mx = Vector((max(p[i] for p in pts) for i in range(3)))
s = 1.64 / (mx.z - mn.z)
arm.scale = (s, s, s)
bpy.ops.object.select_all(action="DESELECT")
arm.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
for o in meshes:
    o.select_set(True)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
bpy.context.view_layer.update()
pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
mn = Vector((min(p[i] for p in pts) for i in range(3)))
for o in [arm] + meshes:
    o.location.z -= mn.z
bpy.context.view_layer.update()


def rot_bone(bone, axis, deg):
    pb = arm.pose.bones[bone]
    p = pb.head.copy()
    M = (Matrix.Translation(p) @ Matrix.Rotation(math.radians(deg), 4, axis)
         @ Matrix.Translation(-p))
    pb.matrix = M @ pb.matrix
    bpy.context.view_layer.update()


for side, sgn in (("L", 1), ("R", -1)):
    rot_bone(f"ValveBiped.Bip01_{side}_UpperArm", "Y", sgn * 37)

# ---- 换玄黑贴图 ----
TEX = os.path.join(REF, "textures_black")
PAIRS = {"t_ger_scout_torso": "t_ger_scout_torso_black_8.png",
         "t_ger_base_legs": "t_ger_base_legs_black_4.png",
         "t_ger_base_extras": "t_ger_base_extras_black_6.png",
         "t_gloves1p_01": "t_gloves1p_01_black_1.png"}
for m in bpy.data.materials:
    if not m.use_nodes:
        continue
    for n in m.node_tree.nodes:
        if n.type == "TEX_IMAGE" and n.image:
            for key, fn in PAIRS.items():
                if key in n.image.name:
                    n.image = bpy.data.images.load(os.path.join(TEX, fn),
                                                   check_existing=True)

# 导入材质呢料化：降高光、压法线
for m in bpy.data.materials:
    if not m.use_nodes:
        continue
    for n in m.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            n.inputs["Roughness"].default_value = 0.88
            try:
                n.inputs["Specular IOR Level"].default_value = 0.15
            except KeyError:
                pass
        if n.type == "NORMAL_MAP":
            n.inputs["Strength"].default_value = 0.18

# ---- 材质 ----
def mat(name, rgb, rough=0.8, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m


skin = bpy.data.materials["t_ger_base_legs_cs"]
coatm = bpy.data.materials["t_ger_scout_torso_cs"]
gold = mat("金", D.srgb_lin(D.SRGB["gold"]), 0.26, 1.0)
leather = bpy.data.materials["t_ger_base_extras_cs"]


def obj_from(name, verts, faces, material, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([Vector(v) for v in verts], [], faces)
    me.validate()
    me.update()
    import bmesh as _bm
    b = _bm.new()
    b.from_mesh(me)
    _bm.ops.recalc_face_normals(b, faces=b.faces)
    b.to_mesh(me)
    b.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    ob.data.materials.append(material)
    col.objects.link(ob)
    return ob


def ring(z, a, b, n=32, exp=2.0, yoff=0.0):
    out = []
    for i in range(n):
        t = 2 * math.pi * i / n
        c, s_ = math.cos(t), math.sin(t)
        out.append((a * math.copysign(abs(c) ** (2 / exp), c),
                    b * math.copysign(abs(s_) ** (2 / exp), s_) + yoff, z))
    return out


def loft(name, prof, material, n=32, exp=2.0):
    rings = [ring(z, a, b, n, exp, yo) for z, a, b, yo in prof]
    verts = [v for r in rings for v in r]
    faces = [(k * n + i, k * n + (i + 1) % n,
              (k + 1) * n + (i + 1) % n, (k + 1) * n + i)
             for k in range(len(rings) - 1) for i in range(n)]
    return obj_from(name, verts, faces, material)


# ---- 头 ----
head_rings = [ring(z, a, b, 40, 2.0, yo) for z, a, b, yo in D.HEAD]
head = obj_from("头", [v for r in head_rings for v in r],
                [(k * 40 + i, k * 40 + (i + 1) % 40,
                  (k + 1) * 40 + (i + 1) % 40, (k + 1) * 40 + i)
                 for k in range(len(head_rings) - 1) for i in range(40)], skin)
neck = obj_from("颈", [v for r in [ring(1.545, 0.060, 0.057, 24),
                                   ring(1.632, 0.056, 0.053, 24)] for v in r],
                [(i, (i + 1) % 24, 24 + (i + 1) % 24, 24 + i) for i in range(24)], skin)
# 头略缩放，收进领口
head.scale = (0.96, 0.96, 0.98)
head.location.z = -0.006

# ---- 帽 ----
C = D.CAP
loft("帽墙", [(C["band_bottom"], C["band_a"], C["band_b"], 0),
              (C["band_top"], C["band_a"] * 0.99, C["band_b"] * 0.99, 0)],
     coatm, n=48, exp=2.2)
loft("帽顶", [(C["band_top"], C["band_a"], C["band_b"], 0),
              (1.812, 0.108, 0.120, -0.004),
              (1.840, 0.114, 0.126, -0.006),
              (C["crown_top"], C["crown_a"], C["crown_b"], -0.006)], coatm, n=48, exp=2.1)
# 帽檐（双层）
th0, th1, nv = math.radians(-118), math.radians(-62), 22
top, bot = [], []
for i in range(nv + 1):
    t = th0 + (th1 - th0) * i / nv
    top.append((C["band_a"] * math.cos(t), C["band_b"] * math.sin(t), C["band_bottom"]))
    bot.append(((C["band_a"] + C["visor_out"]) * math.cos(t),
                (C["band_b"] + C["visor_out"]) * math.sin(t),
                C["band_bottom"] - C["visor_drop"]))
vs = top + bot + [(x, y, z - 0.006) for x, y, z in top] + \
     [(x, y, z - 0.006) for x, y, z in bot]
m = nv + 1
fs = []
for i in range(nv):
    fs.append((i, i + 1, m + i + 1, m + i))
    fs.append((2 * m + i, 2 * m + i + 1, 3 * m + i + 1, 3 * m + i))
    fs.append((m + i, m + i + 1, 3 * m + i + 1, 3 * m + i))
    fs.append((i, 2 * m + i, 2 * m + i + 1, i + 1))
fs.append((0, m, 3 * m, 2 * m))
fs.append((nv, 2 * m + nv, 3 * m + nv, m + nv))
obj_from("帽檐", vs, fs, leather, True)
# 帽徽（星 + 穗环）
c = (0.0, -C["band_b"] - 0.004, C["badge_z"])
sv = []
for i in range(10):
    a_ = math.pi / 2 + i * math.pi / 5
    rr = 0.018 if i % 2 == 0 else 0.0075
    sv.append((c[0] + rr * math.cos(a_), c[1], c[2] + rr * math.sin(a_)))
sv.append((c[0], c[1] - 0.004, c[2]))
obj_from("帽徽星", sv, [(i, (i + 1) % 10, 10) for i in range(10)], gold, False)
arc = []
for i in range(25):
    t = math.radians(20 + 320 * i / 24)
    arc.append((0.026 * math.cos(t), c[1] + 0.001, c[2] + 0.026 * math.sin(t)))
obj_from("帽徽穗", arc, [], gold, True)

# 肩章暂不挂：占位板用底模材质会在肩头出现白边；等 tools/insignia 的三维肩章移植后再挂。

# ---- 背景/灯/机位 ----
me = bpy.data.meshes.new("地")
me.from_pydata([(-8, -8, 0), (8, -8, 0), (8, 8, 0), (-8, 8, 0)], [], [(0, 1, 2, 3)])
fl = bpy.data.objects.new("地", me)
col.objects.link(fl)
gm = mat("地灰", (0.045, 0.047, 0.052), 0.5)
fl.data.materials.append(gm)
world = bpy.data.worlds.new("W")
sc.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.035, 0.037, 0.042, 1)


def light(name, loc, target, energy, size, color):
    d = bpy.data.lights.new(name, "AREA")
    d.energy = energy
    d.size = size
    d.color = color
    ob = bpy.data.objects.new(name, d)
    ob.location = loc
    col.objects.link(ob)
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


light("key", (1.6, -3.2, 2.7), (0, 0, 1.15), 520, 3.0, (1.0, 0.96, 0.91))
light("fill", (-2.4, -2.2, 1.3), (0, 0, 1.05), 230, 3.0, (0.9, 0.94, 1.0))
light("rim", (-1.4, 2.8, 2.5), (0, 0, 1.3), 430, 2.0, (0.85, 0.9, 1.0))

cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
col.objects.link(cam)
sc.camera = cam
cam.data.lens = 85

sc.render.engine = "CYCLES"
pre = bpy.context.preferences.addons["cycles"].preferences
pre.compute_device_type = "OPTIX"
pre.get_devices()
for d in pre.devices:
    d.use = d.type == "OPTIX"
sc.cycles.device = "GPU"
sc.cycles.denoiser = "OPTIX"
print("DEVICE", [d.name for d in pre.devices if d.type == "OPTIX"], flush=True)
sc.cycles.samples = 64
sc.cycles.use_denoising = True
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
sc.view_settings.exposure = 1.1
sc.render.image_settings.file_format = "WEBP"
sc.render.image_settings.quality = 92

for name, loc, target, lens in (
        ("正面", (0.0, -5.4, 1.05), (0, 0, 1.0), 85),
        ("四分之三", (2.0, -4.8, 1.55), (0, 0, 1.02), 85)):
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat(
        "-Z", "Y").to_euler()
    sc.render.resolution_x = 1200
    sc.render.resolution_y = 1500
    sc.render.filepath = os.path.join(
        OUT, f"军礼服(2026)·元帅·资产改造·{name}.webp")
    bpy.ops.render.render(write_still=True)
    print("RENDER", name, flush=True)

print("RESULT ok")
