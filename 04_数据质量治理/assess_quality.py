"""对原始与清洗后的真实 CSV 做可复算的质量评估。"""
import csv
import hashlib
import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent
TABLES = ("schools", "majors", "school_major", "sources")


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ratio(num, den):
    return round(num / den, 6) if den else None


def key_for(table, row):
    if table == "schools":
        return (row["school_name"], row["moe_school_id"])
    if table == "majors":
        return (row["major_code"], row["major_name"])
    if table == "sources":
        return (row["source_url"],)
    return (row["school_name"], row["major_name"], row["data_year"])


def main():
    inputs = {}
    data = {}
    result = {"generated_at": datetime.now().astimezone().isoformat(), "scope": "江苏84校及2025目录；关联年份均未独立核实", "tables": {}, "cross_checks": {}, "pending": {}}
    for table in TABLES:
        raw = ROOT / "02_原始数据" / f"{table}.csv"
        clean = ROOT / "03_数据集成与清洗" / "清洗结果" / f"{table}_clean.csv"
        inputs[str(raw.relative_to(ROOT))] = sha(raw)
        inputs[str(clean.relative_to(ROOT))] = sha(clean)
        data[table] = (read(raw), read(clean))
        common = set(data[table][0][0]) & set(data[table][1][0])
        result["tables"][table] = {}
        for phase, rows in zip(("raw", "clean"), data[table]):
            keys = [key_for(table, r) for r in rows]
            blanks = sum(not r.get(field, "").strip() for r in rows for field in common)
            cells = len(rows) * len(common)
            result["tables"][table][phase] = {
                "rows": len(rows), "shared_fields": sorted(common),
                "shared_field_completeness": ratio(cells - blanks, cells),
                "duplicate_business_key_rows": len(keys) - len(set(keys)),
                "duplicate_business_key_rate": ratio(len(keys) - len(set(keys)), len(keys)),
            }
    schools = data["schools"][1]
    majors = data["majors"][1]
    links = data["school_major"][1]
    sources = data["sources"][1]
    school_ids = {r["moe_school_id"] for r in schools if r["moe_school_id"]}
    major_codes = {r["major_code"] for r in majors if r["major_code"]}
    source_urls = {r["source_url"] for r in sources}
    code_re = re.compile(r"^[0-9]{6}(?:T|K|TK)?$", re.I)
    valid_school_ids = sum(bool(re.fullmatch(r"4132[0-9]{6}", r["moe_school_id"])) for r in schools)
    valid_major_codes = sum(bool(code_re.fullmatch(r["major_code"])) for r in majors)
    result["cross_checks"] = {
        "school_id_format_valid": {"count": valid_school_ids, "denominator": len(schools), "rate": ratio(valid_school_ids, len(schools))},
        "major_code_format_valid": {"count": valid_major_codes, "denominator": len(majors), "rate": ratio(valid_major_codes, len(majors))},
        "association_school_id_catalog_match": {"count": sum(r["moe_school_id"] in school_ids for r in links), "denominator": len(links), "rate": ratio(sum(r["moe_school_id"] in school_ids for r in links), len(links))},
        "association_major_code_catalog_match": {"count": sum(r["major_code"] in major_codes for r in links), "denominator": len(links), "rate": ratio(sum(r["major_code"] in major_codes for r in links), len(links))},
        "association_source_url_register_match": {"count": sum(r["source_url"] in source_urls for r in links), "denominator": len(links), "rate": ratio(sum(r["source_url"] in source_urls for r in links), len(links))},
        "association_analysis_ready": {"count": sum(r["analysis_ready"] == "True" for r in links), "denominator": len(links), "rate": ratio(sum(r["analysis_ready"] == "True" for r in links), len(links))},
        "association_verified_year": {"count": sum(r["data_year_verified"] == "True" for r in links), "denominator": len(links), "rate": ratio(sum(r["data_year_verified"] == "True" for r in links), len(links))},
        "all_2025_declared": all(r["data_year"] == "2025" and r["year_basis"] == "student_declared_unverified" for r in links),
        "source_http_status_200": {"count": sum(r["http_status"] == "200" for r in sources), "denominator": len(sources)},
    }
    result["flags"] = {field: dict(Counter(r[field] for r in links)) for field in ("code_level", "is_vocational", "analysis_ready", "in_schools", "in_majors")}
    result["not_ready_exclusive"] = {
        "vocational": sum(r["analysis_ready"] == "False" and r["is_vocational"] == "True" for r in links),
        "major_category": sum(r["analysis_ready"] == "False" and r["code_level"] == "专业类(major_category)" for r in links),
        "blank_code_nonvocational": sum(r["analysis_ready"] == "False" and not r["major_code"] and r["is_vocational"] == "False" for r in links),
        "school_not_matched": sum(r["analysis_ready"] == "False" and r["in_schools"] == "False" for r in links),
    }
    result["observed_cleaning_changes"] = {
        "school_major_school_name_changed_by_row_position": sum(a["school_name"] != b["school_name"] for a, b in zip(*data["school_major"])),
        "note": "原始与清洗后关联表行数及行顺序一致；此处仅统计校名值变化，不等同于准确率。",
    }
    result["input_sha256"] = inputs
    result["pending"] = {
        "collection_success_rate": "缺少完整请求任务数与逐请求成功/失败记录，不能用已保存行数代替",
        "manual_sample_accuracy": "待学生按抽样核验表逐条查看原网页/原始文件并填核验结果",
        "actual_offering_or_admission_2025": "来源页面为专业介绍；暂不能证实2025年实际开设或招生",
        "catalog_completeness": "此前描述PDF为845专业，本次结构化目录为840行；5条差异尚未核实",
    }
    archive = OUT / "原始复核记录"
    # 复用留存的审核结论，不重写人工填写的表单，不向其他批次外推。
    if sha(ROOT / "02_原始数据" / "school_major.csv") == "1ba02216b0cdc8a0e29b69559fe54e09eb5ea41d747478632f080b5b61be1507":
        for key, name in [("human_review", "人工核验进度.json"), ("agent_candidate_review","人工复核结果.json")]:
            result[key] = json.loads((archive / name).read_text(encoding="utf-8-sig"))
        result["pending"].pop("manual_sample_accuracy",None)
    (OUT / "质量评估_含人工核验.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    with (OUT / "质量对比.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["表名","阶段","行数","共同字段完整率","业务键重复行"])
        for table, info in result["tables"].items():
            for phase, label in [("raw","清洗前"),("clean","清洗后")]:
                item = info[phase]
                w.writerow([table,label,item["rows"],item["shared_field_completeness"],item["duplicate_business_key_rows"]])
    print(json.dumps({"tables": {t: {p: result["tables"][t][p]["rows"] for p in ("raw", "clean")} for t in TABLES}, "cross_checks": result["cross_checks"], "pending": result["pending"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
