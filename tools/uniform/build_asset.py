"""在下载的德军长风衣资产上改：玄黑呢、白手套、立正、帝国头/帽/肩章/腰带。

用法：
    blender -b --factory-startup -P build_asset.py -- --out docs/assets --samples 48 --res 1200
"""
import argparse
import json
import math
import os
import sys
import time

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
REF = os.path.join(ROOT, "refs", "models", "german-great-coat")
sys.path.insert(0, HERE)
import uniform_data as D  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--out", default=os.path.join(ROOT, "docs", "assets"))
ap.add_argument("--samples", type=int, default=48)
ap.add_argument("--res", type=int, default=1200)
ap.add_argument("--only", default="")
ap.add_argument("--no-glb", action="store_true")
ap.add_argument("--preview", action="store_true")
args = ap.parse_args(argv)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
col = sc.collection

MAT = {
    "coat": (0.020, 0.021, 0.026),
    "leather": (0.010, 0.010, 0.012),
    "gold": D.srgb_lin(D.SRGB["gold"]),
    "red": D.srgb_lin(D.SRGB["imperial_red"]),
    "glove": (0.72, 0.70, 0.65),
    "skin": (0.035, 0.033, 0.031),
}


def mat(name, color, rough=0.8, metal=0.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m


print("IMPORT", flush=True)
bpy.ops.import_scene.gltf(filepath=os.path.join(REF, "source",
                                                "German great coat uniform.glb"))

# 删背景球与工兵铲
for name in ("Icosphere", "Shovel_1.smd", "Shovel_2.smd"):
    o = bpy.data.objects.get(name)
    if o:
        bpy.data.objects.remove(o, do_unlink=True)

arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
meshes = [o for o in bpy.data.objects if o.type == "MESH"]

# 统一到 1.86 m
bpy.context.view_layer.update()
pts = []
for o in meshes:
    pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
mn = Vector((min(p[i] for p in pts) for i in range(3)))
mx = Vector((max(p[i] for p in pts) for i in range(3)))
cur = mx.z - mn.z
s = 1.86 / cur
print("SCALE", cur, s)
arm.scale = (s, s, s)
bpy.ops.object.select_all(action="DESELECT")
arm.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

# 落地：脚底 z=0，中心 x=0
bpy.context.view_layer.update()
pts = []
for o in meshes:
    pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
mn = Vector((min(p[i] for p in pts) for i in range(3)))
mx = Vector((max(p[i] for p in pts) for i in range(3)))
dz = -mn.z
dx = -(mn.x + mx.x) / 2
for o in [arm] + meshes:
    o.location.x += dx
    o.location.z += dz
bpy.context.view_layer.update()
print("BBOX", tuple(round(x, 3) for x in mn), tuple(round(x, 3) for x in mx))

# 摆臂
def rot_bone(bone, axis, deg):
    pb = arm.pose.bones[bone]
    p = pb.head.copy()
    M = (Matrix.Translation(p) @ Matrix.Rotation(math.radians(deg), 4, axis)
         @ Matrix.Translation(-p))
    pb.matrix = M @ pb.matrix
    bpy.context.view_layer.update()


for side, sgn in (("L", 1), ("R", -1)):
    rot_bone(f"ValveBiped.Bip01_{side}_UpperArm", "Y", sgn * 50)
    rot_bone(f"ValveBiped.Bip01_{side}_Forearm", "Y", sgn * 4)

# 换玄黑贴图
TEX = os.path.join(REF, "textures_black")
PAIRS = {
    "t_ger_scout_torso": "t_ger_scout_torso_black_8.png",
    "t_ger_base_legs": "t_ger_base_legs_black_4.png",
    "t_ger_base_extras": "t_ger_base_extras_black_6.png",
    "t_gloves1p_01": "t_gloves1p_01_black_1.png",
}
for m in bpy.data.materials:
    if not m.use_nodes:
        continue
    for n in m.node_tree.nodes:
        if n.type == "TEX_IMAGE" and n.image:
            for key, fn in PAIRS.items():
                if key in n.image.name:
                    img = bpy.data.images.load(os.path.join(TEX, fn), check_existing=True)
                    n.image = img
                    print("TEX", m.name, "->", fn)

# ---- 帝国化配件：头、帽、肩章、腰带 ----
def emat(name, color, rough=0.8, metal=0.0):
    return mat(name, color, rough, metal)


coat_m = emat("帝国·玄黑呢", MAT["coat"], 0.86)
gold_m = emat("帝国·金", MAT["gold"], 0.26, 1.0)
leather_m = emat("帝国·黑皮", MAT["leather"], 0.4)
red_m = emat("帝国·赤", MAT["red"], 0.55)
glove_m = emat("帝国·白手套", MAT["glove"], 0.7)
skin_m = emat("帝国·人台", MAT["skin"], 0.55)


def obj_from(name, verts, faces, material, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([Vector(v) for v in verts], [], faces)
    me.validate()
    me.update()
    import bmesh as _bm
    _b = _bm.new()
    _b.from_mesh(me)
    _bm.ops.recalc_face_normals(_b, faces=_b.faces)
    _b.to_mesh(me)
    _b.free()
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
        c, s = math.cos(t), math.sin(t)
        out.append((a * math.copysign(abs(c) ** (2 / exp), c),
                    b * math.copysign(abs(s) ** (2 / exp), s) + yoff, z))
    return out


def loft(name, prof, material, n=32, exp=2.0):
    rings = [ring(z, a, b, n, exp, yo) for z, a, b, yo in prof]
    verts = [v for r in rings for v in r]
    faces = []
    for k in range(len(rings) - 1):
        for i in range(n):
            j = (i + 1) % n
            faces.append((k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i))
    for c0 in (0, 1):
        pass
    return obj_from(name, verts, faces, material)


# 头（人台，无五官）
HEAD_DZ = 0.165
head_rings = [ring(z + HEAD_DZ, a, b, 40, 2.0, yo) for z, a, b, yo in D.HEAD]
head = obj_from("人台头", [v for r in head_rings for v in r],
                [(k * 40 + i, k * 40 + (i + 1) % 40,
                  (k + 1) * 40 + (i + 1) % 40, (k + 1) * 40 + i)
                 for k in range(len(head_rings) - 1) for i in range(40)], skin_m)
obj_from("颈", [v for r in [ring(1.56, 0.062, 0.058, 24), ring(1.73, 0.058, 0.054, 24)]
                for v in r],
         [(i, (i + 1) % 24, 24 + (i + 1) % 24, 24 + i) for i in range(24)], skin_m)

# 帽（复用数据，按头定位）
C = D.CAP
cap = loft("帽墙", [(C["band_bottom"] + HEAD_DZ, C["band_a"], C["band_b"], 0),
                    (C["band_top"] + HEAD_DZ, C["band_a"] * 0.99, C["band_b"] * 0.99, 0)],
           coat_m, n=48, exp=2.2)
loft("帽顶", [(C["band_top"] + HEAD_DZ, C["band_a"], C["band_b"], 0),
              (1.81 + HEAD_DZ, 0.108, 0.120, -0.004),
              (1.84 + HEAD_DZ, 0.114, 0.126, -0.006),
              (C["crown_top"] + HEAD_DZ, C["crown_a"], C["crown_b"], -0.006)], coat_m, n=48, exp=2.1)
# 帽檐
th0, th1, nv = math.radians(-118), math.radians(-62), 24
vs = []
for i in range(nv + 1):
    t = th0 + (th1 - th0) * i / nv
    vs.append((C["band_a"] * math.cos(t), C["band_b"] * math.sin(t), C["band_bottom"] + HEAD_DZ))
for i in range(nv + 1):
    t = th0 + (th1 - th0) * i / nv
    vs.append(((C["band_a"] + C["visor_out"]) * math.cos(t),
               (C["band_b"] + C["visor_out"]) * math.sin(t),
               C["band_bottom"] + HEAD_DZ - C["visor_drop"]))
fs = []
for i in range(nv):
    fs.append((i, i + 1, nv + 1 + i + 1, nv + 1 + i))
# 帽檐下表面（加厚）
vs2 = [(x, y, z - 0.006) for x, y, z in vs]
fs2 = [(i, i + 1, nv + 1 + i + 1, nv + 1 + i) for i in range(nv)]
vs_all = vs + vs2
fs_all = fs + [(a + len(vs), b + len(vs), c + len(vs), d + len(vs)) for a, b, c, d in fs]
for i in range(nv + 1):
    fs_all.append((i, len(vs) + i, len(vs) + nv + 1 + i, nv + 1 + i))
_ = obj_from("帽檐", vs_all, fs_all, leather_m, True)
# 帽徽（星+穗）
import bmesh
for ang in (0,):
    star = []
    for i in range(10):
        a_ = math.pi / 2 + i * math.pi / 5
        r = 0.019 if i % 2 == 0 else 0.008
        star.append((r * math.cos(a_), -C["band_b"] - 0.004, C["badge_z"] + HEAD_DZ + r * math.sin(a_)))
    fs2 = [(i, (i + 1) % 10, 10) for i in range(10)]
    obj_from("帽徽星", star + [(0, -C["band_b"] - 0.006, C["badge_z"])], fs2, gold_m, False)

# 腰带（遮住原弹药袋）
belt = loft("帝国腰带", [(1.010, 0.236, 0.170, 0), (1.075, 0.232, 0.166, 0)],
            leather_m, n=48, exp=2.1)
# 金扣
obj_from("腰扣", [(-0.05, -0.180, 1.025), (0.05, -0.180, 1.025),
                  (0.05, -0.180, 1.060), (-0.05, -0.180, 1.060),
                  (-0.05, -0.188, 1.025), (0.05, -0.188, 1.025),
                  (0.05, -0.188, 1.060), (-0.05, -0.188, 1.060)],
         [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2),
          (2, 6, 7, 3), (3, 7, 4, 0)], gold_m)

# 肩章（占位：黑底+三道金杠+帅星）
B = D.BOARD
for sx in (1, -1):
    M = (Matrix.Translation((sx * 0.225, 0.0, 1.550))
         @ Matrix.Rotation(math.radians(sx * 10), 4, "Y"))
    box = []
    for yy in (-0.078, -0.066, 0.070, 0.082):
        for xx in (-0.030, 0.030):
            box.append((M @ Vector((xx, yy, 0.008)))[:])
    fs3 = []
    for k in range(3):
        for i in (0, 1):
            fs3.append((k * 4 + i, k * 4 + i + 1, (k + 1) * 4 + i + 1, (k + 1) * 4 + i))
    _ = obj_from("肩章" + str(sx), box, fs3, coat_m)
    for k in range(3):
        c = M @ Vector((0, 0.004 + k * 0.018, 0.010))
        obj_from(f"肩章杠{sx}{k}", [(-0.028, -0.003, -0.002), (0.028, -0.003, -0.002),
                                   (0.028, 0.003, -0.002), (-0.028, 0.003, -0.002),
                                   (-0.028, -0.003, 0.002), (0.028, -0.003, 0.002),
                                   (0.028, 0.003, 0.002), (-0.028, 0.003, 0.002)],
                 [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2),
                  (2, 6, 7, 3), (3, 7, 4, 0)], gold_m)
    obj_from(f"肩章星{sx}", [(M @ Vector((0, 0.064, 0.012)))[:]], [], gold_m)
    # 星用八面体近似
    c = M @ Vector((0, 0.064, 0.012))
    sv = []
    for i in range(10):
        a_ = math.pi / 2 + i * math.pi / 5
        rr = 0.016 if i % 2 == 0 else 0.007
        sv.append((c.x + rr * math.cos(a_), c.y + rr * math.sin(a_), c.z))
    sv.append((c.x, c.y, c.z + 0.005))
    obj_from(f"肩章星面{sx}", sv, [(i, (i + 1) % 10, 10) for i in range(10)], gold_m, False)

# 布景/灯/机位
plane = bpy.data.meshes.new("地")
plane.from_pydata([(-6, -6, 0), (6, -6, 0), (6, 6, 0), (-6, 6, 0)], [], [(0, 1, 2, 3)])
floor = bpy.data.objects.new("地", plane)
col.objects.link(floor)
floor.data.materials.append(emat("台面", (0.020, 0.021, 0.024), 0.45))


def light(name, loc, target, energy, size, color):
    d = bpy.data.lights.new(name, "AREA")
    d.energy = energy
    d.size = size
    d.color = color
    ob = bpy.data.objects.new(name, d)
    ob.location = loc
    col.objects.link(ob)
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


light("主光", (0.0, -4.2, 2.2), (0, 0, 1.1), 320, 4.0, (1.0, 0.96, 0.91))
light("左补", (3.0, -2.6, 1.6), (0, 0, 1.05), 65, 3.0, (0.90, 0.94, 1.0))
light("右补", (-3.0, -2.6, 1.6), (0, 0, 1.05), 55, 3.0, (1.0, 0.95, 0.92))
light("顶光", (0, -0.8, 3.8), (0, 0, 1.35), 70, 1.8, (1.0, 0.97, 0.94))
light("侧逆", (2.0, 2.8, 2.2), (0, 0, 1.25), 220, 2.0, (0.82, 0.88, 1.0))
light("红逆", (-2.3, 2.5, 1.4), (0, 0, 1.05), 110, 1.4, (1.0, 0.16, 0.20))

cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
col.objects.link(cam)
sc.camera = cam
cam.data.clip_start = 0.05

sc.render.engine = "CYCLES"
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
        sc.cycles.denoiser = "OPTIX"
        print("DEVICE", backend, [d.name for d in devs], flush=True)
        picked = True
        break
    except Exception as e:
        print("GPU", backend, e)
if not picked:
    raise SystemExit("GPU REQUIRED")
sc.cycles.samples = args.samples
sc.cycles.use_denoising = True
sc.render.image_settings.file_format = "WEBP"
sc.render.image_settings.quality = 92
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
sc.view_settings.exposure = 1.0

SHOTS = [
    ("正面", dict(loc=(0, -5.2, 1.0), target=(0, 0, 1.0), ortho=2.05, ar=0.72)),
    ("四分之三", dict(loc=(2.3, -3.4, 1.45), target=(0, 0, 1.05), lens=82, ar=0.80)),
    ("侧面", dict(loc=(5.2, 0, 1.0), target=(0, 0, 1.0), ortho=2.05, ar=0.72)),
    ("背面", dict(loc=(0, 5.2, 1.0), target=(0, 0, 1.0), ortho=2.05, ar=0.72)),
    ("胸像", dict(loc=(0.6, -1.3, 1.5), target=(0, 0, 1.42), lens=90, ar=1.0)),
]
os.makedirs(args.out, exist_ok=True)
results = {}
for name, s_ in SHOTS:
    if args.only and not any(k and k in name for k in args.only.split(",")):
        continue
    cam.location = s_["loc"]
    if s_.get("ortho"):
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = s_["ortho"]
    else:
        cam.data.type = "PERSP"
        cam.data.lens = s_["lens"]
    cam.rotation_euler = (Vector(s_["target"]) - Vector(s_["loc"])).to_track_quat(
        "-Z", "Y").to_euler()
    sc.render.resolution_x = args.res
    sc.render.resolution_y = int(args.res / s_["ar"])
    path = os.path.join(args.out, f"军礼服(2026)·元帅·资产改造·{name}.webp")
    sc.render.filepath = path
    t1 = time.time()
    bpy.ops.render.render(write_still=True)
    results[name] = round(time.time() - t1, 1)
    print("RENDER", name, results[name], flush=True)

BLEND = os.path.join(os.environ.get("TEMP", ROOT), "uniform_asset.blend")
bpy.ops.wm.save_as_mainfile(filepath=BLEND)
print("RESULT", json.dumps(results, ensure_ascii=False),
      len([o for o in bpy.data.objects if o.type == "MESH"]))
