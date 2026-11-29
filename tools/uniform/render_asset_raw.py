"""只渲染改黑后的资产本体（不套头/帽/腰带），验证大衣质感。"""
import bpy
import math
import os
import sys
from mathutils import Matrix, Vector

sys.stdout.reconfigure(encoding="utf-8")
ROOT = r"E:/AI/帝国"
REF = os.path.join(ROOT, "refs", "models", "german-great-coat")

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=os.path.join(REF, "source",
                                                "German great coat uniform.glb"))
for name in ("Icosphere", "Shovel_1.smd", "Shovel_2.smd"):
    o = bpy.data.objects.get(name)
    if o:
        bpy.data.objects.remove(o, do_unlink=True)

arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
bpy.context.view_layer.update()
pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
mn = Vector((min(p[i] for p in pts) for i in range(3)))
mx = Vector((max(p[i] for p in pts) for i in range(3)))
s = 1.86 / (mx.z - mn.z)
arm.scale = (s, s, s)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.select_all(action="DESELECT")
arm.select_set(True)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
for o in meshes:
    o.select_set(True)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
bpy.context.view_layer.update()
pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
mn = Vector((min(p[i] for p in pts) for i in range(3)))
dz = -mn.z
for o in [arm] + meshes:
    o.location.z += dz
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

# 呢料化：平滑着色、降法线、拉高粗糙度
for o in meshes:
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.shade_smooth()
for m in bpy.data.materials:
    if not m.use_nodes:
        continue
    for n in m.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            n.inputs["Roughness"].default_value = 0.88
            try:
                n.inputs["Specular IOR Level"].default_value = 0.18
            except KeyError:
                pass
        if n.type == "NORMAL_MAP":
            n.inputs["Strength"].default_value = 0.22

# 世界与地面
world = bpy.data.worlds.new("W")
sc.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.045, 0.047, 0.052, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 1.0
me = bpy.data.meshes.new("地")
me.from_pydata([(-8, -8, 0), (8, -8, 0), (8, 8, 0), (-8, 8, 0)], [], [(0, 1, 2, 3)])
fl = bpy.data.objects.new("地", me)
sc.collection.objects.link(fl)
fmat = bpy.data.materials.new("地灰")
fmat.use_nodes = True
fmat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.05, 0.052, 0.056, 1)
fmat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.5
fl.data.materials.append(fmat)


def light(name, loc, target, energy, size, color):
    d = bpy.data.lights.new(name, "AREA")
    d.energy = energy
    d.size = size
    d.color = color
    ob = bpy.data.objects.new(name, d)
    ob.location = loc
    sc.collection.objects.link(ob)
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


light("key", (1.8, -3.2, 2.6), (0, 0, 1.1), 500, 3.0, (1.0, 0.96, 0.91))
light("fill", (-2.4, -2.2, 1.3), (0, 0, 1.0), 220, 3.0, (0.9, 0.94, 1.0))
light("rim", (-1.6, 2.8, 2.4), (0, 0, 1.2), 420, 2.0, (0.85, 0.9, 1.0))

cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.lens = 85
cam.location = (1.9, -4.6, 1.55)
cam.rotation_euler = (Vector((0, 0, 1.05)) - cam.location).to_track_quat("-Z", "Y").to_euler()

sc.render.engine = "CYCLES"
pre = bpy.context.preferences.addons["cycles"].preferences
pre.compute_device_type = "OPTIX"
pre.get_devices()
for d in pre.devices:
    d.use = d.type == "OPTIX"
sc.cycles.device = "GPU"
sc.cycles.denoiser = "OPTIX"
print("DEVICE GPU", [d.name for d in pre.devices if d.type == "OPTIX"])
sc.cycles.samples = 64
sc.cycles.use_denoising = True
sc.render.resolution_x = 1200
sc.render.resolution_y = 1500
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
sc.view_settings.exposure = 1.4
sc.render.image_settings.file_format = "WEBP"
sc.render.image_settings.quality = 92
sc.render.filepath = r"E:/AI/帝国/docs/assets/军礼服(2026)·元帅·资产改造·初稿.webp"
bpy.ops.render.render(write_still=True)
print("RESULT ok")
