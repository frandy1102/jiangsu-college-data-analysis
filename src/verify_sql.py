"""重新连接 MySQL，独立执行只读计数与关联查询。"""
import json
import os
from pathlib import Path

import pymysql

HERE = Path(__file__).resolve().parents[1]
DB = "course_js_majors"


def load_env():
    for line in (HERE / ".env.local").read_text(encoding="utf-8-sig").splitlines():
        if line.strip() and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


def main():
    load_env()
    conn = pymysql.connect(host=os.environ.get("COURSE_MYSQL_HOST", "127.0.0.1"),
                           port=int(os.environ.get("COURSE_MYSQL_PORT", "3306")),
                           user=os.environ["COURSE_MYSQL_USER"], password=os.environ["COURSE_MYSQL_PASSWORD"],
                           database=DB, charset="utf8mb4")
    queries = {
        "tables": "SELECT (SELECT COUNT(*) FROM schools), (SELECT COUNT(*) FROM majors), (SELECT COUNT(*) FROM sources), (SELECT COUNT(*) FROM school_major)",
        "ready": "SELECT COUNT(*) FROM school_major WHERE analysis_ready=1",
        "join_school": "SELECT COUNT(*) FROM school_major a INNER JOIN schools s ON a.moe_school_id=s.moe_school_id",
        "join_major": "SELECT COUNT(*) FROM school_major a INNER JOIN majors m ON a.catalog_major_code=m.major_code",
        "join_source": "SELECT COUNT(*) FROM school_major a INNER JOIN sources s ON a.source_hash=s.source_hash",
        "sample": "SELECT a.school_name, a.major_name, a.major_code, s.province, m.discipline FROM school_major a JOIN schools s ON a.moe_school_id=s.moe_school_id JOIN majors m ON a.catalog_major_code=m.major_code WHERE a.analysis_ready=1 ORDER BY a.relation_id LIMIT 3",
    }
    out = {"queries": queries, "results": {}}
    try:
        with conn.cursor() as cur:
            for name, sql in queries.items():
                cur.execute(sql)
                out["results"][name] = cur.fetchall()
    finally:
        conn.close()
    out["passed"] = (out["results"]["tables"][0] == (84, 840, 312, 3347)
                     and out["results"]["ready"][0][0] == 3001
                     and (out["results"]["join_school"][0][0], out["results"]["join_major"][0][0], out["results"]["join_source"][0][0]) == (3303, 3090, 3347))
    (HERE / "reports/mysql/sql_verify.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out["results"], ensure_ascii=False, indent=2))
    if not out["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
