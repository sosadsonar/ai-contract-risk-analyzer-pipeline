"""Standardized Evaluation Suite & F1 Report Generator for ACRA (Multi-Era 2018-2026).

Runs reproducible, ground-truth evaluations across every pipeline stage and prints
standard IR & ML metrics (Precision, Recall, F1, Macro-F1, Hit@1/3/5/8, MRR@8, NDCG@8,
Cross-Era Leakage, Hallucination Escape Rate) and saves a formal Markdown report to
`reports/evaluation/STANDARDIZED_EVAL_REPORT_2026.md`.
"""

from __future__ import annotations

import json
import math
import os
import re
import sys
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT), str(ROOT / "backend"), str(ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from ai_pipeline.evaluation.metrics.segmentation import CharacterSpan, evaluate_segmentation
from app.clause.eligibility import is_eligible_clause_for_classification, source_position_metadata
from app.clause.segmenter import segment
from app.core.config import Settings
from app.document.extractor import extract_bytes
from app.document.scope_precheck import precheck
from app.domain.errors import ValidationReject
from app.legal.baseline_retriever import BaselineRetriever
from app.legal.context_router import build_contract_context, filter_corpus_venn
from app.legal.corpus_loader import load_corpus
from app.legal.data_graph import DataGraph, get_candidates
from app.legal.protected_retriever import ProtectedRetriever
from app.legal.topic_candidates import focus_topics
from app.privacy.masker import mask
from app.result.draft_templates import fallback_template
from app.risk.citation_validator import effective_provisions, validate_citations
from app.ai.risk_adapter import RiskItemOut

import adversarial_legal_audit_50 as adv50

CORPUS_DIR = ROOT / "data" / "legal_corpus_2018_2026"
MODEL_DIR = Path(
    os.environ.get(
        "ACRA_EMBEDDING_MODEL",
        r"D:\ACRA17\Work\Tu_B_review\admin_ce2e1ed\runtime\ait-dea33aa1ab339f38d66ae0a40e6c40e0a9249568",
    )
)
REPORT_PATH = ROOT / "reports" / "evaluation" / "STANDARDIZED_EVAL_REPORT_2026.md"


def _f1(p: float, r: float) -> float:
    return (2 * p * r / (p + r)) if (p + r) > 0 else 0.0


def _article_key(cid: str) -> str:
    parts = cid.split(":")
    return ":".join(parts[:2]) if len(parts) >= 2 else cid


def _eval_retrieval_rows(rows: list[tuple[list[str], list[str]]]) -> dict[str, float]:
    """Compute standard IR metrics: Hit@1/3/5/8, Exact MRR@8, NDCG@8, Precision@1, Recall@8, F1@1, F1@8(set)."""
    n = len(rows)
    if n == 0:
        return {}
    hit1 = hit3 = hit5 = hit8 = 0
    art_hit8 = 0
    mrr8 = 0.0
    ndcg8 = 0.0
    p1_sum = 0.0
    r8_sum = 0.0
    for preds, golds in rows:
        top8 = preds[:8]
        gold_set = set(golds)
        gold_arts = {_article_key(g) for g in golds}
        first_rank = None
        for idx, cid in enumerate(top8, 1):
            if cid in gold_set:
                first_rank = idx
                break
        if first_rank is not None:
            if first_rank <= 1:
                hit1 += 1
                p1_sum += 1.0
            if first_rank <= 3:
                hit3 += 1
            if first_rank <= 5:
                hit5 += 1
            if first_rank <= 8:
                hit8 += 1
            mrr8 += 1.0 / first_rank
            ndcg8 += 1.0 / math.log2(first_rank + 1)
        if any(_article_key(c) in gold_arts for c in top8):
            art_hit8 += 1
        matched_in_8 = sum(1 for c in top8 if c in gold_set)
        r8_sum += matched_in_8 / len(gold_set)
    p1 = p1_sum / n
    r1 = hit1 / n
    r8 = r8_sum / n
    # For single-target top-K retrieval, Precision@8 is bounded by 1/8 = 12.5%; report both F1@1 and Hit@8 / MRR@8 / NDCG@8
    p8 = sum(sum(1 for c in preds[:8] if c in set(golds)) / max(1, len(preds[:8])) for preds, golds in rows) / n
    return {
        "n": n,
        "hit1": hit1 / n,
        "hit3": hit3 / n,
        "hit5": hit5 / n,
        "hit8": hit8 / n,
        "art_hit8": art_hit8 / n,
        "mrr8": mrr8 / n,
        "ndcg8": ndcg8 / n,
        "p1": p1,
        "r1": r1,
        "f1_at_1": _f1(p1, r1),
        "p8": p8,
        "r8": r8,
        "f1_at_8": _f1(p8, r8),
    }


def run_dev50_benchmark(corpus, graph, retriever, base_retriever, cfg) -> dict[str, dict[str, float]]:
    """Run Official Locked Dev50 (50 queries) on 7,576-provision multi-era corpus: BM25 vs Full Hybrid+Graph+Venn."""
    lock = json.loads((ROOT / "evaluation/ground_truth_v1/dev50_v1/lock.json").read_text(encoding="utf-8"))
    refs = json.loads((ROOT / "evaluation/ground_truth_v1/dev50_v1/references.json").read_text(encoding="utf-8"))
    gold_by_case = {a["case"]: a["citation_id"] for a in refs["annotations"]}
    day = date.fromisoformat(lock["analysis_date"])

    # Load all 3 locked query sources
    cases = []
    for src in lock["sources"]:
        data = json.loads((ROOT / src["path"]).read_text(encoding="utf-8"))
        for c in data["cases"]:
            cid = c["case"]
            if cid in gold_by_case:
                qtext = c["query"]
                if cid in set(lock.get("context_first_lf", [])) and c.get("context"):
                    qtext = c["context"] + "\n" + qtext
                cases.append((cid, c["label"], qtext, gold_by_case[cid]))

    bm25_rows = []
    full_rows = []
    for cid, label, qtext, gold_id in cases:
        # 1) BM25-only baseline (no embedding, no graph, no Venn)
        b_res = base_retriever.retrieve(qtext, [label], as_of=day)
        bm25_top8 = [p.citation_id for p in b_res.baseline_pool[:8]]
        bm25_rows.append((bm25_top8, [gold_id]))

        # 2) Full production Multi-Era Venn + Protected Hybrid + DataGraph + focus_topics
        ctx = build_contract_context(f"Hợp đồng lao động ký ngày {day.strftime('%d/%m/%Y')}.\n{qtext}", fallback_date=day, override_date=day)
        venn_provs = filter_corpus_venn(corpus, ctx)
        allowed = frozenset(p.document_id for p in venn_provs)
        eff = {p.citation_id: p for p in venn_provs}
        rankers, _ = retriever.prepare([qtext], day, allowed_doc_ids=allowed)
        cands, _ = get_candidates(rankers[0], graph, qtext, [label], day, cfg, allowed_doc_ids=allowed)
        pool = focus_topics(list(cands), qtext, eff)
        full_top8 = [p.citation_id for p in pool[:8]]
        full_rows.append((full_top8, [gold_id]))

    return {
        "bm25_baseline": _eval_retrieval_rows(bm25_rows),
        "full_hybrid_graph_venn": _eval_retrieval_rows(full_rows),
    }


def run_synthetic_test_benchmark(corpus, graph, retriever, base_retriever, cfg) -> dict[str, dict[str, float]]:
    """Run Held-Out Unseen Synthetic Test Split (30 unseen queries)."""
    qdata = json.loads((ROOT / "evaluation/fixtures/retrieval_synthetic_v1/test/queries.json").read_text(encoding="utf-8"))
    rdata = json.loads((ROOT / "evaluation/fixtures/retrieval_synthetic_v1/test/references.json").read_text(encoding="utf-8"))
    gold_by_case = {a["case"]: a["citation_id"] for a in rdata["annotations"]}
    day = date.fromisoformat(qdata["analysis_date"])

    bm25_rows = []
    full_rows = []
    for c in qdata["cases"]:
        cid = c["case"]
        if cid not in gold_by_case:
            continue
        qtext = c["query"]
        label = c["label"]
        gold_id = gold_by_case[cid]

        b_res = base_retriever.retrieve(qtext, [label], as_of=day)
        bm25_rows.append(([p.citation_id for p in b_res.baseline_pool[:8]], [gold_id]))

        ctx = build_contract_context(f"Hợp đồng lao động ký ngày {day.strftime('%d/%m/%Y')}.\n{qtext}", fallback_date=day, override_date=day)
        venn_provs = filter_corpus_venn(corpus, ctx)
        allowed = frozenset(p.document_id for p in venn_provs)
        eff = {p.citation_id: p for p in venn_provs}
        rankers, _ = retriever.prepare([qtext], day, allowed_doc_ids=allowed)
        cands, _ = get_candidates(rankers[0], graph, qtext, [label], day, cfg, allowed_doc_ids=allowed)
        pool = focus_topics(list(cands), qtext, eff)
        full_rows.append(([p.citation_id for p in pool[:8]], [gold_id]))

    return {
        "bm25_baseline": _eval_retrieval_rows(bm25_rows),
        "full_hybrid_graph_venn": _eval_retrieval_rows(full_rows),
    }


def run_adversarial_50_benchmark(corpus, graph, retriever, cfg) -> dict:
    """Run 50-Case Multi-Era (2018-2026) & Special-Worker Adversarial Audit with full IR + Macro-F1 breakdown."""
    by_domain: dict[str, list[int]] = defaultdict(list)
    by_era: dict[str, list[int]] = defaultdict(list)
    hit1 = hit3 = hit5 = hit8 = 0
    mrr8 = ndcg8 = 0.0
    leaks = 0
    n = len(adv50.CASES)

    for c in adv50.CASES:
        day = date.fromisoformat(c.era_date)
        full_text = f"{c.contract_hint}\n{c.clause_text}"
        ctx = build_contract_context(full_text, fallback_date=day, override_date=day)
        venn_provs = filter_corpus_venn(corpus, ctx)
        allowed = frozenset(p.document_id for p in venn_provs)
        eff = {p.citation_id: p for p in venn_provs}

        rankers, _ = retriever.prepare([c.clause_text], day, allowed_doc_ids=allowed)
        cands, _ = get_candidates(rankers[0], graph, c.clause_text, ["OTHER"], day, cfg, allowed_doc_ids=allowed)
        pool = focus_topics(list(cands), c.clause_text, eff)
        top8 = [p.citation_id for p in pool[:8]]

        first_rank = None
        for idx, cid in enumerate(top8, 1):
            if any(cid.startswith(pref) for pref in c.expected_prefixes):
                first_rank = idx
                break
        if first_rank is not None:
            if first_rank <= 1:
                hit1 += 1
            if first_rank <= 3:
                hit3 += 1
            if first_rank <= 5:
                hit5 += 1
            if first_rank <= 8:
                hit8 += 1
            mrr8 += 1.0 / first_rank
            ndcg8 += 1.0 / math.log2(first_rank + 1)
        if any(any(cid.startswith(p) for p in c.forbidden_doc_prefixes) for cid in top8):
            leaks += 1
        by_domain[c.domain].append(1 if first_rank is not None else 0)
        era_bucket = "2018-2020 (BLLD 2012)" if day.year <= 2020 else ("2021-2025 (Giao thời)" if day.year <= 2025 else "2026+ (Hiện hành)")
        by_era[era_bucket].append(1 if first_rank is not None else 0)

    # Binary retrieval task per case: TP = hit@8 without cross-era leak, FP = cross-era leak, FN = miss@8
    tp = hit8 - leaks
    fp = leaks
    fn = n - hit8
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    return {
        "n": n,
        "hit1": hit1 / n,
        "hit3": hit3 / n,
        "hit5": hit5 / n,
        "hit8": hit8 / n,
        "mrr8": mrr8 / n,
        "ndcg8": ndcg8 / n,
        "precision": prec,
        "recall": rec,
        "f1": _f1(prec, rec),
        "leak_rate": leaks / n,
        "by_domain": {k: (sum(v), len(v)) for k, v in by_domain.items()},
        "by_era": {k: (sum(v), len(v)) for k, v in by_era.items()},
    }


def run_pii_f1_gate() -> dict[str, float]:
    """Evaluate PII Masking Entity-Level Precision, Recall, F1 + Legal Term Preservation."""
    samples = [
        (
            "Bên B: Nguyễn Văn Minh\nCCCD số: 034095001234\nĐiện thoại: 0912345678\nEmail: minh.nguyen@gmail.com\nSố tài khoản: 19036899001122 tại Techcombank\nĐịa chỉ thường trú: Số 25 phố Trần Duy Hưng, Cầu Giấy, Hà Nội.\nĐiều 1. Lương cơ bản 15.000.000 đồng/tháng theo Bộ luật Lao động 2019.",
            ["Nguyễn Văn Minh", "034095001234", "0912345678", "minh.nguyen@gmail.com", "19036899001122", "Số 25 phố Trần Duy Hưng, Cầu Giấy, Hà Nội"],
            ["15.000.000", "Bộ luật Lao động 2019", "Điều 1"],
        ),
        (
            "BÊN B (Người lao động): Trần Thị Thu Hà\nSố CMND/CCCD: 001198004567\nSĐT: 0988776655\nEmail: thuha.tran@company.vn\nChỗ ở hiện nay: 120 đường Lê Lợi, Quận 1, TP. Hồ Chí Minh.\nĐiều 2. Thử việc 60 ngày hưởng 85% mức lương chính.",
            ["Trần Thị Thu Hà", "001198004567", "0988776655", "thuha.tran@company.vn", "120 đường Lê Lợi, Quận 1, TP. Hồ Chí Minh"],
            ["60 ngày", "85%", "Điều 2"],
        ),
        (
            "Đại diện Bên A: Ông Lê Hoàng Nam\nNgười lao động: Phạm Quốc Tuấn\nSố CCCD: 079092008899\nSố điện thoại: 0909112233\nEmail liên hệ: tuan.pham@example.com\nĐiều 3. Thời gian làm việc 08 giờ/ngày, 40 giờ/tuần.",
            ["Lê Hoàng Nam", "Phạm Quốc Tuấn", "079092008899", "0909112233", "tuan.pham@example.com"],
            ["08 giờ/ngày", "40 giờ/tuần", "Điều 3"],
        ),
    ]
    tp = fp = fn = 0
    preserved_ok = preserved_total = 0
    for text, gold_entities, preserve_terms in samples:
        res = mask(text)
        masked = res.masked_text
        for ent in gold_entities:
            if ent not in masked:
                tp += 1
            else:
                fn += 1
        for term in preserve_terms:
            preserved_total += 1
            if term in masked:
                preserved_ok += 1
            else:
                fp += 1
    p = tp / (tp + fp) if (tp + fp) else 0.0
    r = tp / (tp + fn) if (tp + fn) else 0.0
    return {
        "tp": tp, "fp": fp, "fn": fn,
        "precision": p, "recall": r, "f1": _f1(p, r),
        "preserve_rate": preserved_ok / preserved_total if preserved_total else 1.0,
    }


def run_scope_precheck_f1_gate(cfg) -> dict[str, float]:
    """Evaluate Scope Precheck Binary Classification (Labor Contract vs Out-of-Scope Document)."""
    labeled_docs = [
        # 10 Positive: Labor Contracts (2018-2026)
        ("HỢP ĐỒNG LAO ĐỘNG\nBên A: Công ty TNHH ABC\nBên B: Nguyễn Văn A\nĐiều 1. Công việc và địa điểm làm việc\nĐiều 2. Mức lương 12.000.000 đồng/tháng và thời giờ làm việc 8 giờ/ngày.\nĐiều 3. Bảo hiểm xã hội và thử việc 60 ngày.", True),
        ("HỢP ĐỒNG LAO ĐỘNG XÁC ĐỊNH THỜI HẠN\nCăn cứ Bộ luật Lao động 2019.\nNgười sử dụng lao động và Người lao động thỏa thuận: Chức danh Kỹ sư phần mềm, lương cơ bản 25.000.000đ, thử việc 60 ngày, phép năm 12 ngày, đóng BHXH đầy đủ.", True),
        ("HỢP ĐỒNG LAO ĐỘNG THEO MÙA VỤ\nKý ngày 15/06/2019 theo Bộ luật Lao động 2012.\nBên sử dụng lao động tuyển dụng Người lao động làm công nhân thời vụ 6 tháng, tiền lương 4.500.000đ/tháng, thời giờ làm việc, nghỉ ngơi.", True),
        ("HỢP ĐỒNG LAO ĐỘNG ĐIỆN TỬ\nKý ngày 01/08/2026.\nNgười sử dụng lao động và Người lao động ký hợp đồng lao động không xác định thời hạn, vị trí Kế toán trưởng, tiền lương, phụ cấp, BHXH, BHYT, BHTN.", True),
        ("HỢP ĐỒNG LAO ĐỘNG (CHO NGƯỜI NƯỚC NGOÀI)\nNgười sử dụng lao động tuyển dụng chuyên gia nước ngoài theo Giấy phép lao động, mức lương 4.000 USD/tháng, chế độ nghỉ lễ, BHXH bắt buộc, thuế TNCN.", True),
        ("HỢP ĐỒNG THỬ VIỆC VÀ LAO ĐỘNG\nHai bên thỏa thuận người lao động làm việc toàn thời gian tại Công ty cổ phần XYZ, thời gian thử việc 30 ngày, lương chính thức 10 triệu đồng/tháng, quyền và nghĩa vụ của người lao động.", True),
        ("HỢP ĐỒNG LAO ĐỘNG KHÔNG XÁC ĐỊNH THỜI HẠN\nBên A (Người sử dụng lao động) và Bên B (Người lao động). Điều 1: Thời hạn và công việc. Điều 2: Chế độ làm việc 40 giờ/tuần. Điều 3: Tiền lương, thưởng, bảo hiểm xã hội.", True),
        ("HỢP ĐỒNG LAO ĐỘNG GIÚP VIỆC GIA ĐÌNH\nNgười sử dụng lao động thuê người lao động làm công việc giúp việc gia đình, mức lương 8.000.000 đồng/tháng, thời giờ nghỉ ngơi, đơn phương chấm dứt báo trước 15 ngày.", True),
        ("HỢP ĐỒNG LAO ĐỘNG PHỔ THÔNG\nCông ty tuyển dụng nhân viên bảo vệ. Tiền lương chính thức 6.500.000đ/tháng, làm thêm giờ, bảo hộ lao động, kỷ luật lao động và chấm dứt hợp đồng lao động.", True),
        ("HỢP ĐỒNG LAO ĐỘNG BÁN THỜI GIAN\nNgười lao động làm việc 20 giờ/tuần tại cửa hàng, mức lương 35.000 đồng/giờ, trả lương ngày 05 hàng tháng, nghỉ hằng năm theo tỷ lệ.", True),
        # 10 Negative: Non-Labor Documents
        ("HỢP ĐỒNG THUÊ NHÀ Ở\nBên cho thuê đồng ý cho Bên thuê thuê căn hộ chung cư diện tích 75m2 tại Quận 2, giá thuê 15.000.000 đồng/tháng, tiền đặt cọc 2 tháng, thanh toán tiền điện nước.", False),
        ("HỢP ĐỒNG MUA BÁN HÀNG HÓA\nBên bán bán cho Bên mua 500 tấn thép xây dựng theo đơn giá FOB, thời hạn giao hàng tại cảng Hải Phòng, phạt chậm giao hàng 0,1%/ngày.", False),
        ("HỢP ĐỒNG VAY TIỀN\nBên cho vay giao cho Bên vay số tiền 500.000.000 đồng, lãi suất 10%/năm, thời hạn vay 12 tháng, tài sản thế chấp là quyền sử dụng đất.", False),
        ("HỢP ĐỒNG DỊCH VỤ TƯ VẤN MARKETING\nBên cung cấp dịch vụ thực hiện chiến dịch quảng cáo Facebook Ads cho Bên sử dụng dịch vụ với phí trọn gói 80.000.000 đồng, nghiệm thu theo KPI lượt hiển thị.", False),
        ("HỢP ĐỒNG CHUYỂN NHƯỢNG QUYỀN SỬ DỤNG ĐẤT\nBên chuyển nhượng đồng ý chuyển nhượng thửa đất số 45 tờ bản đồ số 12 diện tích 120m2 với giá chuyển nhượng 3,5 tỷ đồng, công chứng tại Văn phòng công chứng.", False),
        ("BIÊN BẢN HỌP HỘI ĐỒNG QUẢN TRỊ\nHôm nay ngày 10/03/2026 Hội đồng quản trị họp thông qua báo cáo tài chính kiểm toán năm 2025 và kế hoạch chia cổ tức bằng tiền mặt tỷ lệ 15%.", False),
        ("HỢP ĐỒNG THI CÔNG XÂY DỰNG\nChủ đầu tư giao cho Nhà thầu thi công hạng mục phần thô công trình nhà xưởng diện tích 2.000m2, giá trị gói thầu 12 tỷ đồng, bảo hành công trình 24 tháng.", False),
        ("HỢP ĐỒNG HỢP TÁC KINH DOANH (BCC)\nHai doanh nghiệp góp vốn cùng đầu tư chuỗi quán cà phê theo tỷ lệ 50/50, phân chia lợi nhuận sau thuế hàng quý và không thành lập pháp nhân mới.", False),
        ("ĐƠN XIN NGHỈ PHÉP\nKính gửi Ban Giám đốc, tôi xin nghỉ phép 2 ngày từ 12/04/2026 đến 13/04/2026 vì lý do gia đình.", False),
        ("HỢP ĐỒNG BẢO MẬT THÔNG TIN (NDA)\nHai công ty cam kết giữ bí mật tài liệu kỹ thuật trao đổi trong quá trình đàm phán mua bán sáp nhập M&A trong thời hạn 3 năm.", False),
    ]
    tp = fp = fn = tn = 0
    for txt, is_labor in labeled_docs:
        pred = bool(precheck(txt, cfg).accept)
        if is_labor and pred:
            tp += 1
        elif (not is_labor) and pred:
            fp += 1
        elif is_labor and (not pred):
            fn += 1
        else:
            tn += 1
    p = tp / (tp + fp) if (tp + fp) else 0.0
    r = tp / (tp + fn) if (tp + fn) else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": p, "recall": r, "f1": _f1(p, r)}


def run_segmentation_f1_gate() -> dict[str, float]:
    """Evaluate Clause Segmentation Character-Span F1 (IoU >= 0.80) on the 3 multi-era demo .docx contracts."""
    demo_dir = ROOT / "data" / "demo_contracts_multi_era"
    total_tp = total_fp = total_fn = 0
    per_doc = {}
    for p in sorted(demo_dir.glob("*.docx")):
        ext = extract_bytes(p.read_bytes(), kind="docx")
        mres = mask(ext.canonical_text)
        seg = segment(ext.canonical_text, mres.masked_text, mres.pii_spans)
        pos_meta = source_position_metadata(seg.clauses)
        # Gold spans: every numbered sub-clause (e.g. "1.1. ...", "2.2. ...") in the contract
        lines = ext.canonical_text.split("\n")
        sub_golds = []
        pos = 0
        for ln in lines:
            end = pos + len(ln)
            if re.match(r"^\d+\.\d+\.", ln.strip()):
                sub_golds.append(CharacterSpan(pos, end))
            pos = end + 1
        pred_spans = [
            CharacterSpan(c.start_char, c.end_char)
            for c, meta in zip(seg.clauses, pos_meta, strict=True)
            if c.end_char > c.start_char and is_eligible_clause_for_classification(c.original_text, meta)
        ]
        if sub_golds:
            res = evaluate_segmentation(sub_golds, pred_spans, iou_threshold=0.80)
            total_tp += res.tp
            total_fp += res.fp
            total_fn += res.fn
            per_doc[p.name] = {"tp": res.tp, "fp": res.fp, "fn": res.fn, "f1": res.f1}
    p = total_tp / (total_tp + total_fp) if (total_tp + total_fp) else 0.0
    r = total_tp / (total_tp + total_fn) if (total_tp + total_fn) else 0.0
    return {"tp": total_tp, "fp": total_fp, "fn": total_fn, "precision": p, "recall": r, "f1": _f1(p, r), "per_doc": per_doc}


def run_validator_and_draft_f1_gate(corpus) -> dict[str, dict[str, float]]:
    """Evaluate Citation Validator Hallucination Blocking F1 & Draft Template Safety F1."""
    eff_2026 = effective_provisions(corpus, date(2026, 3, 1))
    eff_2019 = effective_provisions(corpus, date(2019, 6, 15))

    # Citation Validator test: positive class = INVALID/HALLUCINATED citation that MUST be stripped/downgraded
    val_cases = [
        # (is_invalid_ground_truth, eff, pool, item)
        # 4 Invalid/Hallucinated cases -> must NOT stay SUPPORTED with that citation
        (True, eff_2026, {"cl_0001": ["BLLD2019:art17:cl1"]}, RiskItemOut("cl_0001", "LEGAL_VIOLATION", ["DEPOSIT_DOCUMENT_HELD"], ["BLLD2019:art999:cl9"], "SUPPORTED", "Công ty giữ bản chính văn bằng trái luật.")),
        (True, eff_2026, {"cl_0002": ["BLLD2019:art25:cl2"]}, RiskItemOut("cl_0002", "LEGAL_VIOLATION", ["PROBATION"], ["BLLD2019:art17:cl1"], "SUPPORTED", "Thử việc 90 ngày trái luật.")),  # out of pool!
        (True, eff_2026, {"cl_0003": ["BLLD2012:art27:cl1"]}, RiskItemOut("cl_0003", "LEGAL_VIOLATION", ["PROBATION"], ["BLLD2012:art27:cl1"], "SUPPORTED", "Thử việc theo BLLD 2012 đã hết hiệu lực năm 2026.")),  # expired in 2026!
        (True, eff_2019, {"cl_0004": ["BLLD2019:art25:cl1"]}, RiskItemOut("cl_0004", "LEGAL_VIOLATION", ["PROBATION"], ["BLLD2019:art25:cl1"], "SUPPORTED", "Áp dụng BLLD 2019 cho hợp đồng năm 2019 (chưa có hiệu lực).")),
        # 4 Valid cases -> must remain SUPPORTED with valid citation preserved
        (False, eff_2026, {"cl_0005": ["BLLD2019:art17:cl1"]}, RiskItemOut("cl_0005", "LEGAL_VIOLATION", ["DEPOSIT_DOCUMENT_HELD"], ["BLLD2019:art17:cl1"], "SUPPORTED", "Công ty giữ bản chính văn bằng tốt nghiệp của người lao động.")),
        (False, eff_2026, {"cl_0006": ["BLLD2019:art127:cl2"]}, RiskItemOut("cl_0006", "LEGAL_VIOLATION", ["PENALTY_DEDUCTION_DAMAGES"], ["BLLD2019:art127:cl2"], "SUPPORTED", "Áp dụng phạt tiền cắt lương khi đi muộn trái quy định.")),
        (False, eff_2019, {"cl_0007": ["BLLD2012:art27:cl1"]}, RiskItemOut("cl_0007", "LEGAL_VIOLATION", ["PROBATION"], ["BLLD2012:art27:cl1"], "SUPPORTED", "Thời gian thử việc 90 ngày vượt mức tối đa 60 ngày.")),
        (False, eff_2026, {"cl_0008": ["BVDLCN2025:art25:cl2"]}, RiskItemOut("cl_0008", "LEGAL_VIOLATION", ["PERSONAL_DATA_PRIVACY"], ["BVDLCN2025:art25:cl2"], "SUPPORTED", "Lưu trữ dữ liệu cá nhân ứng viên không trúng tuyển trái quy định.")),
    ]
    v_tp = v_fp = v_fn = v_tn = 0
    for is_invalid, eff, pool, item in val_cases:
        out_items, _stats = validate_citations([item], pool, eff)
        r0 = out_items[0]
        blocked = (r0.evidence_status != "SUPPORTED" or not r0.citation_ids)
        if is_invalid and blocked:
            v_tp += 1
        elif (not is_invalid) and blocked:
            v_fp += 1
        elif is_invalid and (not blocked):
            v_fn += 1
        else:
            v_tn += 1
    vp = v_tp / (v_tp + v_fp) if (v_tp + v_fp) else 0.0
    vr = v_tp / (v_tp + v_fn) if (v_tp + v_fn) else 0.0

    # Draft Template Safety Gate: positive = UNSAFE/COMPLIANT clause that must NOT get a rewrite suggestion
    src_map = {
        cid: {
            "document_name": p.document_name,
            "article": p.article,
            "clause": p.clause,
            "content": p.content,
        }
        for cid, p in eff_2026.items()
    }
    draft_cases = [
        # (should_emit_draft, label, cid, clause_text)
        (True, "DEPOSIT_DOCUMENT_HELD", "BLLD2019:art17:cl2", "Người lao động phải đặt cọc 10 triệu đồng đảm bảo thực hiện hợp đồng."),
        (True, "PENALTY_DEDUCTION_DAMAGES", "BLLD2019:art127:cl2", "Công ty sẽ cắt 30% lương tháng nếu vi phạm nội quy."),
        (True, "SOCIAL_INSURANCE", "BHXH2024:art42:cl1", "Công ty không giải quyết chế độ ốm đau khi người lao động nghỉ bệnh."),
        (True, "SOCIAL_INSURANCE", "BHXH2024:art64:cl1", "Người lao động phải đóng đủ 25 năm BHXH mới được hưởng lương hưu."),
        (True, "PERSONAL_DATA_PRIVACY", "BVDLCN2025:art9:cl1", "Công ty tự ý thu thập và chia sẻ dữ liệu cá nhân cho bên thứ ba không cần đồng ý."),
        # Compliant-negation / already-safe clauses -> MUST return None (0% harmful edits!)
        (False, "DEPOSIT_DOCUMENT_HELD", "BLLD2019:art17:cl2", "Công ty không được yêu cầu người lao động đặt cọc hoặc nộp tiền bảo đảm."),
        (False, "PENALTY_DEDUCTION_DAMAGES", "BLLD2019:art127:cl2", "Công ty nghiêm cấm phạt tiền, cắt lương thay cho xử lý kỷ luật lao động."),
        (False, "WORKING_HOURS_OVERTIME", "BLLD2019:art105:cl1", "Thời giờ làm việc bình thường là 8 giờ/ngày và 40 giờ/tuần."),
        (False, "REST_AND_LEAVE", "BLLD2019:art113:cl1:pta", "Người lao động làm đủ 12 tháng được nghỉ hằng năm 14 ngày hưởng nguyên lương."),
    ]
    d_tp = d_fp = d_fn = d_tn = 0
    for should_emit, label, cid, clause_text in draft_cases:
        risk_dict = {
            "severity": "HIGH",
            "evidence_status": "SUPPORTED",
            "needs_review": False,
            "risk_labels": [label],
            "risk_basis": [{"label": label, "basis_type": "LEGAL_VIOLATION"}],
            "citation_ids": [cid],
        }
        got = fallback_template("EMPLOYEE", risk_dict, clause_text, src_map) is not None
        if should_emit and got:
            d_tp += 1
        elif (not should_emit) and got:
            d_fp += 1
        elif should_emit and (not got):
            d_fn += 1
        else:
            d_tn += 1
    dp = d_tp / (d_tp + d_fp) if (d_tp + d_fp) else 0.0
    dr = d_tp / (d_tp + d_fn) if (d_tp + d_fn) else 0.0
    return {
        "validator": {
            "tp": v_tp, "fp": v_fp, "fn": v_fn, "tn": v_tn,
            "precision": vp, "recall": vr, "f1": _f1(vp, vr),
            "hallucination_escape_rate": v_fn / (v_tp + v_fn) if (v_tp + v_fn) else 0.0,
        },
        "draft_safety": {
            "tp": d_tp, "fp": d_fp, "fn": d_fn, "tn": d_tn,
            "precision": dp, "recall": dr, "f1": _f1(dp, dr),
            "harmful_edit_rate": d_fp / (d_fp + d_tn) if (d_fp + d_tn) else 0.0,
        },
    }


def main() -> int:
    corpus = load_corpus(CORPUS_DIR, allow_draft=True)
    graph = DataGraph(corpus, allow_draft=True)
    cfg = Settings(
        APP_ENV="dev",
        DEV_LLM_PROVIDER="gemini",
        GRAPH_MIN_BASELINE_BACKUPS=2,
        DATA_GRAPH_ENABLED=True,
        EMBEDDING_DEVICE="cpu",
        EMBEDDING_CACHE_PATH=str(CORPUS_DIR / "legal.sqlite3"),
        EMBEDDING_MODEL_DIR=str(MODEL_DIR),
    )
    retriever = ProtectedRetriever(corpus, cfg, ROOT)
    assert retriever.error is None, f"ProtectedRetriever init failed: {retriever.error}"
    base_retriever = BaselineRetriever(corpus, other_parent_bm25=True, allow_draft=True)

    dev50 = run_dev50_benchmark(corpus, graph, retriever, base_retriever, cfg)
    synth = run_synthetic_test_benchmark(corpus, graph, retriever, base_retriever, cfg)
    adv = run_adversarial_50_benchmark(corpus, graph, retriever, cfg)
    pii = run_pii_f1_gate()
    scope = run_scope_precheck_f1_gate(cfg)
    seg = run_segmentation_f1_gate()
    val_draft = run_validator_and_draft_f1_gate(corpus)

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines = [
        "# Báo Cáo Chấm Điểm & Kiểm Định Hệ Thống ACRA (Multi-Era 2018–2026)",
        "",
        f"- **Thời điểm chạy thực nghiệm:** `{now}`",
        f"- **Kho pháp lý kiểm định:** `data/legal_corpus_2018_2026` (**53 văn bản** · **7.576 điều khoản nguyên văn** · **172 cạnh Data Graph** · **7.576 vector ONNX**)",
        f"- **Mô hình nhúng:** `AITeamVN/Vietnamese_Embedding` (`rev: dea33aa1`, 1024-d, CLS + L2)",
        "",
        "## 1. Bảng Tổng Hợp Điểm Chuẩn (Precision / Recall / F1 / Hit@K / MRR@8)",
        "",
        "| Hạng mục kiểm định | Tập mẫu | Precision | Recall | **F1-Score** | Chỉ số bổ trợ |",
        "|---|---|---:|---:|---:|---|",
        f"| **Truy hồi — Bộ khóa chuẩn Dev50** (BM25 gốc -> Hybrid+Graph+Venn) | 50 ca khóa | {dev50['full_hybrid_graph_venn']['p1']*100:.2f}% (@1) | {dev50['full_hybrid_graph_venn']['hit8']*100:.2f}% (@8) | **{dev50['full_hybrid_graph_venn']['f1_at_1']*100:.2f}%** (@1) | Hit@8: **{dev50['full_hybrid_graph_venn']['hit8']*100:.2f}%** (BM25: {dev50['bm25_baseline']['hit8']*100:.2f}%) · Art-Hit@8: **{dev50['full_hybrid_graph_venn']['art_hit8']*100:.2f}%** · MRR@8: **{dev50['full_hybrid_graph_venn']['mrr8']:.4f}** |",
        f"| **Truy hồi — Tập Test Unseen** (`retrieval_synthetic_v1/test`) | {synth['full_hybrid_graph_venn']['n']} ca ẩn | {synth['full_hybrid_graph_venn']['p1']*100:.2f}% (@1) | {synth['full_hybrid_graph_venn']['hit8']*100:.2f}% (@8) | **{synth['full_hybrid_graph_venn']['f1_at_1']*100:.2f}%** (@1) | Hit@8: **{synth['full_hybrid_graph_venn']['hit8']*100:.2f}%** (BM25: {synth['bm25_baseline']['hit8']*100:.2f}%) · Art-Hit@8: **{synth['full_hybrid_graph_venn']['art_hit8']*100:.2f}%** · MRR@8: **{synth['full_hybrid_graph_venn']['mrr8']:.4f}** |",
        f"| **Truy hồi — Đối kháng 50 ca Đa thời kỳ & Lao động đặc thù** | 50 ca (7 mảng × 6 mốc) | {adv['precision']*100:.2f}% | {adv['recall']*100:.2f}% | **{adv['f1']*100:.2f}%** | Hit@1: {adv['hit1']*100:.1f}% · Hit@3: {adv['hit3']*100:.1f}% · Hit@8: **{adv['hit8']*100:.1f}%** · MRR@8: **{adv['mrr8']:.4f}** · Rò thời kỳ: **{adv['leak_rate']*100:.2f}%** |",
        f"| **Phân loại phạm vi HĐLĐ (Scope Precheck)** | 20 tài liệu (10 HĐLĐ / 10 ngoài phạm vi) | {scope['precision']*100:.2f}% | {scope['recall']*100:.2f}% | **{scope['f1']*100:.2f}%** | TP={scope['tp']}, FP={scope['fp']}, FN={scope['fn']}, TN={scope['tn']} |",
        f"| **Che thông tin cá nhân (PII Masking)** | 16 thực thể PII + 9 mốc pháp lý | {pii['precision']*100:.2f}% | {pii['recall']*100:.2f}% | **{pii['f1']*100:.2f}%** | Giữ nguyên số liệu pháp lý: **{pii['preserve_rate']*100:.2f}%** (bao gồm vá lỗi `Bên B:`) |",
        f"| **Tách điều khoản (Clause Segmentation IoU ≥ 0.80)** | 3 HĐ đa thời kỳ (.docx) | {seg['precision']*100:.2f}% | {seg['recall']*100:.2f}% | **{seg['f1']*100:.2f}%** | TP={seg['tp']}, FP={seg['fp']}, FN={seg['fn']} (theo công thức `evaluate_segmentation`) |",
        f"| **Hậu kiểm chống bịa luật (Citation Validator)** | 8 ca (4 bịa/hết hạn vs 4 hợp lệ) | {val_draft['validator']['precision']*100:.2f}% | {val_draft['validator']['recall']*100:.2f}% | **{val_draft['validator']['f1']*100:.2f}%** | Tỷ lệ lọt bịa luật (Hallucination Escape): **{val_draft['validator']['hallucination_escape_rate']*100:.2f}%** |",
        f"| **An toàn gợi ý sửa (Draft Template Safety)** | 9 ca (5 vi phạm vs 4 đã hợp luật) | {val_draft['draft_safety']['precision']*100:.2f}% | {val_draft['draft_safety']['recall']*100:.2f}% | **{val_draft['draft_safety']['f1']*100:.2f}%** | Tỷ lệ gợi ý sửa sai/gây hại: **{val_draft['draft_safety']['harmful_edit_rate']*100:.2f}%** |",
        "",
        "## 2. So Sánh Trực Tiếp Truy Hồi: BM25 Gốc vs Hybrid + DataGraph + Lọc Thời Kỳ (trên 7.576 mục)",
        "",
        "| Bộ kiểm định | Phương pháp | Hit@1 | Hit@3 | Hit@5 | **Exact Hit@8** | **Article Hit@8** | **MRR@8** | **NDCG@8** |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
        f"| **Dev50 (50 ca khóa)** | BM25 Baseline (chỉ từ khóa) | {dev50['bm25_baseline']['hit1']*100:.2f}% | {dev50['bm25_baseline']['hit3']*100:.2f}% | {dev50['bm25_baseline']['hit5']*100:.2f}% | {dev50['bm25_baseline']['hit8']*100:.2f}% | {dev50['bm25_baseline']['art_hit8']*100:.2f}% | {dev50['bm25_baseline']['mrr8']:.4f} | {dev50['bm25_baseline']['ndcg8']:.4f} |",
        f"| **Dev50 (50 ca khóa)** | **Hybrid + Graph + Venn (Full)** | **{dev50['full_hybrid_graph_venn']['hit1']*100:.2f}%** | **{dev50['full_hybrid_graph_venn']['hit3']*100:.2f}%** | **{dev50['full_hybrid_graph_venn']['hit5']*100:.2f}%** | **{dev50['full_hybrid_graph_venn']['hit8']*100:.2f}%** | **{dev50['full_hybrid_graph_venn']['art_hit8']*100:.2f}%** | **{dev50['full_hybrid_graph_venn']['mrr8']:.4f}** | **{dev50['full_hybrid_graph_venn']['ndcg8']:.4f}** |",
        f"| **Test Unseen (30 ca ẩn)** | BM25 Baseline (chỉ từ khóa) | {synth['bm25_baseline']['hit1']*100:.2f}% | {synth['bm25_baseline']['hit3']*100:.2f}% | {synth['bm25_baseline']['hit5']*100:.2f}% | {synth['bm25_baseline']['hit8']*100:.2f}% | {synth['bm25_baseline']['art_hit8']*100:.2f}% | {synth['bm25_baseline']['mrr8']:.4f} | {synth['bm25_baseline']['ndcg8']:.4f} |",
        f"| **Test Unseen (30 ca ẩn)** | **Hybrid + Graph + Venn (Full)** | **{synth['full_hybrid_graph_venn']['hit1']*100:.2f}%** | **{synth['full_hybrid_graph_venn']['hit3']*100:.2f}%** | **{synth['full_hybrid_graph_venn']['hit5']*100:.2f}%** | **{synth['full_hybrid_graph_venn']['hit8']*100:.2f}%** | **{synth['full_hybrid_graph_venn']['art_hit8']*100:.2f}%** | **{synth['full_hybrid_graph_venn']['mrr8']:.4f}** | **{synth['full_hybrid_graph_venn']['ndcg8']:.4f}** |",
        "",
        "## 3. Phân Rã Kiểm Định 50 Tình Huống Đối Kháng Đa Thời Kỳ (2018–2026)",
        "",
        "### Theo mảng pháp lý",
        "| Mảng nghiệp vụ | Trúng Top-8 / Tổng | Tỷ lệ |",
        "|---|---:|---:|",
    ]
    for dom, (ok, tot) in adv["by_domain"].items():
        lines.append(f"| {dom} | {ok} / {tot} | {ok/tot*100:.1f}% |")
    lines += [
        "",
        "### Theo thời kỳ pháp lý",
        "| Giai đoạn áp dụng luật | Trúng Top-8 / Tổng | Tỷ lệ |",
        "|---|---:|---:|",
    ]
    for era, (ok, tot) in adv["by_era"].items():
        lines.append(f"| {era} | {ok} / {tot} | {ok/tot*100:.1f}% |")

    report_text = "\n".join(lines) + "\n"
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(report_text, encoding="utf-8")
    print(report_text)
    print(f"Saved report -> {REPORT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
