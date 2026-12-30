# FinAtlas-Credit · 企业信用评级下调预测

我们关注未来一年内有债务到期的美国非金融企业债发行人。研究的目标是结合金融新闻、财务数据和市场价格，**预测这些企业的长期发行人信用评级在未来 90 天内下调的概率**。

为此，我们先用 [FinAtlas](https://github.com/PeterQLz/FinAtlas) 的标注训练语言模型，让它从报道中识别风险承担方和融资进展，再将这些信息用于评级预测。

![图 1　FinAtlas-SFT 用于微调金融文本标注模型，FinAtlas-Bench 用于独立测评。我们按月汇总新闻中的风险对象和融资进展，结合财务和市场指标，预测企业未来 90 天的评级下调概率。](assets/credit/framework.png)

[下载信用研究工作簿](data/FinAtlas-Credit.xlsx) · [训练样例](examples/sft-preview.jsonl) · [数据转换脚本](scripts/build_credit.py) · [样本统计与复现方法](docs/credit-study.md)

## 1. 研究背景与动机

一家企业下季度有一笔债券到期。月末复核时，研究员从债务到期表上能查到要还多少钱，却还得从公告和新闻中核实**企业为偿债安排的再融资进展到了哪一步**。

**为什么要读新闻？** [Tran-The（2020）](https://aaai-kdf2020.github.io/assets/pdfs/kdf2020_paper_17.pdf) 将新闻模型的预测结果与量化信用指标结合，改善了对未来一年评级下调的识别。摩根大通的 [Nygaard 等（2024）](https://aclanthology.org/2024.emnlp-industry.32/) 则把新闻监测用于日常信贷工作，自动筛选可能影响客户信用状况的事件，提醒负责该客户的信贷人员。

**新闻的情绪能告诉我们多少？** [Gheidi、Jeon 与 Li（2026，工作论文）](https://experts.mcmaster.ca/scholarly-works/4031393) 发现，即使考虑了信用利差等常用指标，从新闻中提取的信用风险信号仍有助于预测评级下调和违约，而新闻的情感倾向未能充分反映这些信息。

以再融资为例，“公司已提交发债申请”和“公司已收到募集资金”都可能出现在语气中性的公告里。前一句只能确认申请已提交，后一句才说明资金已经到账。同一笔贷款涉及多家机构时，还要分清谁在承担风险。银行担心贷款份额难以转给其他机构，借款企业却可能已经获得包销承诺。

**我们希望模型从报道中识别什么？** [Chen 等（ACL 2024）](https://aclanthology.org/2024.acl-long.402/) 在事件级金融情感分析中，将情感判断与具体企业和事件对应起来。[穆迪（2026，研究白皮书）](https://www.moodys.com/web/en/us/site-assets/moodys-the-signal-in-the-news-final-whitepaper.pdf) 将报道拆成与企业相关的陈述，区分潜在风险的早期信号和对已发生或已披露事件的描述。沿着这一思路，我们把再融资分析拆成两个标注问题。

- **风险暴露**　报道中的风险由谁承担？哪项融资安排受到影响？
- **措辞差异**　哪些进展已有明确披露？哪些仍是计划或受访者的预期？

我们从 [FinAtlas](https://github.com/PeterQLz/FinAtlas) 的五维框架中选出这两个维度，用 FinAtlas-SFT 的标注训练融资事件标注模型，用 FinAtlas-Bench 独立检查模型能否读准风险对象和措辞。随后，我们按企业逐月汇总融资进展，结合财务和市场数据，研究这些信息能否帮助我们提前识别**未来 90 天内可能被下调评级的企业**。验证这一预测所需的实际降级记录来自评级机构的历史公告。

## 2. FinAtlas 训练语料与任务选择

[FinAtlas](https://github.com/PeterQLz/FinAtlas) 为金融新闻、财务报告和社交媒体文本提供了五个维度的金融情感分析（FSA）标注。选取语料时，可以用 FINS 考察各类文本能在多大程度上支持研究任务。我们从 FinAtlas-SFT 中筛选训练样本，另用 FinAtlas-Bench 检查模型在新文本上的标注表现。

**表 1　FinAtlas 可用训练语料及其在信用研究中的用途**

| FinAtlas-SFT 语料（按标注维度） | 可提取的信息 | 在信用模型中的用途 |
|---|---|---|
| 风险暴露 · Risk Exposure | 风险类别、来源和受影响对象 | 区分企业筹资困难与银行贷款分销压力 |
| 措辞差异 · Wording Difference | 陈述类型及支持判断的原文词组 | 区分拟议融资、预期安排与已披露事实 |
| 实体关系 · Entity Relationship | 企业、银行、担保方及其关系 | 将同一笔交易中的风险归到相应主体 |
| 因果关系 · Causal Relationship | 报道描述的原因、传导机制与结果 | 追踪经营现金流下降如何影响再融资能力 |
| 宏观背景 · Macro Context | 宏观事件与市场环境 | 在利率上行等共同冲击下比较不同企业的融资压力 |

在这项研究中，我们选取了**风险暴露**和**措辞差异**两类语料。前者帮助我们识别哪些企业或业务受到影响，后者让我们能从原文中找出判断融资进展的依据。比如，即使银行担心贷款难以分销，我们也不能据此判断借款企业已经遭到拒贷。

## 3. 从 FinAtlas 标注构建训练样本

我们先从两份 FinAtlas-SFT 文件中选出新闻和财务报告，再用融资、债务、流动性和偿付等关键词检索正文。剔除与 FinAtlas-Bench 重合的记录后，我们得到 **345 条候选监督样本**，其中风险暴露 53 条、措辞差异 292 条。

![图 2　从两份 SFT 的 5,000 条记录筛出 368 条，移除 23 条重合记录，得到 345 条候选任务](assets/credit/selection.png)

我们为每条样本编写任务指令（`instruction`），以原文为输入（`input`），保留 FinAtlas 的结构化标注作为参考答案（`output`）。[工作簿](data/FinAtlas-Credit.xlsx) 收录了 12 条样例，下面选取其中的 R01 和 W01。[JSONL](examples/sft-preview.jsonl) 中的 `input_reference` 标明了原文所在的文件和行号。

### 3.1 风险暴露：识别承压企业与风险来源

> third profit warning in four months and said it was talking to lenders to shore up its balance sheet
>
> — Risk SFT · 第 766 行（从零计）

Carpetright 在四个月内第三次发布盈利预警，并与贷款机构商谈如何改善财务状况。我们希望模型从报道中找出面临风险的企业、风险来源以及相应的风险等级和类别。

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

这条样本同时标出了市场、信用和流动性三类风险。我们保留全部类别，月末统计时只把 Carpetright 与贷款机构的这次谈判计作一件事。

### 3.2 措辞差异：识别融资安排的确定性

> BRIEF-Crane Co Files For Potential Debt Shelf Offering, Size Not Disclosed
>
> — Wording SFT · 第 1021 行（从零计）

Crane Co 已提交债务证券发行注册申请。标题中的 “Potential Debt Shelf Offering” 表明公司仍在为可能的发行做准备，“Size Not Disclosed” 则说明发行规模尚未披露。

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

我们根据模型标出的词组回到原文核对交易进展，先将这笔融资记为“已提交申请”。如果公司随后公告发行完成，我们才从公告发布之日起更新这笔交易的状态。

## 4. 模型训练、文本测评与评级预测

我们分两步做预测。第一步训练语言模型，逐篇标注新闻。第二步把同一家企业过去 30 天内的融资进展汇总起来，结合财务和市场数据，估计未来 90 天内评级下调的概率。两个模型的训练数据和判断依据各不相同。

### 4.1 用 FinAtlas-SFT 训练文本标注模型

第 3 节的两类样本共用一个语言模型。微调时，我们会从复核后的两组样本中交替抽取训练数据。模型根据指令阅读原文并生成标注。训练时，我们根据模型输出与 FinAtlas 参考答案之间的差异调整模型参数。

以第 3 节的两条新闻为例，读到 Carpetright 的报道时，模型需要找出哪家企业面临风险，以及哪些信息揭示了这种风险。读到 有关 Crane Co 的报道时，模型需要找出表明发行仍有不确定性的措辞。训练完成后，我们会对每篇新报道分别提出这两类问题。

### 4.2 用 FinAtlas-Bench 检查标注是否准确

我们从 FinAtlas-Bench 中选取未参与训练的新闻，让微调前后的模型在相同指令下分别作答，再对照原始标注检查两点。

- **风险暴露**　模型找对了受影响的对象吗？它给出的风险来源能在原文中找到依据吗？
- **措辞差异**　模型对报道主要表达方式的判断与参考标注是否一致？例如，报道引用的是受访者对未来的判断，模型能否识别出这一点？

这一步衡量模型解读新闻的能力。第 5 节的 DP World 报道单独留作示例，不参与训练或测评计分。

### 4.3 从单篇新闻到企业月度记录

在每个月末，我们回看过去 30 天的新闻，按[发行人和融资交易](docs/research_design.md)合并报道。对同一笔融资，我们保留截至当时已经披露的最新进展，避免把多次报道当成多笔融资。

假设某公司在 6 月提交发债申请，7 月才公告发行完成。如果分别在这两个月末做预测，我们会这样记录这笔融资。

| 预测时点 | 当时能看到的消息 | 这笔融资如何计入当月记录 |
|---|---|---|
| 6 月末 | 公司已提交申请，尚未披露发行结果 | 待确认的融资计划 1 笔，已完成融资 0 笔 |
| 7 月末 | 公司公告发行完成 | 待确认的融资计划 0 笔，已完成融资 1 笔 |

即使后来知道发行成功，我们也会保留 6 月末的原始判断。按同样的方法汇总其他交易后，每家企业在每个月末就有一条记录，列出待确认的融资计划、已完成的融资和筹资受阻事件各有多少。

### 4.4 用历史评级变动训练预测模型

我们把每家企业的月度记录与当时已知的杠杆率、现金对到期债务的覆盖率、债券利差和当前评级合并，作为预测模型的输入。

训练这个模型还需要知道，企业的评级后来究竟有没有下调。我们查阅评级机构的历史公告。如果一家企业在月末后的 90 天内长期发行人评级下调至少一档，就将该月的记录标为 `1`。完整观察 90 天且没有下调则标为 `0`。仅有评级展望转负不算降级。

我们计划用这些已有结果的历史记录训练正则化逻辑回归模型。预测新的月份时，模型只使用截至当月末能获得的信息，为每家企业估计未来 90 天内的降级概率。

![图 3　过去 30 天收集新闻，月末排序，未来 90 天验证评级行动](assets/credit/window.png)

## 5. 案例分析与模型预期输出：DP World 银团贷款

### 5.1 新闻原文节选与标注任务

**[Reduced appetite expected for DP World’s US$9bn loan](https://www.maritimeprofessional.com/amp/news/reduced-appetite-expected-world-loan-356894)** · LPC · 2020 年 3 月 24 日

花旗集团和德意志银行已全额包销 DP World 的 90 亿美元贷款，首轮银团组建按原条件结束。部分参与行原本计划在下一轮把一部分贷款份额转给其他银行。疫情引发市场动荡后，一位受访银行人士预计，下一轮分销可能不如原先预想的顺利。

> The loan was fully underwritten by Citigroup and Deutsche Bank […]
>
> “I don’t think general syndication will be as successful now as initially contemplated,” the first banker said.

我们请模型找出报道中面临风险的对象及风险来源，并引用原文，区分已确认的融资进展和受访者对后续分销的预期。

### 5.2 模型预期输出

以下是我们预期模型能给出的参考输出。我们将风险暴露和措辞差异两项任务的答案与原文依据列在一起。

| 任务 | 预期标注 | 原文依据 |
|---|---|---|
| 风险暴露 · 贷款融资 | 流动性风险。市场动荡可能削弱其他银行参与这笔贷款的意愿。 | “market turmoil caused by the coronavirus” |
| 风险暴露 · 首轮参与行 | 流动性风险。若分销不及预期，希望缩减份额的银行可能保留更多贷款敞口。 | “expectation of a significant scale back” |
| 措辞差异 · 已确认事实 | 花旗和德意志银行已全额包销，首轮银团组建已结束。 | “fully underwritten” 和 “senior closed with unchanged terms” |
| 措辞差异 · 主观预期 | 对后续分销效果的判断来自受访银行人士。报道发布时，下一轮的结果仍未确定。 | “I don’t think” 和 “will be as successful” |

### 5.3 这条新闻如何影响 DP World 的月度信用记录？

我们将这笔贷款记为“已全额包销”，**不计入 DP World 当月的筹资受阻事件**。受访者担心的是参与行能否顺利转出贷款份额。报道没有提到包销行撤回承诺，也没有确认 DP World 已经收到资金。

按第 4 节的处理方法，我们将这条新闻整理成以下记录。最后一项为 `0`，表示这条报道没有增加企业筹资受阻的次数。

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

这篇报道取自 FinAtlas-Bench 第 854 行（从零计），情感极性为 `NEUTRAL`。原标注列出了 DP World 与七家银行的融资关系，也记录了市场动荡如何影响银行的参与意愿。全文的措辞标签为 `SUBJECTIVE_PROJECTION`。我们在此基础上逐句区分事实和预期，并为信用分析另行定义了上面的事件字段。

<details>
<summary>查看 FinAtlas-Bench 第 854 行的五维原始字段（从零计）</summary>

下方保留了与这笔贷款有关的第一组实体关系和两条风险记录，数组字段按 JSON 展开。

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

我们只用这篇报道演示标注方法，未将 DP World 纳入美国发行人预测样本。[工作簿「标注映射」](data/FinAtlas-Credit.xlsx) · [样本来源与核验](docs/methodology.md)

## 6. 数据来源与引用

- **FinAtlas 团队** · [原始项目与数据说明](https://github.com/PeterQLz/FinAtlas) · [上游版本参考](https://github.com/PeterQLz/FinAtlas/tree/bc00a1d0ba7ee2c9526a0edd576ce887162f6958)。我们使用了 Risk、Wording 的 10.2 快照及独立 Bench，具体文件以[哈希清单](examples/counts.json)为准。
- **FinAtlas-FX** · [汇率预测样本构造案例](https://github.com/RamboLQX/FinAtlas-FX/tree/5987490857d7ba23e9955ff2352de355b659bbec)。
- **研究依据** · [Tran-The, 2020](https://aaai-kdf2020.github.io/assets/pdfs/kdf2020_paper_17.pdf) · [Nygaard et al., EMNLP Industry 2024](https://aclanthology.org/2024.emnlp-industry.32/)。

引用本研究时，请同时注明 FinAtlas 原始项目和所用数据版本。我们筛选了原始记录，转换了标注格式，并编写了中文摘要和任务指令。FinAtlas 衍生标注沿用上游的 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)，新闻原文权利归原出版方，代码许可见 [LICENSE](LICENSE)。

[样本复现](docs/credit-study.md) · [字段字典](docs/data_dictionary.md) · [数据与练习索引](data/README.md)
