"""实际输入的口径核验与图形冒烟测试。"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from data_model import (city_summary, discipline_summary, filter_relation,
                        key_major_summary, load_data, major_summary, project_root, read_csv)
from map_plot import draw_map, map_coverage


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    root = project_root()
    data = load_data(root)
    nat, rel, quality = data["national"], data["relation"], data["quality"]
    assert len(nat) == 31 and nat["高校总数"].sum() == 2952
    assert len(rel) == 3001 and rel["moe_school_id"].nunique() == 73
    assert not rel["city_short"].isna().any() and not (rel["city_short"] == "").any()
    assert not rel["discipline"].isna().any() and not (rel["discipline"] == "").any()
    assert city_summary(rel)["专业介绍条目"].sum() == len(rel)
    assert discipline_summary(rel)["专业介绍条目"].sum() == len(rel)
    assert major_summary(rel, 1).iloc[0]["收录高校数"] == 62
    assert len(key_major_summary(rel).columns) == 4
    assert len(filter_relation(rel, cities=["南京"])) == 1273
    assert len(filter_relation(rel, major_keyword="人工智能")) > 0
    assert quality["cross_checks"]["association_analysis_ready"]["count"] == 3001
    # 将看板动态聚合与学生第十一阶段导出的三张统计表逐项比较。
    result_dir = root / "06_数据分析" / "结果"
    stage11_city = read_csv(result_dir / "分析2_江苏设区市专业设置.csv")
    actual_city = city_summary(rel).set_index("设区市")["专业介绍条目"].to_dict()
    assert {r["设区市"]: int(r["专业点数"]) for _, r in stage11_city.iterrows()} == actual_city
    stage11_disc = read_csv(result_dir / "分析3_学科门类分布.csv")
    actual_disc = discipline_summary(rel).set_index("学科门类")["专业介绍条目"].to_dict()
    assert {r["学科门类"]: int(r["专业点数"]) for _, r in stage11_disc.iterrows()} == actual_disc
    stage11_rank = read_csv(result_dir / "分析4_开设高校最多专业.csv")
    actual_rank = major_summary(rel, len(stage11_rank))
    rank_map = dict(zip(actual_rank["专业代码"], actual_rank["收录高校数"]))
    assert {r["专业代码"]: int(r["开设高校数"]) for _, r in stage11_rank.iterrows()} == rank_map
    geo = Path(__file__).resolve().parent / "assets" / "china_adm1_simplified.geojson"
    assert not map_coverage(nat, geo), f"地图缺少省份：{map_coverage(nat, geo)}"
    fig = draw_map(nat, "高校总数", selected="江苏")
    out = Path(__file__).resolve().parent / "evidence"
    out.mkdir(exist_ok=True)
    fig.savefig(out / "national_map_test.png", dpi=150)
    import matplotlib.pyplot as plt
    plt.close(fig)
    paths = {
        "national": root / "06_数据分析" / "结果" / "分析1_全国高校区域分布.csv",
        "relation": root / "03_数据集成与清洗" / "清洗结果" / "school_major_分析视图.csv",
        "schools": root / "03_数据集成与清洗" / "清洗结果" / "schools_clean.csv",
        "majors": root / "03_数据集成与清洗" / "清洗结果" / "majors_clean.csv",
        "quality": root / "04_数据质量治理" / "质量评估_含人工核验.json",
        "map": geo,
    }
    result = {
        "project_root": root.name,
        "national_schools": int(nat["高校总数"].sum()),
        "national_provinces": len(nat),
        "jiangsu_relation_rows": len(rel),
        "jiangsu_schools_with_analysis_rows": rel["moe_school_id"].nunique(),
        "jiangsu_cities": len(city_summary(rel)),
        "disciplines": len(discipline_summary(rel)),
        "stage11_city_discipline_major_counts_match": True,
        "map_unmatched_provinces": [],
        "input_sha256": {key: sha256(path) for key, path in paths.items()},
        "verified": True,
    }
    (out / "verify.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
