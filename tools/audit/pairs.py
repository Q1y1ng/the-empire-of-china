# -*- coding: utf-8 -*-
"""成对常量契约：把「540 处缝」收敛成「5 条可裁决的声明」。

为什么要有这一层（2026-11-29）
--------------------------------
宫城精模第六十五~六十七轮连着三轮回退，都是同一个病：**在症状层逐个调常数**。
角梁抬 4 cm → 接缝 2437 涨到 2717；再改截面 → 还是 2717。根因不是数字，
是「槛墙的 gap」和「墙身内收 0.70」**两个独立常量各算各的，谁也不知道对方让了多少**。
把每一个缝都调到 0，必然撞墙——约束互相牵制。

病根的正确写法是**接口契约**（assume/guarantee）：声明「A 与 B 应当成什么关系」，
让检查去验关系，而不是每次事后量一遍缝宽。540 处里真正需要裁决的是 5 类常量。

用法
----
    # ① 学现状：从包围盒数据里自动归纳「哪几类构件在什么轴上相邻多少」
    py -3 tools/audit/pairs.py --learn

    # ② 把要守住的那几条抄进契约表，填 target
    #    tools/audit/contracts/palace_pairs.json

    # ③ 验：每条契约下所有实例都必须落在 target±tol
    py -3 tools/audit/pairs.py --contract tools/audit/contracts/palace_pairs.json

数据源：`$TEMP/palace_massing/bounds.csv`（由 `tools/palace/dump_bounds.py` 导出，
34,004 行 / 3 MB；没有就先跑一次 dump）。

口径
----
- gap > 0 = 两块之间有空档（缝），gap < 0 = 相互咬入，gap ≈ 0 = 贴面。
- 只统计「另两轴重叠 ≥ 0.4 m」的对——两片墙只是路过不算相邻。
- 实例编号（E0/E12/±1/3…）在归纳时归一掉，才能把同一类构造聚到一起。

退出码：0 全过；1 有契约被破坏；2 输入/数据问题。
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import statistics
import sys
from collections import defaultdict

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

CELL = 20.0          # 分桶边长（m）
OVER = 0.40          # 另两轴至少重叠这么多才算「相邻」
GAP_LO, GAP_HI = 0.005, 0.200   # 只关心 0.5–20 cm 的缝
DEFAULT_CSV = os.path.join(os.environ.get("TEMP", "."),
                           "palace_massing", "bounds.csv")

_INST = re.compile(r"^(?:[A-Za-z]{0,2}\d+|[ENSW]{1,2}\d*)$")


def norm_name(n: str, suffix: int = 0) -> str:
    """去掉实例编号；`suffix>0` 时只保留末 N 段（丢掉建筑名前缀）。

    `角楼·楼·E0·槛墙·E` → 去编号 `角楼·楼·槛墙·E` → `--suffix 2` → `槛墙·E`

    suffix 是复现「540 处拆成 5 类」的关键：不带它，每个殿宇各算一类（5,372 类）；
    带上它，`墙身 × 槛墙` 会跨十几座殿合并成一类，一眼看出是同一个构造常量。
    """
    parts = []
    for p in n.split("·"):
        if _INST.match(p) and not re.search(r"[^\x00-\x7f]", p):
            continue
        parts.append(p)
    if suffix > 0:
        parts = parts[-suffix:]
    return "·".join(parts)


def load(csv_path: str, suffix: int = 0):
    if not os.path.exists(csv_path):
        print(f"找不到 {csv_path}\n先跑：py -3 tools/palace/dump_bounds.py", file=sys.stderr)
        return None
    objs = []
    with open(csv_path, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            try:
                objs.append({
                    "name": r["name"], "norm": norm_name(r["name"], suffix),
                    "x0": float(r["x0"]), "x1": float(r["x1"]),
                    "y0": float(r["y0"]), "y1": float(r["y1"]),
                    "z0": float(r["z0"]), "z1": float(r["z1"]),
                })
            except (KeyError, ValueError):
                continue
    return objs


def pairs_of(objs):
    """返回 [(gap, axis, a, b)]，只保留相邻 0.5–20 cm 且另两轴重叠够大的对。"""
    grid = defaultdict(list)
    for i, o in enumerate(objs):
        for ix in range(int(o["x0"] // CELL), int(o["x1"] // CELL) + 1):
            for iy in range(int(o["y0"] // CELL), int(o["y1"] // CELL) + 1):
                grid[(ix, iy)].append(i)

    out, seen = [], set()
    for ids in grid.values():
        if len(ids) < 2:
            continue
        for ii in range(len(ids)):
            for jj in range(ii + 1, len(ids)):
                a_i, b_i = ids[ii], ids[jj]
                key = (a_i, b_i) if a_i < b_i else (b_i, a_i)
                if key in seen:
                    continue
                seen.add(key)
                a, b = objs[key[0]], objs[key[1]]
                for ax in ("x", "y", "z"):
                    u, v = {"x": ("y", "z"), "y": ("x", "z"), "z": ("x", "y")}[ax]
                    ou = min(a[u + "1"], b[u + "1"]) - max(a[u + "0"], b[u + "0"])
                    ov = min(a[v + "1"], b[v + "1"]) - max(a[v + "0"], b[v + "0"])
                    if ou < OVER or ov < OVER:
                        continue
                    g = max(a[ax + "0"] - b[ax + "1"], b[ax + "0"] - a[ax + "1"])
                    if GAP_LO <= g <= GAP_HI:
                        out.append((round(g, 4), ax, a, b))
                        break
    return out


def learn(objs, top: int = 25):
    ps = pairs_of(objs)
    bucket = defaultdict(list)
    for g, ax, a, b in ps:
        k = (a["norm"], b["norm"], ax) if a["norm"] <= b["norm"] else (b["norm"], a["norm"], ax)
        bucket[k].append((g, a["name"], b["name"]))
    ranked = sorted(bucket.items(), key=lambda kv: -len(kv[1]))

    print(f"相邻 0.5–20 cm 的对：{len(ps)} 处，归并为 {len(bucket)} 类")
    print(f"{'对数':>5}  {'轴':<2} {'左侧构件':<34} {'右侧构件':<34} {'间距 min/中位/max'}")
    print("-" * 118)
    for (na, nb, ax), items in ranked[:top]:
        gs = [g for g, _, _ in items]
        print(f"{len(items):>5}  {ax:<2} {na:<34} {nb:<34} "
              f"{min(gs):6.3f} / {statistics.median(gs):6.3f} / {max(gs):6.3f}")
    if len(ranked) > top:
        print(f"…还有 {len(ranked) - top} 类（--top 调大）")
    return bucket


def verify(objs, contract_path: str) -> int:
    with open(contract_path, encoding="utf-8") as fh:
        doc = json.load(fh)
    items = doc.get("items", [])
    if not items:
        print("契约表是空的", file=sys.stderr)
        return 2

    ps = pairs_of(objs)
    idx = defaultdict(list)
    for g, ax, a, b in ps:
        for (x, y) in ((a, b), (b, a)):
            idx[(x["norm"], y["norm"], ax)].append((g, x["name"], y["name"]))

    bad = 0
    print(f"{'契约':<7} {'状态':<7} {'对数':>5} {'基准':>8} {'实测 min/max':>18}  判定  说明")
    print("-" * 116)
    for it in items:
        a, b, ax = it["a"], it["b"], it.get("axis", "x")
        status = it.get("status", "target")
        base = float(it["target"])
        tol = float(it.get("tol", 0.01))
        rows = idx.get((a, b, ax), [])
        if not rows:
            print(f"{it.get('id','?'):<7} {status:<7} {0:>5} {base:>8.3f} {'—':>18}  SKIP  "
                  f"没有配对实例（名字改了？用 --learn --suffix 2 重查）")
            continue
        gs = [g for g, _, _ in rows]
        if status == "report":
            verdict, ok = "INFO", True
        else:
            ok = max(abs(g - base) for g in gs) <= tol
            verdict = "PASS" if ok else "FAIL"
        if not ok:
            bad += 1
        worst = max(rows, key=lambda r: abs(r[0] - base))
        print(f"{it.get('id','?'):<7} {status:<7} {len(gs):>5} {base:>8.3f} "
              f"{min(gs):>8.3f}/{max(gs):>8.3f}  {verdict}  "
              f"最差 {worst[0]:.3f}（±{tol}，{worst[1]} × {worst[2]}）")
    print("-" * 116)
    print(f"{len(items)} 条契约，{bad} 条被破坏")
    if bad:
        print("提醒：改 target 类的常量时，先看 guard 类有没有跟着变——角梁那两轮就是改 A 拆 B。")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="成对常量契约：学现状 / 验契约")
    ap.add_argument("--csv", default=DEFAULT_CSV)
    ap.add_argument("--learn", action="store_true", help="归纳现状，输出候选分类")
    ap.add_argument("--contract", default="", help="契约表 json，逐条验证")
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--suffix", type=int, default=0,
                    help="只保留名字末 N 段（丢掉建筑名前缀）。"
                         "复现「540 处 → 5 类」用 --suffix 2")
    args = ap.parse_args()

    # 契约表自带 suffix 时以它为准（否则名字对不上，会全部 SKIP）
    suffix = args.suffix
    if args.contract and os.path.exists(args.contract):
        with open(args.contract, encoding="utf-8") as fh:
            suffix = json.load(fh).get("suffix", suffix)
    objs = load(args.csv, suffix)
    if objs is None:
        return 2
    print(f"读取 {len(objs)} 个物体：{args.csv}")

    if args.contract:
        return verify(objs, args.contract)
    if args.learn:
        learn(objs, args.top)
        return 0
    print("要么 --learn（学现状），要么 --contract（验契约）", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
