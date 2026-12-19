"""数据读取与统计口径。仅加载现有成果，不改写上游数据。"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def project_root() -> Path:
    import os

    override = os.environ.get("COURSE_PROJECT_ROOT")
    return Path(override).resolve() if override else Path(__file__).resolve().parent.parent


def read_csv(path: Path) -> pd.DataFrame:
    if not path.is_file():
        raise FileNotFoundError(f"缺少输入文件：{path}")
    return pd.read_csv(path, dtype=str, encoding="utf-8-sig", keep_default_na=False)


def load_data(root: Path | None = None) -> dict:
    root = root or project_root()
    result = root / "06_数据分析" / "结果"
    national = read_csv(result / "分析1_全国高校区域分布.csv")
    relation = read_csv(root / "03_数据集成与清洗" / "清洗结果" / "school_major_分析视图.csv")
    source_schools = read_csv(root / "01_数据采集" / "data" / "schools.csv")
    quality_path = root / "04_数据质量治理" / "质量评估_含人工核验.json"
    if not quality_path.is_file():
        raise FileNotFoundError(f"缺少质量评估快照：{quality_path}")
    quality = json.loads(quality_path.read_text(encoding="utf-8"))

    # 标识码与专业代码始终用字符串，避免科学计数法、前导零丢失。
    relation = add_property(relation, source_schools)
    for col in ["高校总数", "本科", "专科", "双一流"]:
        national[col] = pd.to_numeric(national[col], errors="raise").astype(int)
    return {"national": national, "relation": relation, "quality": quality}


def filter_relation(
    relation: pd.DataFrame,
    cities: list[str] | None = None,
    disciplines: list[str] | None = None,
    properties: list[str] | None = None,
    major_keyword: str = "",
) -> pd.DataFrame:
    out = relation
    if cities:
        out = out[out["city_short"].isin(cities)]
    if disciplines:
        out = out[out["discipline"].isin(disciplines)]
    if properties:
        out = out[out["院校属性"].isin(properties)]
    if major_keyword.strip():
        out = out[out["major_name"].str.contains(major_keyword.strip(), regex=False, case=False)]
    return out.copy()


def add_property(df, source_schools):
    premium = source_schools.loc[source_schools["院校特性"].str.contains("双一流", na=False), "校名"]
    names = set(premium.str.replace("(", "（", regex=False).str.replace(")", "）", regex=False).str.strip())
    df = df.copy()
    df["院校属性"] = df["school_name"].map(lambda name: "双一流" if name in names else "其他/未标注")
    return df


def city_summary(df):
    return (df.groupby("city_short", dropna=False)
            .agg(专业介绍条目=("major_code","size"), 专业种类=("major_code","nunique"),
                 收录高校数=("moe_school_id","nunique"), 门类数=("discipline","nunique"))
            .reset_index().rename(columns={"city_short":"设区市"})
            .sort_values("专业介绍条目", ascending=False))


def discipline_summary(df):
    out = (df.groupby("discipline", dropna=False)
           .agg(专业介绍条目=("major_code","size"), 专业种类=("major_code","nunique"),
                收录高校数=("moe_school_id","nunique"))
           .reset_index().rename(columns={"discipline":"学科门类"})
           .sort_values("专业介绍条目", ascending=False))
    out["占比%"] = (100 * out["专业介绍条目"] / max(len(df),1)).round(2)
    return out


def major_summary(df: pd.DataFrame, top_n: int = 15) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["专业名称", "专业代码", "收录高校数", "学科门类"])
    out = (df.groupby(["major_name", "major_code", "discipline"], dropna=False)["moe_school_id"]
           .nunique().reset_index(name="收录高校数")
           .rename(columns={"major_name": "专业名称", "major_code": "专业代码", "discipline": "学科门类"})
           .sort_values(["收录高校数", "专业名称"], ascending=[False, True]))
    return out.head(top_n)


TARGET = {"人工智能": "080717T", "计算机科学与技术": "080901", "数据科学与大数据技术": "080910T"}


def key_detail(df):
    rows = []
    for nm, code in TARGET.items():
        for city, g in df[df["major_code"] == code].groupby("city_short"):
            rows.append({"专业":nm, "专业代码":code, "设区市":city, "开设高校数":g["moe_school_id"].nunique(),
                         "高校名单":"、".join(sorted(g["school_name"].unique()))})
    return pd.DataFrame(rows, columns=["专业","专业代码","设区市","开设高校数","高校名单"])


def focus_matrix(detail):
    return (detail.pivot(index="设区市", columns="专业", values="开设高校数")
            .reindex(columns=list(TARGET)).fillna(0).astype(int))


def key_major_summary(df):
    return focus_matrix(key_detail(df)).reset_index()
