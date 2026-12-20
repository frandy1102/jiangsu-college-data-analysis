# -*- coding: utf-8 -*-
"""
按交付清单生成四张表（仅江苏省本科）。
数据来源分工：
  schools.csv      <- 教育部《全国普通高等学校名单》(hudong.moe.gov.cn)
  majors.csv       <- 教育部《普通高等学校本科专业目录（2025年）》PDF
  school_major.csv <- 阳光高考院校「专业介绍」页
  sources.csv      <- 上述原始页/文档登记
未确认字段留空，不臆造。
"""
import os
import sys, os, re, csv, json, datetime
from collections import Counter
sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "interim")
OUTD = os.path.join(ROOT, "data", "input")
os.makedirs(OUTD, exist_ok=True)
NOW = datetime.datetime.now().isoformat(timespec="seconds")

# 省级行政区划码（GB/T 2260 前两位）
PROV = {
    "11": "北京市", "12": "天津市", "13": "河北省", "14": "山西省", "15": "内蒙古自治区",
    "21": "辽宁省", "22": "吉林省", "23": "黑龙江省", "31": "上海市", "32": "江苏省",
    "33": "浙江省", "34": "安徽省", "35": "福建省", "36": "江西省", "37": "山东省",
    "41": "河南省", "42": "湖北省", "43": "湖南省", "44": "广东省", "45": "广西壮族自治区",
    "46": "海南省", "50": "重庆市", "51": "四川省", "52": "贵州省", "53": "云南省",
    "54": "西藏自治区", "61": "陕西省", "62": "甘肃省", "63": "青海省",
    "64": "宁夏回族自治区", "65": "新疆维吾尔自治区",
}

moe = json.load(open(os.path.join(DATA, "moe_school_list.json"), encoding="utf-8"))
for r in moe:
    r["省"] = PROV.get(r["学校标识码"][2:4], "")
js_bk = [r for r in moe if r["省"] == "江苏省" and r["办学层次"] == "本科"]
print(f"教育部名单全量 {len(moe)} 所，江苏 {sum(1 for r in moe if r['省']=='江苏省')} 所"
      f"（本科 {len(js_bk)}）")

# ---------- 1. schools.csv ----------
timestamps = {}
existing = os.path.join(OUTD, "schools.csv")
if os.path.isfile(existing) and not os.path.isdir(os.path.join(DATA, "raw_moe")):
    with open(existing, encoding="utf-8-sig", newline="") as old:
        timestamps = {s["moe_school_id"]:s["collected_at"] for s in csv.DictReader(old)}
schools_out = [{
    "school_name": r["学校名称"],
    "moe_school_id": r["学校标识码"],
    "province": r["省"],
    "city": r["所在地"],          # 教育部名单所在地即城市
    "level": r["办学层次"],
    "source_url": "https://hudong.moe.gov.cn/school/wcmdata/getDataIndex.jsp?listid=10000101",
    "collected_at": timestamps.get(r["学校标识码"], NOW),
} for r in js_bk]
p = os.path.join(OUTD, "schools.csv")
with open(p, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["school_name", "moe_school_id", "province", "city",
                                      "level", "source_url", "collected_at"])
    w.writeheader(); w.writerows(schools_out)
print(f"schools.csv: {len(schools_out)} 行  城市非空 {sum(1 for x in schools_out if x['city'])}")

# ---------- 2. majors.csv ----------
majors = list(csv.DictReader(open(os.path.join(DATA, "majors_moe_2025.csv"), encoding="utf-8-sig")))
majors_out = [{
    "major_code": m["major_code"], "major_name": m["major_name"],
    "discipline": m["discipline"], "major_category": m["major_category"],
    "study_years": m["study_years"], "degree_category": m["degree_category"],
    "catalog_year": m["catalog_year"], "source_url": m["source_url"],
} for m in majors]
p = os.path.join(OUTD, "majors.csv")
with open(p, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["major_code", "major_name", "discipline", "major_category",
                                      "study_years", "degree_category", "catalog_year", "source_url"])
    w.writeheader(); w.writerows(majors_out)
print(f"majors.csv: {len(majors_out)} 行  study_years 空 {sum(1 for x in majors_out if not x['study_years'])}")

# ---------- 3. school_major.csv ----------
matched = list(csv.DictReader(open(os.path.join(DATA, "jiangsu_school_major_matched.csv"), encoding="utf-8-sig")))
# 校名 -> 教育部标识码（按名称精确匹配，未命中记录并统计）
id_by_name = {r["学校名称"]: r["学校标识码"] for r in js_bk}
name_hit, name_miss = 0, Counter()
sm_out = []
seen_sm = set()
dup_removed = []
for r in matched:
    sn = r["school_name"]
    key = (sn, r["major_name"])
    if key in seen_sm:
        dup_removed.append(key)
        continue
    seen_sm.add(key)
    mid = id_by_name.get(sn)
    if mid:
        name_hit += 1
    else:
        name_miss[sn] += 1
    mt = r["match_type"]
    VOC = ("电子与信息", "装备制造", "财经商贸", "土木建筑", "文化艺术",
           "交通运输", "教育与体育", "旅游", "公共管理与服务", "能源动力与材料",
           "医药卫生", "资源环境与安全", "农林牧渔", "新闻传播", "水利",
           "公安与司法", "生物与化工", "轻工纺织", "食品药品与粮食")
    # relation_type 严格取口径三分类之一
    rel = "专业介绍（口径待核实）"
    if r["discipline"] in VOC:
        note = "疑为高职专科专业目录条目，非本科专业设置"
    elif mt == "major_category":
        note = "专业类层次(4位代码)，非具体专业"
    elif mt == "major":
        note = "专业级，专业代码已匹配《本科专业目录(2025)》"
    elif mt == "unresolved":
        note = "专业名未匹配《本科专业目录(2025)》，代码留空待核"
    else:
        note = "专业类名未匹配专业类表，代码留空待核"
    sm_out.append({
        "school_name": sn,
        "major_name": r["major_name"],
        "major_code": r["major_code"],
        "moe_school_id": mid or "",
        "data_year": "2025",
        "year_basis": "student_declared_unverified",                     # 阳光高考页面未标年份
        "relation_type": rel,
        "relation_note": note,
        "source_url": r["source_url"],
        "collected_at": r["collected_at"],
        "raw_file": f"raw/z_{r['schId']}.html.gz",
    })
p = os.path.join(OUTD, "school_major.csv")
with open(p, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["school_name", "major_name", "major_code", "moe_school_id",
                                      "data_year", "relation_type", "relation_note",
                                      "source_url", "collected_at", "raw_file", "year_basis"])
    w.writeheader(); w.writerows(sm_out)
print(f"school_major.csv: {len(sm_out)} 行")
print("  relation_type:", dict(Counter(x["relation_type"] for x in sm_out)))
print("  relation_note:", dict(Counter(x["relation_note"] for x in sm_out)))
print(f"  moe_school_id 匹配: {name_hit}/{len(sm_out)}")
print(f"  已去除重复(学校+专业): {len(dup_removed)} 条 -> {dup_removed}")
if name_miss:
    print("  未匹配到教育部名单的校名:", dict(name_miss))

print("\n输出:", OUTD)
