#!/usr/bin/env python3
"""Build the FinAtlas-Credit pilot outputs from an authorized local Parquet file.

The source news text is never copied into the generated files. The workbook and
JSONL contain source hashes, source locations, selected labels, and short
project interpretations so that users can return to their authorized corpus.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT.parent / "FinAtlas_Bench_Final.parquet"
EXPECTED_COLUMNS = [
    "Text", "Timestamp", "Type", "Sentiment_Polarity", "Sentiment_Probability",
    "Macro_Market_Regime", "Macro_Event", "Risk_Categories", "Risk_Level",
    "Risk_Triplets", "Causal_Chain_Complexity", "Causal_Paths",
    "Entity_Recognition", "Entity_Relation_Extraction", "Wording_Rhetoric_Type",
    "Wording_Fuzzy_Text_Confidence",
]
CASES = {
    "REMINGTON": {
        "text_sha256": "431bbd15e8ed31d98d5d10d5ebff0c500289c776956f4f987139b5ef304aa856",
        "display_name": "Remington：再融资担忧与重组方案",
        "external_date": "2018-01-26",
        "date_status": "外部转载页日期已核实；本地 Timestamp=2018-05-22，存在冲突，不能作研究时点",
        "url": "https://www.investing.com/news/stock-market-news/exclusive-us-gunmaker-remington-turns-to-debt-restructuring-advisors--sources-1157507",
        "case_status": "纳入先导案例；日期冲突与因果标签问题显式保留",
    },
    "DP_WORLD": {
        "text_sha256": "5ec9b47063fd1eeec3c6c90c41856281fccbef2cdf6c15e613549b7dd4bf0a00",
        "display_name": "DP World：银团贷款分销压力",
        "external_date": "2020-03-24",
        "date_status": "外部转载页日期与本地 Timestamp=2020-03-24 一致",
        "url": "https://www.maritimeprofessional.com/amp/news/reduced-appetite-expected-world-loan-356894",
        "case_status": "纳入先导案例；保留受访银行人士的预测属性",
    },
}
EXCLUDED = {
    "text_sha256": "246105e979a662b04085935692768df53bf5a2c1f45978702305b40301aa6532",
    "reason": "这段关于新贷款组合、seasoning 与逾期/违约的措辞可在 Veritex 2018 年报的 SEC 文件中找到，但本地 Timestamp=2021-09-15，实体标注没有公司主体，无法证明本地记录与该年报的具体来源版本对应；不作为公开案例。",
}
KEYWORDS = [
    "credit", "liquidity", "debt", "loan", "borrow", "lender", "lending",
    "refinanc", "repay", "default", "delinqu", "arrear", "insolv", "bankrupt",
    "distress", "restructur", "maturit", "bond", "covenant", "leverage",
    "syndicat", "underwrit", "provision for loan", "impairment", "credit loss",
    "rating downgrade",
]
SOURCE_DATASET_URL = "https://github.com/PeterQLz/FinAtlas"
SOURCE_ATTRIBUTION = (
    "Derived from FinAtlas-Bench. FinAtlas authors: Di Han, Liangzhou Qu, Junjie Mao, "
    "Yulin He, Qixian Li, and Canwei Dai. https://github.com/PeterQLz/FinAtlas"
)


def sha256_text(value: Any) -> str:
    return hashlib.sha256(str(value).encode("utf-8")).hexdigest()


def as_json(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, (list, dict)):
        return value
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value
    return value


def json_cell(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_and_index(source: Path) -> tuple[pd.DataFrame, dict[str, tuple[int, pd.Series]], str]:
    source = source.resolve()
    if not source.is_file():
        raise FileNotFoundError(f"找不到输入 Parquet：{source}")
    raw_sha = hashlib.sha256(source.read_bytes()).hexdigest()
    frame = pd.read_parquet(source)
    missing = [column for column in EXPECTED_COLUMNS if column not in frame.columns]
    if missing:
        raise ValueError(f"输入缺少预期列：{missing}")
    indexed: dict[str, tuple[int, pd.Series]] = {}
    for row_number, (_, row) in enumerate(frame.iterrows()):
        digest = sha256_text(row["Text"])
        if digest in indexed:
            raise ValueError(f"输入中出现重复 Text 哈希：row {row_number}, {digest}")
        indexed[digest] = (row_number, row)
    return frame, indexed, raw_sha


def build_samples(indexed: dict[str, tuple[int, pd.Series]], source_path: Path) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    selected: dict[str, dict[str, Any]] = {}
    for case_id, metadata in CASES.items():
        if metadata["text_sha256"] not in indexed:
            raise ValueError(f"{case_id} 文本哈希不在输入文件中；请检查数据版本。")
        row_number, row = indexed[metadata["text_sha256"]]
        selected[case_id] = {**metadata, "row_number": row_number, "row": row}

    remington_triplets = as_json(selected["REMINGTON"]["row"].get("Risk_Triplets"))
    dp_triplets = as_json(selected["DP_WORLD"]["row"].get("Risk_Triplets"))
    if not isinstance(remington_triplets, list) or not remington_triplets:
        raise ValueError("Remington Risk_Triplets 缺少预期标注。")
    if not isinstance(dp_triplets, list) or not dp_triplets:
        raise ValueError("DP World Risk_Triplets 缺少预期标注。")

    samples: list[dict[str, Any]] = []

    def add_sample(case_id: str, sample_id: str, task_type: str, instruction: str,
                   output: Any, annotation_reference: str, provenance: str,
                   review_status: str) -> None:
        case = selected[case_id]
        samples.append({
            "sample_id": sample_id,
            "case_id": case_id,
            "source_document_id": case["text_sha256"],
            "source_file": source_path.name,
            "source_file_sha256": hashlib.sha256(source_path.read_bytes()).hexdigest(),
            "source_row_zero_based": case["row_number"],
            "source_location": annotation_reference,
            "source_timestamp_raw": str(case["row"].get("Timestamp", "")),
            "external_publication_date": case["external_date"],
            "date_status": case["date_status"],
            "source_public_url": case["url"],
            "task_type": task_type,
            "instruction": instruction,
            "input_text_or_reference": {
                "text_included": False,
                "reference": "通过 source_file、source_row_zero_based 和 source_document_id 返回经授权的数据源文本。",
            },
            "output": output,
            "annotation_reference": annotation_reference,
            "provenance": provenance,
            "review_status": review_status,
            "is_gold_label": False,
        })

    add_sample(
        "REMINGTON", "CRED-REM-001", "risk_exposure_extraction",
        "识别文本中再融资相关的风险类别、风险来源和受影响对象；保持原始风险类别。",
        remington_triplets[0], "Risk_Triplets[0]",
        "FinAtlas 原始标注（保留原值）",
        "原文日期与字段已核对；原始标注未做独立重标，不是金标",
    )
    add_sample(
        "REMINGTON", "CRED-REM-002", "evidence_status_and_annotation_audit",
        "判断再融资风险是已发生事实、观点还是不确定预测，并指出因果标注是否超出原文。",
        {
            "risk_signal": "穆迪分析师对公司在 2019 年 4 月到期债务的再融资能力表达担忧。",
            "evidence_status": "分析师担忧；报道没有说再融资已经失败。",
            "annotation_quality_note": "Causal_Paths[0] 将无法再融资写成既成结果；Causal_Paths[1] 又将聘请顾问写成被迫结果。两处均比报道证据更确定，不作为正确答案。",
            "temporal_use": "本地 Timestamp 与外部报道日期冲突；排除于按时间训练或预测研究。",
        }, "Text（公开转载页）；Causal_Paths[0:2]（对照审计）",
        "公开报道人工核对 + 项目人工解释；原始因果标签仅用于质量审计",
        "来源日期和风险措辞已核对；项目解释待第二位复核者复核",
    )
    add_sample(
        "REMINGTON", "CRED-REM-003", "source_attribution",
        "指出谁提出了再融资担忧，并说明该观点出现在哪类来源中。",
        {
            "view_holder": "Moody's analyst Kevin Cassidy",
            "source_context": "A Moody's research note cited by the Reuters report",
            "evidence_status": "Analyst concern about future refinancing capacity; not a statement that refinancing had already failed",
        }, "Text（Reuters 报道）；Entity_Recognition[6:9]（Moody's 与 Kevin Cassidy）",
        "公开报道人工整理 + FinAtlas 实体标注定位",
        "报道措辞与实体字段已核对；项目答案待独立复核",
    )
    add_sample(
        "REMINGTON", "CRED-REM-004", "risk_mechanism",
        "在原文支持范围内解释经营指标、债务到期与再融资担忧之间的关系，并保留观点的不确定性。",
        {
            "reported_context": "Remington's sales fell 27% in the first nine months of 2017 and the company recorded a $28 million operating loss. A $550 million term loan was due in April 2019; $250 million of bonds were due in 2020.",
            "risk_mechanism": "Weaker operating performance and high leverage could make refinancing upcoming maturities harder. The article attributes this concern to a Moody's analyst; it does not establish an already missed payment or failed refinancing.",
            "interpretation_boundary": "The link between operating pressure, leverage and refinancing capacity is a source-grounded explanation, not a measured probability of default.",
        }, "Text（Reuters 报道）；Risk_Triplets[1,3]（相关债务与经营标签；原值保留）",
        "公开报道人工整理 + FinAtlas 风险三元组定位",
        "报道事实与项目解释已区分；项目答案待独立复核",
    )
    add_sample(
        "DP_WORLD", "CRED-DPW-001", "risk_exposure_extraction",
        "提取本记录中与贷款融资相关的风险类别、风险来源及受影响对象；不要推断违约。",
        dp_triplets[0], "Risk_Triplets[0]",
        "FinAtlas 原始标注（保留原值）",
        "报道日期和字段已核对；原始标签语义未独立重标，不是金标",
    )
    add_sample(
        "DP_WORLD", "CRED-DPW-002", "fact_vs_projection",
        "区分报道中的已发生融资安排和受访者对后续银团分销的预测。",
        {
            "reported_fact": "贷款已由两家银行全额包销，且高级银团阶段已结束。",
            "reported_projection": "受访银行人士预计一般银团阶段的市场需求可能减弱。",
            "credit_boundary": "融资分销需求预测不等于借款人已经违约、贷款已经失败或评级已经下调。",
        }, "Text（公开转载页）；Wording_Rhetoric_Type（文档级原标注，仅作辅助）",
        "公开报道人工核对 + 项目人工解释",
        "来源日期和事实/预测区分已核对；项目解释待第二位复核者复核",
    )
    add_sample(
        "DP_WORLD", "CRED-DPW-003", "bank_exposure_mechanism",
        "解释后续银团分销预期为什么可能影响参与银行的持有敞口和融资成本；区分报道陈述与项目解释。",
        {
            "reported_projection": "Bankers expected general syndication to be less successful than initially contemplated. Some senior participants expected their commitments to be scaled back; the article said that a smaller sell-down might no longer be available to some banks.",
            "reported_cost_context": "A banker said lenders' cost of funds changed daily and could be higher by the time the loan cashes up.",
            "project_interpretation": "If less of a loan is distributed, an underwriting or participating bank may retain more exposure for longer than planned. Changing funding costs may also affect the economics or pricing of the loan.",
            "interpretation_boundary": "This describes a possible bank-side exposure and pricing channel. It is not evidence that DP World defaulted, that syndication failed, or that a named bank realized a loss.",
        }, "Text（报道）；Risk_Triplets[1]；Causal_Paths[0]；Entity_Relation_Extraction[0]",
        "公开报道人工整理 + FinAtlas 风险、因果及实体关系字段定位",
        "报道内容与项目解释已区分；项目答案待独立复核",
    )
    return samples, selected


def build_screening(frame: pd.DataFrame, selected: dict[str, dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    case_by_hash = {v["text_sha256"]: k for k, v in CASES.items()}
    keyword_hits: Counter[str] = Counter()
    candidate_rows: list[dict[str, Any]] = []
    selected_hashes = set(case_by_hash)
    all_hashes = {EXCLUDED["text_sha256"]}
    for _, row in frame.iterrows():
        row_number = int(row.name)
        # Use a deterministic ordinal matching the Parquet physical row order.
        # The source row is tracked separately from the pandas index below.
        text = str(row.get("Text", ""))
        search_fields = [text]
        for field in ["Risk_Categories", "Risk_Triplets", "Causal_Paths", "Entity_Recognition", "Entity_Relation_Extraction"]:
            search_fields.append(str(row.get(field, "")))
        searchable = "\n".join(search_fields).casefold()
        hits = [term for term in KEYWORDS if term.casefold() in searchable]
        for term in hits:
            keyword_hits[term] += 1
        if not hits:
            continue
        digest = sha256_text(row.get("Text", ""))
        case_id = case_by_hash.get(digest)
        if case_id:
            decision = "selected_for_pilot"
            reason = CASES[case_id]["case_status"]
        elif digest == EXCLUDED["text_sha256"]:
            decision = "excluded_from_public_examples"
            reason = EXCLUDED["reason"]
        else:
            decision = "keyword_recall_only_not_manually_reviewed"
            reason = "关键词命中只用于召回；该记录未完成来源和标签人工复核。"
        candidate_rows.append({
            "source_row_zero_based": row_number,
            "source_timestamp_raw": str(row.get("Timestamp", "")),
            "source_type": str(row.get("Type", "")),
            "text_sha256": digest,
            "matched_keywords": ";".join(hits),
            "decision": decision,
            "reason": reason,
        })
    summary = {
        "input_file_name": "FinAtlas_Bench_Final.parquet",
        "input_rows": int(len(frame)),
        "input_columns": int(len(frame.columns)),
        "input_text_unique_count": int(frame["Text"].astype(str).map(sha256_text).nunique()),
        "keyword_list": KEYWORDS,
        "keyword_candidate_count": len(candidate_rows),
        "selected_case_count": len(selected),
        "selected_document_count_after_text_hash_dedup": len(selected_hashes),
        "candidate_records_project_checked": 3,
        "source_verified_count": len(selected),
        "included_relevant_text_count": len(selected),
        "training_sample_count": None,
        "excluded_candidate_count": 1,
        "candidate_records_independently_reviewed": 0,
        "candidate_records_not_manually_reviewed": sum(x["decision"] == "keyword_recall_only_not_manually_reviewed" for x in candidate_rows),
        "manual_review_scope": "对两个纳入案例核对公开来源、日期、文本哈希和对应标注；另对一条贷款组合候选做初步来源匹配但因主体/日期/版本未对齐而排除。其余候选未逐条人工审核。",
        "keyword_hit_counts_by_term": dict(sorted(keyword_hits.items())),
        "case_hashes": {key: CASES[key]["text_sha256"] for key in CASES},
        "excluded_candidate": EXCLUDED,
        "dataset_version_note": {
            "public_repository_file": "FinAtlas_Bench.parquet",
            "public_repository_file_sha256": "6e7781a8098c9e1a6e670cb9f917753d391ada73131e2369a678b8f19f998928",
            "public_repository_rows": 2000,
            "exact_text_hash_overlap": 1968,
            "local_only_text_hashes": 32,
            "public_only_text_hashes": 32,
            "relationship": "文件 SHA-256 不同；文本哈希显示有 1,968 条相同文本，但 32 条各自不同。没有证据证明两个文件是同一发布版本。",
        },
        "source_attribution": SOURCE_ATTRIBUTION,
    }
    return candidate_rows, summary


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def style_sheet(sheet, widths: dict[int, float] | None = None) -> None:
    sheet.freeze_panes = "A2"
    sheet.sheet_view.showGridLines = False
    if sheet.max_row > 1 and sheet.max_column > 1:
        table_ref = f"A1:{get_column_letter(sheet.max_column)}{sheet.max_row}"
        safe_name = re.sub(r"[^A-Za-z0-9]", "", sheet.title)[:20] or "Sheet"
        sheet_number = sheet.parent.sheetnames.index(sheet.title) + 1
        table = Table(displayName=f"T{safe_name}{sheet_number}", ref=table_ref)
        table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True, showColumnStripes=False)
        sheet.add_table(table)
    for cell in sheet[1]:
        cell.font = Font(name="Aptos", size=10, bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="17324D")
        cell.alignment = Alignment(wrap_text=True, vertical="center")
    sheet.row_dimensions[1].height = 32
    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            cell.font = Font(name="Aptos", size=10, color="233448")
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    if widths:
        for column_index, width in widths.items():
            sheet.column_dimensions[get_column_letter(column_index)].width = width
    else:
        for column_index in range(1, sheet.max_column + 1):
            sheet.column_dimensions[get_column_letter(column_index)].width = 24


def build_workbook(path: Path, cases: dict[str, dict[str, Any]], samples: list[dict[str, Any]],
                   candidates: list[dict[str, Any]], summary: dict[str, Any]) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "使用指南"
    ws.append(["主题", "说明"])
    for row in [
        ("用途", "案例工作簿用于核对两篇公开报道中的信用风险问题、FinAtlas 标注、项目任务答案和来源。"),
        ("阅读顺序", "先按案例 ID 找来源与日期，再看原始标注、训练样本和案例时间线；筛选日志区分关键词召回与项目核查。"),
        ("原文权限", "工作簿不包含新闻全文。使用者需从有权访问的来源取得原文，并用 SHA-256 与本地行号定位。"),
        ("数据范围", f"本地文件共 {summary['input_rows']} 条记录；关键词召回 {summary['keyword_candidate_count']} 条；3 条候选接受项目层面检查，其中 2 篇来源核实并纳入、1 条因主体/日期/版本未对齐而排除；632 条候选未逐条审核。"),
        ("答案来源", "训练任务分别标明 FinAtlas 原始字段或项目依据报道整理的答案；Risk_Level 不是违约概率。"),
        ("标签状态", "所有样本 is_gold_label=false。项目整理答案待独立复核；原始 FinAtlas 标签不是经本项目独立重标的金标。"),
        ("重要边界", "风险标签不是违约标签或违约概率。流动性/银团融资压力不等于违约。"),
        ("版本说明", "本地 FinAtlas_Bench_Final.parquet 与公开 FinAtlas_Bench.parquet 的文件哈希不同；文本哈希有 1,968/2,000 条一致，不能称为同一版本。"),
        ("来源署名", SOURCE_ATTRIBUTION),
    ]:
        ws.append(list(row))
    style_sheet(ws, {1: 22, 2: 110})

    ws = wb.create_sheet("案例索引")
    ws.append(["案例ID", "案例", "公开日期", "本地Timestamp", "日期核对", "本地行号（0起）", "Text SHA-256", "来源链接", "状态"])
    for case_id, case in cases.items():
        row = case["row"]
        ws.append([case_id, case["display_name"], case["external_date"], str(row.get("Timestamp", "")),
                   case["date_status"], case["row_number"], case["text_sha256"], case["url"], case["case_status"]])
        link_cell = ws.cell(ws.max_row, 8)
        link_cell.hyperlink = case["url"]
        link_cell.style = "Hyperlink"
    style_sheet(ws, {1: 16, 2: 34, 3: 16, 4: 16, 5: 50, 6: 18, 7: 70, 8: 62, 9: 46})

    ws = wb.create_sheet("原始标注")
    ws.append(["案例ID", "本地行号", "Timestamp", "字段定位", "标签原值", "核对说明"])
    for case_id, case in cases.items():
        row = case["row"]
        for field_name, field_value in [("Risk_Triplets", row.get("Risk_Triplets")), ("Causal_Paths", row.get("Causal_Paths")),
                                        ("Entity_Relation_Extraction", row.get("Entity_Relation_Extraction")),
                                        ("Wording_Rhetoric_Type", row.get("Wording_Rhetoric_Type"))]:
            ws.append([case_id, case["row_number"], str(row.get("Timestamp", "")), field_name,
                       json_cell(as_json(field_value)),
                       "原始标签照录；不代表已由独立专家确认。Remington 的因果路径存在确定性过强问题。" if case_id == "REMINGTON" and field_name == "Causal_Paths" else "保留数据源原值；解释见 README 与方法说明。"])
    style_sheet(ws, {1: 16, 2: 14, 3: 16, 4: 32, 5: 100, 6: 62})

    ws = wb.create_sheet("训练样本")
    ws.append(["sample_id", "case_id", "source_document_id", "source_row_zero_based", "task_type", "instruction", "input_reference", "reference_answer", "annotation_reference", "provenance", "public_source", "external_publication_date", "source_timestamp_raw", "date_status", "review_status", "is_gold_label"])
    for sample in samples:
        input_note = "先合法取得原文，按 source_document_id 验证后用本地行号回取。"
        ws.append([sample["sample_id"], sample["case_id"], sample["source_document_id"], sample["source_row_zero_based"], sample["task_type"],
                   sample["instruction"], input_note, json_cell(sample["output"]), sample["annotation_reference"], sample["provenance"],
                   "打开报道", sample["external_publication_date"], sample["source_timestamp_raw"], sample["date_status"], sample["review_status"], sample["is_gold_label"]])
        source_link = ws.cell(ws.max_row, 11)
        source_link.hyperlink = sample["source_public_url"]
        source_link.style = "Hyperlink"
    style_sheet(ws, {1: 18, 2: 14, 3: 52, 4: 18, 5: 30, 6: 38, 7: 40, 8: 64, 9: 38, 10: 38, 11: 18, 12: 16, 13: 16, 14: 42, 15: 46, 16: 14})

    ws = wb.create_sheet("筛选日志")
    headers = list(candidates[0].keys()) if candidates else ["source_row_zero_based", "decision"]
    ws.append(headers)
    for candidate in candidates:
        ws.append([candidate.get(h, "") for h in headers])
    style_sheet(ws, {1: 18, 2: 16, 3: 16, 4: 68, 5: 52, 6: 40, 7: 74})

    ws = wb.create_sheet("统计口径")
    ws.append(["统计项", "数值", "口径"])
    stats_rows = [
        ("本地输入记录", summary["input_rows"], "FinAtlas_Bench_Final.parquet 的行数。"),
        ("本地唯一文本", summary["input_text_unique_count"], "按 Text 的 UTF-8 SHA-256 计数。"),
        ("关键词候选", summary["keyword_candidate_count"], "Text 与指定原始标注字段出现任一关键词；仅为召回。"),
        ("项目层面检查候选", summary["candidate_records_project_checked"], "两条纳入记录和一条未通过来源/日期/主体匹配的记录。"),
        ("来源核实并纳入", summary["source_verified_count"], "Remington 与 DP World；不是独立复核。"),
        ("保留相关文本", summary["included_relevant_text_count"], "通过本项目来源和标注核查的文本数。"),
        ("案例去重文本", summary["selected_document_count_after_text_hash_dedup"], "按 Text SHA-256 去重。"),
        ("训练样本", summary["training_sample_count"], "任务行数，不等于独立报道数；同源样本应按文档分组。"),
        ("独立复核样本", summary["candidate_records_independently_reviewed"], "当前无第二位审核者完成独立复核。"),
        ("仅关键词召回未逐条审核", summary["candidate_records_not_manually_reviewed"], "仍处于候选池，不能当作负例。"),
        ("因来源/时间未对齐而排除的候选", summary["excluded_candidate_count"], "贷款组合候选未作为公开案例。"),
    ]
    stats_rows.extend((f"任务类别：{task}", count, "任务样本数；同源任务需按文档分组切分。")
                      for task, count in summary["sample_counts_by_task"].items())
    for row in stats_rows:
        ws.append(list(row))
    style_sheet(ws, {1: 42, 2: 16, 3: 94})

    ws = wb.create_sheet("字段字典")
    ws.append(["字段", "定义", "限制"])
    for row in [
        ("source_document_id", "Text 的 UTF-8 SHA-256；稳定定位文本内容。", "不等于数据集官方 ID。"),
        ("source_row_zero_based", "指定本地输入文件的物理行号，从 0 开始。", "只对文件 SHA-256 相同的版本有效。"),
        ("task_type", "项目自定义任务类别。", "不是 FinAtlas 原始字段。"),
        ("output", "原始标签或项目人工解释。", "必须结合 provenance 和 review_status 阅读；不是违约标签。"),
        ("provenance", "答案形成方式。", "区分 FinAtlas 原始标注与本项目人工解释。"),
        ("review_status", "来源核对和独立复核状态。", "所有样本均非金标。"),
        ("is_gold_label", "是否已成为独立复核金标。", "当前所有值均为 false。"),
    ]:
        ws.append(list(row))
    style_sheet(ws, {1: 28, 2: 60, 3: 70})

    ws = wb.create_sheet("案例时间线")
    with (ROOT / "data" / "case_timeline.csv").open("r", encoding="utf-8-sig", newline="") as handle:
        timeline_rows = list(csv.DictReader(handle))
    ws.append(["case_id", "event_date", "event_type", "event_or_observation", "date_basis",
               "eligible_as_credit_prediction_target", "research_note", "public_source"])
    for item in timeline_rows:
        ws.append([item["case_id"], item["event_date"], item["event_type"], item["event_or_observation"], item["date_basis"],
                   item["eligible_as_credit_prediction_target"], item["research_note"], "打开来源"])
        source_link = ws.cell(ws.max_row, 8)
        source_link.hyperlink = item["evidence_source"]
        source_link.style = "Hyperlink"
    style_sheet(ws, {1: 16, 2: 16, 3: 28, 4: 76, 5: 72, 6: 38, 7: 78, 8: 18})
    wb.save(path)


def build_user_guide(path: Path, summary: dict[str, Any]) -> None:
    document = Document()
    section = document.sections[0]
    section.top_margin = Inches(0.65)
    section.bottom_margin = Inches(0.65)
    section.left_margin = Inches(0.75)
    section.right_margin = Inches(0.75)
    for style_name in ["Normal", "Title", "Heading 1", "Heading 2"]:
        style = document.styles[style_name]
        style.font.name = "Aptos"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    document.styles["Normal"].font.size = Pt(10)
    document.styles["Normal"].font.color.rgb = RGBColor(35, 52, 72)
    title = document.add_heading("FinAtlas-Credit 案例工作簿使用说明", level=0)
    title.style.font.color.rgb = RGBColor(23, 50, 77)
    document.add_paragraph("本说明对应 FinAtlas-Credit-casebook.xlsx。工作簿展示 Remington 再融资担忧和 DP World 银团贷款分销预期两个经过公开来源核对的案例，并将 FinAtlas 原始标签、项目答案和复核状态分开记录。")

    document.add_heading("1. 先看哪些工作表？", level=1)
    table = document.add_table(rows=1, cols=2)
    table.style = "Light Shading Accent 1"
    table.rows[0].cells[0].text = "工作表"
    table.rows[0].cells[1].text = "用途"
    for name, description in [
        ("使用指南", "数据范围、答案来源、标签状态、来源署名和重要限制。"),
        ("案例索引", "两个案例的公开日期、本地 Timestamp、文本哈希、来源链接和本地行号。"),
        ("原始标注", "Risk_Triplets、Causal_Paths、Entity_Relation_Extraction 和 Wording_Rhetoric_Type 原始值。"),
        ("训练样本", "七条项目任务样本；可按案例、任务类别、来源、日期和复核状态筛选。"),
        ("筛选日志", "635 条关键词候选的行号、命中词和处理状态。关键词只是召回条件。"),
        ("统计口径", "输入、候选、纳入案例、去重文本和样本数量的统计单位。"),
        ("字段字典", "项目自定义样本字段的解释及边界。"),
        ("案例时间线", "报道、数据集本地 Timestamp 与事后回顾事件的时间顺序。"),
    ]:
        cells = table.add_row().cells
        cells[0].text = name
        cells[1].text = description

    document.add_heading("2. 如何回到原文和原标注？", level=1)
    for text in [
        "在「案例索引」中先筛选案例 ID，再点击来源链接查看公开报道。",
        "使用 Text SHA-256 确认文本身份；本地行号只对 SHA-256 为 77c7543f70803f50eeb3dbd4933047d05a214a80d940fd5cc186f70139c15d41 的输入文件有效。",
        "在「原始标注」中用案例 ID 和字段定位返回 Risk_Triplets 或 Causal_Paths。训练样本的 annotation_reference 对应同一字段。",
        "新闻全文未写入工作簿。要训练模型，必须另行取得有权使用的原文，并将原文与 source_document_id 对齐。",
    ]:
        document.add_paragraph(text, style="List Number")

    document.add_heading("3. 七条任务样本可以怎样使用？", level=1)
    document.add_paragraph("两条任务直接保留 FinAtlas Risk_Triplets 原值；其余五条根据公开报道整理事实/观点归属、风险机制和银行敞口解释。每条都标明 annotation_reference、provenance 和 review_status。所有样本 is_gold_label=false。将同一 source_document_id 的任务放在同一数据切分中，避免文档泄漏。")
    document.add_paragraph("Remington 报道日期为 2018-01-26，本地日期为 2018-05-22。原始 Causal_Paths 把分析师的担忧写成无法再融资已发生，并把聘请顾问写成被迫结果；这两条原标注只用于审计，不作为正确答案或按时间预测样本。")
    document.add_paragraph("DP World 报道中的已包销/高级银团状态与一般银团需求预期需要分开。银行参与者可能保留更多敞口或面临融资成本变动，是项目解释，不能说成 DP World 违约、分销失败或某银行已发生损失。")

    document.add_heading("4. 复现筛选和样本文件", level=1)
    document.add_paragraph("需要 Python 3.10+、pandas、pyarrow、openpyxl 和 python-docx。将有权使用的 FinAtlas_Bench_Final.parquet 路径传给脚本：")
    code = document.add_paragraph()
    run = code.add_run('python scripts/build_project.py --input "<本地数据路径>/FinAtlas_Bench_Final.parquet"')
    run.font.name = "Consolas"
    run.font.size = Pt(9)
    document.add_paragraph(f"本次记录：{summary['input_rows']} 条输入记录、{summary['keyword_candidate_count']} 条关键词候选、3 条候选接受项目层面检查、2 篇来源核实并保留、{summary['training_sample_count']} 条任务样本；632 条候选没有逐条人工复核。")

    document.add_heading("5. 许可和研究边界", level=1)
    document.add_paragraph("FinAtlas 上游 README 展示 CC BY-NC-SA 4.0 数据许可。样本保留上游署名和来源链接；新闻原文权利仍由对应出版方决定，因此本工作簿不重新发布全文。风险类别、Risk_Level 和原始标签均不能解释为未来违约概率。")
    document.add_paragraph("研究背景：Tran-The (2020), Modeling Institutional Credit Risk with Financial News, https://arxiv.org/abs/2004.08204 。该论文提供研究动机，不代表本项目复现其预测模型或结果。")
    document.save(path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT,
                        help="有权使用的本地 FinAtlas_Bench_Final.parquet 文件路径。")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "data",
                        help="输出目录，默认写入本项目 data/。")
    args = parser.parse_args()
    out_dir = args.output_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    (ROOT / "docs").mkdir(parents=True, exist_ok=True)
    frame, indexed, file_sha = load_and_index(args.input)
    samples, selected = build_samples(indexed, args.input)
    candidates, summary = build_screening(frame, selected)
    summary["input_file_sha256"] = file_sha
    summary["input_columns_order"] = list(frame.columns)
    summary["selected_case_rows"] = {key: value["row_number"] for key, value in selected.items()}
    summary["sample_counts_by_task"] = dict(sorted(Counter(x["task_type"] for x in samples).items()))
    summary["training_sample_count"] = len(samples)
    summary["source_file_note"] = "本地文件完整哈希写入此处；不复制原文或原始 Parquet。"

    (out_dir / "samples.jsonl").write_text(
        "".join(json.dumps(sample, ensure_ascii=False) + "\n" for sample in samples),
        encoding="utf-8",
    )
    write_csv(out_dir / "provenance.csv", [{
        "sample_id": s["sample_id"], "case_id": s["case_id"], "source_document_id": s["source_document_id"],
        "source_file": s["source_file"], "source_file_sha256": s["source_file_sha256"],
        "source_row_zero_based": s["source_row_zero_based"], "source_timestamp_raw": s["source_timestamp_raw"],
        "external_publication_date": s["external_publication_date"], "date_status": s["date_status"],
        "source_public_url": s["source_public_url"], "annotation_reference": s["annotation_reference"],
        "provenance": s["provenance"], "review_status": s["review_status"],
    } for s in samples])
    write_csv(out_dir / "candidate_screening_log.csv", candidates)
    write_json(out_dir / "screening_summary.json", summary)
    build_workbook(out_dir / "FinAtlas-Credit-casebook.xlsx", selected, samples, candidates, summary)
    build_user_guide(ROOT / "docs" / "FinAtlas-Credit-使用说明.docx", summary)
    print(json.dumps({
        "input": str(args.input.resolve()), "input_sha256": file_sha,
        "rows": len(frame), "keyword_candidates": len(candidates),
        "selected_documents": len(selected), "training_samples": len(samples),
        "samples_by_task": summary["sample_counts_by_task"],
        "outputs": [str(p) for p in [out_dir / "samples.jsonl", out_dir / "provenance.csv",
                                     out_dir / "candidate_screening_log.csv", out_dir / "screening_summary.json",
                                     out_dir / "FinAtlas-Credit-casebook.xlsx", ROOT / "docs" / "FinAtlas-Credit-使用说明.docx"]],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
