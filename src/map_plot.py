"""使用本地 GeoJSON 绘制省级分布图；不依赖运行时外部 JS。"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
from matplotlib.patches import Polygon
from matplotlib.collections import PatchCollection
import pandas as pd


ENGLISH_TO_CN = {
    "Hainan Province": "海南", "Taiwan Province": "台湾", "Guangxi Zhuang Autonomous Region": "广西",
    "Fujian Province": "福建", "Yunnan Province": "云南", "Guizhou Province": "贵州",
    "Jiangxi Province": "江西", "Hunan Province": "湖南", "Zhejiang Province": "浙江",
    "Shanghai Municipality": "上海", "Chongqing Municipality": "重庆", "Hubei Province": "湖北",
    "Sichuan Province": "四川", "Anhui Province": "安徽", "Jiangsu Province": "江苏",
    "Henan Province": "河南", "Tibet Autonomous Region": "西藏", "Shandong Province": "山东",
    "Qinghai Province": "青海", "Ningxia Ningxia Hui Autonomous Region": "宁夏",
    "Shaanxi Province": "陕西", "Tianjin Municipality": "天津", "Shanxi Province": "山西",
    "Beijing Municipality": "北京", "Gansu Province": "甘肃", "Hebei Province": "河北",
    "Liaoning Province": "辽宁", "Jilin Province": "吉林", "Xinjiang Uyghur Autonomous Region": "新疆",
    "Inner Mongolia Autonomous Region": "内蒙古", "Heilongjiang Province": "黑龙江",
    "Macau Special Administrative Region": "澳门", "Hong Kong Special Administrative Region": "香港",
    # 上游 geoBoundaries 的英文标签写成 Guangzhou Province，地形位置对应广东。
    "Guangzhou Province": "广东",
}


def map_coverage(national: pd.DataFrame, geojson_path: Path) -> set[str]:
    data = json.loads(geojson_path.read_text(encoding="utf-8"))
    geo_names = {ENGLISH_TO_CN[f["properties"]["shapeName"]] for f in data["features"]}
    return set(national["省"]) - geo_names


def draw_map(national: pd.DataFrame, value_column: str, selected: str | None = None):
    geojson_path = Path(__file__).resolve().parents[1] / "data/assets" / "china_adm1_simplified.geojson"
    data = json.loads(geojson_path.read_text(encoding="utf-8"))
    values = national.set_index("省")[value_column].to_dict()
    fig, ax = plt.subplots(figsize=(10, 6), dpi=150)
    fig.patch.set_facecolor("#f8fafc")
    ax.set_facecolor("#f8fafc")
    cmap = plt.get_cmap("Blues")
    norm = Normalize(vmin=0, vmax=max(values.values()))
    patches, colors = [], []
    for feature in data["features"]:
        name = ENGLISH_TO_CN[feature["properties"]["shapeName"]]
        shape = feature["geometry"]
        groups = [shape["coordinates"]] if shape["type"] == "Polygon" else shape["coordinates"]
        for group in groups:
            ring = group[0]
            if len(ring) < 3:
                continue
            patches.append(Polygon(ring, closed=True))
            colors.append(cmap(norm(values[name])) if name in values else (0.86, 0.89, 0.92, 1))
            if name == selected:
                xx, yy = zip(*ring)
                ax.plot(xx, yy, color="#f97316", linewidth=1.7, zorder=4)
    collection = PatchCollection(patches, facecolor=colors, edgecolor="#ffffff", linewidth=0.65)
    ax.add_collection(collection)
    ax.set_xlim(72, 136)
    ax.set_ylim(15, 54)
    ax.set_aspect("equal", adjustable="box")
    ax.axis("off")
    sm = plt.cm.ScalarMappable(norm=norm, cmap=cmap)
    sm.set_array([])
    cb = fig.colorbar(sm, ax=ax, shrink=0.65, fraction=0.028, pad=0.02)
    cb.ax.tick_params(labelsize=8, colors="#475569")
    fig.tight_layout(pad=0.5)
    return fig
