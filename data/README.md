# 数据文件说明

- `samples.jsonl`：4 条项目任务样本；不含新闻全文，输入字段指向授权数据源。
- `provenance.csv`：样本 ID 到本地记录、文本哈希、公开报道和原始标注位置的映射。
- `candidate_screening_log.csv`：635 条关键词候选及本轮处理状态。其余候选没有逐条人工审核。
- `screening_summary.json`：输入文件 SHA-256、筛选规模、任务计数和数据版本对照。
- `FinAtlas-Credit-casebook.xlsx`：七张工作表的案例浏览与核对工具。

本地原始 Parquet 未包含在本项目中。样本 `source_row_zero_based` 只对 `screening_summary.json` 记录的同一输入文件版本有效。文本 SHA-256 可用于核对文本是否相同。

FinAtlas 上游 README 展示数据采用 CC BY-NC-SA 4.0；样本记录保留来源和作者署名。公开转载新闻全文未复制，使用者应遵守出版方访问与使用条件。
