# -*- coding: utf-8 -*-
"""从全国院校主表筛出江苏省院校，统计层次分布。"""
import os
import sys, csv, json
from collections import Counter
sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "interim")
rows = list(csv.DictReader(open(os.path.join(DATA, "schools.csv"), encoding="utf-8-sig")))
js = [r for r in rows if r["所在地"] == "江苏"]
print("全国院校:", len(rows))
print("江苏院校:", len(js))
print("层次分布:", dict(Counter(r["层次"] for r in js)))
bk = [r for r in js if r["层次"] == "本科"]
print("江苏本科:", len(bk))
print("院校代码范围:", min(r["院校代码"] for r in js), "-", max(r["院校代码"] for r in js))
print("\n前 12 条:")
for r in js[:12]:
    print("  ", r["院校代码"], r["校名"], "|", r["主管部门"], "|", r["层次"], "| schId=", r["schId"])

json.dump(js, open(os.path.join(DATA, "jiangsu_schools.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("\n已存 jiangsu_schools.json")
