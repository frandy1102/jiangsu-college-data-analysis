# -*- coding: utf-8 -*-
"""
实体对齐：阳光高考专业名 -> 教育部目录专业代码
规则:
  1) 非"类"结尾: 精确匹配 majors.major_name
  2) "类"结尾:   匹配 major_categories.major_category (relation_type=major_category)
  3) 未命中:     留空并标记 unresolved，交人工/Agent 复核
输出对齐诊断，不直接写最终表。
"""
import os
import sys, os, csv, re
from collections import Counter, defaultdict
sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "interim")

majors = list(csv.DictReader(open(os.path.join(DATA, "majors_moe_2025.csv"), encoding="utf-8-sig")))
cats = list(csv.DictReader(open(os.path.join(DATA, "major_categories_2025.csv"), encoding="utf-8-sig")))
js = list(csv.DictReader(open(os.path.join(DATA, "jiangsu_majors_raw.csv"), encoding="utf-8-sig")))

by_name = defaultdict(list)
for m in majors:
    by_name[m["major_name"].strip()].append(m)
cat_by_name = {c["major_category"].strip(): c for c in cats}

print(f"目录专业 {len(majors)} / 专业类 {len(cats)} / 江苏记录 {len(js)}")
print("目录内同名专业数>1:", {k: len(v) for k, v in by_name.items() if len(v) > 1})

stat = Counter()
unmatched = Counter()
rows = []
for r in js:
    nm = r["major_name"].strip()
    rec = dict(r)
    if nm.endswith("类"):
        c = cat_by_name.get(nm)
        if c:
            rec["major_code"] = c["major_category_code"]
            rec["match_type"] = "major_category"
            rec["match_major_name"] = c["major_category"]
            stat["类-命中"] += 1
        else:
            rec["major_code"] = ""
            rec["match_type"] = "unresolved_category"
            stat["类-未命中"] += 1
            unmatched[nm] += 1
    else:
        hit = by_name.get(nm)
        if hit:
            rec["major_code"] = hit[0]["major_code"]
            rec["match_type"] = "major"
            rec["match_major_name"] = hit[0]["major_name"]
            stat["专业-命中"] += 1
            if len(hit) > 1:
                stat["专业-同名多码"] += 1
        else:
            rec["major_code"] = ""
            rec["match_type"] = "unresolved"
            stat["专业-未命中"] += 1
            unmatched[nm] += 1
    rows.append(rec)

total = len(rows)
hit = stat["类-命中"] + stat["专业-命中"]
print(f"\n匹配率: {hit}/{total} = {hit/total*100:.2f}%")
print("明细:", dict(stat))

print(f"\n未命中唯一名称 {len(unmatched)} 个，Top40（按出现次数）:")
for k, v in unmatched.most_common(40):
    print(f"   {v:>4}x  {k}")

out = os.path.join(DATA, "jiangsu_school_major_matched.csv")
with open(out, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader(); w.writerows(rows)
print("\n已保存:", out)
