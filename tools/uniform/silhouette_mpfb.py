# -*- coding: utf-8 -*-
"""从 mpfb_coat.blend 出剪影（RGBA，Workbench 平光），用于 fit_iou 判定。

    blender -b "$TEMP/mpfb_coat.blend" -P tools/uniform/silhouette_mpfb.py -- --out DIR [--no-cap]

参考照（refs/礼服·大白底.jpg）不戴帽，比对必须加 `--no-cap`，否则头顶高度分位整体错位。
"""
from __future__ import annotations

import os
import sys

import bpy

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opts = {}
for i in range(0, len(argv) - 1, 2):
    opts[argv[i].lstrip("-")] = argv[i + 1]
OUT = opts.get("out", os.path.join(os.environ.get("TEMP", "."), "silh_mpfb"))
NOCAP = "--no-cap" in argv
RES = int(opts.get("res", 760))
os.makedirs(OUT, exist_ok=True)

sc = bpy.context.scene
sc.render.engine = "BLENDER_WORKBENCH"
sc.display.shading.light = "FLAT"
sc.display.shading.color_type = "SINGLE"
sc.display.shading.single_color = (1, 1, 1)
sc.render.film_transparent = True
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGBA"

for o in bpy.data.objects:
    if NOCAP and o.name.startswith("帽"):
        o.hide_render = True

cam = bpy.data.objects.get("Cam")
if cam is None:
    cam_data = bpy.data.cameras.new("Cam")
    cam = bpy.data.objects.new("Cam", cam_data)
    sc.collection.objects.link(cam)
sc.camera = cam
cam.data.type = "ORTHO"
cam.data.ortho_scale = 2.06
cam.location = (0, -6.0, 0.95)
cam.rotation_euler = (1.5708, 0, 0)
sc.render.resolution_x = RES
sc.render.resolution_y = int(RES / 0.72)
sc.render.filepath = os.path.join(OUT, "silh.png")
bpy.ops.render.render(write_still=True)
print("SILH", sc.render.filepath)
