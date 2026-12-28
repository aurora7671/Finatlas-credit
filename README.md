# 金融新闻能否提前提示企业信用恶化？

![AI 生成的研究情境插画：分析员核验新闻线索，背景为制造业厂区和货运港口](assets/credit-research-hero.png)

*这是一张 GPT 生成的概念插画，用于表现制造业再融资与港口融资两类分析背景；不是案例现场照片、原始报道截图，也不代表任何真实公司的具体场景。*

**真实研究场景：**机构信用分析员每天需要判断，哪些发行人的新闻值得升级人工审查。再融资困难、流动性紧张和重组消息可能出现在评级下调或债务事件之前，但也可能只是市场人士的预测。

**本项目要问的问题：**以新闻原始发布时间为观察时点，新闻中可追溯的风险信号，能否在结构化信用指标之外，帮助识别未来 12 个月内的评级下调或信用事件？这是研究问题，不是本项目已经得到的预测结果。


机构信贷与信用研究需要从财务指标之外的新闻、债务安排和经营披露中识别风险来源、传导机制及受影响对象。FinAtlas 的多维标注可用于构造这些信息抽取任务。本项目以本地 FinAtlas 基准数据中的真实案例说明这种做法；它不是已训练的信用评级器，也没有验证违约或评级预测效果。

本次先导筛选实际处理 **2,000 条本地记录**：关键词召回 **635 条候选**，其中 **2 篇报道**完成来源、日期和相关标注核对，生成 **4 条任务样本**。另有 **1 条贷款组合候选**因来源与日期未对齐而排除；剩余 **632 条候选**没有逐条人工审核。关键词数不是人工确认的信用样本规模。

[研究问题](#怎样把预警问题拆成可复核的新闻信号) · [真实案例](#两篇报道展示不同的融资风险) · [训练样本](#一篇报道如何对应多个任务) · [数据与方法](#如何复现本次先导筛选)

## 怎样把预警问题拆成可复核的新闻信号？

这不是凭空设定的题目。Tam Tran-The 在 2020 年公开的研究论文以 MassMutual 的评级下调监测为背景，研究怎样把公司新闻作为量化信用指标之外的风险信号。论文报告其新闻模型 AUC 超过 80%，并称加入定量基准后 AUC 和召回率各有超过 5% 的提升。本项目引用它作为真实机构研究场景的依据；这些指标是论文报告值，**不是本项目复现结果**。[论文：Modeling Institutional Credit Risk with Financial News](https://arxiv.org/abs/2004.08204)

| 机构问题 | FinAtlas 字段 | 可构造的抽取任务 |
| --- | --- | --- |
| 谁面临哪类融资风险？ | `Risk_Categories`, `Risk_Triplets` | 提取风险类别、来源及受影响对象 |
| 风险如何传导？ | `Causal_Paths` | 提取原因、机制和结果；逐项对照原文确定性 |
| 哪些机构参与融资？ | `Entity_Recognition`, `Entity_Relation_Extraction` | 识别实体和原始关系标签，另行复核方向与语义 |
| 哪些是事实，哪些是预测或传闻？ | `Wording_Rhetoric_Type` | 识别表述方式；这是文档级标注，不能直接当句级标签 |

FinAtlas 原始字段和数据说明见[上游仓库](https://github.com/PeterQLz/FinAtlas)。`Risk_Level` 是数据集风险标注，不是违约概率；风险敞口、融资压力、贷款分销预期和实际违约事件必须分开。

## 参考信用预测数据集怎样定义问题？

公开信用数据集的共同做法，是先说清楚一行代表什么、预测结果是什么、哪些信息在预测时点已经可用。它们的消费信贷人群与本项目的企业新闻不同，适合作为数据设计参照，不能直接拼接成同一个训练集。

| 公开参照 | 样本单位与结果 | 对本研究的启发 | 与本项目的差别 |
| --- | --- | --- | --- |
| [Home Credit Default Risk](https://www.kaggle.com/competitions/home-credit-default-risk/data) | 主表一行对应一笔贷款；训练表含 `TARGET`，测试表不含目标；历史征信、还款等放在相关表中 | 先固定贷款申请时点，再将申请前历史与目标分开，避免把未来信息放进特征 | 消费贷款申请人风险，不是企业评级下调或新闻风险 |
| [UCI Default of Credit Card Clients](https://archive.ics.uci.edu/dataset/350/defaultofcreditcardclients) | 30,000 位客户、23 个特征，研究目标是信用卡违约付款 | 结果标签有明确定义，且把历史还款、账单和额度作为特征 | 消费者样本，不适用于企业债券与新闻分析 |

本项目应沿用它们对“单位、时点、标签、特征”的明确要求，而不是借用它们的数据标签。建议的企业新闻样本单位、观察窗口、基线和评估方式见[研究设计](docs/research_design.md)。

## 从报道到可追溯样本

![方法流程图：从授权文本输入、关键词候选筛选，到案例核对和多任务样本](assets/workflow.svg)

*上图说明本次先导数据的处理路径。插画帮助读者进入研究情境；流程图说明数据怎样形成。两者都不替代案例来源与标签审计。*

## 两篇报道展示不同的融资风险

### 为什么 Remington 的再融资担忧不能写成既成违约？

路透报道援引 Moody’s 分析师对 Remington 2019 年到期债务再融资能力的担忧，并称公司正在与 Lazard 研究重组选择。前者是分析师观点，后者是报道中的公司行动；报道没有说再融资已经失败，也没有说公司已经违约。[公开转载报道](https://www.investing.com/news/stock-market-news/exclusive-us-gunmaker-remington-turns-to-debt-restructuring-advisors--sources-1157507)

本地记录的 `Risk_Triplets[0]` 将信用风险、再融资担忧和受影响的再融资能力连接起来。原始 `Causal_Paths[0]` 把“担心无法再融资”写成“无法再融资”，`Causal_Paths[1]` 又把聘请顾问说成被迫结果。这些是过度确定的原标注问题，已记入审计；它们不作为正确答案或金标。

**这是一条真实但只能事后审计的时间线：**2018-01-26 的 Reuters 报道记录了再融资担忧；Reuters 于 2018-03-26 报道 Remington 已于前一日申请 Chapter 11；本地 FinAtlas `Timestamp` 却是 2018-05-22。换句话说，若把本地时间当成新闻发布时间，目标事件已经发生，模型会看到“未来”信息。此案例适合演示时间泄漏和证据复核，不能按本地时间作为预测样本。[后续 Chapter 11 报道](https://www.investing.com/news/stock-market-news/gunmaker-remington-files-for-bankruptcy-1359253)

**来源日期冲突：**早期公开转载页标示 2018-01-26，本地 `Timestamp` 是 2018-05-22。来源文本哈希能将具体文本匹配至公开基准的一条记录，但不能自动修复本地时间字段。

<details>
<summary><strong>查看 Remington 的记录位置和标注依据</strong></summary>

- 本地行号（从 0 起）：`129`；文本 SHA-256：`431bbd15e8ed31d98d5d10d5ebff0c500289c776956f4f987139b5ef304aa856`
- 原始标注：`Risk_Triplets[0]`；质量审计对照：`Causal_Paths[0:2]`
- 项目样本：`CRED-REM-001`（原始风险三元组）、`CRED-REM-002`（事实状态与标注审计）
- 可筛选字段与完整来源链接见[案例工作簿](data/FinAtlas-Credit-casebook.xlsx)和[溯源表](data/provenance.csv)。新闻全文未在本项目重发。

</details>

### DP World 的贷款分销预期说明了什么？

2020-03-24 的报道写到，DP World 的 90 亿美元贷款已由两家银行全额包销，高级银团阶段已完成；受访银行人士预计，疫情引发的市场动荡可能削弱一般银团阶段的需求。[公开转载报道](https://www.maritimeprofessional.com/amp/news/reduced-appetite-expected-world-loan-356894)

本地 `Risk_Triplets[0]` 把市场动荡与 DP World 融资列为流动性风险。该标签指向融资安排和参与银行的市场环境，不能改写成 DP World 已违约、融资已经失败或评级已经下调。

时间线把“已发生的贷款安排”和“市场人士对后续分销的预期”分开：DP World 2021 年报回溯记载，母公司于 2020-02-17 签订 90 亿美元银团贷款，2020 年提取 79 亿美元；2020-03-24 的报道则预期一般银团阶段需求可能变弱。年报能佐证贷款及提取情况，不能证明当时的分销预测等同违约风险。[DP World 2021 年报](https://www.dpworld.com/egypt/-/media/project/dpwg/dpwg-tenant/corporate/global/media-files/annual-report-2021/dpw-annual-report-2021_financial-statements.pdf?rev=f95715a2ad3747bbb164274e11ccd06a#page=28) 年报佐证贷款安排与后续提取，不会把报道中的“一般银团需求可能走弱”变成已证实的违约或评级下调。

<details>
<summary><strong>查看 DP World 的记录位置和标注依据</strong></summary>

- 本地行号（从 0 起）：`864`；文本 SHA-256：`5ec9b47063fd1eeec3c6c90c41856281fccbef2cdf6c15e613549b7dd4bf0a00`
- 原始标注：`Risk_Triplets[0]`、`Causal_Paths[0]`、`Entity_Relation_Extraction[0]`
- 项目样本：`CRED-DPW-001`（风险三元组）、`CRED-DPW-002`（事实与预测区分）
- 本地 `Timestamp=2020-03-24` 与公开转载页日期一致；完整字段和来源链接见[案例工作簿](data/FinAtlas-Credit-casebook.xlsx)。

</details>

## 一篇报道如何对应多个任务？

每个 `source_document_id` 是原文 UTF-8 SHA-256。同一篇报道产生的多条样本必须在同一数据切分中，避免文档泄漏。样本字段是本项目定义的格式，不是 FinAtlas 原始 schema。

| 样本 | 任务 | 答案来源 | 状态 |
| --- | --- | --- | --- |
| `CRED-REM-001` | 风险类别、来源和对象 | FinAtlas `Risk_Triplets[0]` 原标注 | 原文和字段已核对；标签未独立重标 |
| `CRED-REM-002` | 观点确定性与标注审计 | 公开报道核对 + 项目人工解释 | 待第二位复核者复核 |
| `CRED-DPW-001` | 融资风险三元组 | FinAtlas `Risk_Triplets[0]` 原标注 | 原文和字段已核对；标签未独立重标 |
| `CRED-DPW-002` | 已发生安排与预测区分 | 公开报道核对 + 项目人工解释 | 待第二位复核者复核 |

下面展示一条实际 JSONL 记录的核心字段。完整字段、日期、来源和复核状态见 [`samples.jsonl`](data/samples.jsonl)。

```json
{
  "sample_id": "CRED-REM-001",
  "source_document_id": "431bbd15e8ed31d98d5d10d5ebff0c500289c776956f4f987139b5ef304aa856",
  "source_row_zero_based": 129,
  "task_type": "risk_exposure_extraction",
  "output": {
    "risk_category": "Credit Risk",
    "risk_source": "Moody's expressed concern that Remington will be unable to refinance debt maturing in April 2019",
    "affected_object": "Remington's debt refinancing capability"
  },
  "provenance": "FinAtlas 原始标注（保留原值）",
  "is_gold_label": false
}
```

`input_text_or_reference` 指向授权数据中的原文；本项目不包含新闻全文。样本不能在缺少原文输入的情况下直接用于模型训练。原始标注、项目人工解释和未复核状态分别列在 JSONL 和 Excel 中。

## 如何复现本次先导筛选？

输入文件是工作区 `FinAtlas_Bench_Final.parquet`，SHA-256：`77c7543f70803f50eeb3dbd4933047d05a214a80d940fd5cc186f70139c15d41`。项目没有复制该文件。

本地文件和公开仓库的 `FinAtlas_Bench.parquet` 都有 2,000 行、16 列；两者文件 SHA-256 不同。文本 SHA-256 对照发现 **1,968 条相同文本、32 条本地独有、32 条公开文件独有**。因此本地文件不是已确认相同版本；案例哈希匹配只证明具体文本相同。详见[筛选方法与版本核对](docs/methodology.md)。

```powershell
python -m pip install pandas pyarrow openpyxl python-docx
python scripts/build_project.py --input "<本地路径>/FinAtlas_Bench_Final.parquet"
```

脚本输出 JSONL、溯源 CSV、关键词候选日志、统计 JSON、案例工作簿和 Word 使用说明。所有统计都来自本次输入文件；完整统计见 [`screening_summary.json`](data/screening_summary.json)。

## 下载与使用

- [4 条项目样本（JSONL）](data/samples.jsonl)
- [样本到原文与标注的溯源表（CSV）](data/provenance.csv)
- [案例工作簿（Excel）](data/FinAtlas-Credit-casebook.xlsx)
- [工作簿使用说明（Word）](docs/FinAtlas-Credit-使用说明.docx) · [Markdown 版](docs/使用说明.md)
- [数据字段字典](docs/data_dictionary.md) · [筛选方法](docs/methodology.md) · [研究设计](docs/research_design.md) · [案例时间线](data/case_timeline.csv)

工作簿包含「使用指南」「案例索引」「原始标注」「训练样本」「筛选日志」「统计口径」「字段字典」七张表。它保留文本哈希和来源索引，不复制新闻全文。

## 许可与限制

FinAtlas 上游仓库 README 展示数据采用 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)；本项目对上游字段与标注保留署名及来源链接。Reuters 和其他出版方的新闻全文权利另行适用，因此此处只链接来源，不再发布全文。代码许可见 [`LICENSE`](LICENSE)。

本项目只展示文本信息抽取与数据构造。要研究评级下调或违约，需要另外取得有授权的未来评级/违约事件、财务与市场变量，并按严格可得时间建立标签和切分；这里没有训练、测试或预测结果。

## 复现与验收

逐项核对结果见[验收记录](docs/验收结果.md)。项目目标仓库为 [`aurora7671/Finatlas-credit`](https://github.com/aurora7671/Finatlas-credit)。
