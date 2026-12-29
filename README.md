# FinAtlas-Credit · 企业信用评级下调预测

本项目研究如何利用 [FinAtlas](https://github.com/PeterQLz/FinAtlas) 训练金融文本模型，并将提取的风险信息用于**预测企业未来 90 天内的长期发行人信用评级下调概率**。研究对象为未来一年内有债务到期的美国非金融企业债发行人。

[下载信用研究工作簿](data/FinAtlas-Credit.xlsx) · [训练样例](examples/sft-preview.jsonl) · [数据转换脚本](scripts/build_credit.py) · [样本统计与复现方法](docs/credit-study.md)

## 1. 研究背景与动机

企业的债务到期表能告诉研究员下一笔本金何时到期。要判断企业能否及时筹到资金，还要跟踪它与银行的谈判、新债的发行进度和授信条件。这些变化往往首先见于新闻和公司公告。

[Tran-The（2020）](https://aaai-kdf2020.github.io/assets/pdfs/kdf2020_paper_17.pdf) 将金融新闻与量化指标结合，用于预测信用评级下调。[Nygaard 等（2024）](https://aclanthology.org/2024.emnlp-industry.32/) 介绍了银行如何从客户新闻中筛选与信用风险相关的事件，并通知负责该客户的信贷人员。

在这类任务中，情感极性可以概括报道的倾向，却很难区分“公司正在洽谈融资”和“公司已经获得资金”。即使两篇报道的语气相近，它们对短期偿债能力的含义也可能不同。

我们的研究问题是，**在财务指标、市场价格和新闻情绪之外，识别风险承担主体与融资进展，能否帮助信用团队更早发现可能被降级的企业？**

![图 1　FinAtlas 训练阅读模型，独立新闻与财务数据按发行人月度汇合，历史评级用于验证](assets/credit/framework.png)

## 2. FinAtlas 训练语料与任务选择

[FinAtlas](https://github.com/PeterQLz/FinAtlas) 从金融新闻、财务报告和社交媒体等来源构建语料，为金融情感分析（FSA）提供五个维度的标注。研究者可以用 FINS 评估候选语料对研究任务的支持程度，从 FinAtlas-SFT 选取监督训练样本，再用 FinAtlas-Bench 独立评估模型的金融文本理解能力。

**表 1　FinAtlas 可用训练语料及其在信用研究中的用途**

| FinAtlas-SFT 语料（按标注维度） | 可提取的信息 | 在信用模型中的用途 |
|---|---|---|
| 风险暴露 · Risk Exposure | 风险类别、来源和受影响对象 | 区分企业筹资困难与银行贷款分销压力 |
| 措辞差异 · Wording Difference | 陈述类型及支持判断的原文词组 | 区分拟议融资、预期安排与已披露事实 |
| 实体关系 · Entity Relationship | 企业、银行、担保方及其关系 | 将同一笔交易中的风险归到相应主体 |
| 因果关系 · Causal Relationship | 报道描述的原因、传导机制与结果 | 追踪经营现金流下降如何影响再融资能力 |
| 宏观背景 · Macro Context | 宏观事件与市场环境 | 在利率上行等共同冲击下比较不同企业的融资压力 |

本案例选取**风险暴露和措辞差异**两类语料。前者定位承压的企业及业务，后者帮助判断报道中的融资安排到了哪一步。这两类信息共同决定哪些新闻应进入发行人的月度风险记录。

## 3. 从 FinAtlas 标注构建训练样本

从两份 FinAtlas-SFT 文件中选取新闻和财务报告，按融资、债务、流动性及偿付等关键词筛选正文，并与 FinAtlas-Bench 比对去重，得到 **345 条候选监督样本**，其中风险暴露 53 条、措辞差异 292 条。

![图 2　从两份 SFT 的 5,000 条记录筛出 368 条，移除 23 条重合记录，得到 345 条候选任务](assets/credit/selection.png)

[工作簿](data/FinAtlas-Credit.xlsx) 的「训练样例」选录 12 条记录。以下两例分别对应 R01 和 W01。转换时，将原文作为模型输入（input），为对应任务编写指令（instruction），保留 FinAtlas 的结构化答案（output）。[JSONL](examples/sft-preview.jsonl) 中的 input_reference 指向完整输入。

### 3.1 风险暴露：识别承压企业与风险来源

> third profit warning in four months and said it was talking to lenders to shore up its balance sheet
>
> — Risk SFT · 第 766 行（从零计）

Carpetright 在四个月内第三次发布盈利预警，并与贷款人商谈改善财务状况的方案。输入这篇新闻后，模型需要提取风险等级、类别、来源和受影响对象。

~~~json
{
  "instruction": "Extract financial risk exposure. Return JSON with risk_level, risk_categories, risk_source and affected_object.",
  "input_reference": "FinAtlas_Risk_SFT_10.2.parquet / row 766 / prompt",
  "output": {
    "risk_level": "High Risk",
    "risk_categories": [
      "Market Risk",
      "Credit Risk",
      "Liquidity Risk"
    ],
    "risk_source": "third profit warning in four months and said it was talking to lenders to shore up its balance sheet",
    "affected_object": "Carpetright"
  }
}
~~~


信用模型可以据此把事件归到 Carpetright 名下，同时保留信用和流动性风险。月末汇总时，同一篇报道涉及多类风险，融资事件仍只计一次。

### 3.2 措辞差异：识别融资安排的确定性

> BRIEF-Crane Co Files For Potential Debt Shelf Offering, Size Not Disclosed
>
> — Wording SFT · 第 1021 行（从零计）

Crane Co 提交了一项潜在债务发行申请。FinAtlas 标注保留了两个关键短语，分别指出发行仍处于计划阶段、规模尚未披露。

~~~json
{
  "instruction": "Identify the rhetoric of the main financial claim. Return JSON with rhetoric_type and anchor_words.",
  "input_reference": "FinAtlas_Wording_SFT_10.2.parquet / row 1021 / prompt",
  "output": {
    "rhetoric_type": "Forward_Looking_Hedging",
    "anchor_words": [
      "Potential Debt Shelf Offering",
      "Size Not Disclosed"
    ]
  }
}
~~~

措辞标签保留表达的确定性，具体交易阶段由本项目根据原文另行编码。这条新闻记为“已提交申请”。如果后续公告确认发行完成，再更新同一笔交易的状态。由此，模型能分别使用融资计划与实际筹资进展两类信号。

### 3.3 同一篇新闻的多维评估：DP World 银团融资

2020 年 3 月 24 日，[LPC 报道](https://www.maritimeprofessional.com/amp/news/reduced-appetite-expected-world-loan-356894)称，DP World 的 90 亿美元融资已有花旗和德意志银行全额包销。受访银行人士却担心，市场动荡会降低其他银行参与后续分销的意愿。

> The loan was fully underwritten by Citigroup and Deutsche Bank
>
> I don’t think general syndication will be as successful now as initially contemplated

第一句陈述已经获得的承诺，第二句表达银行人士对后续分销的预期。将同一篇报道作为输入，下面四个问题分别调用不同标注。表中答案为中文摘要，问题由本项目编写。

| 维度与原始字段 | 给模型的任务 | 标注支持的回答 |
|---|---|---|
| 实体关系 · `Entity_Relation_Extraction[0]` | 识别参与融资的机构 | DP World 与花旗、德意志银行等机构存在融资关系。包销角色由报道确认。 |
| 风险暴露 · `Risk_Triplets[0:2]` | 区分两项流动性风险各自的对象 | 一项涉及贷款融资，另一项涉及希望缩减承诺份额的参与行。 |
| 因果关系 · `Causal_Paths[0]` | 解释报道如何将市场动荡与分销需求联系起来 | 银行风险偏好下降、资金成本上升，可能削弱参与意愿。 |
| 措辞差异 · `Wording_Rhetoric_Type` | 判断全文的主要表达类型 | 原标签为 `SUBJECTIVE_PROJECTION`。上面的两处引文用于说明判断依据。 |

**信用特征如何记账。** 若一家银行承诺 8 亿美元、计划留存 6 亿美元，就需要分出 2 亿美元。分出不足时，银行可能持有更多敞口。该示例支持记录“银行分销承压”，企业偿债能力是否恶化仍需其他证据。

本例取自 FinAtlas-Bench 公开快照第 854 行，单列为阅读评估题。它与 345 条候选训练任务分开，也不进入美国发行人预测面板。[字段对照](data/FinAtlas-Credit.xlsx) · [核验说明](docs/methodology.md)

## 4. 模型训练与评级预测

**金融文本模型。** 将两类样本用于多任务监督微调。训练时分别采样风险和措辞任务，使模型既能提取风险来源，也能定位支持判断的原文证据。随后用 FinAtlas-Bench 评估对应维度的理解能力。

**发行人月度特征。** 用同一个文本模型处理过去 30 天的企业新闻，对每篇报道分别执行两项任务。按[发行人和融资交易](docs/research_design.md)合并结果，统计筹资受阻事件、待确认的融资计划和已完成的融资安排。训练样本来自两组独立语料，两类信息在分析同一篇新报道时汇合。

**评级预测模型。** 每家企业每月形成一条记录，将新闻特征与杠杆率、现金对到期债务的覆盖、债券利差和当前评级合并。采用正则化逻辑回归估计降级概率，预测标签取自随后 90 天内评级机构公布的长期发行人评级行动。

![图 3　过去 30 天收集新闻，月末排序，未来 90 天验证评级行动](assets/credit/window.png)

## 5. 实验设计与贡献检验

假设债券研究团队每月能深入复核 5% 的发行人。四组模型使用相同的观察期、发行人和复核名额，按月末预测概率排序。主要指标是实际发生的降级事件中，有多少在此前 90 天内至少进入过一次复核名单。

| 对照 | 控制条件与新增信息 | 目的 |
|---|---|---|
| M0 | 财务、市场及评级 | 测量结构化信息的预测能力 |
| M1 | M0 加新闻量、覆盖标记和情感极性 | 测量传统 FSA 的增量 |
| M2 | M1 加同批全文的冻结向量 | 控制全文语义信息 |
| M3 | M2 加风险对象、风险类别及措辞特征 | 检验 FinAtlas 结构化信息的增量 |

比较 M3 与 M2，检验风险对象和措辞证据在全文语义之外的预测价值。再固定特征定义和提取指令，比较同一基座模型经 FinAtlas-SFT 微调前后的表现，分别观察文本理解和信用预警两项任务的变化。

## 6. 数据来源与引用

- **FinAtlas 团队** · [原始项目与数据说明](https://github.com/PeterQLz/FinAtlas) · [上游版本参考](https://github.com/PeterQLz/FinAtlas/tree/bc00a1d0ba7ee2c9526a0edd576ce887162f6958)。本案例选用 Risk、Wording 的 10.2 快照及独立 Bench，具体文件以[哈希清单](examples/counts.json)为准。
- **FinAtlas-FX** · [汇率预测样本构造案例](https://github.com/RamboLQX/FinAtlas-FX/tree/5987490857d7ba23e9955ff2352de355b659bbec)。本项目借鉴其从同一篇报道设计多维问题的方法。
- **研究依据** · [Tran-The, 2020](https://aaai-kdf2020.github.io/assets/pdfs/kdf2020_paper_17.pdf) · [Nygaard et al., EMNLP Industry 2024](https://aclanthology.org/2024.emnlp-industry.32/)。

引用本案例时，请同时注明原始 FinAtlas 项目和所用快照。项目对原标注做筛选、格式转换和中文摘要，并另编任务指令。FinAtlas 衍生标注沿用上游标示的 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)，新闻原文权利归原出版方，代码许可见 [LICENSE](LICENSE)。

[样本复现](docs/credit-study.md) · [字段字典](docs/data_dictionary.md) · [数据与练习索引](data/README.md)
