# -*- coding: utf-8 -*-
"""每个 STEP 之后打一遍世界坐标包围盒：把「悬空 / 坐标翻倍 / 跑原点」当场抓出来。

为什么要有这一条（2026-11-29）
-------------------------------
4 个农棚那篇的第 4 条经验：每步结束跑一段打印世界坐标 AABB 的例程，立刻发现
「墙悬空」「坐标翻倍」。这是整套方法里**最土、但最快见效**的一条——它不需要断言框架，
也不挑模型格式。宫城那堆「座椅整体浮起 0.18 m」「box() 是底锚」「台基重叠 273 m²」
全是同一类病，本来都该在构建那一秒就被看见。

用法
----
    # 读 manifest（纯 Python，0.5 s，适合每次构建后立刻跑）
    py -3 tools/audit/bbox.py --manifest build/hall_manifest.json

    # 只看关心的构件，并跟上一轮比
    py -3 tools/audit/bbox.py --manifest build/hall_manifest.json \
        --only 墙身,槛墙 --baseline "$TEMP/prev_bbox.json" --out "$TEMP/bbox.json"

    # 直接开 .blend 量（任何模型都能用，不必有 manifest）
    blender -b model.blend --factory-startup -P tools/audit/bbox.py -- --only 墙身

会报什么
--------
- 整体 AABB 与前缀分组（一眼看尺度有没有翻倍）
- 筛选到的构件逐个：尺寸 / 中心 / 最低点
- 三类硬毛病：堆在原点、零尺寸、相对基线漂移超过容差
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

try:
    import bpy                      # noqa: F401  （Blender 内运行）
    HAS_BPY = True
except Exception:
    HAS_BPY = False


# ------------------------------------------------------------------ 取数
def items_from_manifest(path: str):
    with open(path, encoding="utf-8") as fh:
        doc = json.load(fh)
    raw = doc.get("items")
    if raw is None:
        raw = []
        for o in doc.get("objects", []):
            bb = o.get("bbox") or {}
            raw.append({"name": o.get("name"), "group": o.get("group"),
                        "min": bb.get("min"), "max": bb.get("max"),
                        "tris": o.get("tris")})
    out = []
    for o in raw:
        if not o.get("name") or not o.get("min") or not o.get("max"):
            continue
        out.append({"name": o["name"], "group": o.get("group") or o["name"].split("·")[0],
                    "min": [float(v) for v in o["min"]],
                    "max": [float(v) for v in o["max"]],
                    "tris": int(o.get("tris") or 0)})
    return out


def items_from_blend():
    from mathutils import Vector
    out = []
    for ob in bpy.context.scene.objects:
        if ob.type != "MESH" or not ob.data.vertices:
            continue
        cs = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
        xs = [c.x for c in cs]
        ys = [c.y for c in cs]
        zs = [c.z for c in cs]
        out.append({"name": ob.name, "group": ob.name.split("·")[0],
                    "min": [min(xs), min(ys), min(zs)],
                    "max": [max(xs), max(ys), max(zs)],
                    "tris": len(ob.data.loop_triangles) if ob.data.loop_triangles else 0})
    return out


# ------------------------------------------------------------------ 计算
def size(it):
    return [it["max"][i] - it["min"][i] for i in range(3)]


def center(it):
    return [(it["max"][i] + it["min"][i]) / 2.0 for i in range(3)]


def union(items):
    if not items:
        return None
    lo = [min(it["min"][i] for it in items) for i in range(3)]
    hi = [max(it["max"][i] for it in items) for i in range(3)]
    return lo, hi


def fmt_box(lo, hi):
    return (f"x[{lo[0]:>9.3f},{hi[0]:>9.3f}] "
            f"y[{lo[1]:>9.3f},{hi[1]:>9.3f}] "
            f"z[{lo[2]:>9.3f},{hi[2]:>9.3f}]  "
            f"尺寸 {hi[0]-lo[0]:.2f}×{hi[1]-lo[1]:.2f}×{hi[2]-lo[2]:.2f}")


def anomalies(items):
    """三类硬毛病。返回 [(级别, 名字, 说明)]。

    注意别把「平面」当错误：地面、幕墙、圆盘本来就有一个分量为 0，
    只有**两个以上**分量都退化才是真错（点/线状坍塌）。
    """
    out = []
    near_origin = 0
    for it in items:
        lo, hi = it["min"], it["max"]
        s = size(it)
        c = center(it)
        if sum(1 for v in s if v < 1e-6) >= 2:
            out.append(("零尺寸", it["name"], f"尺寸 {s[0]:.4f}×{s[1]:.4f}×{s[2]:.4f}"))
        if any(math.isnan(v) or math.isinf(v) for v in (*lo, *hi)):
            out.append(("非法坐标", it["name"], "含 NaN/Inf"))
        if all(abs(v) < 5.0 for v in c):
            near_origin += 1
    # 单个小构件在原点附近是正常的；成片堆在原点才是「忘了套世界变换」
    if near_origin >= 5 and near_origin > len(items) * 0.2:
        out.append(("堆在原点", f"{near_origin} 个物体",
                    f"占总数的 {near_origin / len(items) * 100:.0f}%，"
                    f"检查是不是漏了 matrix_world"))
    return out


def drift(items, base_path: str, tol: float):
    with open(base_path, encoding="utf-8") as fh:
        base = {o["name"]: o for o in json.load(fh).get("items", [])}
    cur = {it["name"]: it for it in items}
    added = [n for n in cur if n not in base]
    removed = [n for n in base if n not in cur]
    moved = []
    for n, it in cur.items():
        b = base.get(n)
        if not b:
            continue
        d = max(abs(a - c) for a, c in zip(it["min"] + it["max"], b["min"] + b["max"]))
        if d > tol:
            moved.append((n, d, it, b))
    return added, removed, moved


# ------------------------------------------------------------------ 主流程
def main() -> int:
    # Blender 用 `-- 参数` 传参；普通 Python 直接吃 sys.argv[1:]
    argv = sys.argv[1:]
    if "--" in sys.argv:
        argv = sys.argv[sys.argv.index("--") + 1:]
    ap = argparse.ArgumentParser(description="STEP 之后打包围盒：抓悬空/翻倍/跑原点")
    ap.add_argument("--manifest", default="", help="build/*.json；不给则从当前 .blend 取")
    ap.add_argument("--only", default="", help="只看名字含这些子串的（逗号分隔）")
    ap.add_argument("--baseline", default="", help="上一轮的 bbox.json，用来报漂移")
    ap.add_argument("--out", default="", help="把本轮结果写成 json（下次当 baseline）")
    ap.add_argument("--tol", type=float, default=0.02, help="漂移容差（m，默认 2 cm）")
    ap.add_argument("--top", type=int, default=12, help="分组表显示前几组")
    args = ap.parse_args(argv)

    if args.manifest:
        items = items_from_manifest(args.manifest)
        src = f"manifest: {args.manifest}"
    elif HAS_BPY:
        items = items_from_blend()
        src = f"blend: {bpy.data.filepath or '(未保存)'}"
    else:
        print("没给 --manifest，也不在 Blender 里。二选一：\n"
              "  py -3 tools/audit/bbox.py --manifest build/hall_manifest.json\n"
              "  blender -b x.blend -P tools/audit/bbox.py --",
              file=sys.stderr)
        return 2

    print(f"数据源     {src}")
    print(f"物体数     {len(items)}")
    u = union(items)
    if u:
        print(f"整体 AABB  {fmt_box(*u)}")

    # 分组
    groups = {}
    for it in items:
        g = groups.setdefault(it["group"], [])
        g.append(it)
    rows = []
    for g, its in groups.items():
        lo, hi = union(its)
        rows.append((len(its), g, lo, hi))
    rows.sort(key=lambda r: -(r[3][2] - r[2][2]))
    print(f"\n按前缀分组（{len(groups)} 组，按高度排序，前 {min(args.top, len(rows))}）：")
    print(f"{'物体':>5}  {'组':<28}  Z 范围")
    print("-" * 100)
    for n, g, lo, hi in rows[:args.top]:
        print(f"{n:>5}  {g:<28}  {lo[2]:>9.3f} … {hi[2]:>9.3f}   (高 {hi[2]-lo[2]:.2f})")
    if len(rows) > args.top:
        print(f"…还有 {len(rows) - args.top} 组")

    # 明细
    if args.only:
        keys = [k.strip() for k in args.only.split(",") if k.strip()]
        sel = [it for it in items if any(k in it["name"] for k in keys)]
        print(f"\n筛选「{args.only}」命中 {len(sel)} 个：")
        print(f"{'构件':<44} {'尺寸 x×y×z':>24}  {'中心 x,y':>18} {'最低 z':>9}")
        print("-" * 104)
        for it in sorted(sel, key=lambda o: (o["min"][2], o["name"]))[:60]:
            s, c = size(it), center(it)
            print(f"{it['name'][:44]:<44} {s[0]:>7.2f}×{s[1]:>6.2f}×{s[2]:>6.2f}  "
                  f"{c[0]:>8.2f},{c[1]:>7.2f} {it['min'][2]:>9.3f}")
        if len(sel) > 60:
            print(f"…还有 {len(sel) - 60} 个（--only 收窄）")

    # 异常
    bad = anomalies(items)
    print(f"\n硬毛病     {len(bad)} 条")
    for lvl, name, msg in bad[:20]:
        print(f"  [{lvl}] {name[:48]:<48} {msg}")
    if len(bad) > 20:
        print(f"  …还有 {len(bad) - 20} 条")

    # 漂移
    code = 0
    if args.baseline and os.path.exists(args.baseline):
        added, removed, moved = drift(items, args.baseline, args.tol)
        print(f"\n相对基线  +{len(added)}  −{len(removed)}  ~{len(moved)}（容差 {args.tol} m）")
        for n in added[:8]:
            print(f"  [+] {n[:70]}")
        for n in removed[:8]:
            print(f"  [-] {n[:70]}")
        for n, d, it, b in sorted(moved, key=lambda r: -r[1])[:10]:
            print(f"  [~] {n[:52]:<52} 漂移 {d:.3f} m")
        if added or removed or moved:
            code = 1

    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)) or ".", exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump({"source": src, "items": items}, fh, ensure_ascii=False)
        print(f"\n已写       {args.out}")

    return code


if __name__ == "__main__":
    sys.exit(main())
