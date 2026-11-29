"""MPFB2 男性人体 → 立正姿态 → 冻结为静态网格，供布料模拟与渲染。

产物：
    build/uniform_body.blend   只有 BodyPosed（静态、脚底 z=0、身高 1.856）
    build/uniform_body.glb
    build/uniform_body.json    量体（各高度层的半宽/前后深，去掉手臂）
"""
import bpy
import json
import math
import os
import sys
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(ROOT, "build")
os.makedirs(OUT, exist_ok=True)

sys.stdout.reconfigure(encoding="utf-8")

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.preferences.addon_enable(module="bl_ext.user_default.mpfb")
from bl_ext.user_default.mpfb.services.humanservice import HumanService  # noqa: E402
from bl_ext.user_default.mpfb.services.targetservice import TargetService  # noqa: E402

d = TargetService.get_default_macro_info_dict()
d.update({"gender": 1.0, "age": 0.50, "muscle": 0.82, "weight": 0.58,
          "height": 0.70, "proportions": 0.50})
d["race"] = {"asian": 0.55, "caucasian": 0.25, "african": 0.20}
h = HumanService.create_human(macro_detail_dict=d)
print("DIM0", tuple(round(x, 3) for x in h.dimensions))

bpy.ops.object.select_all(action="DESELECT")
h.select_set(True)
bpy.context.view_layer.objects.active = h
bpy.ops.mpfb.add_standard_rig()
arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]


def rot_bone(name, axis, deg, pivot=None):
    pb = arm.pose.bones[name]
    p = Vector(pivot) if pivot else pb.head.copy()
    M = (Matrix.Translation(p) @ Matrix.Rotation(math.radians(deg), 4, axis)
         @ Matrix.Translation(-p))
    pb.matrix = M @ pb.matrix
    bpy.context.view_layer.update()


# 手臂收到体侧（A 字 → 立正），再让前臂略向前
for side, sgn in (("L", 1), ("R", -1)):
    rot_bone(f"upperarm01.{side}", "Y", sgn * 39)
    rot_bone(f"upperarm02.{side}", "Y", sgn * 2)
    rot_bone(f"lowerarm01.{side}", "X", 5)
    rot_bone(f"lowerarm02.{side}", "X", 3)

# 冻结姿态
dg = bpy.context.evaluated_depsgraph_get()
he = h.evaluated_get(dg)
me = bpy.data.meshes.new_from_object(he)
body = bpy.data.objects.new("BodyPosed", me)
bpy.context.scene.collection.objects.link(body)
body.matrix_world = h.matrix_world.copy()

# 清掉原人体与骨架，只留静态体
for o in list(bpy.data.objects):
    if o is not body:
        bpy.data.objects.remove(o, do_unlink=True)

# 统一到 1.86 m
bpy.context.view_layer.update()
bb = [body.matrix_world @ Vector(c) for c in body.bound_box]
cur = max(v.z for v in bb) - min(v.z for v in bb)
s = 1.86 / cur
body.scale = (s, s, s)
bpy.ops.object.select_all(action="DESELECT")
body.select_set(True)
bpy.context.view_layer.objects.active = body
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

# 量体：只取躯干（|x|<0.24），逐层半宽与前后深
vs = [body.matrix_world @ v.co for v in me.vertices]
zmin = min(v.z for v in vs)
zmax = max(v.z for v in vs)
print("HEIGHT", round(zmax - zmin, 4))
levels = {}
for z in [round(0.05 + 0.05 * i, 2) for i in range(38)]:
    sel = [v for v in vs if abs(v.z - z) <= 0.025 and abs(v.x) < 0.24]
    if len(sel) < 8:
        continue
    levels[z] = {
        "a": round(max(abs(v.x) for v in sel), 3),
        "front": round(min(v.y for v in sel), 3),
        "back": round(max(v.y for v in sel), 3),
    }
print("LEVELS", json.dumps(levels, ensure_ascii=False)[:600])

# 场景清理
bpy.context.scene.unit_settings.system = "METRIC"
# 预览
sc = bpy.context.scene
sc.render.engine = "BLENDER_WORKBENCH"
sc.display.shading.light = "STUDIO"
sc.display.shading.color_type = "SINGLE"
sc.display.shading.show_cavity = True
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.type = "ORTHO"
cam.data.ortho_scale = 2.1
cam.location = (0, -5, 0.95)
cam.rotation_euler = (Vector((0, 0, 0.95)) - cam.location).to_track_quat("-Z", "Y").to_euler()
sc.render.resolution_x = 700
sc.render.resolution_y = 1000
sc.render.image_settings.file_format = "PNG"
sc.render.filepath = os.path.join(os.environ.get("TEMP", OUT), "uniform_body_preview.png")
bpy.ops.render.render(write_still=True)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "uniform_body.blend"))
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "uniform_body.glb"),
                          export_format="GLB", export_apply=True)
with open(os.path.join(OUT, "uniform_body.json"), "w", encoding="utf-8") as f:
    json.dump({"height": round(zmax - zmin, 4), "levels": levels}, f,
              ensure_ascii=False, indent=1)
print("RESULT", os.path.join(OUT, "uniform_body.blend"), len(me.vertices),
      len(me.polygons))
