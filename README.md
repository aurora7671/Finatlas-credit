# FinAtlas-Credit · 企业信用评级下调预测

本项目研究如何利用 [FinAtlas](https://github.com/PeterQLz/FinAtlas) 训练金融文本模型，并将提取的风险信息用于**预测企业未来 90 天内的长期发行人信用评级下调概率**。研究对象为未来一年内有债务到期的美国非金融企业债发行人。

[下载信用研究工作簿](data/FinAtlas-Credit.xlsx) · [训练样例](examples/sft-preview.jsonl) · [数据转换脚本](scripts/build_credit.py) · [样本统计与复现方法](docs/credit-study.md)

## 1. 研究背景与动机

企业的债务到期表能告诉研究员下一笔本金何时到期。要判断企业能否及时筹到资金，还要跟踪它与银行的谈判、新债的发行进度和授信条件。这些变化往往首先见于新闻和公司公告。

[Tran-The（2020）](https://aaai-kdf2020.github.io/assets/pdfs/kdf2020_paper_17.pdf) 将金融新闻与量化指标结合，用于预测信用评级下调。[Nygaard 等（2024）](https://aclanthology.org/2024.emnlp-industry.32/) 介绍了银行如何从客户新闻中筛选与信用风险相关的事件，并通知负责该客户的信贷人员。

在这类任务中，情感极性可以概括报道的倾向，却很难区分“公司正在洽谈融资”和“公司已经获得资金”。即使两篇报道的语气相近，它们对短期偿债能力的含义也可能不同。

**信用团队如何从新闻中识别谁在承担风险、融资进展到了哪一步，并将这些信息用于企业评级下调预警？**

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

## 4. 模型训练、文本测评与评级预测

**金融文本模型。** 将两类样本用于多任务监督微调。训练时分别采样风险和措辞任务，使模型既能提取风险来源，也能定位支持判断的原文证据。

**文本测评。** 让微调前后的模型在相同指令下独立阅读 Bench 新闻。分别对照原标注，检查模型能否找对风险对象和风险来源、判断主要措辞类型。第 5 节的 DP World 报道用于展示预期输出，单独留出，不参与训练或测评计分。

**发行人月度特征。** 用同一个文本模型处理过去 30 天的企业新闻，对每篇报道分别执行两项任务。按[发行人和融资交易](docs/research_design.md)合并结果，统计筹资受阻事件、待确认的融资计划和已完成的融资安排。训练样本来自两组独立语料，两类信息在分析同一篇新报道时汇合。

**评级预测模型。** 每家企业每月形成一条记录，将新闻特征与杠杆率、现金对到期债务的覆盖、债券利差和当前评级合并。采用正则化逻辑回归估计降级概率，预测标签取自随后 90 天内评级机构公布的长期发行人评级行动。

![图 3　过去 30 天收集新闻，月末排序，未来 90 天验证评级行动](assets/credit/window.png)

## 5. 案例分析与模型预期输出：DP World 银团贷款

### 输入｜一篇真实的融资新闻

**[Reduced appetite expected for DP World’s US$9bn loan](https://www.maritimeprofessional.com/amp/news/reduced-appetite-expected-world-loan-356894)** · LPC · 2020 年 3 月 24 日

花旗集团和德意志银行已全额包销 DP World 的 90 亿美元贷款，首轮银团组建按原条件结束。疫情引发市场动荡后，一位受访银行人士预计，下一轮分销可能难以吸引足够多的银行分担贷款。部分首轮参与行原本打算借此减少自己持有的贷款份额。

> The loan was fully underwritten by Citigroup and Deutsche Bank […]
>
> “I don’t think general syndication will be as successful now as initially contemplated,” the first banker said.

**给模型的任务**　请根据报道指出哪些对象面临什么风险，区分已经确认的融资进展与受访者的预期，并引用原文支持判断。

### 预期输出｜谁面临风险，哪些事已经发生？

以下是本项目根据新闻全文和 FinAtlas-Bench 第 854 行（从零计）编写的参考答案。表中按风险暴露与措辞差异两项任务列出预期输出。

| 任务 | 预期标注 | 原文依据 |
|---|---|---|
| 风险暴露 · 贷款融资 | 流动性风险。市场动荡可能削弱其他银行参与这笔贷款的意愿。 | “market turmoil caused by the coronavirus” |
| 风险暴露 · 首轮参与行 | 流动性风险。若分销不及预期，希望缩减份额的银行可能保留更多贷款敞口。 | “expectation of a significant scale back” |
| 措辞差异 · 已确认事实 | 花旗和德意志银行已全额包销，首轮银团组建已结束。 | “fully underwritten” 和 “senior closed with unchanged terms” |
| 措辞差异 · 主观预期 | 对后续分销效果的判断来自受访银行人士。报道发布时，下一轮的结果仍未确定。 | “I don’t think” 和 “will be as successful” |

### 信用分析｜这条新闻应给 DP World 记一次筹资受阻吗？

**本次不新增。** 银行担心的是能否把贷款份额分给其他机构。报道已确认包销安排，却没有说银行撤回了承诺，也没有确认借款人已收到资金。若把“银行可能难以转出份额”记成“企业没能借到钱”，就会在借款人的月度记录中多计一次风险事件。

按第 4 节的特征定义，这篇报道可以整理成下面的信用事件记录。这里的数字表示本条新闻对事件计数的贡献。

~~~json
{
  "issuer": "DP World",
  "as_of": "2020-03-24",
  "underwriting_status": "confirmed",
  "bank_distribution_pressure": "expected",
  "funds_received": "unknown",
  "issuer_funding_setback_increment": 0
}
~~~

**如何核对参考答案？** 在这条情感极性为 `NEUTRAL` 的样本中，Bench 的实体关系标注列出 DP World 与七家银行，宏观背景和因果路径记录了市场动荡如何影响银行的参与意愿。它们为风险归属提供上下文。全文措辞标签为 `SUBJECTIVE_PROJECTION`，上表进一步按原文区分事实和预期。上述信用事件字段由本项目定义。

<details>
<summary>查看 FinAtlas-Bench 第 854 行的五维原始字段（从零计）</summary>

以下摘录与贷款相关的第一组实体关系，保留两条风险记录。数组字段按 JSON 展开。

~~~json
{
  "Macro_Event": [
    {
      "anchor": "Coronavirus market turmoil reduces loan appetite",
      "confidence": "High"
    }
  ],
  "Risk_Triplets": [
    {
      "risk_category": "Liquidity Risk",
      "risk_source": "market turmoil caused by coronavirus",
      "affected_object": "DP World's US$9bn loan financing"
    },
    {
      "risk_category": "Liquidity Risk",
      "risk_source": "reduced syndication success",
      "affected_object": "Banks in senior syndication expecting scaleback"
    }
  ],
  "Entity_Relation_Extraction": [
    {
      "Relation": "INVESTMENT_FINANCING",
      "Clean_Entities": [
        "DP World",
        "Citigroup",
        "Deutsche Bank",
        "Abu Dhabi Commercial Bank",
        "MUFG",
        "Emirates NBD",
        "First Abu Dhabi Bank",
        "HSBC"
      ]
    }
  ],
  "Causal_Paths": [
    {
      "Chain_ID": 1,
      "Cause": "Market turmoil caused by the coronavirus",
      "Mechanism": "Banks' risk aversion increases and they face higher cost of funds, reducing their willingness to participate",
      "Effect": "Weakened appetite for DP World's US$9bn loan financing"
    }
  ],
  "Wording_Rhetoric_Type": "SUBJECTIVE_PROJECTION"
}
~~~

</details>

[工作簿「标注映射」](data/FinAtlas-Credit.xlsx) · [样本来源与核验](docs/methodology.md) · 本例仅示范文本标注，不纳入美国发行人预测面板。

## 6. 数据来源与引用

- **FinAtlas 团队** · [原始项目与数据说明](https://github.com/PeterQLz/FinAtlas) · [上游版本参考](https://github.com/PeterQLz/FinAtlas/tree/bc00a1d0ba7ee2c9526a0edd576ce887162f6958)。本案例选用 Risk、Wording 的 10.2 快照及独立 Bench，具体文件以[哈希清单](examples/counts.json)为准。
- **FinAtlas-FX** · [汇率预测样本构造案例](https://github.com/RamboLQX/FinAtlas-FX/tree/5987490857d7ba23e9955ff2352de355b659bbec)。本项目借鉴其从同一篇报道设计多维问题的方法。
- **研究依据** · [Tran-The, 2020](https://aaai-kdf2020.github.io/assets/pdfs/kdf2020_paper_17.pdf) · [Nygaard et al., EMNLP Industry 2024](https://aclanthology.org/2024.emnlp-industry.32/)。

引用本案例时，请同时注明原始 FinAtlas 项目和所用快照。项目对原标注做筛选、格式转换和中文摘要，并另编任务指令。FinAtlas 衍生标注沿用上游标示的 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)，新闻原文权利归原出版方，代码许可见 [LICENSE](LICENSE)。

[样本复现](docs/credit-study.md) · [字段字典](docs/data_dictionary.md) · [数据与练习索引](data/README.md)
