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

## 案例分析｜DP World 的贷款分销可能遇冷，是否意味着企业融资受阻？

[2020 年 3 月 24 日的 LPC 报道](https://www.maritimeprofessional.com/amp/news/reduced-appetite-expected-world-loan-356894)提到，DP World 的 90 亿美元贷款已由花旗和德意志银行全额包销。银团贷款的后续分销，是邀请其他银行分担贷款份额。第一轮银团组建已按原条件结束，受访银行人士却预计，下一轮可能较难吸引更多银行加入。

**如果你负责跟踪 DP World 的信用风险，这一天应不应该给它记一次“融资受阻”？** 这篇新闻在 FinAtlas-Bench 中的情感极性为 `NEUTRAL`。要决定如何记录这笔交易，还得看谁承担风险、哪一步已经完成，以及哪一步仍是预期。

### 同一篇报道的五维标注

下表按信用分析师阅读这篇报道的顺序列出五个问题。第三列为 Bench 原标注的中文摘要，第四列是本项目依据报道作出的信用解读。

| 维度 | 阅读问题 | Bench 标注摘要 | 对这笔贷款的解读 |
|---|---|---|---|
| 实体关系 | 谁借款，谁负责包销？ | 融资关系涉及 DP World 和七家银行。 | 报道确认 DP World 是借款人，花旗与德意志银行负责全额包销。其余五家银行参与了第一轮银团。 |
| 宏观背景 | 哪个外部事件改变了融资环境？ | 疫情引发市场动荡，银行参与贷款的意愿减弱。 | 需求变化发生在市场动荡期间，仅凭这段描述无法判断企业自身的偿债能力是否下降。 |
| 因果关系 | 市场动荡如何影响后续分销？ | 银行风险偏好下降，资金成本上升，参与意愿随之减弱。 | 新银行若不愿加入，原有参与行就更难把部分贷款份额转出去。 |
| 风险暴露 | 哪些对象可能受到影响？ | 两条流动性风险标注分别指向这笔贷款融资，以及希望缩减份额的首轮参与行。 | 贷款分销可能放缓，部分银行也可能被迫保留比计划更多的敞口。两项风险应分开记录。 |
| 措辞差异 | 哪些进展已确认，哪些仍是预期？ | 全文标为 `SUBJECTIVE_PROJECTION`，即主观预测。 | 原文 “fully underwritten” 确认包销安排。“I don’t think” 引出受访者对下一轮分销的判断。 |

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

### 从原文证据到信用事件记录

下表是本项目根据报道发布当日可获得的信息所做的信用任务标注。

| 记录对象 | 事件 | 本次标注 | 依据 |
|---|---|---|---|
| DP World 的贷款 | 全额包销 | 已确认 | 报道明确给出两家包销行，首轮银团已按原条件结束。 |
| 希望缩减份额的首轮参与行 | 后续分销承压 | 受访者预期 | 一位银行人士预计下一轮需求减弱，同时仍认为分销可能延期完成。 |
| DP World | 企业筹资受阻 | **本次不新增记录** | 报道没有确认包销承诺撤回或借款人未能取得资金。贷款是否已到账也需另查。 |

因此，**这篇新闻可以提示银行端的潜在分销压力，但不足以给 DP World 记一次筹资受阻。** 如果把“预计难以转出贷款份额”读成“企业未能借到钱”，月末就会给借款人多计一次风险事件。第 4 节用风险暴露识别受影响对象，用措辞差异区分已发生的事件和预期。

本例来自 [FinAtlas-Bench](https://github.com/PeterQLz/FinAtlas)，仅用于展示标注方法，独立于第 3 节的 345 条候选训练任务和美国发行人预测面板。[工作簿](data/FinAtlas-Credit.xlsx) · [来源核验](docs/methodology.md)

## 4. 模型训练、文本测评与评级预测

**金融文本模型。** 将两类样本用于多任务监督微调。训练时分别采样风险和措辞任务，使模型既能提取风险来源，也能定位支持判断的原文证据。

**文本测评。** 让微调前后的模型在相同指令下独立阅读 Bench 新闻。分别对照原标注，检查模型能否找对风险对象和风险来源、判断主要措辞类型。上面的 DP World 案例用于讲解，不计入比较得分。第 5 节再检验这些能力是否有助于提前识别降级。

**发行人月度特征。** 用同一个文本模型处理过去 30 天的企业新闻，对每篇报道分别执行两项任务。按[发行人和融资交易](docs/research_design.md)合并结果，统计筹资受阻事件、待确认的融资计划和已完成的融资安排。训练样本来自两组独立语料，两类信息在分析同一篇新报道时汇合。

**评级预测模型。** 每家企业每月形成一条记录，将新闻特征与杠杆率、现金对到期债务的覆盖、债券利差和当前评级合并。采用正则化逻辑回归估计降级概率，预测标签取自随后 90 天内评级机构公布的长期发行人评级行动。

![图 3　过去 30 天收集新闻，月末排序，未来 90 天验证评级行动](assets/credit/window.png)

## 5. 预警效果检验：同样的复核名额，能否提前发现更多降级事件？

假设研究团队每月只能深入复核 5% 的发行人。若当月有 1,000 家符合条件，团队就只能选出 50 家。每组模型都给同一批企业排序，选出风险最高的 50 家。随后查阅评级机构的历史记录，看哪份名单提前覆盖了更多实际降级事件。

| 模型 | 排名时可以使用的信息 | 这一步检验什么？ |
|---|---|---|
| M0 | 财务指标、市场价格和当前评级 | 只看结构化数据能提前发现多少次降级？ |
| M1 | M0 加新闻数量、是否有报道及情感极性 | 新闻覆盖和情绪能提供多少额外信息？ |
| M2 | M1 加同批新闻全文的向量表示，文本编码器参数固定 | 保留全文语义后，预警覆盖率是否提高？ |
| M3 | M2 加风险对象、风险类别和措辞特征 | 明确区分谁承压、事件是否已发生，还能否发现更多降级？ |

**怎样算提前发现？** 对每次实际降级，回看此前 90 天内发行人符合筛选条件的各个月末。只要有一次进入当月前 5%，该事件就算命中一次。没有合格月末的事件不进入分母。比如，某企业在 5 月底和 6 月底都入选，7 月发生一次降级，只计一次命中。

**重点比较 M3 和 M2。** 两组都能使用同一批新闻的全文信息，只有 M3 额外使用 FinAtlas 提取的结构化特征。比较两组命中事件占全部可预警事件的比例，就能检验这些特征是否改善了信用预警。另在 M3 中固定提取指令与特征口径，分别用微调前后的同一基座模型提取特征，检验 FinAtlas-SFT 训练带来的变化。[时间切分与评价口径](docs/credit-study.md)

## 6. 数据来源与引用

- **FinAtlas 团队** · [原始项目与数据说明](https://github.com/PeterQLz/FinAtlas) · [上游版本参考](https://github.com/PeterQLz/FinAtlas/tree/bc00a1d0ba7ee2c9526a0edd576ce887162f6958)。本案例选用 Risk、Wording 的 10.2 快照及独立 Bench，具体文件以[哈希清单](examples/counts.json)为准。
- **FinAtlas-FX** · [汇率预测样本构造案例](https://github.com/RamboLQX/FinAtlas-FX/tree/5987490857d7ba23e9955ff2352de355b659bbec)。本项目借鉴其从同一篇报道设计多维问题的方法。
- **研究依据** · [Tran-The, 2020](https://aaai-kdf2020.github.io/assets/pdfs/kdf2020_paper_17.pdf) · [Nygaard et al., EMNLP Industry 2024](https://aclanthology.org/2024.emnlp-industry.32/)。

引用本案例时，请同时注明原始 FinAtlas 项目和所用快照。项目对原标注做筛选、格式转换和中文摘要，并另编任务指令。FinAtlas 衍生标注沿用上游标示的 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)，新闻原文权利归原出版方，代码许可见 [LICENSE](LICENSE)。

[样本复现](docs/credit-study.md) · [字段字典](docs/data_dictionary.md) · [数据与练习索引](data/README.md)
