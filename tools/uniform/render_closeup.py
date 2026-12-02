# -*- coding: utf-8 -*-
"""从已保存的场景渲染近景（头/帽、腰带、手），用于细节验收。

    blender -b "$TEMP/mpfb_coat.blend" -P tools/uniform/render_closeup.py -- --out DIR
"""
import bpy
import math
import os
import sys

from mathutils import Vector

sys.stdout.reconfigure(encoding="utf-8")
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opts = {}
for i in range(0, len(argv) - 1, 2):
    opts[argv[i].lstrip("-")] = argv[i + 1]
OUT = opts.get("out", os.path.join(os.environ["TEMP"], "closeup"))
RES = int(opts.get("res", 900))
os.makedirs(OUT, exist_ok=True)

sc = bpy.context.scene
cam = [o for o in bpy.data.objects if o.type == "CAMERA"][0]
sc.camera = cam
cam.data.type = "PERSP"
cam.data.lens = 85
sc.cycles.samples = 160
sc.render.resolution_x = RES
sc.render.resolution_y = int(RES * 1.06)


def look(loc, tgt):
    cam.location = loc
    d = (Vector(tgt) - Vector(loc)).normalized()
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


SHOTS = [
    # 头/帽的两张必须放在**眼平高度**：相机高于帽檐时帽檐会把眼睛整个挡掉（和参考照角度也不同）
    ("近景·头", (0.30, -1.05, 1.775), (0.0, 0.0, 1.760)),
    ("近景·脸", (0.05, -0.62, 1.750), (0.0, -0.01, 1.762)),
    ("近景·头侧", (0.85, -0.80, 1.780), (0.0, 0.0, 1.760)),
    ("近景·上身", (0.25, -1.80, 1.45), (0.0, 0.0, 1.33)),
    ("近景·手", (0.55, -0.75, 1.02), (0.20, -0.02, 0.95)),
]
for name, loc, tgt in SHOTS:
    look(loc, tgt)
    sc.render.filepath = os.path.join(OUT, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDER", name, flush=True)
