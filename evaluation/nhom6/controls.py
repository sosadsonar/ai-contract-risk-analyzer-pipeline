"""Private offline input, link and evidence checks. Not a benchmark of model quality."""

import io
import json
import sys
from pathlib import Path

import fitz
from app.ai.risk_adapter import RiskItemOut
from app.legal.corpus_loader import load_corpus
from app.result.export_docx import export_docx
from app.result.report_model import build_report_model
from app.risk.citation_validator import effective_provisions, validate_citations
from compare import INPUTS, digest, locate, read_targets, require
from docx import Document
from probe import DAY, pay_days, run


def changed(raw):
    doc = Document(io.BytesIO(raw))
    (p,) = [p for p in doc.paragraphs if "ngày 10 của tháng kế tiếp" in p.text]
    p.text = p.text.replace("ngày 10 của tháng kế tiếp", "ngày 05 của tháng kế tiếp")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def fresh_inputs(font):
    lines = [
        "HỢP ĐỒNG LAO ĐỘNG",
        "Người sử dụng lao động là bên thuê lao động.",
        "Người lao động là bên thực hiện công việc.",
        "Điều 1. Công việc và thời hạn",
        "1.1. Người lao động chăm sóc cây tại vườn ươm.",
        "1.2. Hợp đồng lao động có thời hạn 18 tháng.",
        "Điều 2. Tiền lương và thời giờ làm việc",
        "2.1. Mức lương theo tháng là 13.800.000 đồng.",
        "2.2. Thời giờ làm việc là 40 giờ mỗi tuần, từ thứ hai tới thứ sáu.",
        "Điều 3. Điều kiện làm việc",
        "3.1. Dụng cụ làm vườn do người sử dụng lao động cấp.",
    ]
    doc = Document()
    for line in lines:
        doc.add_paragraph(line)
    buf = io.BytesIO()
    doc.save(buf)
    yield "new.docx", buf.getvalue()
    with fitz.open() as pdf:
        page = pdf.new_page()
        page.insert_text((56, 70), "\n".join(lines), fontname="F0", fontfile=str(font), fontsize=12)
        yield "new.pdf", pdf.tobytes()


def controls(spec, folder, font, out):
    data = load_corpus(folder, allow_draft=True)
    active = effective_provisions(data, DAY)
    matrix = read_targets(spec / "kiem-tra/doi-chieu-24.csv")
    cases = {}
    for case, sha in INPUTS.items():
        raw = (spec / "moc-quay" / f"HDLD-{case}-2026.docx").read_bytes()
        require(digest(raw) == sha, "source")
        cases[case] = ("same-name.docx", raw)
    cases["fixed"] = ("same-name.docx", changed(cases["043"][1]))
    cases["rename"] = ("other-name.docx", cases["042"][1])
    for file, content in fresh_inputs(font):
        cases[file] = (file, content)
    reports = []
    for case, (name, raw) in cases.items():
        for role in ["EMPLOYEE", "EMPLOYER"]:
            d, sink, n = run(raw, name, role, data)
            text = d["canonical_text"]
            require(not sink.gaps, "partition")
            model = build_report_model(d)
            word = Document(io.BytesIO(export_docx(model)))
            body = "\n".join(p.text for p in word.paragraphs)
            require(all(v in body for v in (model.general_info.role_label, d["disclaimer"], d["data_notice"], model.no_risk_message)), "report")
            receipt = dict(
                case=case,
                role=role,
                pins=d["version_pins"],
                file_sha256=digest(raw),
                canonical=digest(text.encode()),
                word_role_and_notices=True,
                pii_spans=n,
                clauses=len(d["clauses"]),
                mock_calls=sink.calls,
                session=digest(d["session_id"].encode()),
                links={},
                metadata_only=True,
            )
            if case.startswith("new"):
                require("vườn ươm" in text and "13.800.000" in text, "unicode")
            else:
                key = {"fixed": "043", "rename": "042"}.get(case, case)
                for (doc, who, num), t in matrix.items():
                    if doc != key or role != who or not t["link"]:
                        continue
                    anchor = t["anchor"] if case != "fixed" or num != "4.4" else "Bên A trả lương vào ngày 05"
                    cid = locate(d, anchor)
                    item = sink.requests[cid]
                    (rel,) = [j for j in item["related_clauses"] if j["masked_text"].strip().startswith(t["link"] + ".")]
                    receipt["links"][num] = [t["link"], rel["relation"]]
                    if num == "4.4":
                        other = rel["clause_id"]
                        masked = {cid: item["masked_text"], other: rel["masked_text"]}
                        days = pay_days(*masked.values())
                        require(days == ([] if case == "fixed" else [5, 10]), "date control")
                        require("phí chuyển tiền lương" in masked[other], "lost fee")
                        # A deliberately stale answer injected ONLY into the validator, not the pipeline.
                        stale = RiskItemOut(
                            cid,
                            "AMBIGUOUS",
                            ["PAYMENT_TIMING_METHOD"],
                            ["BLLD2019:art97:cl2"],
                            "SUPPORTED",
                            "Ngày trả lương ghi ngày 05 nhưng khoản khác ghi ngày 10.",
                            related_clause_ids=[other],
                        )
                        fee = RiskItemOut(
                            other,
                            "LEGAL_VIOLATION",
                            ["PAYMENT_TIMING_METHOD"],
                            ["BLLD2019:art96:cl2"],
                            "SUPPORTED",
                            "Người lao động chịu phí chuyển tiền lương.",
                        )
                        pool = {k: sink.requests[k]["candidate_ids"] for k in masked}
                        rows, _ = validate_citations([stale, fee], pool, active, masked_clause_texts=masked, role=role)
                        require((len(rows) == 1) == (case == "fixed") and rows[-1].citation_ids == fee.citation_ids, "fee/date independence")
                        receipt["isolated_validator"] = dict(
                            days=days, fee=rows[-1].evidence_status, date="REMOVED" if len(rows) == 1 else rows[0].evidence_status
                        )
            if case == "rename":
                earlier = next(x for x in reports if x["role"] == role and x["case"] == "042")
                require(receipt["canonical"] == earlier["canonical"] and receipt["links"] == earlier["links"], "rename")
            reports.append(receipt)
            print(case, role, len(d["clauses"]), receipt.get("isolated_validator", {}))
    require(len({x["session"] for x in reports}) == len(reports), "reused session")
    out.write_text(
        json.dumps(
            dict(mode="FAKE_NO_RISK_AND_ISOLATED_VALIDATOR_CHALLENGE", external_calls=0, cost=0, analysis_date=str(DAY), records=reports), indent=2
        ),
        "utf8",
    )


if __name__ == "__main__":
    controls(*map(Path, sys.argv[1:]))
