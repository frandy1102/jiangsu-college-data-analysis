# -*- coding: utf-8 -*-
"""
六项区域分布分析（数据边界如实标注）
  分析1  全国高校区域分布        —— 教育部全国高校名单 2952 所（真全国）
  分析2  江苏省设区市本科专业设置 —— 江苏 84 所 / 3001 条
  分析3  学科门类专业分布         —— 江苏
  分析4  开设高校数较多的专业     —— 江苏
  分析5  不同类型高校专业设置差异 —— 江苏
  分析6  人工智能/计科/数据科学区域分布 —— 江苏

输出: reports/analysis/*.csv
"""
import sys, os
import pandas as pd
import numpy as np
sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from data_model import add_property, city_summary, discipline_summary, major_summary, key_detail, focus_matrix, TARGET
DATA = os.path.join(ROOT, "data", "interim")
DC = os.path.join(ROOT, "data", "processed")
OUT = os.path.join(ROOT, "reports", "analysis")
os.makedirs(OUT, exist_ok=True)

def L(p, **kw):
    return pd.read_csv(p, encoding="utf-8-sig", dtype=str, keep_default_na=False, **kw)

# ---------- 基础数据 ----------
moe = L(os.path.join(DATA, "moe_school_list.csv"))          # 全国名单
gkc = L(os.path.join(DATA, "schools.csv"))                  # 阳光高考全国列表
sm = L(os.path.join(DC, "school_major_分析视图.csv"))       # 3001

PROV = {"11":"北京","12":"天津","13":"河北","14":"山西","15":"内蒙古","21":"辽宁","22":"吉林",
        "23":"黑龙江","31":"上海","32":"江苏","33":"浙江","34":"安徽","35":"福建","36":"江西",
        "37":"山东","41":"河南","42":"湖北","43":"湖南","44":"广东","45":"广西","46":"海南",
        "50":"重庆","51":"四川","52":"贵州","53":"云南","54":"西藏","61":"陕西","62":"甘肃",
        "63":"青海","64":"宁夏","65":"新疆"}

moe["省"] = moe["学校标识码"].str[2:4].map(PROV)
print(f"全国名单 {len(moe)} 所；江苏专业关联 {len(sm)} 条，覆盖 {sm['school_name'].nunique()} 校")

# ================= 分析1：全国高校区域分布 =================
print("\n[分析1] 全国高校区域分布")
a1 = (moe.groupby("省")
        .agg(高校总数=("学校名称", "count"),
             本科=("办学层次", lambda s: (s == "本科").sum()),
             专科=("办学层次", lambda s: (s != "本科").sum()))
        .reset_index())
a1["本科占比%"] = (a1["本科"] / a1["高校总数"] * 100).round(1)
# 部属高校：主管部门为中央部委（含"省/市/自治区"字样者视为地方）
LOCAL_PAT = r"省|市|自治区|兵团"
moe["部属"] = ~moe["主管部门"].fillna("").str.contains(LOCAL_PAT)
dep = moe[moe["部属"]].groupby("省")["学校名称"].count().rename("部属高校")
a1 = a1.merge(dep, on="省", how="left").fillna({"部属高校": 0})
a1["部属高校"] = a1["部属高校"].astype(int)
a1["部属占比%"] = (a1["部属高校"] / a1["高校总数"] * 100).round(1)
# 双一流（取自阳光高考院校特性）
gkc["双一流"] = gkc["院校特性"].str.contains("双一流", na=False)
syl = gkc[gkc["双一流"]].groupby("所在地")["校名"].count().rename("双一流")
a1 = a1.merge(syl, left_on="省", right_index=True, how="left").fillna({"双一流": 0})
a1["双一流"] = a1["双一流"].astype(int)
a1 = a1.sort_values("高校总数", ascending=False).reset_index(drop=True)
a1.insert(0, "排名", a1.index + 1)
a1.to_csv(os.path.join(OUT, "分析1_全国高校区域分布.csv"), index=False, encoding="utf-8-sig")
print(a1.head(10).to_string(index=False))
print(f"  合计: {a1['高校总数'].sum()} 所（本科 {a1['本科'].sum()}，专科 {a1['专科'].sum()}，双一流 {a1['双一流'].sum()}）")

# ---------- 江苏专业数据合并 ----------
m = add_property(sm, gkc)  # 城市、学科和专业类来自 Kettle，不再二次查表。
moe_dep = moe[["学校标识码", "主管部门"]].rename(
    columns={"学校标识码": "moe_school_id", "主管部门": "主管部门"})
m = m.merge(moe_dep, on="moe_school_id", how="left")
m["部属"] = m["主管部门"].notna() & ~m["主管部门"].fillna("").str.contains(LOCAL_PAT)

# 双一流：阳光高校列表校名统一括号后关联
m["双一流"] = m["院校属性"].eq("双一流")
print(f"\n江苏分析用表 {len(m)} 条，门类缺失 {m['discipline'].isna().sum()}")
print(f"  主管部门关联成功 {m['主管部门'].notna().sum()}/{len(m)}；"
      f"部属 {m['部属'].sum()} 条；双一流 {m['双一流'].sum()} 条")

# ================= 分析2：江苏设区市专业设置 =================
print("\n[分析2] 江苏省设区市本科专业设置")
a2 = city_summary(m).rename(columns={"专业介绍条目":"专业点数","收录高校数":"高校数"})
a2["校均专业数"] = (a2["专业点数"] / a2["高校数"]).round(1)
a2 = a2.rename(columns={"city_short": "设区市"})
a2.to_csv(os.path.join(OUT, "分析2_江苏设区市专业设置.csv"), index=False, encoding="utf-8-sig")
print(a2.to_string(index=False))

# 各市门类结构（矩阵）
piv = m.pivot_table(index="city_short", columns="discipline", values="major_name",
                    aggfunc="count", fill_value=0)
piv.to_csv(os.path.join(OUT, "分析2b_各市学科门类矩阵.csv"), encoding="utf-8-sig")
print("  门类矩阵已存（行=市，列=门类）")

# ================= 分析3：学科门类分布 =================
print("\n[分析3] 学科门类分布（江苏）")
a3 = discipline_summary(m).rename(columns={"专业介绍条目":"专业点数","收录高校数":"开设高校数"})
a3["每种专业平均条目数"] = (a3["专业点数"] / a3["专业种类"]).round(2)
a3 = a3.rename(columns={"discipline": "学科门类"})
a3.to_csv(os.path.join(OUT, "分析3_学科门类分布.csv"), index=False, encoding="utf-8-sig")
print(a3.to_string(index=False))

# ================= 分析4：开设高校最多的专业 =================
print("\n[分析4] 开设高校数量较多的专业（江苏）")
a4 = major_summary(m,len(m)).rename(columns={"收录高校数":"开设高校数"})
a4.insert(0, "排名", range(1, len(a4) + 1))
a4 = a4.rename(columns={"major_name": "专业名称", "major_code": "专业代码", "discipline": "学科门类"})
a4.to_csv(os.path.join(OUT, "分析4_开设高校最多专业.csv"), index=False, encoding="utf-8-sig")
print(a4.head(15).to_string(index=False))
print(f"  共 {len(a4)} 个专业出现在江苏高校，开设≥10所的有 {(a4['开设高校数']>=10).sum()} 个")

# ================= 分析5：不同类型高校差异 =================
print("\n[分析5] 不同类型高校专业设置差异（江苏）")
def profile(g):
    return pd.Series({
        "高校数": g["school_name"].nunique(),
        "专业点数": len(g),
        "校均专业数": round(len(g) / g["school_name"].nunique(), 1),
        "涉及门类数": g["discipline"].nunique(),
        "专业种类": g["major_code"].nunique(),
        "工科占比%": round((g["discipline"] == "工学").mean() * 100, 1),
    })

rows5 = []
rows5.append(pd.concat([pd.Series({"分组维度": "院校属性", "分组": "双一流"}), profile(m[m["双一流"]])]))
rows5.append(pd.concat([pd.Series({"分组维度": "院校属性", "分组": "其他/未标注"}), profile(m[~m["双一流"]])]))
rows5.append(pd.concat([pd.Series({"分组维度": "隶属关系", "分组": "部属"}), profile(m[m["部属"]])]))
rows5.append(pd.concat([pd.Series({"分组维度": "隶属关系", "分组": "地方"}), profile(m[~m["部属"]])]))
a5 = pd.DataFrame(rows5)
a5.to_csv(os.path.join(OUT, "分析5_院校类型差异.csv"), index=False, encoding="utf-8-sig")
print(a5.to_string(index=False))

# ================= 分析6：三个重点专业区域分布 =================
print("\n[分析6] 重点专业区域分布（江苏）")
a6 = key_detail(m)
a6.to_csv(os.path.join(OUT, "分析6_重点专业区域分布_明细.csv"), index=False, encoding="utf-8-sig")

piv6 = focus_matrix(a6).sort_index(axis=1)
piv6["合计"] = piv6.sum(axis=1)
piv6 = piv6.sort_values("合计", ascending=False)
piv6.to_csv(os.path.join(OUT, "分析6b_重点专业城市矩阵.csv"), encoding="utf-8-sig")
print(piv6.to_string())
print("\n三专业合计:", {k: int(( a6[a6['专业']==k]['开设高校数']).sum()) for k in TARGET})

# ---------- 汇总 ----------
print("\n" + "=" * 70)
print("输出文件:")
for f in sorted(os.listdir(OUT)):
    print("  ", f, f"{os.path.getsize(os.path.join(OUT, f))/1024:.1f} KB")
