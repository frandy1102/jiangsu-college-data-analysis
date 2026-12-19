# -*- coding: utf-8 -*-
"""
解析《普通高等学校本科专业目录（2025年）》PDF
输出:
  data/majors_moe_2025.csv        具体专业(840)
  data/major_categories_2025.csv  专业类(93)
"""
import os
import sys, os, re, csv, pdfplumber
sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
PDF = os.path.join(DATA, "moe_benke_mulu_2025.pdf")
if not os.path.exists(PDF):
    PDF = os.path.join(os.path.dirname(ROOT), "02_原始数据", "raw", os.path.basename(PDF))
SRC_URL = ("http://www.moe.gov.cn/srcsite/A08/moe_1034/s4930/202504/"
           "W020250422312780837078.pdf")

with pdfplumber.open(PDF) as pdf:
    lines = []
    for pg in pdf.pages:
        lines.extend((pg.extract_text() or "").split("\n"))

RE_MENLEI = re.compile(r"^(\d{2})\s*学科门类[:：]\s*(\S+)")
RE_ZYLEI = re.compile(r"^(\d{4})\s+(\S+?类)\s*$")
RE_ZY = re.compile(r"^(\d{6})([TK]{0,2})\s+(.+?)\s*$")

majors, cats = [], []
cur_menlei, cur_zylei = None, None

for raw in lines:
    ln = raw.strip()
    if not ln or re.match(r"^—\s*\d+\s*—$", ln):
        continue
    m = RE_MENLEI.match(ln)
    if m:
        cur_menlei = m.group(2).strip()
        continue
    m = RE_ZYLEI.match(ln)
    if m:
        cur_zylei = m.group(2).strip()
        cats.append({
            "major_category_code": m.group(1),
            "major_category": cur_zylei,
            "discipline": cur_menlei,
            "catalog_year": 2025,
            "source_url": SRC_URL,
        })
        continue
    m = RE_ZY.match(ln)
    if m and cur_menlei:
        code, suffix, rest = m.group(1), m.group(2), m.group(3)
        # 剥离学位注释
        note = ""
        nm = re.search(r"[（(]注[:：]\s*([^）)]*)[）)]", rest)
        if nm:
            note = nm.group(1).strip()
            name = rest[:nm.start()].strip()
        else:
            name = rest.strip()
        # 学位门类：有注释取注释中的门类，否则按学科门类
        deg = cur_menlei
        dm = re.search(r"可授(.+?)学士学位", note)
        if dm:
            deg = dm.group(1).replace("或", "/").strip()
        majors.append({
            "major_code": code + suffix,
            "major_name": name,
            "discipline": cur_menlei,
            "major_category": cur_zylei,
            "study_years": "",           # 目录未逐专业给出，留空待补
            "degree_category": deg,
            "is_special": "T" if "T" in suffix else "",
            "is_state_controlled": "K" if "K" in suffix else "",
            "catalog_year": 2025,
            "degree_note": note,
            "source_url": SRC_URL,
        })

p1 = os.path.join(DATA, "majors_moe_2025.csv")
with open(p1, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(majors[0].keys()))
    w.writeheader(); w.writerows(majors)

p2 = os.path.join(DATA, "major_categories_2025.csv")
with open(p2, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(cats[0].keys()))
    w.writeheader(); w.writerows(cats)

print(f"专业 {len(majors)} 条 -> {p1}")
print(f"专业类 {len(cats)} 条 -> {p2}")
from collections import Counter
print("门类分布:", dict(Counter(m["discipline"] for m in majors)))
print("\n样本:")
for m in majors[:3] + [x for x in majors if x["degree_note"]][:2]:
    print("  ", m)
print("\n专业类样本:", cats[:2])
