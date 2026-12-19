"""阶段八：从真实清洗数据生成待人工审核的专业名称对齐建议。"""
import csv
import gzip
import hashlib
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent / "候选复算"
OUT.mkdir(exist_ok=True)
CLEAN = ROOT / "03_数据集成与清洗" / "清洗结果"
SUFFIX = "(中外合作办学)"


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_csv(path, data, fields):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fields)
        w.writeheader()
        w.writerows(data)


def main():
    association = CLEAN / "school_major_clean.csv"
    catalog = CLEAN / "majors_clean.csv"
    school_rows = rows(association)
    major_rows = rows(catalog)
    by_name = defaultdict(list)
    for m in major_rows:
        by_name[m["major_name"]].append(m)

    unresolved = [r for r in school_rows if r["in_majors"] == "False"
                  and r["is_vocational"] == "False" and not r["major_code"]]
    candidates = []
    for r in unresolved:
        original = r["major_name"]
        base = original[:-len(SUFFIX)] if original.endswith(SUFFIX) else original
        matches = by_name.get(base, [])
        status = "候选待人工复核" if original.endswith(SUFFIX) and len(matches) == 1 else "未解决"
        archived = ROOT / "02_原始数据" / r["raw_file"]
        page_contains = archived.is_file() and original.encode("utf-8") in gzip.open(archived, "rb").read()
        candidates.append({
            "school_name": r["school_name"], "original_major_name": original,
            "base_major_name": base, "candidate_major_code": matches[0]["major_code"] if len(matches) == 1 else "",
            "candidate_count": len(matches), "match_method": "去合作办学后缀+2025目录唯一精确匹配" if status != "未解决" else "无可靠候选",
            "review_status": status, "reviewer_decision": "", "reviewer_note": "",
            "archived_page_contains_original_name": page_contains,
            "source_url": r["source_url"], "raw_file": r["raw_file"],
            "caveat": "仅对齐目录基础专业；不证明该校2025年实际开设/招生，也不验证合作办学专业代码",
        })
    fields = list(candidates[0]) if candidates else []
    write_csv(OUT / "待人工审核_专业对齐.csv", candidates, fields)
    summary = {
        "generated_at": datetime.now().astimezone().isoformat(),
        "input_sha256": {str(association.relative_to(ROOT)): sha(association), str(catalog.relative_to(ROOT)): sha(catalog)},
        "scope": "仅处理非职业技术且原专业代码为空的未匹配关联，不修改清洗原表",
        "baseline_exact_match_count": sum(len(by_name.get(r["major_name"], [])) == 1 for r in unresolved),
        "agent_assisted_candidate_count": sum(c["review_status"] == "候选待人工复核" for c in candidates),
        "archived_page_original_name_found_count": sum(c["archived_page_contains_original_name"] for c in candidates),
        "total_reviewed": len(candidates),
        "human_verified_count": 0,
        "accuracy": None,
        "note": "候选覆盖率不是准确率；未获人工复核前不得作为事实入库或回写。",
    }
    (OUT / "候选统计.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
