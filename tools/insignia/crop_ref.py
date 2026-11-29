# -*- coding: utf-8 -*-
"""裁切放大参考图的关键部位，供目视核对。"""
import sys, os
import numpy as np
from PIL import Image

src = sys.argv[1]
out = sys.argv[2] if len(sys.argv) > 2 else os.environ.get("TEMP", ".")
im = Image.open(src).convert("RGB")
W, H = im.size
crops = {
    "top":    (28, 4, 130, 96),
    "center": (18, 130, 138, 300),
    "bottom": (28, 296, 130, 380),
}
for name, box in crops.items():
    c = im.crop(box)
    s = 5
    c = c.resize((c.width * s, c.height * s), Image.LANCZOS)
    p = os.path.join(out, f"ref_{name}.png")
    c.save(p)
    print(p, c.size)
