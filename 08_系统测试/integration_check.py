"""只读核验实际工程产物；不重新访问源站、不覆盖学生原始数据。"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT
APP = ROOT / "07_数据可视化"
sys.path.insert(0, str(APP))
from data_model import load_data, city_summary, discipline_summary, major_summary, filter_relation
from map_plot import map_coverage


def count_csv(path: Path) -> int:
    data = path.read_bytes()
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            text = data.decode(encoding)
            return sum(1 for _ in csv.DictReader(text.splitlines()))
        except UnicodeDecodeError:
            continue
    raise UnicodeError(f"CSV 编码无法识别：{path}")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    start = time.perf_counter()
    checks: dict = {}
    raw_counts = {name: count_csv(ROOT / "02_原始数据" / f"{name}.csv")
                  for name in ("schools", "majors", "school_major", "sources")}
    clean_counts = {"schools": count_csv(ROOT / "03_数据集成与清洗" / "清洗结果" / "schools_clean.csv"),
                    "majors": count_csv(ROOT / "03_数据集成与清洗" / "清洗结果" / "majors_clean.csv"),
                    "school_major": count_csv(ROOT / "03_数据集成与清洗" / "清洗结果" / "school_major_clean.csv"),
                    "sources": count_csv(ROOT / "03_数据集成与清洗" / "清洗结果" / "sources_clean.csv")}
    checks["raw_clean_count_preservation"] = raw_counts == clean_counts == {
        "schools": 84, "majors": 840, "school_major": 3347, "sources": 312}

    clean = ROOT / "03_数据集成与清洗" / "清洗结果"
    def records(path):
        with path.open(encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))
    links = records(clean / "school_major_clean.csv")
    view = records(clean / "school_major_分析视图.csv")
    ready = [row for row in links if row["analysis_ready"]=="True"]
    checks["kettle_subset"] = len(view)==len(ready)==3001 and all(all(row[k]==val for k,val in by.items()) for by,row in zip(ready,view))
    checks["year_status"] = all(row["data_year"]=="2025" and row["year_basis"]=="student_declared_unverified" and row["data_year_verified"]=="False" for row in links)
    sources = records(clean / "sources_clean.csv")
    checks["evidence"] = all((ROOT / "02_原始数据" / row["raw_file"]).is_file() and row["raw_file_exists"]=="True" for row in sources)
    checks["lookup_fields"] = all(row["city_short"] and row["discipline"] and row["source_title"] for row in view)

    t_load = time.perf_counter()
    data = load_data(ROOT)
    load_seconds = round(time.perf_counter() - t_load, 4)
    national, relation, quality = data["national"], data["relation"], data["quality"]
    checks["analysis_and_view"] = (int(national["高校总数"].sum()) == 2952 and len(relation) == 3001
                                   and relation["moe_school_id"].nunique() == 73
                                   and city_summary(relation)["专业介绍条目"].sum() == 3001
                                   and discipline_summary(relation)["专业介绍条目"].sum() == 3001
                                   and int(major_summary(relation, 1).iloc[0]["收录高校数"]) == 62)
    checks["map_coverage"] = not map_coverage(national, APP / "assets/china_adm1_simplified.geojson")
    checks["quality_view"] = quality["cross_checks"]["association_analysis_ready"]["count"] == 3001
    checks["empty_filter_safe"] = filter_relation(relation, cities=["不存在的城市"]).empty
    try:
        load_data(ROOT / "__stage13_missing_input_test__")
        checks["missing_input_reports_error"] = False
    except FileNotFoundError as exc:
        checks["missing_input_reports_error"] = "缺少输入文件" in str(exc)

    checks["quality_inputs"] = all(sha(ROOT / Path(k.replace(chr(92),"/")))==value for k,value in quality["input_sha256"].items())
    db = {"status":"not_checked", "note":"独立核验请使用 05_数据库存储/verify_sql.py"}
    paths = {"delivery_schools": ROOT / "02_原始数据/schools.csv",
             "delivery_majors": ROOT / "02_原始数据/majors.csv",
             "delivery_relation": ROOT / "02_原始数据/school_major.csv",
             "delivery_sources": ROOT / "02_原始数据/sources.csv",
             "analysis_view": ROOT / "03_数据集成与清洗/清洗结果/school_major_分析视图.csv",
             "national_summary": ROOT / "06_数据分析/结果/分析1_全国高校区域分布.csv"}
    out = {"tested_at": datetime.now(timezone.utc).astimezone().isoformat(),
           "checks": checks, "passed": all(checks.values()), "raw_counts": raw_counts,
           "clean_counts": clean_counts, "mysql": db,
           "timing_seconds": {"dashboard_data_load": load_seconds,
                              "entire_read_only_audit": round(time.perf_counter() - start, 4)},
           "input_sha256": {key: sha(path) for key, path in paths.items()},
           "scope_limit": "本测试复核文件与展示逻辑，不连接数据库；未重新访问阳光高考、未重跑网络采集或消息系统。"}
    dest = Path(__file__).with_name("integration_result.json")
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=True, indent=2))
    if not out["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
