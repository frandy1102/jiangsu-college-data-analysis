"""全国高校与江苏专业介绍数据可视化。运行：streamlit run app.py"""

from __future__ import annotations

import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
from data_model import (city_summary, discipline_summary, filter_relation,
                        key_major_summary, load_data, major_summary)
from map_plot import draw_map


st.set_page_config(page_title="高校与本科专业数据观察", page_icon="🎓", layout="wide")
st.markdown("""
<style>
.block-container {padding-top: 1.8rem; max-width: 1450px;}
h1,h2,h3 {color: #13304b;}
div[data-testid="stMetric"] {padding: 13px 17px; border-radius: 12px; border: 1px solid rgba(128,128,128,.35);}
.scope-note {background:#eaf4f9; border-left:4px solid #1d809d; border-radius:5px;
             padding:10px 14px; color:#244556; margin: 10px 0 18px 0;}
</style>
""", unsafe_allow_html=True)


@st.cache_data(show_spinner=False)
def get_data():
    return load_data()


try:
    data = get_data()
except (FileNotFoundError, KeyError, ValueError) as exc:
    st.error(f"数据加载失败：{exc}")
    st.info("请确认本文件夹位于项目根目录下，或设置 COURSE_PROJECT_ROOT 指向项目根目录。")
    st.stop()

national: pd.DataFrame = data["national"]
relation: pd.DataFrame = data["relation"]
quality: dict = data["quality"]

st.title("全国高校与江苏本科专业数据观察")
st.caption("《数据采集与预处理》课程设计 · 教育部高校名单 + 阳光高考专业介绍页 + 2025 年本科专业目录")
st.markdown("""<div class="scope-note"><b>统计口径：</b>全国地图仅展示教育部名单中的高校数量（2952 所、31 个省级地区）；
专业相关图表仅覆盖江苏 73 所有可分析记录的高校、3001 条专业介绍记录。该页面不能证明这些专业在 2025 年实际开设或招生；
“2025”是待核实的学生声明，不作为已验证年份。</div>""", unsafe_allow_html=True)

tab_nat, tab_js, tab_focus, tab_quality = st.tabs(["全国高校", "江苏专业概览", "重点专业与院校", "数据质量与口径"])


def horizontal_bar(df: pd.DataFrame, category: str, value: str, height: int = 420):
    return (alt.Chart(df).mark_bar(cornerRadiusEnd=3, color="#2d89ad")
            .encode(x=alt.X(f"{value}:Q", title=value),
                    y=alt.Y(f"{category}:N", sort="-x", title=None),
                    tooltip=[category, alt.Tooltip(f"{value}:Q", format=",d")])
            .properties(height=height))


with tab_nat:
    st.subheader("全国普通高等学校省级分布")
    c1, c2 = st.columns([1, 1])
    metric = c1.selectbox("地图指标", ["高校总数", "本科", "专科"], key="map_metric")
    province = c2.selectbox("省份筛选", ["全国"] + sorted(national["省"].tolist()), key="province")
    scope = national if province == "全国" else national[national["省"] == province]
    m1, m2, m3 = st.columns(3)
    m1.metric("高校总数", f"{scope['高校总数'].sum():,} 所")
    m2.metric("本科", f"{scope['本科'].sum():,} 所")
    m3.metric("专科", f"{scope['专科'].sum():,} 所")
    left, right = st.columns([1.28, 1])
    with left:
        fig = draw_map(national, metric, selected=None if province == "全国" else province)
        st.pyplot(fig, width="stretch")
        import matplotlib.pyplot as plt
        plt.close(fig)
        st.caption("地图边界为 geoBoundaries 2019 简化行政区，仅用于示意；港澳台无此高校名单口径，显示为灰色。")
    with right:
        bars = national.sort_values(metric, ascending=False).head(12) if province == "全国" else scope
        st.altair_chart(horizontal_bar(bars, "省", metric), width="stretch")
        st.caption("全国名单来源：教育部；“双一流”字段是跨来源补充，不参与地图总数。")
    with st.expander("查看 31 个省级地区统计表与下载"):
        st.dataframe(national[["省", "高校总数", "本科", "专科", "部属高校", "双一流"]],
                     hide_index=True, width="stretch")
        st.download_button("下载当前表格 CSV", national.to_csv(index=False).encode("utf-8-sig"),
                           "全国高校区域分布.csv", "text/csv")


with tab_js:
    st.subheader("江苏省专业介绍记录概览")
    a, b, c = st.columns(3)
    cities = a.multiselect("设区市", sorted(relation["city_short"].dropna().unique()), key="cities")
    disciplines = b.multiselect("学科门类", sorted(relation["discipline"].dropna().unique()), key="disciplines")
    properties = c.multiselect("院校属性", sorted(relation["院校属性"].unique()), key="properties",
                               help="按阳光高考院校特性标注；其他/未标注不等同于官方判定的非双一流。")
    filtered = filter_relation(relation, cities, disciplines, properties)
    x1, x2, x3 = st.columns(3)
    x1.metric("专业介绍条目", f"{len(filtered):,}")
    x2.metric("收录高校", f"{filtered['moe_school_id'].nunique():,}")
    x3.metric("涉及专业代码", f"{filtered['major_code'].nunique():,}")
    if filtered.empty:
        st.warning("当前筛选条件没有记录，请放宽筛选。")
    else:
        left, right = st.columns(2)
        with left:
            st.markdown("#### 各设区市专业介绍条目")
            city = city_summary(filtered)
            st.altair_chart(horizontal_bar(city, "设区市", "专业介绍条目", 440), width="stretch")
        with right:
            st.markdown("#### 学科门类分布")
            disc = discipline_summary(filtered)
            st.altair_chart(horizontal_bar(disc, "学科门类", "专业介绍条目", 440), width="stretch")
        st.markdown("#### 当前筛选下的专业排行")
        top_n = st.slider("显示前 N 个专业", 5, 30, 15, key="top_n")
        ranking = major_summary(filtered, top_n)
        st.altair_chart(horizontal_bar(ranking, "专业名称", "收录高校数", max(300, top_n * 27)),
                        width="stretch")
        with st.expander("查看筛选后明细与下载"):
            view_cols = ["school_name", "major_name", "major_code", "city_short", "discipline", "院校属性", "source_url"]
            st.dataframe(filtered[view_cols], hide_index=True, width="stretch")
            st.download_button("下载筛选后的 CSV", filtered[view_cols].to_csv(index=False).encode("utf-8-sig"),
                               "江苏专业介绍_筛选结果.csv", "text/csv")
    st.caption("此页所有数量均为网站“专业介绍”栏目收录记录，不应表述为当年实际开设专业数或招生计划数。")


with tab_focus:
    st.subheader("重点专业的江苏设区市分布")
    focus = key_major_summary(relation)
    if not focus.empty:
        focus["合计"] = focus.iloc[:, 1:].sum(axis=1)
        city_order = focus.sort_values("合计", ascending=False)["设区市"].tolist()
        long = focus.melt("设区市", var_name="专业", value_name="收录高校数")
        long = long[long["专业"] != "合计"]
        chart = (alt.Chart(long).mark_bar().encode(
            y=alt.Y("设区市:N", sort=city_order, title=None),
            x=alt.X("收录高校数:Q"), color="专业:N", tooltip=["设区市", "专业", "收录高校数"])
                 .properties(height=400))
        st.altair_chart(chart, width="stretch")
        st.dataframe(focus, hide_index=True, width="stretch")
    st.divider()
    st.subheader("按专业名称查询收录高校")
    keyword = st.text_input("输入专业名称关键词", value="人工智能", key="major_keyword")
    search = filter_relation(relation, major_keyword=keyword) if keyword.strip() else relation.iloc[0:0]
    st.caption(f"找到 {len(search)} 条专业介绍记录，涉及 {search['moe_school_id'].nunique()} 所高校。")
    if not search.empty:
        st.dataframe(search[["school_name", "city_short", "major_name", "major_code", "source_url"]],
                     hide_index=True, width="stretch")
    st.caption("院校查询结果仅说明该来源页面中出现专业介绍；需要其他证据才可确认实际开设或招生。")


with tab_quality:
    st.subheader("数据清洗与质量评估")
    qtable = quality["tables"]
    comparison = []
    for code, label in [("schools", "高校"), ("majors", "专业目录"), ("school_major", "高校—专业"), ("sources", "来源登记")]:
        item = qtable[code]
        for phase, title in [("raw", "清洗前"), ("clean", "清洗后")]:
            comparison.append({"数据表": label, "阶段": title,
                               "共享字段完整率%": round(item[phase]["shared_field_completeness"] * 100, 2),
                               "重复业务键记录": item[phase]["duplicate_business_key_rows"]})
    compare = pd.DataFrame(comparison)
    st.info("比较的是清洗前后共同字段，不能把清洗新增字段的空值计为质量下降；真实数据在此指标上未出现明显改善。")
    st.altair_chart((alt.Chart(compare).mark_bar().encode(
        x=alt.X("数据表:N", title=None), y=alt.Y("共享字段完整率%:Q", scale=alt.Scale(domain=[0, 100])),
        color="阶段:N", xOffset="阶段:N", tooltip=["数据表", "阶段", "共享字段完整率%", "重复业务键记录"])
                     .properties(height=320)), width="stretch")
    st.dataframe(compare, hide_index=True, width="stretch")
    st.markdown("#### 关联记录的分析可用性")
    ready = quality["cross_checks"]["association_analysis_ready"]
    y1, y2, y3 = st.columns(3)
    y1.metric("原始关联记录", f"{ready['denominator']:,}")
    y2.metric("分析视图记录", f"{ready['count']:,}")
    y3.metric("分析可用率", f"{ready['rate']*100:.2f}%")
    excluded = quality["not_ready_exclusive"]
    excluded_df = pd.DataFrame([{"原因": k, "记录数": v} for k, v in excluded.items()])
    excluded_df["原因"] = excluded_df["原因"].replace({
        "vocational": "高职/职业专业", "major_category": "专业类非具体专业",
        "blank_code_nonvocational": "专业代码未匹配", "school_not_matched": "高校标识码未匹配"})
    st.altair_chart(horizontal_bar(excluded_df, "原因", "记录数", 230), width="stretch")
    st.caption("四类互斥，合计 346 条；保留于清洗后的总表，未从原始数据删除。")
    review = quality.get("human_review", {})
    if review:
        page = review["page_school_major_consistency"]
        catalog = review["catalog_code_consistency"]
        st.success(f"人工抽样：页面关联核对 {page['correct_count']}/{page['verified_count']}；"
                   f"目录代码核对 {catalog['correct_count']}/{catalog['verified_count']}。"
                   "仅对本次有效样本成立，不代表总体准确率。")
    st.warning("2025 年实际开设/招生仍未核实；采集成功率缺完整请求任务日志，不能计算。")
    with st.expander("查看质量文件来源与剩余问题"):
        st.json(quality["pending"], expanded=False)
        st.caption("质量数据来自reports/quality中的“质量评估_含人工核验.json”。")

