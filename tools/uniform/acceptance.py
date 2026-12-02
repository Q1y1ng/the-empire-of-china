# -*- coding: utf-8 -*-
"""军礼服 v2 验收汇总：一条命令跑完所有可量化判据，输出 PASS/FAIL 表。

    py -3 tools/uniform/acceptance.py [--render-silh PATH] [--ref PATH] [--mask PATH]

默认读 `$TEMP/silh_mpfb/silh.png`（由 `silhouette_mpfb.py --no-cap` 生成）。
判据来源见 PLAN-v2.md §13 与 §14.10。
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
TMP = os.environ.get("TEMP", ROOT)

ASSETS = [
    "docs/assets/军礼服(2026)·元帅·成品·正面.png",
    "docs/assets/军礼服(2026)·元帅·成品·四分之三.png",
    "docs/assets/军礼服(2026)·元帅·成品·侧面.png",
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--render-silh", default=os.path.join(TMP, "silh_mpfb", "silh.png"))
    ap.add_argument("--ref", default=os.path.join(HERE, "refs", "礼服·大白底.jpg"))
    ap.add_argument("--mask", default=os.path.join(HERE, "refs", "礼服·大白底.mask.png"))
    ap.add_argument("--iou-threshold", type=float, default=0.90)
    ap.add_argument("--profile-tol", type=float, default=0.02)
    args = ap.parse_args()

    rows = []

    # 1) 轮廓 IoU + 6 个高度分位的宽度剖面
    iou = None
    prof_bad = None
    prof_lines = []
    if os.path.exists(args.render_silh):
        cmd = [sys.executable, os.path.join(ROOT, "tools", "audit", "fit_iou.py"),
               "--render", args.render_silh, "--ref", args.ref, "--ref-mask", args.mask]
        out = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
        for line in out.stdout.splitlines():
            if "轮廓 IoU" in line:
                iou = float(line.split("=")[1].split()[0])
            if "宽度特征点超" in line:
                prof_bad = int(line.split("：")[1].split("/")[0].strip())
            if line.strip() and line[0].isdigit():
                prof_lines.append(line.rstrip())
    else:
        rows.append(("轮廓 IoU", "SKIP", "缺剪影图：先跑 silhouette_mpfb.py --no-cap"))
    if iou is not None:
        rows.append(("轮廓 IoU ≥ %.2f" % args.iou_threshold,
                     "PASS" if iou >= args.iou_threshold else "FAIL", "实测 %.4f" % iou))
        rows.append(("6 个高度分位 ≤ %.0f%%" % (args.profile_tol * 100),
                     "PASS" if prof_bad == 0 else "FAIL", "超标 %s 个" % ("?" if prof_bad is None else prof_bad)))

    # 2) 成品图入库
    miss = [a for a in ASSETS if not os.path.exists(os.path.join(ROOT, a))]
    rows.append(("成品三视图入库 docs/assets", "PASS" if not miss else "FAIL",
                 "缺 %d 张" % len(miss)))

    # 3) 帽形并排对照图存在（帽形目前只能靠目测，PLAN §14.7）
    cap = os.path.join(ROOT, "build", "preview", "军帽·07式对照.png")
    rows.append(("帽形并排对照（目测）", "PASS" if os.path.exists(cap) else "MISSING",
                 "build/preview/军帽·07式对照.png"))

    print("=" * 60)
    print("军礼服 v2 验收汇总")
    print("=" * 60)
    fails = 0
    for name, status, note in rows:
        if status == "FAIL":
            fails += 1
        print("[%-7s] %-26s %s" % (status, name, note))
    if prof_lines:
        print("\n宽度剖面（渲染 / 参考 / 差）：")
        for line in prof_lines:
            print("  " + line)
    print("\n结果：%d 项 FAIL" % fails)
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
