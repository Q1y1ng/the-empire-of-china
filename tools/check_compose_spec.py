#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""规格文件（docs/compose/spec/*.md）的前置信息校验。

《设定集·缺口复查(2026-11)》P2-6 与《设定一致性审计报告(2026-11-29)》§二#6 均点名：
`docs/compose/spec` 的前置信息（YAML front-matter）此前**没有任何脚本校验**，
`tools/` 下 33 个脚本无一实现。「未查证」不等于没问题——本脚本把格式变成可跑的判据。

用法：
    py -3 tools/check_compose_spec.py            # 校验并打印逐项结果
    py -3 tools/check_compose_spec.py --quiet    # 只打印汇总，供体检脚本调用

判据（任何一条不满足即算失败，退出码 1）：
  1. 文件以 `---` 开头，且前置信息块能闭合；
  2. 必填字段 `feature`／`status`／`updated`／`branch`／`commits` 齐备且非空；
  3. `feature` 与文件名（去 .md）一致；
  4. `status` 取值在 STATUSES 内；
  5. `updated` 形如 YYYY-MM-DD，且能被 date 解析；
  6. `commits` 形如 `abc1234` 或 `abc1234..def5678`（7—40 位十六进制）；
  7. 正文须有 `# ` 一级标题、`## Report` 小节，以及至少一个 `## [S<n>]` 小节。
"""
from __future__ import annotations

import argparse
import datetime
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC_DIR = ROOT / "docs" / "compose" / "spec"
REQUIRED = ("feature", "status", "updated", "branch", "commits")
STATUSES = {"draft", "in-progress", "delivered", "superseded", "abandoned"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
COMMIT_RE = re.compile(r"^[0-9a-f]{7,40}(\.\.[0-9a-f]{7,40})?$", re.I)
SHA_HEAD = re.compile(r"^[0-9a-f]{7,40}$", re.I)


def parse_front(text: str) -> tuple[dict[str, str], str]:
    if not text.startswith("---"):
        raise ValueError("缺少前置信息块（--- 开头）")
    end = text.find("\n---", 3)
    if end < 0:
        raise ValueError("前置信息块未闭合")
    front = text[3:end]
    body = text[end + 4 :]
    meta: dict[str, str] = {}
    for raw in front.split("\n"):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        key, sep, val = line.partition(":")
        if not sep:
            raise ValueError(f"前置信息行缺冒号：{line[:40]}")
        meta[key.strip()] = val.split("#")[0].strip()
    return meta, body


def check_file(path: Path) -> tuple[list[str], list[str]]:
    fails: list[str] = []
    notes: list[str] = []
    try:
        meta, body = parse_front(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        return [str(exc)], notes

    for key in REQUIRED:
        if not meta.get(key):
            fails.append(f"缺字段 {key}")
    if meta.get("feature") and meta["feature"] != path.stem:
        fails.append(f"feature({meta['feature']}) 与文件名不符")
    if (status := meta.get("status")) and status not in STATUSES:
        fails.append(f"status 非法：{status}（应为 {'/'.join(sorted(STATUSES))}）")
    if (updated := meta.get("updated")) and updated:
        if not DATE_RE.match(updated):
            fails.append(f"updated 格式非 YYYY-MM-DD：{updated}")
        else:
            try:
                datetime.date.fromisoformat(updated)
            except ValueError:
                fails.append(f"updated 不是合法日期：{updated}")
    if (commits := meta.get("commits")) and commits:
        if not COMMIT_RE.match(commits):
            fails.append(f"commits 不是 7—40 位短哈希或 a..b 区间：{commits}")
        else:
            for part in commits.split(".."):
                if not SHA_HEAD.match(part):
                    fails.append(f"commits 段非法：{part}")

    heads = [ln for ln in body.split("\n") if ln.startswith("# ")]
    if not heads:
        fails.append("正文缺一级标题（# ）")
    if "## Report" not in body:
        fails.append("正文缺 `## Report` 小节")
    if not re.search(r"^## \[S\d+\]", body, re.M):
        fails.append("正文缺 `## [S<n>]` 设计小节")

    words = len(re.sub(r"\s", "", body))
    if words < 800:
        notes.append(f"正文仅 {words} 字（方案文档宜 ≥800）")
    return fails, notes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quiet", action="store_true", help="只打印汇总")
    args = ap.parse_args()

    files = sorted(SPEC_DIR.glob("*.md"))
    if not files:
        print(f"[失败] 找不到规格文件目录：{SPEC_DIR}")
        return 1

    total_fail = 0
    for p in files:
        fails, notes = check_file(p)
        if fails:
            total_fail += 1
            print(f"[失败] {p.name}")
            for msg in fails:
                print(f"    - {msg}")
        elif not args.quiet:
            extra = ("；" + "；".join(notes)) if notes else ""
            print(f"[通过] {p.name}{extra}")

    print(f"\n共 {len(files)} 份规格文件：通过 {len(files) - total_fail}，失败 {total_fail}")
    return 1 if total_fail else 0


if __name__ == "__main__":
    sys.exit(main())
