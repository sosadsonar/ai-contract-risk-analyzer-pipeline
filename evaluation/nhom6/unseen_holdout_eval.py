"""Independent Unseen Holdout Benchmark (6 brand-new realistic VN contracts: 4 DOCX + 2 PDF, 12 live sessions).

Strictly disjoint from Data23 Dev and locked T1/T2. Evaluates end-to-end live extraction, precheck, PII masking,
segmentation, retrieval (candidate380), Gemini Risk AI, 21-label followup, draft recommendations, DOCX export,
and session deletion (410 Gone) via the live local server.
"""

from __future__ import annotations

import io
import json
import sys
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass
from pathlib import Path

import fitz
from docx import Document

BASE = "http://127.0.0.1:5138"
FONT_PATH = r"C:\Windows\Fonts\arial.ttf"


@dataclass(frozen=True)
class ClauseSpec:
    text: str
    # Expected labels per role (empty tuple => compliant / true negative).
    emp_labels: tuple[str, ...] = ()
    empr_labels: tuple[str, ...] = ()


@dataclass(frozen=True)
class ContractSpec:
    doc_id: str
    fmt: str  # "docx" | "pdf"
    header: list[str]
    table_rows: list[tuple[str, str]]
    clauses: list[ClauseSpec]
    pii_tokens: tuple[str, ...]


CONTRACTS: list[ContractSpec] = [
    ContractSpec(
        doc_id="H01_IT_Probation_Term",
        fmt="docx",
        header=[
            "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM",
            "Độc lập - Tự do - Hạnh phúc",
            "HỢP ĐỒNG LAO ĐỘNG",
            "Số: 108/2026/HĐLĐ-TECH",
        ],
        table_rows=[
            ("Bên A (Người sử dụng lao động)", "Công ty TNHH Phần mềm Việt Tín - Quận Ba Đình, Hà Nội"),
            ("Bên B (Người lao động)", "Ông Nguyễn Hoàng Nam - CCCD: 001095887766 - ĐT: 0987654321"),
        ],
        clauses=[
            ClauseSpec(
                "Điều 1. Thời hạn hợp đồng: Hai bên giao kết hợp đồng lao động xác định thời hạn 48 tháng kể từ ngày 01/11/2026.",
                emp_labels=("CONTRACT_TERM_TYPE",),
                empr_labels=("CONTRACT_TERM_TYPE",),
            ),
            ClauseSpec(
                "Điều 2. Thử việc: Vị trí lập trình viên yêu cầu trình độ đại học; thời gian thử việc là 90 ngày với mức lương thử việc bằng 75% mức lương chính.",
                emp_labels=("PROBATION",),
                empr_labels=("PROBATION",),
            ),
            ClauseSpec(
                "Điều 3. Chế độ nghỉ lễ: Người lao động được nghỉ hưởng nguyên lương đầy đủ các ngày lễ, tết theo quy định hiện hành của Bộ luật Lao động.",
                emp_labels=(),
                empr_labels=(),
            ),
        ],
        pii_tokens=("001095887766", "0987654321", "Nguyễn Hoàng Nam"),
    ),
    ContractSpec(
        doc_id="H02_Factory_Hours_OSH",
        fmt="docx",
        header=[
            "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM",
            "HỢP ĐỒNG LAO ĐỘNG",
            "Bên A (Người sử dụng lao động): Công ty CP Cơ khí Sông Hồng, tỉnh Bắc Ninh.",
            "Bên B (Người lao động): Anh Phạm Văn Đức, CCCD 027092112233, ĐT 0911223344.",
        ],
        table_rows=[],
        clauses=[
            ClauseSpec(
                "Điều 1. Thời giờ làm việc bình thường của công nhân là 10 giờ mỗi ngày, làm việc 6 ngày mỗi tuần.",
                emp_labels=("WORKING_HOURS_OVERTIME",),
                empr_labels=("WORKING_HOURS_OVERTIME",),
            ),
            ClauseSpec(
                "Điều 2. Khi nhà máy có đơn hàng gấp, công nhân bắt buộc phải làm thêm giờ theo lệnh điều động của quản đốc mà không cần sự đồng ý trước.",
                emp_labels=("WORKING_HOURS_OVERTIME",),
                empr_labels=("WORKING_HOURS_OVERTIME",),
            ),
            ClauseSpec(
                "Điều 3. Người lao động phải tự bỏ tiền mua giày bảo hộ, kính chống bụi và chịu 100% chi phí khám sức khỏe định kỳ hằng năm.",
                emp_labels=("OSH_OBLIGATION",),
                empr_labels=("OSH_OBLIGATION",),
            ),
            ClauseSpec(
                "Điều 4. Tiền lương hàng tháng được thanh toán đầy đủ vào ngày 05 của tháng kế tiếp bằng chuyển khoản, Công ty chịu toàn bộ phí chuyển khoản.",
                emp_labels=(),
                empr_labels=(),
            ),
        ],
        pii_tokens=("027092112233", "0911223344", "Phạm Văn Đức"),
    ),
    ContractSpec(
        doc_id="H03_Sales_Bonus_Deposit_Fine",
        fmt="docx",
        header=[
            "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM",
            "HỢP ĐỒNG LAO ĐỘNG",
            "Bên A (Người sử dụng lao động): Công ty TNHH Thương mại An Phát, Quận 3, TP. Hồ Chí Minh.",
            "Bên B (Người lao động): Chị Vũ Thị Lan, CCCD 079196445566, Email lan.vu@example.vn.",
        ],
        table_rows=[],
        clauses=[
            ClauseSpec(
                "Điều 1. Bảo đảm thực hiện hợp đồng: Khi nhận việc, Người lao động phải nộp bản chính bằng tốt nghiệp đại học và đặt cọc 10.000.000 đồng cho Công ty giữ đến khi nghỉ việc.",
                emp_labels=("DEPOSIT_DOCUMENT_HELD",),
                empr_labels=("DEPOSIT_DOCUMENT_HELD",),
            ),
            ClauseSpec(
                "Điều 2. Kỷ luật lao động: Mỗi lần đi làm muộn quá 10 phút, Công ty phạt tiền 1.000.000 đồng và cắt trực tiếp vào lương tháng thay cho hình thức kỷ luật.",
                emp_labels=("PENALTY_DEDUCTION_DAMAGES",),
                empr_labels=("PENALTY_DEDUCTION_DAMAGES",),
            ),
            ClauseSpec(
                "Điều 3. Thưởng doanh số: Khoản thưởng quý hoàn toàn tùy thuộc cảm tính đánh giá của Giám đốc mà không có tiêu chí hay mức tính cụ thể.",
                emp_labels=("BONUS_BENEFITS",),
                empr_labels=("BONUS_BENEFITS",),
            ),
        ],
        pii_tokens=("079196445566", "lan.vu@example.vn", "Vũ Thị Lan"),
    ),
    ContractSpec(
        doc_id="H04_Privacy_Union_Training",
        fmt="docx",
        header=[
            "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM",
            "HỢP ĐỒNG LAO ĐỘNG",
            "Bên A (Người sử dụng lao động): Công ty CP Dịch vụ Số Minh Anh, Đà Nẵng.",
            "Bên B (Người lao động): Ông Đỗ Quốc Bảo, CCCD 048094998877.",
        ],
        table_rows=[],
        clauses=[
            ClauseSpec(
                "Điều 1. Quyền hội đoàn: Người lao động cam kết không gia nhập công đoàn cơ sở và từ bỏ quyền khiếu nại, khởi kiện tại Tòa án đối với mọi tranh chấp lao động.",
                emp_labels=("WAIVER_RIGHTS_DISPUTE",),
                empr_labels=("WAIVER_RIGHTS_DISPUTE",),
            ),
            ClauseSpec(
                "Điều 2. Dữ liệu cá nhân: Công ty được thu thập dữ liệu sinh trắc học, lịch sử khám chữa bệnh của Người lao động và chia sẻ cho đối tác tiếp thị bên ngoài không cần sự đồng ý.",
                emp_labels=("PERSONAL_DATA_PRIVACY",),
                empr_labels=("PERSONAL_DATA_PRIVACY",),
            ),
            ClauseSpec(
                "Điều 3. Đào tạo nghề: Người lao động tham gia khóa đào tạo do Công ty đài thọ phải cam kết làm việc lại theo thời hạn do Công ty tự ấn định sau khi kết thúc khóa học mà không ghi rõ chi phí đào tạo.",
                emp_labels=("TRAINING_COMMITMENT",),
                empr_labels=("TRAINING_COMMITMENT",),
            ),
        ],
        pii_tokens=("048094998877", "Đỗ Quốc Bảo"),
    ),
    ContractSpec(
        doc_id="H05_PDF_Leave_Insurance_Form",
        fmt="pdf",
        header=[
            "CÔNG TY TNHH LOGISTICS ĐÔNG NAM",
            "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM",
            "HỢP ĐỒNG LAO ĐỘNG",
            "Bên A (Người sử dụng lao động): Công ty TNHH Logistics Đông Nam, TP. Hải Phòng.",
            "Bên B (Người lao động): Bà Trần Thu Trang, CCCD 031197334455, ĐT 0933445566.",
        ],
        table_rows=[],
        clauses=[
            ClauseSpec(
                "Điều 1. Nghỉ hằng năm: Nhân viên làm việc đủ 12 tháng trong điều kiện bình thường chỉ được nghỉ phép năm 06 ngày làm việc hưởng lương.",
                emp_labels=("REST_AND_LEAVE",),
                empr_labels=("REST_AND_LEAVE",),
            ),
            ClauseSpec(
                "Điều 2. Bảo hiểm xã hội: Công ty không đóng bảo hiểm xã hội bắt buộc cho Người lao động trong 12 tháng đầu làm việc dù hợp đồng có thời hạn 24 tháng.",
                emp_labels=("SOCIAL_INSURANCE",),
                empr_labels=("SOCIAL_INSURANCE",),
            ),
            ClauseSpec(
                "Điều 3. Hình thức hợp đồng: Hợp đồng lao động này chỉ lập thành 01 bản giấy duy nhất do Công ty lưu giữ, không giao bản nào cho Người lao động.",
                emp_labels=("CONTRACT_FORM_RULES",),
                empr_labels=("CONTRACT_FORM_RULES",),
            ),
        ],
        pii_tokens=("031197334455", "0933445566", "Trần Thu Trang"),
    ),
    ContractSpec(
        doc_id="H06_PDF_Change_Termination_PostEmp",
        fmt="pdf",
        header=[
            "CÔNG TY CP TƯ VẤN TÀI CHÍNH HÒA BÌNH",
            "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM",
            "HỢP ĐỒNG LAO ĐỘNG",
            "Bên A (Người sử dụng lao động): Công ty CP Tư vấn Tài chính Hòa Bình, Hà Nội.",
            "Bên B (Người lao động): Ông Lê Quang Huy, CCCD 001091556677.",
        ],
        table_rows=[],
        clauses=[
            ClauseSpec(
                "Điều 1. Điều chỉnh hợp đồng: Công ty có toàn quyền đơn phương cắt giảm mức lương cơ bản và thay đổi vĩnh viễn nội dung hợp đồng dù Người lao động không đồng ý.",
                emp_labels=("UNILATERAL_CHANGE",),
                empr_labels=("UNILATERAL_CHANGE",),
            ),
            ClauseSpec(
                "Điều 2. Hạn chế sau nghỉ việc: Sau khi chấm dứt hợp đồng, Người lao động bị cấm làm việc cho bất kỳ doanh nghiệp cùng ngành tài chính nào trên toàn lãnh thổ Việt Nam trong 36 tháng.",
                emp_labels=("POST_EMPLOYMENT_RESTRICTION",),
                empr_labels=("POST_EMPLOYMENT_RESTRICTION",),
            ),
            ClauseSpec(
                "Điều 3. Thanh toán khi nghỉ việc: Mọi khoản tiền lương và quyền lợi khi chấm dứt hợp đồng chỉ được Công ty thanh toán sau 90 ngày kể từ ngày nghỉ việc.",
                emp_labels=("TERMINATION_SETTLEMENT",),
                empr_labels=("TERMINATION_SETTLEMENT",),
            ),
        ],
        pii_tokens=("001091556677", "Lê Quang Huy"),
    ),
]


def build_docx(spec: ContractSpec) -> bytes:
    doc = Document()
    for line in spec.header:
        doc.add_paragraph(line)
    if spec.table_rows:
        tbl = doc.add_table(rows=len(spec.table_rows), cols=2)
        for i, (k, v) in enumerate(spec.table_rows):
            tbl.rows[i].cells[0].text = k
            tbl.rows[i].cells[1].text = v
    for c in spec.clauses:
        doc.add_paragraph(c.text)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def build_pdf(spec: ContractSpec) -> bytes:
    doc = fitz.open()
    all_lines = [*spec.header, *[c.text for c in spec.clauses]]
    mid = max(3, len(all_lines) // 2)
    chunks = [all_lines[:mid], all_lines[mid:]]
    for idx, lines in enumerate(chunks, 1):
        page = doc.new_page()
        page.insert_font(fontname="vn", fontfile=FONT_PATH)
        y = 55
        for line in lines:
            rect = fitz.Rect(50, y, 545, y + 70)
            page.insert_textbox(rect, line, fontname="vn", fontsize=10.5)
            y += 62
        page.insert_text((50, 800), f"Trang {idx}/{len(chunks)}", fontname="vn", fontsize=8.5)
    return doc.tobytes()


def req(method: str, path: str, body=None, headers=None, timeout=180):
    r = urllib.request.Request(BASE + path, data=body, headers=headers or {}, method=method)
    with urllib.request.urlopen(r, timeout=timeout) as resp:
        return resp.status, resp.read()


def upload(fname: str, content: bytes, ctype: str, role: str) -> str:
    boundary = "----ACRAUNSEEN" + uuid.uuid4().hex
    body = b"".join([
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"role\"\r\n\r\n{role}\r\n".encode(),
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{fname}\"\r\nContent-Type: {ctype}\r\n\r\n".encode()
        + content
        + b"\r\n",
        f"--{boundary}--\r\n".encode(),
    ])
    status, data = req("POST", "/api/v1/sessions", body, {"Content-Type": f"multipart/form-data; boundary={boundary}"})
    assert status == 201, status
    return json.loads(data)["session_id"]


def run_benchmark(out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    tp = fp = fn = 0
    supp_tp = supp_fp = supp_fn = 0
    total_cards = total_supp = total_recs = pii_leaks = docx_ok = gone_ok = 0
    sessions_report = []

    for spec in CONTRACTS:
        blob = build_docx(spec) if spec.fmt == "docx" else build_pdf(spec)
        ctype = (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            if spec.fmt == "docx"
            else "application/pdf"
        )
        fname = f"{spec.doc_id}.{spec.fmt}"
        for role in ("EMPLOYEE", "EMPLOYER"):
            t0 = time.time()
            sid = upload(fname, blob, ctype, role)
            st = {}
            for _ in range(240):
                _, raw_s = req("GET", f"/api/v1/sessions/{sid}/status")
                st = json.loads(raw_s)
                if st["status"] in ("COMPLETED", "FAILED", "REJECTED", "EXPIRED"):
                    break
                time.sleep(0.4)
            assert st["status"] == "COMPLETED", f"{spec.doc_id}/{role} failed: {st}"
            _, raw_r = req("GET", f"/api/v1/sessions/{sid}/result?view=draft")
            res = json.loads(raw_r)

            # Verify DOCX export and DELETE -> 410
            exp_st, exp_b = req("GET", f"/api/v1/sessions/{sid}/export?format=docx&view=draft")
            if exp_st == 200 and exp_b[:2] == b"PK" and len(exp_b) > 2000:
                docx_ok += 1
            del_st, _ = req("DELETE", f"/api/v1/sessions/{sid}")
            gone = False
            if del_st == 200:
                try:
                    req("GET", f"/api/v1/sessions/{sid}/result")
                except urllib.error.HTTPError as e:
                    gone = (e.code == 410)
            if gone:
                gone_ok += 1

            (out_dir / f"{spec.doc_id}_{role}.json").write_text(
                json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8"
            )

            # Match each predicted card to its ground-truth ClauseSpec by clause text overlap
            clause_map = {c["clause_id"]: c["original_text"] for c in res["clauses"]}
            gold_set = set()
            for idx, cs in enumerate(spec.clauses):
                labels = cs.emp_labels if role == "EMPLOYEE" else cs.empr_labels
                for lbl in labels:
                    gold_set.add((idx, lbl))

            pred_actual = set()
            pred_supp = set()
            for card in res["risks"]:
                total_cards += 1
                if card["evidence_status"] == "SUPPORTED":
                    total_supp += 1
                if card.get("recommendation"):
                    total_recs += 1
                if any(tok in card.get("explanation", "") for tok in spec.pii_tokens):
                    pii_leaks += 1
                ctext = " ".join(clause_map.get(card["clause_id"], "").split())
                matched_idx = None
                for idx, cs in enumerate(spec.clauses):
                    prefix = f"Điều {idx + 1}."
                    if prefix in ctext:
                        matched_idx = idx
                        break
                key_idx = matched_idx if matched_idx is not None else card["clause_id"]
                for lbl in card["risk_labels"]:
                    pred_actual.add((key_idx, lbl))
                    if card["evidence_status"] == "SUPPORTED" and card["citation_ids"]:
                        pred_supp.add((key_idx, lbl))

            s_tp = len(gold_set & pred_actual)
            s_fp = len(pred_actual - gold_set)
            s_fn = len(gold_set - pred_actual)
            tp += s_tp
            fp += s_fp
            fn += s_fn
            supp_tp += len(gold_set & pred_supp)
            supp_fp += len(pred_supp - gold_set)
            supp_fn += len(gold_set - pred_supp)
            dt = round(time.time() - t0, 2)
            print(
                f"UNSEEN {spec.doc_id:32s} [{role:8s}] ({spec.fmt}) dt={dt:5.2f}s "
                f"tp={s_tp}/{len(gold_set)} fp={s_fp} fn={s_fn} supp={len(gold_set & pred_supp)}/{len(gold_set)}"
            )
            sessions_report.append(
                {
                    "doc_id": spec.doc_id,
                    "format": spec.fmt,
                    "role": role,
                    "dt_s": dt,
                    "tp": s_tp,
                    "fp": s_fp,
                    "fn": s_fn,
                    "gold_count": len(gold_set),
                    "supp_tp": len(gold_set & pred_supp),
                }
            )

    def f1_stats(t: int, f_p: int, f_n: int) -> dict:
        p = t / (t + f_p) if (t + f_p) else 0.0
        r = t / (t + f_n) if (t + f_n) else 0.0
        f1 = 2 * t / (2 * t + f_p + f_n) if (2 * t + f_p + f_n) else 0.0
        return {"tp": t, "fp": f_p, "fn": f_n, "precision": round(p * 100, 2), "recall": round(r * 100, 2), "micro_f1": round(f1 * 100, 2)}

    summary = {
        "benchmark": "unseen_holdout_v1",
        "contracts": len(CONTRACTS),
        "sessions": len(sessions_report),
        "formats": {"docx": sum(c.fmt == "docx" for c in CONTRACTS), "pdf": sum(c.fmt == "pdf" for c in CONTRACTS)},
        "actual": f1_stats(tp, fp, fn),
        "supported": f1_stats(supp_tp, supp_fp, supp_fn),
        "cards": total_cards,
        "supported_cards": total_supp,
        "supported_rate_pct": round(total_supp / total_cards * 100, 2) if total_cards else 0.0,
        "recommendations": total_recs,
        "rec_of_supported_pct": round(total_recs / total_supp * 100, 2) if total_supp else 0.0,
        "pii_leaks": pii_leaks,
        "docx_export_ok": docx_ok,
        "delete_410_ok": gone_ok,
        "sessions_detail": sessions_report,
    }
    (out_dir / "unseen_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("UNSEEN_SUMMARY:", json.dumps({k: v for k, v in summary.items() if k != "sessions_detail"}, ensure_ascii=False))
    return summary


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"D:\ACRA17\Return\Admin_N2delta372\n2_40_unseen")
    run_benchmark(out)
