# 信用预测字段字典

| 层级 | 字段 | 定义 |
|---|---|---|
| SFT 风险 | risk_level、risk_categories、risk_source、affected_object | 文本风险等级、类别、来源和对象 |
| SFT 措辞 | rhetoric_type、anchor_words | 陈述类型与证据词组 |
| 交易 | stage、issuer_id、event_id | 用原文及交易信息核对的项目字段 |
| 发行人月 | pending_count、closed_count、bank_pressure_count | 过去 30 天去重后的待确认、已交割及银行分销承压事件数 |
| 结果 | downgrade_90d | 未来 90 天内长期发行人评级下调记 1，完整观察未降记 0，观察不全且未降留空 |

以下字段属于七道 Bench 练习。



## 项目样本字段

以下字段为 FinAtlas-Credit 的转换格式，不是 FinAtlas 原始 schema。

| 字段 | 类型 | 含义 |
| --- | --- | --- |
| `sample_id` | string | 项目任务样本编号。 |
| `case_id` | string | 关联的案例 ID，便于一文多任务按案例分组。 |
| `source_document_id` | string | 原文 UTF-8 SHA-256。 |
| `source_file` | string | 生成样本时使用的本地数据文件名。 |
| `source_file_sha256` | string | 输入 Parquet 文件 SHA-256。 |
| `source_row_zero_based` | integer | 输入文件中的 0 起始行号；需与文件哈希一起使用。 |
| `source_timestamp_raw` | string | FinAtlas 本地 `Timestamp` 原值。 |
| `external_publication_date` | string | 公开转载页显示的日期。 |
| `date_status` | string | 本地时间与外部日期核对状态。 |
| `source_public_url` | string | 可访问的公开报道链接。 |
| `source_location` | string | 输入引用和答案依据在原文本/FinAtlas 标注中的位置说明。 |
| `task_type` | string | 项目定义的任务类别。 |
| `instruction` | string | 给模型或人工标注者的任务指令。 |
| `input_text_or_reference` | object | 输入全文未随项目分发时，保存授权语料定位方式。 |
| `output` | object | 对应原始标签或项目人工解释。 |
| `annotation_reference` | string | 原始字段/数组索引或公开来源定位。 |
| `provenance` | string | 答案来自 FinAtlas 原始标注还是项目依据报道整理；项目答案需看复核状态。 |
| `review_status` | string | 来源核对、标签检查及独立复核状态。 |
| `is_gold_label` | boolean | 是否被确认为独立复核金标；当前均为 `false`。 |

## 本地 FinAtlas 字段映射

| 本地列 | 结构 | 本项目用途和限制 |
| --- | --- | --- |
| `Text` | string | 原金融文本；不复制到发布产物。 |
| `Timestamp` | string/date | 本地日期字段；必须与外部发布时间核验。 |
| `Type` | string | NEWS、TWEET 或 REPORT 等来源类型。 |
| `Sentiment_Polarity`, `Sentiment_Probability` | scalar | 整体情绪与相应概率，不代表信用事件真值。 |
| `Macro_Market_Regime`, `Macro_Event` | scalar/JSON | 宏观背景字段。 |
| `Risk_Categories` | JSON array | 风险类别集合。 |
| `Risk_Level` | categorical | 原始风险等级；不是违约概率或未来评级标签。 |
| `Risk_Triplets` | JSON array | 每项含 `risk_category`、`risk_source`、`affected_object`。对象可能是能力、资产或融资安排，不保证是企业实体。 |
| `Causal_Chain_Complexity` | categorical | 因果路径复杂度标记。 |
| `Causal_Paths` | JSON array | 每项含 `Chain_ID`、`Cause`、`Mechanism`、`Effect`；须对照来源复核因果强度和事实/预测语气。 |
| `Entity_Recognition` | JSON array | 实体名称与类型。 |
| `Entity_Relation_Extraction` | JSON array | 关系标签及实体列表；方向和语义仍需结合文本检查。 |
| `Wording_Rhetoric_Type` | categorical | 文档级措辞/修辞类型，不可直接当句级事实状态。 |
| `Wording_Fuzzy_Text_Confidence` | categorical/numeric | 对措辞判断的置信字段；不是信用风险概率。 |

数组项索引从 0 起。源文本 SHA-256 是跨文件核对依据；本地行号仅对完整文件 SHA-256 相同的版本有效。
