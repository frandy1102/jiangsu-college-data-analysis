"""将既有清洗数据原样导入 MySQL；不将 Agent 候选当作事实回写。"""
import csv
import hashlib
import json
import os
from datetime import datetime
from pathlib import Path

import pymysql

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parents[1]
DB = "course_js_majors"
BOOL = {"True": 1, "False": 0, "": None}


def read_csv(name):
    with (ROOT / "data/processed" / f"{name}_clean.csv").open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def env_local():
    path = HERE / ".env.local"
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def b(v):
    return BOOL[v]


def n(v):
    return int(v) if v else None


def dt(v):
    return datetime.fromisoformat(v) if v else None


def source_hash(url):
    return hashlib.sha256(url.encode("utf-8")).hexdigest()


def insert_rows(cur, table, columns, values):
    cols = ",".join(f"`{c}`" for c in columns)
    sql = f"INSERT INTO `{table}` ({cols}) VALUES ({','.join(['%s'] * len(columns))})"
    cur.executemany(sql, values)


def main():
    env_local()
    user = os.environ.get("COURSE_MYSQL_USER")
    password = os.environ.get("COURSE_MYSQL_PASSWORD")
    if not user or password is None or user.startswith("请填写") or password.startswith("请填写"):
        raise SystemExit("缺少 .env.local 的有效 MySQL 用户名/密码；未修改数据库。")
    conn_args = dict(host=os.environ.get("COURSE_MYSQL_HOST", "127.0.0.1"),
                     port=int(os.environ.get("COURSE_MYSQL_PORT", "3306")),
                     user=user, password=password, charset="utf8mb4", autocommit=False)
    # 拆分当前受控 schema.sql 的语句，不接受任意外部 SQL 文件。
    statements = [s.strip() for s in (HERE / "sql/mysql/schema.sql").read_text(encoding="utf-8").split(";") if s.strip()]
    connection = pymysql.connect(**conn_args, connect_timeout=5, read_timeout=30, write_timeout=30)
    try:
        with connection.cursor() as cur:
            for statement in statements:
                cur.execute(statement)
            connection.commit()
            existing = {}
            for table in ("schools", "majors", "sources", "school_major"):
                cur.execute(f"SELECT COUNT(*) FROM `{table}`")
                existing[table] = cur.fetchone()[0]
            if any(existing.values()) and os.environ.get("COURSE_MYSQL_REPLACE_EXISTING") != "1":
                raise RuntimeError(f"目标库已有数据 {existing}；为防覆盖已停止。确认要重载后才可设置 COURSE_MYSQL_REPLACE_EXISTING=1")
            schools = read_csv("schools")
            majors = read_csv("majors")
            sources = read_csv("sources")
            links = read_csv("school_major")
            expected = {"schools": len(schools), "majors": len(majors), "sources": len(sources), "school_major": len(links)}
            # 清空顺序尊重外键；事务中整体重载，防止重复叠加。
            for table in ("school_major", "sources", "majors", "schools"):
                cur.execute(f"DELETE FROM `{table}`")
            s_cols = list(schools[0]); m_cols = list(majors[0]); o_cols = list(sources[0])
            sm_cols = list(links[0])
            insert_rows(cur, "schools", s_cols, [tuple(b(r[c]) if c in ("id_valid", "id_province_match") else dt(r[c]) if c == "collected_at" else r[c] or None for c in s_cols) for r in schools])
            insert_rows(cur, "majors", m_cols, [tuple(b(r[c]) if c in ("is_special", "is_state_controlled", "code_valid", "discipline_valid") else n(r[c]) if c == "catalog_year" else r[c] or None for c in m_cols) for r in majors])
            source_cols = ["source_hash"] + o_cols
            insert_rows(cur, "sources", source_cols, [tuple([source_hash(r["source_url"])] + [b(r[c]) if c == "raw_file_exists" else n(r[c]) if c in ("published_year", "http_status") else dt(r[c]) if c == "fetched_at" else r[c] or None for c in o_cols]) for r in sources])
            school_ids = {r["moe_school_id"] for r in schools}
            major_codes = {r["major_code"] for r in majors}
            source_urls = {r["source_url"] for r in sources}
            if any(r["source_url"] not in source_urls for r in links):
                raise ValueError("关联数据的 source_url 未全部登记在 sources 表")
            relation_cols = sm_cols + ["source_hash", "catalog_major_code"]
            def relation_values(r):
                vals = []
                for c in sm_cols:
                    v = r[c]
                    if c in ("id_valid", "in_schools", "in_majors", "is_vocational", "analysis_ready", "data_year_verified"):
                        v = b(v)
                    elif c == "data_year":
                        v = n(v)
                    elif c == "collected_at":
                        v = dt(v)
                    elif c == "moe_school_id" and v not in school_ids:
                        v = None
                    vals.append(v if v != "" else None)
                vals.extend([source_hash(r["source_url"]), r["major_code"] if r["major_code"] in major_codes else None])
                return tuple(vals)
            insert_rows(cur, "school_major", relation_cols, [relation_values(r) for r in links])
            actual = {}
            for table in expected:
                cur.execute(f"SELECT COUNT(*) FROM `{table}`")
                actual[table] = cur.fetchone()[0]
            if actual != expected:
                raise ValueError(f"入库计数不一致：{actual} != {expected}")
            cur.execute("SELECT COUNT(*) FROM school_major WHERE analysis_ready=1")
            ready = cur.fetchone()[0]
            if ready != 3001:
                raise ValueError(f"分析视图行数异常：{ready}")
            cur.execute("SELECT COUNT(*) FROM school_major sm JOIN schools s ON sm.moe_school_id=s.moe_school_id")
            school_join = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM school_major sm JOIN majors m ON sm.catalog_major_code=m.major_code")
            major_join = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM school_major sm JOIN sources o ON sm.source_hash=o.source_hash")
            source_join = cur.fetchone()[0]
            if (school_join, major_join, source_join) != (3303, 3090, 3347):
                raise ValueError(f"关联数量异常：{school_join}, {major_join}, {source_join}")
            connection.commit()
            result = {"database": DB, "counts": actual, "analysis_ready": ready,
                      "join_counts": {"schools": school_join, "majors": major_join, "sources": source_join},
                      "passed": True, "agent_candidates_applied": False}
            (HERE / "reports/mysql/mysql_verify.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
            print(json.dumps(result, ensure_ascii=False, indent=2))
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


if __name__ == "__main__":
    main()
