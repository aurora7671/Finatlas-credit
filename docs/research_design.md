# 研究设计：新闻信号与企业信用恶化

**状态：研究方案与先导案例。当前仓库没有评级/违约目标数据，也没有训练或验证模型。**

## 1. 决策场景

债券投资、保险资产管理和企业信用研究团队要从每天的大量报道中决定：哪些发行人需要尽快复核？研究者不仅要识别风险类别，还要区分报道确认的事实、分析师观点和市场预测，并保留可回到来源的证据。

公开研究已提出类似需求。Tran-The（2020）以 MassMutual 的评级下调监测为背景，研究新闻信号能否补充量化信用指标；本项目将这个问题转成可核验的企业新闻数据设计，而不宣称复现论文结论。

## 2. 可检验问题

> 在新闻发布时点可得的信息中，新闻风险信号能否为未来 12 个月内的企业评级下调或信用事件提供结构化财务/信用变量之外的增量预警能力？

主要假设（待检验）：

- **H1：增量信息。** 合并新闻特征的模型在时间外样本上优于只用结构化信用变量的基线。
- **H2：证据可追溯。** 对高风险预警，模型可以回指出处新闻、对应句段、风险来源、受影响主体，以及它是事实、观点还是预测。

H1 与 H2 都是待验证假设，不是本仓库已有发现。

## 3. 样本单位、时点与标签

建议样本单位为 **发行人 × 新闻文档 × 原始发布时间**。每篇报道可形成风险抽取、事实/预测判别等多个任务，但同一篇文章以及同一发行人的近重复报道必须在同一个数据分组，避免训练与测试泄漏。

观察时点 `t0` 必须采用可核验的原始报道发布时间。`FinAtlas_Bench_Final.parquet` 的本地 `Timestamp` 与公开文件版本不完全一致；Remington 的本地时间还晚于对应的公开报道和破产事件，因此日期未经来源核实的记录不能进入时序预测样本。

建议把结果标签分开建模，不把不同事件简单合并：

1. **评级下调：**预先固定评级机构、公司级或债项级口径，以及至少下调一档等规则；标签窗口为 `t0` 后 12 个月。
2. **信用事件：**破产申请、未按期偿还、困境债务交换等分别保留事件类型和日期；报告来源要能回溯至评级公告、法院文件或可靠公开披露。

如果 12 个月观察窗尚未走完，应记为右删失/未知，不应当作“没有违约”的负例。评级下调和破产也不是同一个终点。

## 4. 信息集与模型比较

所有特征只使用 `t0` 时已公开的信息。推荐比较三组：

| 组别 | 信息 | 用途 |
| --- | --- | --- |
| 结构化基线 | 当时可得评级、杠杆、利息保障、流动性、债务到期结构等 | 代表传统信用监测基线 |
| 新闻信号 | FinAtlas 风险类别/三元组/因果路径，另加报道时间、来源与事实/预测状态 | 检查文本信号单独提供什么 |
| 融合模型 | 结构化基线 + 新闻信号 | 检验新闻是否带来增量信息 |

同一发行人和同一事件的文档不能随机拆开。先按时间划分训练、验证和最终测试区间，再检查测试期发行人与训练期重合造成的记忆效应。结果应至少报告 ROC-AUC、PR-AUC、Brier 分数或校准图，以及固定人工复核容量下的召回率；同时披露事件基准率和覆盖率。

## 5. 相似公开数据库给出的设计参照

- [Home Credit Default Risk](https://www.kaggle.com/competitions/home-credit-default-risk/data) 明确一行代表一笔贷款，并将 `TARGET` 放在训练主表；征信和还款历史在相关表中。它示范了预测时点和历史表的区分，但其人群是消费贷款申请人。
- [UCI Default of Credit Card Clients](https://archive.ics.uci.edu/dataset/350/defaultofcreditcardclients) 有 30,000 个客户样本和 23 个特征，目标明确为信用卡违约付款。它示范了如何把历史还款与结果标签变成可复核基准，但不是企业级新闻数据。

这些数据库可以指导数据字典、标签定义和时间边界；它们不能替代本研究需要的企业评级与新闻数据，也不能直接证明企业新闻模型有效。

## 6. 真实案例时间线

- **Remington：**2018-01-26 的报道呈现再融资担忧；Reuters 在 2018-03-26 报道公司前一日申请 Chapter 11；本地数据 `Timestamp=2018-05-22`。在事件研究中，它是一个具体的时间泄漏审计案例。只有先解决原始发布日期与本地字段冲突，才能考虑将它作为预测样本。
- **DP World：**年报回溯显示，母公司于 2020-02-17 签订 90 亿美元银团贷款；2020-03-24 报道称市场人士预期一般银团需求变弱；2021 年报记载 2020 年提取 79 亿美元。这组事实适合研究事实与预期的区分，不足以作为违约或评级下调标签。

机器可读的证据索引见 [`data/case_timeline.csv`](../data/case_timeline.csv)。事件来源只支持文档中写明的事实，不给未披露的信息补标签。

## 7. 当前先导数据能回答什么

当前本地文件共有 2,000 条记录，关键词召回 635 条；本轮只核对 2 篇、构造 4 条信息抽取任务样本，另 1 条候选因来源和日期未对齐而排除，632 条候选未逐条人工复核。4 条样本均不是独立复核的金标。仓库不含授权新闻全文，也不含未来评级/违约目标或结构化财务基线。

因此，当前能展示的是：真实文本如何形成可追溯的风险抽取任务、FinAtlas 标注可能有哪些过度确定性、时间戳错位如何制造泄漏。当前不能回答 H1 的预测效果。

## 8. 开始预测研究前的必要条件

1. 固定公开数据版本，明确差异文件的来源和可复现方式。
2. 逐条核实企业实体、原始发布时间和转载关系；为同一发行人建立稳定标识。
3. 通过授权来源补充按发行人/债项记录的评级历史、违约/破产日期和财务变量。
4. 写定标签规则与删失处理；由至少两名标注者独立复核关键事件和证据状态，并记录裁决。
5. 完成发行人级、时间外切分后，才开始建模和报告基线。
6. 在公开分发前单独核对 FinAtlas 许可、上游文本/标注条款、新闻来源版权以及各输出字段能否再分发。

## 来源

- Tran-The, Tam (2020), [Modeling Institutional Credit Risk with Financial News](https://arxiv.org/abs/2004.08204).
- Reuters/Investing.com, [Remington debt advisers and refinancing concern (2018-01-26)](https://www.investing.com/news/stock-market-news/exclusive-us-gunmaker-remington-turns-to-debt-restructuring-advisors--sources-1157507).
- Reuters/Investing.com, [Remington Chapter 11 filing reported (2018-03-26)](https://www.investing.com/news/stock-market-news/gunmaker-remington-files-for-bankruptcy-1359253).
- LPC/Maritime Professional, [DP World loan syndication expectations (2020-03-24)](https://www.maritimeprofessional.com/amp/news/reduced-appetite-expected-world-loan-356894).
- DP World, [2021 Annual Report and financial statements](https://www.dpworld.com/egypt/-/media/project/dpwg/dpwg-tenant/corporate/global/media-files/annual-report-2021/dpw-annual-report-2021_financial-statements.pdf?rev=f95715a2ad3747bbb164274e11ccd06a#page=28).
