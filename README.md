# 江苏高校分类统计

## 项目简介

基于教育部全国高校名单和阳光高考专业介绍页，使用 Python、Kettle 和 Streamlit 分析全国高校分布及江苏本科专业结构。

全国统计覆盖 **2,952 所高校**。江苏分析样本包含 **73 所高校的 3,001 条专业介绍记录**，可按城市、学科门类和院校属性筛选。南京收录 1,273 条，占样本的 42.42%；工学收录 1,264 条，占 42.12%。

> 专业介绍记录反映网页收录情况，不等于实际开设专业数或招生计划数。关联表中的 2025 年为声明年份，未经独立核实。

## 技术栈

| 技术 | 用途 |
|---|---|
| Python、Playwright | 采集高校名单、院校信息及专业介绍 |
| pdfplumber | 解析本科专业目录，提取专业代码和名称 |
| Kettle（PDI） | 规范字段、关联多张表、筛选分析记录 |
| pandas、NumPy | 统计城市、学科门类及院校分组指标 |
| MySQL、PyMySQL | 存储清洗结果，校验主外键和入库行数 |
| Streamlit、Matplotlib | 展示全国高校地图、专业分布和质量指标 |

## 项目架构

```text
教育部高校名单、专业目录 PDF、阳光高考院校库
                  ↓
         Python 采集与专业对齐
                  ↓
       院校、专业、关联、来源四张表
                  ↓
         Kettle 清洗与流查询
                  ↓
       全量清洗表与分析视图
          ├── 数据质量检查与人工复核
          ├── MySQL 入库与校验（可选）
          └── pandas 统计分析
                    ↓
              Streamlit 看板
```

## 数据表设计

| 数据表 | 内容 | 记录数 |
|---|---|---:|
| schools_clean | 江苏院校、学校标识码及所在城市 | 84 |
| majors_clean | 专业代码、名称、门类与学制 | 840 |
| school_major_clean | 院校与专业的全量关联及质量标记 | 3,347 |
| sources_clean | 来源网址、采集时间与原件路径 | 312 |
| school_major_分析视图 | 学校、具体专业和来源均匹配的非职业类记录 | 3,001 |

[MySQL 建表脚本](sql/mysql/schema.sql) 定义前四张表的存储结构。分析视图由 Kettle 输出为 CSV，看板可直接读取，无需启动数据库。

## 核心功能

- **多源数据集成**：统一院校名称、学校标识码和专业代码，通过 3 次 Stream Lookup 关联四张表。
- **数据质量检查**：检查重复键、字段完整率和来源匹配情况。未进入分析视图的 346 条记录保留在全量表中，便于复核。
- **分类统计**：比较 13 个设区市、12 个学科门类和 425 种专业代码的分布，支持查看重点专业覆盖的院校。
- **交互看板**：按城市、学科和院校属性组合筛选，支持下载筛选后的 CSV。

## 数据处理成果

| 分析内容 | 结果 |
|---|---|
| 全国高校分布 | 31 个省级地区，本科 1,412 所、专科 1,540 所 |
| 江苏院校分布 | 南京 33 所高校，收录 1,273 条专业介绍 |
| 学科门类分布 | 工学占 42.12%，管理学占 14.33% |
| 重点专业覆盖 | 计算机科学与技术涉及 62 所高校，英语涉及 57 所 |
| 分析输出 | 6 组分析、8 张统计表、4 个看板页签 |

![江苏专业概览](reports/figures/02_江苏专业概览.png)

[全国高校地图](reports/figures/01_全国高校.png) · [重点专业与院校](reports/figures/03_重点专业.png) · [数据质量](reports/figures/04_数据质量.png) · [分析报告](reports/analysis/分析报告.md) · [统计结果](reports/analysis/)

## 项目目录

```text
jiangsu-college-data-analysis/
├── data/
│   ├── raw/                 # 已归档的原始网页与专业目录 PDF
│   ├── interim/             # 采集与专业对齐中间表
│   ├── input/               # Kettle 输入四表
│   ├── processed/           # 清洗结果与分析视图
│   └── assets/              # 地图边界数据
├── docs/                    # 清洗规则与运行说明
├── notebooks/               # 交互分析预留目录
├── reports/                 # 分析结果、看板截图、质量及测试记录
├── sql/mysql/               # MySQL 建表脚本
├── src/                     # Python 脚本与 Kettle 转换文件
├── requirements.txt         # Python 依赖
├── .env.local.example       # MySQL 配置示例
├── .gitignore               # Git 忽略规则
└── README.md                # 项目说明
```

## 环境配置

使用 Python 3.11，在项目根目录执行：

```bash
python -m pip install -r requirements.txt
python -m streamlit run src/app.py --server.address 127.0.0.1
```

查看已保存的结果无需重新采集、运行 Kettle 或连接 MySQL。启动后，在“江苏专业概览”选择南京，可查看 1,273 条记录、33 所高校和 369 种专业。

重新生成统计表并验证看板：

```bash
python src/run_analysis.py
python src/verify.py
python src/app_test.py
```

完整清洗使用 [Kettle 转换文件](src/school_major_integrate.ktr)（PDI 9.4 CE、Java 17）。MySQL 为可选模块，连接信息放在本地 `.env.local`，不要提交真实凭据。

GitHub 版本不含 162 份 `.html.gz` 网页缓存。上面的分析与看板可以直接运行；完整来源核验和重跑清洗需要先补齐原件。详见[运行说明](docs/运行说明.md)和[清洗规则](docs/清洗规则.md)。

## 数据来源

- [教育部全国普通高等学校名单](https://hudong.moe.gov.cn/school/)：全国高校分布及江苏高校基础信息。
- [普通高等学校本科专业目录（2025 年）](https://www.moe.gov.cn/srcsite/A08/moe_1034/s4930/202504/W020250422312780837078.pdf)：专业代码、门类和学制。
- [阳光高考](https://gaokao.chsi.com.cn/sch/)：院校信息和专业介绍。原始网址见[来源登记表](data/input/sources.csv)。
- [geoBoundaries CHN ADM1](https://www.geoboundaries.org/api/current/gbOpen/CHN/ADM1/)：全国地图边界，仅作统计示意。

## 项目进度

- [x] 高校名单与专业介绍采集
- [x] 专业代码匹配与 Kettle 数据清洗
- [x] 质量检查、抽样复核与候选记录整理
- [x] MySQL 表结构、入库脚本及校验脚本
- [x] 分类统计与 Streamlit 看板
- [x] 离线集成检查与看板交互测试
- [ ] 核实专业介绍记录的实际适用年份
- [ ] 复核专业目录解析结果与 PDF 所列数量的差异
