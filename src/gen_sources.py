# -*- coding: utf-8 -*-
"""生成 sources.csv，并把原始文件复制到 data/raw/ 下，使 raw_file 可追溯。"""
import os
import sys, os, csv, re, json, shutil, glob, datetime, hashlib
sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "interim")
OUTD = os.path.join(ROOT, "data", "input")
RAWD = os.path.join(ROOT, "data", "raw")
os.makedirs(RAWD, exist_ok=True)

def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()

def mtime(p):
    return datetime.datetime.fromtimestamp(os.path.getmtime(p)).isoformat(timespec="seconds")

# 已归档的采集时间不能用重新解压的时间覆盖。
saved = {}
registry = os.path.join(OUTD, "sources.csv")
if os.path.isfile(registry):
    with open(registry, encoding="utf-8-sig", newline="") as old:
        saved = {x["raw_file"]: x for x in csv.DictReader(old)}
rows = []
BASE_CHSI = "https://gaokao.chsi.com.cn"

# ---- 1. 教育部高校名单（逐页） ----
pages = {os.path.basename(x): x for folder in [RAWD, os.path.join(DATA,"raw_moe")] for x in glob.glob(os.path.join(folder,"page_*.html"))}
for f in sorted(pages.values(),
                key=lambda x: int(re.search(r"page_(\d+)", x).group(1))):
    n = re.search(r"page_(\d+)", f).group(1)
    dst = os.path.join(RAWD, os.path.basename(f))
    if f != dst: shutil.copy2(f, dst)
    if int(n) in (1, 2, 38) or int(n) == 1:
        pass
    rows.append({
        "source_url": f"https://hudong.moe.gov.cn/school/wcmdata/getDataIndex.jsp?listid=10000101&page={n}",
        "source_title": f"全国普通高等学校名单 第{n}页",
        "publisher": "中华人民共和国教育部",
        "published_year": 2026,
        "raw_file": f"raw/{os.path.basename(f)}",
        "fetched_at": mtime(f),
        "http_status": 200,
        "note": "名单发布于2026-06-18；所在地字段为城市，省级归属由学校标识码第3-4位判定",
    })

# ---- 2. 教育部本科专业目录 PDF ----
pdf = os.path.join(DATA, "moe_benke_mulu_2025.pdf")
if os.path.isfile(pdf): shutil.copy2(pdf, os.path.join(RAWD, os.path.basename(pdf)))
else: pdf = os.path.join(RAWD, os.path.basename(pdf))
rows.append({
    "source_url": "http://www.moe.gov.cn/srcsite/A08/moe_1034/s4930/202504/W020250422312780837078.pdf",
    "source_title": "普通高等学校本科专业目录（2025年）",
    "publisher": "中华人民共和国教育部",
    "published_year": 2025,
    "raw_file": "raw/moe_benke_mulu_2025.pdf",
    "fetched_at": mtime(pdf),
    "http_status": 200,
    "note": ("教高函〔2025〕3号附件2；提供专业代码/门类/专业类/学位授予；"
             "未逐专业列出修业年限，仅说明本科基本修业年限四至五年，故 majors.csv 的 study_years 留空；"
             f"sha256={sha256(pdf)}"),
})

# ---- 3. 阳光高考院校详情页 + 专业介绍页 ----
matched = list(csv.DictReader(open(os.path.join(DATA, "jiangsu_school_major_matched.csv"), encoding="utf-8-sig")))
seen, schools = set(), {}
for r in matched:
    if r["schId"] not in seen:
        seen.add(r["schId"])
        schools[r["schId"]] = r

for sid, r in schools.items():
    for kind, sub in (("d", "院校详情页"), ("z", "专业介绍页")):
        src = os.path.join(DATA, "raw", f"{kind}_{sid}.html.gz")
        if not os.path.exists(src):
            src = os.path.join(RAWD, os.path.basename(src))
            if not os.path.isfile(src): continue
        dst = os.path.join(RAWD, f"{kind}_{sid}.html.gz")
        if src != dst: shutil.copy2(src, dst)
        if kind == "d":
            url = f"{BASE_CHSI}/sch/schoolInfoMain--schId-{sid}.dhtml"
            note = "用于获取该院校专业介绍入口(categoryId)与详细地址；页面未标注数据年份"
        else:
            url = r["source_url"]
            note = ("学校-专业关联原始页；页面未标注数据年份，关联表2025年为学生声明、未核实；"
                    "该页为“专业介绍”栏目，不能确认等同该校完整专业设置清单")
        rows.append({
            "source_url": url,
            "source_title": f"阳光高考 {sub} {r['school_name']}",
            "publisher": "教育部学生服务与素质发展中心（阳光高考）",
            "published_year": "",
            "raw_file": f"raw/{kind}_{sid}.html.gz",
            "fetched_at": mtime(src),
            "http_status": 200,
            "note": note,
        })

for row in rows:
    key = row["raw_file"]
    prior = saved.get(key)
    name = os.path.basename(key)
    if prior and prior["source_url"] == row["source_url"] and not any(os.path.isfile(os.path.join(folder, name)) for folder in [DATA,os.path.join(DATA,"raw_moe"),os.path.join(DATA,"raw")]):
        row["fetched_at"] = prior["fetched_at"]
        row["note"] = prior["note"]  # 快照注释保留原文，年份依据见关联表 year_basis
p = os.path.join(OUTD, "sources.csv")
with open(p, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["source_url", "source_title", "publisher", "published_year",
                                      "raw_file", "fetched_at", "http_status", "note"])
    w.writeheader(); w.writerows(rows)

print(f"sources.csv: {len(rows)} 行")
print("raw 目录文件数:", len(os.listdir(RAWD)))
print("raw 总大小: %.1f MB" % (sum(os.path.getsize(os.path.join(RAWD, x)) for x in os.listdir(RAWD)) / 1e6))
