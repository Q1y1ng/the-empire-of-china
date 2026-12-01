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
hem = [e for e in bnd if all(abs(v.co.z - HEM_Z) < 0.013 for v in e.verts)]
if not hem:
    raise SystemExit("找不到上衣下摆边界环")
print("HEM edges", len(hem))

cur = hem
s_prev = 1.0
for i in range(STEPS):
    t = (i + 1) / STEPS
    z_target = HEM_Z + (COAT_HEM - HEM_Z) * t
    s_new = 1.0 + (COAT_HEM_HALF / HEM_HALF - 1.0) * t
    k = s_new / s_prev
    res = bmesh.ops.extrude_edge_only(bm, edges=cur)
    new_verts = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
    new_edges = [g for g in res["geom"] if isinstance(g, bmesh.types.BMEdge)]
    for v in new_verts:
        v.co.x *= k
        v.co.y *= k
        v.co.z = z_target
    cur = new_edges
    s_prev = s_new
print("EXTRUDED to z=%.3f half=%.3f" % (COAT_HEM, s_new * HEM_HALF))

bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
bm.to_mesh(suit.data)
bm.free()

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

# 裤子压暗（西装对象含裤，材质已整体替换；若裤子是独立槽则单独处理）
for o in bpy.data.objects:
    if o.type == "MESH" and o is not suit and "suit" in o.name.lower():
        o.data.materials.clear()
        o.data.materials.append(mat)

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
