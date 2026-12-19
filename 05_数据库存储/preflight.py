"""在未获得 MySQL 凭据时先核对待入库数据与外键映射。"""
import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent


def read(name):
    with (ROOT / "03_数据集成与清洗" / "清洗结果" / f"{name}_clean.csv").open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def main():
    schools, majors, sources, links = (read(t) for t in ("schools", "majors", "sources", "school_major"))
    school_ids = {r["moe_school_id"] for r in schools}
    major_codes = {r["major_code"] for r in majors}
    source_urls = {r["source_url"] for r in sources}
    keys = [(r["school_name"], r["major_name"], r["data_year"]) for r in links]
    result = {
        "rows": {"schools": len(schools), "majors": len(majors), "sources": len(sources), "school_major": len(links)},
        "school_primary_keys_unique": len(school_ids) == len(schools),
        "major_primary_keys_unique": len(major_codes) == len(majors),
        "source_urls_unique": len(source_urls) == len(sources),
        "relation_business_keys_unique": len(keys) == len(set(keys)),
        "source_fk_unmatched": sum(r["source_url"] not in source_urls for r in links),
        "school_fk_matched": sum(r["moe_school_id"] in school_ids for r in links),
        "major_fk_matched": sum(r["major_code"] in major_codes for r in links),
        "null_fk_preserved": {"school": sum(r["moe_school_id"] not in school_ids for r in links), "major": sum(r["major_code"] not in major_codes for r in links)},
        "ready_rows": sum(r["analysis_ready"] == "True" for r in links),
    }
    result["passed"] = (result["school_primary_keys_unique"] and result["major_primary_keys_unique"]
                        and result["source_urls_unique"] and result["relation_business_keys_unique"]
                        and result["source_fk_unmatched"] == 0)
    (OUT / "preflight.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
