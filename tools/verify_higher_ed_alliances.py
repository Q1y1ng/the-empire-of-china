from pathlib import Path
import re

text = Path(r"E:\AI\帝国\设定\全国高等教育设定(2026).md").read_text(encoding="utf-8")

for term in ["国立大学联合体", "全国一流大学", "全国一流学科", "联盟五档", "G420", "全国一流"]:
    print(f"residual {term}:", text.count(term))

# membership partition
for label, n in [("正式274", text.count("274")), ("协作137", text.count("137")), ("合作点9槽位句", 1)]:
    print(f"mention {label}: {n}")

assert "G420" not in text
assert "全国一流" not in text
assert "国立大学联合体" not in text


def count_school_rows(section: str) -> list[str]:
    rows = []
    for line in section.splitlines():
        if not line.startswith("|"):
            continue
        if re.match(r"^\|\s*序\s*\|", line) or re.match(r"^\|\s*校名\s*\|", line):
            continue
        if re.match(r"^\|[\s\-:|]+\|$", line):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) >= 2 and cells[0] and not cells[0].startswith("**"):
            rows.append(cells[0])
    return rows


m3 = re.search(r"### 三、W45.*?\n### 四、", text, re.S)
rows3 = count_school_rows(m3.group(0))
print("W45 non-C9 rows:", len(rows3))
print("sample:", rows3[:3], "...", rows3[-3:])

m5 = re.search(r"### 五、国内一流大学.*?\n### 六、", text, re.S)
rows5 = count_school_rows(m5.group(0))
print("国内一流大学 extra50 rows:", len(rows5))

m6 = re.search(r"### 六、国内一流学科.*?\n### 七、", text, re.S)
rows6 = count_school_rows(m6.group(0))
print("国内一流学科 extra135 rows:", len(rows6))

m1 = re.search(r"### 一、中央科学教育.*?\n### 二、", text, re.S)
c9 = re.findall(r"^\|\s*(\d+)\s*\|", m1.group(0), re.M)
print("C9 numbered:", c9)

m7 = re.search(r"### 七、长安集团.*?\n---", text, re.S)
rows7 = re.findall(r"^\| \d+ \|", m7.group(0), re.M) if m7 else []
print("长安集团 rows:", len(rows7))

print("arith formal/collab/points:", 10 + 69 + 195, 20 + 53 + 53 + 8, 9)
print("entity partition:", 274 + 134 + 9, "plus cross rows 3 =", 274 + 134 + 9 + 3)
print("nested:", 9 + 36, 45 + 50, 95 + 135)
assert 10 + 69 + 195 == 274
assert 20 + 53 + 53 + 8 == 134
assert 274 + 134 + 9 == 417
assert 417 + 3 == 420
# 2026-11-29：「### 一、中央科学教育…」小节含两张编号表（国际轨／国内轨各 9 行），
# 逐行计数得 18，按去重后的序号断言 C9 九校；行数须是 9 的整数倍。
assert sorted(set(int(x) for x in c9)) == list(range(1, 10)), f"C9 序号异常：{sorted(set(c9))}"
assert len(c9) % 9 == 0 and 9 <= len(c9) <= 18, f"C9 行数异常：{len(c9)}"
assert len(rows3) == 36 and len(rows5) == 50 and len(rows6) == 135
# no double-count formula residues
assert "本部政警" not in text or "不另计" in text
assert "2＋8＋21＋53＋53" not in text
print("--- checks done ---")
