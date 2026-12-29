import fs from 'node:fs/promises';
import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';

// The Codex workspace packages are read-only. Resolve the installed Artifact Tool
// from the runtime's node_modules path without copying or modifying that runtime.
const runtimeModules = process.env.FINATLAS_NODE_MODULES ??
  'C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1221-1159-0_26.1221.1159.0_x64__3k8sg7r9htsxt/dependencies/node/node_modules';
const runtimeRequire = createRequire(path.join(path.dirname(runtimeModules), 'finatlas-resolver.cjs'));
const { FileBlob, SpreadsheetFile } = await import(pathToFileURL(runtimeRequire.resolve('@oai/artifact-tool')).href);

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const dataDir = path.join(root, 'data');
const inputWorkbook = path.join(dataDir, 'FinAtlas-Credit-casebook.xlsx');
const samples = (await fs.readFile(path.join(dataDir, 'samples.jsonl'), 'utf8'))
  .split(/\r?\n/).filter(Boolean).map((line) => JSON.parse(line));
const summary = JSON.parse(await fs.readFile(path.join(dataDir, 'screening_summary.json'), 'utf8'));
const timelineCsv = await fs.readFile(path.join(dataDir, 'case_timeline.csv'), 'utf8');

function parseCsv(source) {
  const records = [];
  let row = [];
  let field = '';
  let quoted = false;
  for (let i = 0; i < source.length; i += 1) {
    const char = source[i];
    if (quoted) {
      if (char === '"' && source[i + 1] === '"') {
        field += '"';
        i += 1;
      } else if (char === '"') {
        quoted = false;
      } else {
        field += char;
      }
    } else if (char === '"') {
      quoted = true;
    } else if (char === ',') {
      row.push(field);
      field = '';
    } else if (char === '\n') {
      row.push(field.replace(/\r$/, ''));
      if (row.some((cell) => cell !== '')) records.push(row);
      row = [];
      field = '';
    } else {
      field += char;
    }
  }
  if (field !== '' || row.length) {
    row.push(field.replace(/\r$/, ''));
    records.push(row);
  }
  const headers = records.shift().map((header) => header.replace(/^\uFEFF/, ''));
  return records.map((values) => Object.fromEntries(headers.map((header, index) => [header, values[index] ?? ''])));
}

function jsonCell(value) {
  return JSON.stringify(value);
}

function sourceFormula(url) {
  return `=HYPERLINK("${String(url).replaceAll('"', '""')}","打开报道")`;
}

function replaceWithTable(sheet, rows, tableName, columnWidths, freezeColumns = 0) {
  for (const table of [...sheet.tables.items]) table.delete();
  const lastRow = rows.length;
  const lastColumn = rows[0].length;
  const address = `A1:${columnName(lastColumn)}${lastRow}`;
  sheet.getRange(address).values = rows;
  const range = sheet.getRange(address);
  range.format.font = { name: 'Aptos', size: 10, color: '#233448' };
  range.format.wrapText = true;
  range.format.verticalAlignment = 'top';
  const header = sheet.getRange(`A1:${columnName(lastColumn)}1`);
  header.format.fill = '#17324D';
  header.format.font = { name: 'Aptos', size: 10, bold: true, color: '#FFFFFF' };
  header.format.verticalAlignment = 'center';
  header.format.rowHeight = 34;
  const table = sheet.tables.add(address, true, tableName);
  table.style = 'TableStyleMedium2';
  table.showFilterButton = true;
  sheet.showGridLines = false;
  sheet.freezePanes.unfreeze();
  sheet.freezePanes.freezeRows(1);
  if (freezeColumns) sheet.freezePanes.freezeColumns(freezeColumns);
  for (const [column, width] of Object.entries(columnWidths)) {
    sheet.getRange(`${column}1:${column}${lastRow}`).format.columnWidth = width;
  }
  if (lastRow > 1) sheet.getRange(`A2:${columnName(lastColumn)}${lastRow}`).format.autofitRows();
}

function columnName(number) {
  let result = '';
  let n = number;
  while (n > 0) {
    const remainder = (n - 1) % 26;
    result = String.fromCharCode(65 + remainder) + result;
    n = Math.floor((n - 1) / 26);
  }
  return result;
}

if (samples.length !== summary.training_sample_count) {
  throw new Error(`样本文件有 ${samples.length} 条，统计 JSON 为 ${summary.training_sample_count} 条。`);
}

const workbook = await SpreadsheetFile.importXlsx(await FileBlob.load(inputWorkbook));
const training = workbook.worksheets.getItem('训练样本');
const trainingHeaders = [
  'sample_id', 'case_id', 'source_document_id', 'source_row_zero_based', 'task_type',
  'instruction', 'input_reference', 'reference_answer', 'annotation_reference',
  'provenance', 'public_source', 'external_publication_date', 'source_timestamp_raw',
  'date_status', 'review_status', 'is_gold_label',
];
const trainingRows = samples.map((sample) => [
  sample.sample_id,
  sample.case_id,
  sample.source_document_id,
  sample.source_row_zero_based,
  sample.task_type,
  sample.instruction,
  sample.input_text_or_reference?.text_included
    ? '输入文本来自有权访问的本地语料。'
    : '先合法取得原文，按 source_document_id 验证后用本地行号回取。',
  JSON.stringify(sample.output, null, 2),
  sample.annotation_reference,
  sample.provenance,
  '打开报道',
  sample.external_publication_date,
  sample.source_timestamp_raw,
  sample.date_status,
  sample.review_status,
  sample.is_gold_label,
]);
replaceWithTable(training, [trainingHeaders, ...trainingRows], 'TrainingTasks', {
  A: 18, B: 14, C: 52, D: 18, E: 30, F: 38, G: 40, H: 64,
  I: 38, J: 38, K: 18, L: 16, M: 16, N: 42, O: 46, P: 14,
}, 2);
training.getRange(`K2:K${trainingRows.length + 1}`).formulas = samples.map((sample) => [sourceFormula(sample.source_public_url)]);

const caseIndex = workbook.worksheets.getItem('案例索引');
const caseIndexRows = caseIndex.getRange('A1:I3').values;
const caseLinks = new Map(samples.map((sample) => [sample.case_id, sample.source_public_url]));
caseIndex.getRange('H2:H3').formulas = caseIndexRows.slice(1).map((row) => [sourceFormula(caseLinks.get(row[0]))]);

const guide = workbook.worksheets.getItem('使用指南');
guide.getRange('A2:B9').values = [
  ['用途', '围绕两篇真实报道，核对金融问题、FinAtlas 原始标注、项目答案和来源。'],
  ['阅读顺序', '案例索引 → 原始标注 → 训练样本 → 案例时间线；候选与计数见筛选日志和统计口径。'],
  ['原文权限', '工作簿不含新闻全文。先合法取得原文，再用文本 SHA-256 确认身份；行号只对指定输入文件有效。'],
  ['数据范围', `${summary.input_rows} 条输入，${summary.keyword_candidate_count} 条关键词候选；3 条接受项目检查，2 条核实纳入，1 条排除，632 条未逐条审核。`],
  ['答案来源', 'provenance 区分 FinAtlas 原始标签与项目依据报道整理的答案；字段名、样本编号和项目答案不是 FinAtlas 原生标注。'],
  ['复核状态', '当前独立复核数为 0；所有 is_gold_label=false。原始标签未独立重标，项目整理答案待独立复核。'],
  ['重要边界', 'Remington 时间冲突不能用于时序预测；DP World 的分销和持有敞口讨论不等于违约或已发生损失。'],
  ['版本与署名', '本地输入与公开 FinAtlas 文件有 32 条文本差异；保留 FinAtlas 作者/来源，新闻全文受出版方权利约束。'],
];

const taskCounts = Object.entries(summary.sample_counts_by_task).sort(([a], [b]) => a.localeCompare(b));
const statRows = [
  ['统计项', '数量', '口径'],
  ['原始输入记录', summary.input_rows, '本地 FinAtlas_Bench_Final.parquet 的全部行。'],
  ['唯一文本', summary.input_text_unique_count, '按 Text 的 UTF-8 SHA-256 计数。'],
  ['关键词召回候选', summary.keyword_candidate_count, '自动召回池；不代表相关或已人工审核。'],
  ['项目层面检查候选', summary.candidate_records_project_checked, '两条纳入记录和一条未通过来源/日期/主体匹配的记录。'],
  ['来源与日期核实并纳入', summary.source_verified_count, 'Remington 与 DP World；不是独立复核。'],
  ['保留相关文本', summary.included_relevant_text_count, '通过本项目来源和标注核查的文本数。'],
  ['去重后的保留文本', summary.selected_document_count_after_text_hash_dedup, '按 Text SHA-256 去重。'],
  ['训练任务样本', summary.training_sample_count, '任务行数，不等于独立报道数。'],
  ['独立复核样本', summary.candidate_records_independently_reviewed, '当前无第二位审核者完成独立复核。'],
  ['仅关键词召回未逐条审核', summary.candidate_records_not_manually_reviewed, '仍处于候选池，不能当作负例。'],
  ['因来源/时间未对齐而排除', summary.excluded_candidate_count, '贷款组合披露候选，不作为第三个案例。'],
  ...taskCounts.map(([task, count]) => [`任务类别：${task}`, count, '样本任务计数；同源任务需按文档分组切分。']),
];
replaceWithTable(workbook.worksheets.getItem('统计口径'), statRows, 'ScreeningCounts', { A: 42, B: 16, C: 94 });

const timelineRows = parseCsv(timelineCsv);
const timelineHeaders = [
  'case_id', 'event_date', 'event_type', 'event_or_observation', 'date_basis',
  'eligible_as_credit_prediction_target', 'research_note', 'public_source',
];
const timelineTableRows = timelineRows.map((row) => [
  row.case_id,
  row.event_date,
  row.event_type,
  row.event_or_observation,
  row.date_basis,
  row.eligible_as_credit_prediction_target,
  row.research_note,
  '打开来源',
]);
let timeline = workbook.worksheets.getItemOrNullObject('案例时间线');
if (timeline.isNullObject) timeline = workbook.worksheets.add('案例时间线');
replaceWithTable(timeline, [timelineHeaders, ...timelineTableRows], 'CaseTimeline', {
  A: 16, B: 16, C: 28, D: 76, E: 72, F: 38, G: 78, H: 18,
}, 2);
timeline.getRange(`H2:H${timelineRows.length + 1}`).formulas = timelineRows.map((row) => [sourceFormula(row.evidence_source)]);

workbook.recalculate();

const outputDir = path.resolve(root, '..', 'outputs', '01a2bc85-d0aa-7bb1-b767-b4a2f0355292');
await fs.mkdir(outputDir, { recursive: true });
const stagedWorkbook = path.join(outputDir, 'FinAtlas-Credit-casebook.xlsx');
const exported = await SpreadsheetFile.exportXlsx(workbook);
await exported.save(stagedWorkbook);
await fs.copyFile(stagedWorkbook, inputWorkbook);

const reopened = await SpreadsheetFile.importXlsx(await FileBlob.load(inputWorkbook));
const savedTraining = reopened.worksheets.getItem('训练样本');
const savedTimeline = reopened.worksheets.getItem('案例时间线');
const savedStats = reopened.worksheets.getItem('统计口径');
const checks = {
  sheets: reopened.worksheets.items.map((sheet) => sheet.name),
  training_table: savedTraining.tables.items.map((table) => ({ name: table.name, address: table.address, filter: table.showFilterButton })),
  training_sample_ids: savedTraining.getRange(`A2:A${trainingRows.length + 1}`).values.flat(),
  training_public_source_formulas: savedTraining.getRange(`K2:K${trainingRows.length + 1}`).formulas.flat(),
  training_review_statuses: savedTraining.getRange(`O2:P${trainingRows.length + 1}`).values,
  statistics_rows: savedStats.getRange(`A1:C${statRows.length}`).values,
  timeline_table: savedTimeline.tables.items.map((table) => ({ name: table.name, address: table.address, filter: table.showFilterButton })),
  timeline_case_ids: savedTimeline.getRange(`A2:A${timelineRows.length + 1}`).values.flat(),
  timeline_source_formulas: savedTimeline.getRange(`H2:H${timelineRows.length + 1}`).formulas.flat(),
};
await fs.writeFile(path.join(outputDir, 'workbook-checks.json'), JSON.stringify(checks, null, 2), 'utf8');
for (const [sheetName, fileName] of [['案例索引', 'case-index-preview.png'], ['训练样本', 'training-preview.png'], ['案例时间线', 'timeline-preview.png']]) {
  const preview = await reopened.render({ sheetName, autoCrop: 'all', scale: 1, format: 'png' });
  await fs.writeFile(path.join(outputDir, fileName), new Uint8Array(await preview.arrayBuffer()));
}
console.log(JSON.stringify({
  output: inputWorkbook,
  staged_output: stagedWorkbook,
  sheets: checks.sheets,
  task_samples: samples.length,
  candidate_rows: summary.keyword_candidate_count,
  timeline_rows: timelineRows.length,
}, null, 2));
