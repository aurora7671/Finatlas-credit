# 数据文件说明

- `samples.jsonl`：7 条任务样本，Remington 4 条、DP World 3 条；不含新闻全文，保留授权数据定位、任务答案、答案来源和复核状态。
- `provenance.csv`：每条样本到输入文件、文本哈希、本地行号、报道 URL、FinAtlas 标注位置和答案来源的映射。
- `candidate_screening_log.csv`：635 条关键词召回候选及本轮处理状态；632 条只被自动召回、未逐条人工审核。
- `screening_summary.json`：输入文件哈希、筛选统计、任务类别计数、候选排除理由和上游数据版本对照。
- `FinAtlas-Credit-casebook.xlsx`：案例索引、原始标注、训练任务、筛选日志、统计口径、字段字典和案例时间线。
- `case_timeline.csv`：报道/事件日期、本地 Timestamp 和事后信息的时间定位。

## 数量口径

2,000 条本地输入 → 635 条关键词候选 → 3 条接受项目层面检查 → 2 条来源/日期核实后纳入 → 2 条去重文本 → 7 条任务样本。独立复核样本数为 0。关键词命中不等于人工审核通过；未审核候选不代表无风险负例。

原始 Parquet 未包含在本仓库。`source_row_zero_based` 只对 `screening_summary.json` 记录的同一输入文件 SHA-256 有效；使用其他版本时，先按文本 SHA-256 匹配并核验来源。

FinAtlas 上游 README 展示数据采用 CC BY-NC-SA 4.0；样本记录保留作者与来源。公开报道全文未复制。使用者应遵守出版方访问与使用条件，并自行从有权访问的来源恢复模型输入。
