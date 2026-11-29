"""把下载模型的灰呢贴图转成玄黑（保留布纹与红滚边），手套转白。

输入：refs/models/german-great-coat/textures/*_cs_*.png
输出：refs/models/german-great-coat/textures_black/*.png
"""
import os
import sys
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")
SRC = r"E:/AI/帝国/refs/models/german-great-coat/textures"
DST = r"E:/AI/帝国/refs/models/german-great-coat/textures_black"
os.makedirs(DST, exist_ok=True)

XL = r"C:/Users/s3431/AppData/Local/Temp/coat_black"


def convert(name, mode):
    im = Image.open(os.path.join(SRC, name)).convert("RGB")
    w, h = im.size
    src = im.load()
    out = Image.new("RGB", (w, h))
    dst = out.load()
    for y in range(h):
        for x in range(w):
            r, g, b = src[x, y]
            lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
            if mode == "glove":
                v = 0.55 + 0.55 * lum
                dst[x, y] = (min(255, int(236 * v)), min(255, int(231 * v)),
                             min(255, int(218 * v)))
                continue
            red = r > 92 and g < 0.55 * r and b < 0.55 * r
            leather = (r > g * 1.05 and g >= b and r > 26)
            if red:
                v = 0.55 + 0.55 * lum
                dst[x, y] = (min(255, int(196 * v)), min(255, int(18 * v)),
                             min(255, int(44 * v)))
            elif leather:
                v = 0.45 + 0.85 * lum
                dst[x, y] = (min(255, int(9 * v)), min(255, int(8 * v)),
                             min(255, int(7 * v)))
            else:
                v = 0.45 + 0.95 * lum
                dst[x, y] = (min(255, int(30 * v)), min(255, int(32 * v)),
                             min(255, int(40 * v)))
    dst_path = os.path.join(DST, name.replace("_cs_", "_black_"))
    out.save(dst_path)
    print("OUT", dst_path, out.size)


convert("t_ger_scout_torso_cs_8.png", "cloth")
convert("t_ger_base_legs_cs_4.png", "cloth")
convert("t_ger_base_extras_cs_6.png", "cloth")
convert("t_gloves1p_01_cs_1.png", "glove")
print("OK")
