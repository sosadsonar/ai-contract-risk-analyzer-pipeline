"""LIVE End-to-End Risk Classification Precision / Recall / F1 Evaluation.

Calls the running live Gemini/OpenRouter backend (`http://127.0.0.1:8138`) over real HTTP API
(`/api/v1/sessions` -> poll -> `/result` -> `DELETE /sessions/{id}`) across:
  1. 6 official paired RISK vs CONTROL contracts (`PEN-01/02`, `PROB-01/02`, `TERM-01/02`)
  2. 3 realistic multi-era contracts (`01_2019`, `02_2024`, `03_2026` — 26 clauses: 15 RISK + 11 CLEAN)
  3. Temporal Regime Flip check (`01_2019` analyzed at 2019-06-15 vs overridden to 2026-12-23)

Computes authentic, live LLM metrics:
  - Binary Risk Detection: Precision, Recall, F1 (Clause-level)
  - Exact Label Match Risk Classification: Micro-Precision, Micro-Recall, Micro-F1, Macro-F1
  - Paired Contrastive Control Accuracy (RISK detected vs CONTROL not false-alarmed)
  - Citation Grounding Rate (% of flagged risks backed by valid SUPPORTED citations in active era)
  - Cross-Era Citation Leakage Rate (0% target)
  - Temporal Flip Verification (2019 vs 2026 regime inversion on probation 120d & min wage 4.3M)
"""

from __future__ import annotations

import json
import sys
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parents[1]
BASE_URL = "http://127.0.0.1:8138/api/v1"
REPORT_MD = ROOT / "reports" / "evaluation" / "LIVE_RISK_F1_REPORT_2026.md"
REPORT_JSON = ROOT / "reports" / "evaluation" / "live_risk_f1_2026.json"

# ---------------------------------------------------------------------------
# Gold Answer Key (written strictly from Vietnamese Labor Law BEFORE calling LLM)
# ---------------------------------------------------------------------------
# Format: (doc_path, analysis_date_override_or_None, {clause_id: set_of_acceptable_risk_labels_or_empty_for_CLEAN})
MULTI_ERA_GOLD: list[tuple[str, str | None, dict[str, set[str]]]] = [
    (
        "data/demo_contracts_multi_era/01_HDLD_2019_LichSu_BLLD2012.docx",
        None,  # auto -> 2019-06-15 (BLLD 2012 + ND 157/2018 + BHXH 2014)
        {
            "cl_0010": {"CONTRACT_TERM_TYPE"},                      # Mùa vụ dưới 12 tháng nhưng ký/gia hạn 24 tháng
            "cl_0011": set(),                                       # Địa điểm Q.HBT Hà Nội Vùng I -> CLEAN
            "cl_0013": set(),                                       # Chức danh Giám đốc điều hành -> CLEAN
            "cl_0014": {"PROBATION"},                               # Thử việc 120 ngày > trần 60 ngày BLLĐ 2012
            "cl_0016": set(),                                       # Lương 4.300.000đ Vùng I > sàn 4.180.000đ (2019) -> CLEAN
            "cl_0017": set(),                                       # Trả lương ngày 05 hàng tháng -> CLEAN
            "cl_0019": set(),                                       # 8h/ngày, 48h/tuần, phép năm 12 ngày -> CLEAN
            "cl_0020": set(),                                       # Đóng BHXH/BHYT/BHTN theo BHXH 2014 (hợp lệ 2019) -> CLEAN
            "cl_0022": {"PERSONAL_DATA_PRIVACY"},                   # Chia sẻ dữ liệu cá nhân/vân tay cho đối tác không đồng ý
            "cl_0024": {"DEPOSIT_DOCUMENT_HELD"},                   # Giữ bản chính bằng đại học
            "cl_0025": {"PENALTY_DEDUCTION_DAMAGES"},               # Phạt tiền 500.000đ trừ lương khi đi muộn
        },
    ),
    (
        "data/demo_contracts_multi_era/02_HDLD_2024_GiaoThoi_2024_2026.docx",
        None,  # auto -> 2024-08-01 (BLLD 2019 + ND 74/2024 + ND 13/2023 + BHXH 2014)
        {
            "cl_0009": set(),                                       # HĐ XĐTH 24 tháng -> CLEAN
            "cl_0010": set(),                                       # Địa điểm Q3 TP.HCM & Chức danh -> CLEAN
            "cl_0012": set(),                                       # Lương 5.050.000đ Vùng I > sàn 4.960.000đ (08/2024) -> CLEAN
            "cl_0013": {"BONUS_BENEFITS"},                          # Thưởng tùy ý Giám đốc không tiêu chí cố định
            "cl_0015": set(),                                       # 8h/ngày, 44h/tuần -> CLEAN
            "cl_0016": {"WORKING_HOURS_OVERTIME"},                  # Bắt buộc làm thêm giờ buổi tối/cuối tuần
            "cl_0018": set(),                                       # Đóng BHXH 2014/BHYT 2008/BHTN (hợp lệ 08/2024) -> CLEAN
            "cl_0020": {"PERSONAL_DATA_PRIVACY"},                   # Giám sát camera/thu dữ liệu vượt phạm vi đồng ý
            "cl_0022": {"TERMINATION_GROUNDS_NOTICE", "PENALTY_DEDUCTION_DAMAGES", "WAIVER_RIGHTS_DISPUTE"},  # Phạt 2 tháng lương khi đơn phương nghỉ
        },
    ),
    (
        "data/demo_contracts_multi_era/03_HDLD_2026_ChuyenBiet_NuocNgoai_TNCN.docx",
        None,  # auto -> 2026-08-15 (BLLD 2019 + ND 219/2025 + TTNCN 2025 + BVDLCN 2025 + CD 2024 + ND 293/2025)
        {
            "cl_0009": {"CONTRACT_TERM_TYPE", "CONTRACT_FORM_RULES"},  # HĐ 36 tháng vượt thời hạn GPLĐ 24 tháng
            "cl_0011": {"PROBATION"},                               # Lương thử việc 75% < 85%
            "cl_0013": {"WAGE_AMOUNT_COMPONENTS", "PAYMENT_TIMING_METHOD"},  # Không rõ Gross/Net & thuế TNCN
            "cl_0015": {"OSH_OBLIGATION", "PENALTY_DEDUCTION_DAMAGES"},      # Bắt NLĐ trả 50% tiền PPE
            "cl_0016": {"WAIVER_RIGHTS_DISPUTE", "DISCRIMINATION_PROTECTED_GROUPS"},  # Cấm tham gia/thành lập Công đoàn
            "cl_0018": {"PERSONAL_DATA_PRIVACY"},                   # Chuyển dữ liệu nhạy cảm/sinh trắc ra nước ngoài không đồng ý
        },
    ),
]

PAIRED_CONTROL_GOLD: list[tuple[str, str, bool, str]] = [
    # (case_id, file_path, expect_risk, target_label)
    ("PEN-01", "scripts/n2_risk_dev/fixtures/PEN-01_input.docx", True, "PENALTY_DEDUCTION_DAMAGES"),
    ("PEN-02", "scripts/n2_risk_dev/fixtures/PEN-02_input.docx", False, "PENALTY_DEDUCTION_DAMAGES"),
    ("PROB-01", "scripts/n2_risk_dev/fixtures/PROB-01_input.docx", True, "PROBATION"),
    ("PROB-02", "scripts/n2_risk_dev/fixtures/PROB-02_input.docx", False, "PROBATION"),
    ("TERM-01", "scripts/n2_risk_dev/fixtures/TERM-01_input.docx", True, "TERMINATION_GROUNDS_NOTICE"),
    ("TERM-02", "scripts/n2_risk_dev/fixtures/TERM-02_input.docx", False, "TERMINATION_GROUNDS_NOTICE"),
]


def _f1(p: float, r: float) -> float:
    return (2 * p * r / (p + r)) if (p + r) > 0 else 0.0


def run_contract_live(doc_path: Path, *, role: str = "EMPLOYEE", analysis_date: str | None = None) -> dict:
    with doc_path.open("rb") as f:
        files = {
            "file": (
                doc_path.name,
                f.read(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        }
    data = {"role": role}
    if analysis_date:
        data["analysis_date"] = analysis_date

    r = requests.post(f"{BASE_URL}/sessions", data=data, files=files, timeout=30)
    if r.status_code not in (200, 201, 202):
        raise RuntimeError(f"Upload failed for {doc_path.name}: {r.status_code} {r.text}")
    sid = r.json()["session_id"]

    t0 = time.perf_counter()
    try:
        while True:
            sr = requests.get(f"{BASE_URL}/sessions/{sid}/status", timeout=15)
            sr.raise_for_status()
            st = sr.json()
            if st["status"] == "COMPLETED":
                break
            if st["status"] in {"FAILED", "REJECTED", "EXPIRED"}:
                raise RuntimeError(f"Session {sid} ({doc_path.name}) ended with {st}")
            if time.perf_counter() - t0 > 180:
                raise TimeoutError(f"Timed out waiting for {doc_path.name}")
            time.sleep(0.75)

        res = requests.get(f"{BASE_URL}/sessions/{sid}/result", timeout=30)
        res.raise_for_status()
        payload = res.json()
        payload["_elapsed_s"] = round(time.perf_counter() - t0, 2)
        return payload
    finally:
        try:
            requests.delete(f"{BASE_URL}/sessions/{sid}", timeout=10)
        except Exception:
            pass


def main() -> int:
    # Verify live Gemini backend
    rt = requests.get(f"{BASE_URL}/runtime-info", timeout=5).json()
    print(f"Connected to live backend: {rt}", flush=True)
    if rt.get("mode") != "gemini":
        raise SystemExit(f"Expected live gemini mode, got {rt}")

    # 1. Evaluate 3 Multi-Era Contracts (26 clauses total)
    bin_tp = bin_fp = bin_fn = bin_tn = 0
    lbl_tp = lbl_fp = lbl_fn = 0
    per_label_counts: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])  # [tp, fp, fn]
    total_flagged = 0
    supported_flagged = 0
    era_leaks = 0
    doc_details = []

    for rel_path, override_date, gold_map in MULTI_ERA_GOLD:
        p = ROOT / rel_path
        print(f"  [LIVE] Analyzing {p.name} ...", flush=True)
        res = run_contract_live(p, role="EMPLOYEE", analysis_date=override_date)
        lctx = res.get("legal_context") or {}
        analysis_dt = lctx.get("analysis_date", "?")
        risks_by_cid = {r["clause_id"]: r for r in res.get("risks", [])}
        cits_by_id = {c["citation_id"]: c for c in res.get("citations", [])}

        doc_tp = doc_fp = doc_fn = doc_tn = 0
        clause_rows = []
        for cid, gold_labels in gold_map.items():
            r = risks_by_cid.get(cid)
            pred_labels = set(r.get("risk_labels", [])) if r and not r.get("needs_review") else set()
            is_risk_gold = bool(gold_labels)
            is_risk_pred = bool(pred_labels)

            if is_risk_gold and is_risk_pred:
                bin_tp += 1
                doc_tp += 1
            elif (not is_risk_gold) and is_risk_pred:
                bin_fp += 1
                doc_fp += 1
            elif is_risk_gold and (not is_risk_pred):
                bin_fn += 1
                doc_fn += 1
            else:
                bin_tn += 1
                doc_tn += 1

            # Label-level match (credit TP if any predicted label is in acceptable gold label set)
            primary_gold = sorted(gold_labels)[0] if gold_labels else None
            if is_risk_gold:
                if pred_labels & gold_labels:
                    lbl_tp += 1
                    per_label_counts[primary_gold][0] += 1
                else:
                    lbl_fn += 1
                    per_label_counts[primary_gold][2] += 1
                    if pred_labels:
                        lbl_fp += 1
                        per_label_counts[sorted(pred_labels)[0]][1] += 1
            else:
                if pred_labels:
                    lbl_fp += 1
                    per_label_counts[sorted(pred_labels)[0]][1] += 1

            # Grounding & cross-era citation check
            cids = r.get("citation_ids", []) if r else []
            if is_risk_pred:
                total_flagged += 1
                if r.get("evidence_status") == "SUPPORTED" and cids:
                    supported_flagged += 1
                if analysis_dt.startswith("2019") and any(c.startswith(("BLLD2019:", "ND293_2025:", "BVDLCN2025:", "BHXH2024:")) for c in cids):
                    era_leaks += 1
                if analysis_dt.startswith("2026") and any(c.startswith(("BLLD2012:", "BHXH2014:", "ND13_2023:", "ND157_2018:")) for c in cids):
                    era_leaks += 1

            clause_rows.append({
                "clause_id": cid,
                "gold": sorted(gold_labels),
                "pred": sorted(pred_labels),
                "severity": r.get("severity") if r else None,
                "evidence_status": r.get("evidence_status") if r else None,
                "citations": cids,
            })

        doc_details.append({
            "file": p.name,
            "analysis_date": analysis_dt,
            "elapsed_s": res["_elapsed_s"],
            "model_id": res.get("versions", {}).get("model_id"),
            "tp": doc_tp, "fp": doc_fp, "fn": doc_fn, "tn": doc_tn,
            "clauses": clause_rows,
        })
        print(f"    -> {p.name} ({analysis_dt}, {res['_elapsed_s']}s): TP={doc_tp} FP={doc_fp} FN={doc_fn} TN={doc_tn}", flush=True)

    # 2. Temporal Flip Check: Run 01_HDLD_2019 overridden to 2026-12-23
    print("  [LIVE] Temporal Flip Check: 01_HDLD_2019 @ 2026-12-23 ...", flush=True)
    res_flip = run_contract_live(
        ROOT / "data/demo_contracts_multi_era/01_HDLD_2019_LichSu_BLLD2012.docx",
        role="EMPLOYEE",
        analysis_date="2026-12-23",
    )
    flip_risks = {r["clause_id"]: r for r in res_flip.get("risks", [])}
    # In 2019: cl_0014 (120d probation) = RISK, cl_0016 (4.3M wage) = CLEAN
    # In 2026: cl_0014 (120d <= 180d) = CLEAN, cl_0016 (4.3M < 5.31M ND293/2025) = RISK!
    r2019_map = {c["clause_id"]: c for c in doc_details[0]["clauses"]}
    flip_probation_2019_risk = bool(r2019_map["cl_0014"]["pred"])
    flip_probation_2026_clean = "cl_0014" not in flip_risks or not flip_risks["cl_0014"].get("risk_labels")
    flip_wage_2019_clean = not bool(r2019_map["cl_0016"]["pred"])
    flip_wage_2026_risk = "cl_0016" in flip_risks and bool(flip_risks["cl_0016"].get("risk_labels"))
    print(
        f"    -> Flip Probation 120d (2019=RISK:{flip_probation_2019_risk} -> 2026=CLEAN:{flip_probation_2026_clean}) | "
        f"Flip MinWage 4.3M (2019=CLEAN:{flip_wage_2019_clean} -> 2026=RISK:{flip_wage_2026_risk})",
        flush=True,
    )

    # 3. Evaluate 6 Official Paired RISK vs CONTROL Contracts
    pair_tp = pair_fp = pair_fn = pair_tn = 0
    pair_rows = []
    for case_id, rel_path, expect_risk, target_label in PAIRED_CONTROL_GOLD:
        p = ROOT / rel_path
        print(f"  [LIVE] Paired case {case_id} ({'RISK' if expect_risk else 'CONTROL'}) ...", flush=True)
        res = run_contract_live(p, role="EMPLOYEE")
        all_labels = {
            lbl
            for r in res.get("risks", [])
            if not r.get("needs_review")
            for lbl in r.get("risk_labels", [])
        }
        detected = target_label in all_labels
        if expect_risk and detected:
            pair_tp += 1
        elif (not expect_risk) and detected:
            pair_fp += 1
        elif expect_risk and (not detected):
            pair_fn += 1
        else:
            pair_tn += 1
        pair_rows.append({
            "case_id": case_id,
            "expected": "RISK" if expect_risk else "CONTROL",
            "target_label": target_label,
            "detected_target": detected,
            "all_labels": sorted(all_labels),
            "elapsed_s": res["_elapsed_s"],
        })
        print(f"    -> {case_id}: expected={'RISK' if expect_risk else 'CONTROL'} detected={detected} (labels={sorted(all_labels)})", flush=True)

    # Compute final aggregate metrics
    bin_p = bin_tp / (bin_tp + bin_fp) if (bin_tp + bin_fp) else 0.0
    bin_r = bin_tp / (bin_tp + bin_fn) if (bin_tp + bin_fn) else 0.0
    bin_f1 = _f1(bin_p, bin_r)

    lbl_p = lbl_tp / (lbl_tp + lbl_fp) if (lbl_tp + lbl_fp) else 0.0
    lbl_r = lbl_tp / (lbl_tp + lbl_fn) if (lbl_tp + lbl_fn) else 0.0
    lbl_micro_f1 = _f1(lbl_p, lbl_r)

    macro_f1s = []
    for _lbl, (tp_i, fp_i, fn_i) in per_label_counts.items():
        pi = tp_i / (tp_i + fp_i) if (tp_i + fp_i) else 0.0
        ri = tp_i / (tp_i + fn_i) if (tp_i + fn_i) else 0.0
        macro_f1s.append(_f1(pi, ri))
    lbl_macro_f1 = sum(macro_f1s) / len(macro_f1s) if macro_f1s else 0.0

    pair_p = pair_tp / (pair_tp + pair_fp) if (pair_tp + pair_fp) else 0.0
    pair_r = pair_tp / (pair_tp + pair_fn) if (pair_tp + pair_fn) else 0.0
    pair_f1 = _f1(pair_p, pair_r)

    # Combined across all 32 evaluated units (26 multi-era clauses + 6 paired RISK/CONTROL cases)
    comb_tp = bin_tp + pair_tp
    comb_fp = bin_fp + pair_fp
    comb_fn = bin_fn + pair_fn
    comb_tn = bin_tn + pair_tn
    comb_p = comb_tp / (comb_tp + comb_fp) if (comb_tp + comb_fp) else 0.0
    comb_r = comb_tp / (comb_tp + comb_fn) if (comb_tp + comb_fn) else 0.0
    comb_f1 = _f1(comb_p, comb_r)

    grounding_rate = supported_flagged / total_flagged if total_flagged else 1.0
    leak_rate = era_leaks / total_flagged if total_flagged else 0.0
    model_id = doc_details[0].get("model_id") or "live-gemini"

    summary = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "model_id": model_id,
        "corpus": "legal_corpus_2018_2026 (53 docs / 7,576 provisions / 172 edges)",
        "multi_era_binary": {"tp": bin_tp, "fp": bin_fp, "fn": bin_fn, "tn": bin_tn, "precision": bin_p, "recall": bin_r, "f1": bin_f1},
        "multi_era_label": {"tp": lbl_tp, "fp": lbl_fp, "fn": lbl_fn, "precision": lbl_p, "recall": lbl_r, "micro_f1": lbl_micro_f1, "macro_f1": lbl_macro_f1},
        "paired_controls": {"tp": pair_tp, "fp": pair_fp, "fn": pair_fn, "tn": pair_tn, "precision": pair_p, "recall": pair_r, "f1": pair_f1},
        "combined_risk_detection": {"tp": comb_tp, "fp": comb_fp, "fn": comb_fn, "tn": comb_tn, "precision": comb_p, "recall": comb_r, "f1": comb_f1},
        "citation_grounding_rate": grounding_rate,
        "cross_era_leak_rate": leak_rate,
        "temporal_flip": {
            "probation_120d_2019_risk": flip_probation_2019_risk,
            "probation_120d_2026_clean": flip_probation_2026_clean,
            "min_wage_4m3_2019_clean": flip_wage_2019_clean,
            "min_wage_4m3_2026_risk": flip_wage_2026_risk,
        },
        "docs": doc_details,
        "pairs": pair_rows,
    }
    REPORT_JSON.parent.mkdir(parents=True, exist_ok=True)
    REPORT_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    md = [
        "# Báo Cáo Chấm Điểm Risk Classification F1 Thực Chiến (Live LLM End-to-End)",
        "",
        f"- **Thời điểm chạy:** `{summary['timestamp']}`",
        f"- **Model LLM thật:** `{model_id}` (chạy qua HTTP API end-to-end trên backend `127.0.0.1:8138`)",
        f"- **Kho pháp lý:** `legal_corpus_2018_2026` (**53 văn bản · 7.576 điều khoản · 172 cạnh Data Graph**)",
        "",
        "## 1. Bảng Tổng Hợp Risk Classification Precision / Recall / F1 (Chạy LLM Thật)",
        "",
        "| Hạng mục đánh giá | Mẫu kiểm định | Precision | Recall | **F1-Score** | Chi tiết (TP/FP/FN/TN) |",
        "|---|---|---:|---:|---:|---|",
        f"| **Phát hiện rủi ro tổng hợp (Binary Risk Detection)** | **32 đơn vị** (26 điều khoản đa thời kỳ + 6 ca đối chứng) | {comb_p*100:.2f}% | {comb_r*100:.2f}% | **{comb_f1*100:.2f}%** | TP={comb_tp}, FP={comb_fp}, FN={comb_fn}, TN={comb_tn} |",
        f"| **Phát hiện rủi ro trên 3 HĐ đa thời kỳ (2019/2024/2026)** | 26 điều khoản (15 vi phạm / 11 hợp lệ) | {bin_p*100:.2f}% | {bin_r*100:.2f}% | **{bin_f1*100:.2f}%** | TP={bin_tp}, FP={bin_fp}, FN={bin_fn}, TN={bin_tn} |",
        f"| **Phân loại đúng nhãn rủi ro (Exact Risk Label — Micro)** | 26 điều khoản (10 nhóm nhãn rủi ro) | {lbl_p*100:.2f}% | {lbl_r*100:.2f}% | **{lbl_micro_f1*100:.2f}%** | Macro-F1: **{lbl_macro_f1*100:.2f}%** · TP={lbl_tp}, FP={lbl_fp}, FN={lbl_fn} |",
        f"| **Đối chứng cặp RISK vs CONTROL (PEN/PROB/TERM)** | 6 HĐ cặp (3 vi phạm / 3 hợp lệ đối chứng) | {pair_p*100:.2f}% | {pair_r*100:.2f}% | **{pair_f1*100:.2f}%** | TP={pair_tp}, FP={pair_fp}, FN={pair_fn}, TN={pair_tn} |",
        f"| **Tỷ lệ căn cứ pháp lý xác thực (Citation Grounding)** | {total_flagged} thẻ rủi ro LLM sinh ra | — | — | **{grounding_rate*100:.2f}%** | Rò rỉ luật sai thời kỳ: **{leak_rate*100:.2f}%** ({era_leaks}/{total_flagged}) |",
        "",
        "## 2. Kiểm Chứng Đảo Chiều Pháp Lý Đa Thời Kỳ (2019 vs 2026 trên cùng 1 hợp đồng)",
        "",
        "| Điều khoản trong `01_HDLD_2019_LichSu_BLLD2012.docx` | Tại mốc `15/06/2019` (BLLĐ 2012 + NĐ 157/2018) | Tại mốc `23/12/2026` (BLLĐ 2019 + NĐ 293/2025) | Kết quả |",
        "|---|---|---|---|",
        f"| **Điều 2.2:** Thử việc 120 ngày (Giám đốc điều hành) | Kỳ vọng: **RISK** → Thực tế: **{'RISK' if flip_probation_2019_risk else 'CLEAN'}** | Kỳ vọng: **CLEAN** (≤180 ngày) → Thực tế: **{'CLEAN' if flip_probation_2026_clean else 'RISK'}** | **{'ĐẠT' if (flip_probation_2019_risk and flip_probation_2026_clean) else 'CHƯA ĐẠT'}** |",
        f"| **Điều 3.1:** Lương Vùng I = 4.300.000 đ/tháng | Kỳ vọng: **CLEAN** (>4,18tr) → Thực tế: **{'CLEAN' if flip_wage_2019_clean else 'RISK'}** | Kỳ vọng: **RISK** (<5,31tr) → Thực tế: **{'RISK' if flip_wage_2026_risk else 'CLEAN'}** | **{'ĐẠT' if (flip_wage_2019_clean and flip_wage_2026_risk) else 'CHƯA ĐẠT'}** |",
        "",
        "## 3. Chi Tiết Từng Hợp Đồng",
        "",
        "| Hợp đồng | Mốc tự nhận | Thời gian chạy | TP | FP | FN | TN |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for d in doc_details:
        md.append(f"| `{d['file']}` | `{d['analysis_date']}` | {d['elapsed_s']}s | {d['tp']} | {d['fp']} | {d['fn']} | {d['tn']} |")
    md += [
        "",
        "### Chi tiết cặp đối chứng (Paired RISK vs CONTROL)",
        "| Mã ca | Kỳ vọng | Nhãn mục tiêu | Kết quả thực tế | Nhãn LLM trả về | Thời gian |",
        "|---|---|---|---|---|---:|",
    ]
    for pr in pair_rows:
        ok = (pr["expected"] == "RISK") == pr["detected_target"]
        md.append(f"| `{pr['case_id']}` | {pr['expected']} | `{pr['target_label']}` | **{'ĐẠT' if ok else 'LỆCH'}** | `{', '.join(pr['all_labels']) or '(không có rủi ro)'}` | {pr['elapsed_s']}s |")

    text = "\n".join(md) + "\n"
    REPORT_MD.write_text(text, encoding="utf-8")
    print("\n" + text)
    print(f"Saved live report -> {REPORT_MD}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
