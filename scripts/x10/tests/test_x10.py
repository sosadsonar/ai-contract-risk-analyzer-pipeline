"""Synthetic-data unit tests for scripts/x10 (pii_patterns.py and x10.py).

Security: all test documents are generated synthetically inside pytest tmp_path
with fake personal data only. No real contracts are ever touched.
"""

from __future__ import annotations

import base64
import csv
import io
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import docx
import pymupdf
import pytest
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

_X10_DIR = Path(__file__).resolve().parent.parent
if str(_X10_DIR) not in sys.path:
    sys.path.insert(0, str(_X10_DIR))

import pii_patterns  # noqa: E402
import x10  # noqa: E402

# 1x1 transparent PNG bytes for synthetic embedded-image tests
_TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
)

# Synthetic fake PII constants (100% invented)
FAKE_PERSON_A = "Nguyễn Văn Thử Nghiệm"
FAKE_PERSON_B = "Trần Thị Mẫu Giả"
FAKE_ORG = "Công ty TNHH Thử Nghiệm Ánh Sao"
FAKE_ADDR = "999 Đường Mẫu Giả, Phường Giả Định, Thành phố Thử Nghiệm"
FAKE_PHONE_1 = "0912 345 678"
FAKE_PHONE_2 = "+84 987 654 321"
FAKE_EMAIL = "mau.gia.test@example.invalid"
FAKE_CCCD = "079095001234"
FAKE_CMND = "023456789"
FAKE_MST = "0312345678"
FAKE_STK = "19034567890123"
FAKE_DOB = "15/08/1995"
FAKE_DEL_PHONE = "0909 111 222"
FAKE_INS_EMAIL = "chen.moi.test@example.invalid"
FAKE_COMMENT_EMAIL = "ghi.chu.test@example.invalid"


def _write_names_file(tmp_path: Path) -> Path:
    names_file = tmp_path / "names.txt"
    names_file.write_text(
        "\n".join(
            [
                "# Synthetic test entities",
                f"PERSON_NAME|{FAKE_PERSON_A}",
                f"PERSON_NAME|{FAKE_PERSON_B}",
                f"ORG_NAME|{FAKE_ORG}",
                f"ADDRESS|{FAKE_ADDR}",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return names_file


def _inject_docx_company_and_comment(docx_path: Path, company: str, comment_text: str) -> None:
    """Inject <Company> in docProps/app.xml and a word/comments.xml comment into a synthetic DOCX."""
    with zipfile.ZipFile(docx_path, "r") as zin:
        items = {name: zin.read(name) for name in zin.namelist()}

    # 1. Inject <Company> into docProps/app.xml
    app_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
        f"<Company>{company}</Company>"
        "</Properties>"
    ).encode("utf-8")
    items["docProps/app.xml"] = app_xml

    # Ensure root _rels/.rels references docProps/app.xml
    rels_xml = items["_rels/.rels"].decode("utf-8")
    if "extended-properties" not in rels_xml:
        rel_entry = (
            '<Relationship Id="rIdApp99" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" '
            'Target="docProps/app.xml"/>'
        )
        rels_xml = rels_xml.replace("</Relationships>", rel_entry + "</Relationships>")
        items["_rels/.rels"] = rels_xml.encode("utf-8")

    # 2. Inject word/comments.xml and relationship
    comments_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:comments xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:comment w:id="0" w:author="FakeReviewer">'
        f"<w:p><w:r><w:t>{comment_text}</w:t></w:r></w:p>"
        "</w:comment></w:comments>"
    ).encode("utf-8")
    items["word/comments.xml"] = comments_xml

    doc_rels = items["word/_rels/document.xml.rels"].decode("utf-8")
    if "/comments" not in doc_rels:
        c_rel = (
            '<Relationship Id="rIdComm99" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/comments" '
            'Target="comments.xml"/>'
        )
        doc_rels = doc_rels.replace("</Relationships>", c_rel + "</Relationships>")
        items["word/_rels/document.xml.rels"] = doc_rels.encode("utf-8")

    ct_xml = items["[Content_Types].xml"].decode("utf-8")
    if "/word/comments.xml" not in ct_xml:
        ct_entry = (
            '<Override PartName="/word/comments.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml"/>'
        )
        ct_xml = ct_xml.replace("</Types>", ct_entry + "</Types>")
        items["[Content_Types].xml"] = ct_xml.encode("utf-8")

    with zipfile.ZipFile(docx_path, "w", zipfile.ZIP_DEFLATED) as zout:
        for name, data in items.items():
            zout.writestr(name, data)


def _create_synthetic_docx(path: Path, *, with_image: bool = True) -> Path:
    """Create a rich synthetic DOCX containing all PII types, multi-run spans,
    metadata, header/footer, text box, tracked changes, comments, and an image.
    """
    doc = docx.Document()
    doc.core_properties.author = "Tac Gia Gia"
    doc.core_properties.last_modified_by = "Nguoi Sua Gia"

    # Header & Footer with PII
    sec = doc.sections[0]
    sec.header.paragraphs[0].text = f"Liên hệ trụ sở: {FAKE_ORG} - SĐT {FAKE_PHONE_2}"
    sec.footer.paragraphs[0].text = f"Email hỗ trợ: {FAKE_EMAIL}"

    # Body paragraphs
    doc.add_paragraph("HỢP ĐỒNG LAO ĐỘNG MẪU TỔNG HỢP")
    doc.add_paragraph(f"Người sử dụng lao động: {FAKE_ORG}")
    doc.add_paragraph(f"Đại diện: Ông {FAKE_PERSON_A}, Chức vụ: Giám đốc")
    doc.add_paragraph(f"Địa chỉ: {FAKE_ADDR}")
    doc.add_paragraph(f"Mã số thuế: {FAKE_MST}")
    doc.add_paragraph(f"Người lao động: {FAKE_PERSON_B}")
    doc.add_paragraph(f"Họ và tên: {FAKE_PERSON_B}")
    doc.add_paragraph(f"Ngày sinh: {FAKE_DOB}")
    doc.add_paragraph(f"Số CCCD: {FAKE_CCCD}")
    doc.add_paragraph(f"Số CMND cũ: {FAKE_CMND}")
    doc.add_paragraph(f"Số tài khoản: {FAKE_STK}")
    # Ordinary non-PII number (not near ID/MST/STK label) should NOT trigger ID_NUMBER
    doc.add_paragraph("Điều 1. Mức lương cơ bản là 15000000 đồng mỗi tháng và không được giữ giấy tờ.")

    # Multi-run split phone & multi-run split name preserving surrounding formatting
    p_multi = doc.add_paragraph()
    r0 = p_multi.add_run("Số ĐT liên hệ: ")
    r0.bold = True
    r1 = p_multi.add_run("0912 ")
    r1.italic = True
    p_multi.add_run("345 ")
    r3 = p_multi.add_run("678 (giờ hành chính)")
    r3.bold = False

    p_multi_name = doc.add_paragraph()
    rn0 = p_multi_name.add_run("Người ký: Bà ")
    rn0.bold = True
    p_multi_name.add_run("Trần Thị ")
    p_multi_name.add_run("Mẫu Giả")
    rn3 = p_multi_name.add_run(" xác nhận.")
    rn3.italic = True

    # Tracked changes (<w:del> and <w:ins>)
    p_tc = doc.add_paragraph()
    p_tc._p.append(
        parse_xml(
            f'<w:del {nsdecls("w")} w:id="1" w:author="EditorFake">'
            f"<w:r><w:delText>Số cũ: {FAKE_DEL_PHONE}</w:delText></w:r>"
            "</w:del>"
        )
    )
    p_tc._p.append(
        parse_xml(
            f'<w:ins {nsdecls("w")} w:id="2" w:author="EditorFake">'
            f"<w:r><w:t>Email mới: {FAKE_INS_EMAIL}</w:t></w:r>"
            "</w:ins>"
        )
    )

    # Text box (<w:txbxContent>) with PII inside
    p_tb = doc.add_paragraph()
    tb_xml = parse_xml(
        f'<w:r {nsdecls("w")}>'
        '<w:pict xmlns:v="urn:schemas-microsoft-com:vml">'
        '<v:shape id="tb1"><v:textbox>'
        f"<w:txbxContent><w:p><w:r><w:t>Hộp ghi chú địa chỉ: {FAKE_ADDR}</w:t></w:r></w:p></w:txbxContent>"
        "</v:textbox></v:shape>"
        "</w:pict></w:r>"
    )
    p_tb._p.append(tb_xml)

    # Embedded image
    if with_image:
        doc.add_picture(io.BytesIO(_TINY_PNG))

    # Comment reference marker in body
    p_comm = doc.add_paragraph("Điều khoản kiểm thử ghi chú.")
    p_comm._p.append(parse_xml(f'<w:commentReference {nsdecls("w")} w:id="0"/>'))

    doc.save(str(path))
    _inject_docx_company_and_comment(
        path,
        company="Cong Ty Gia Metadata",
        comment_text=f"Liên hệ nội bộ {FAKE_COMMENT_EMAIL}",
    )
    return path


def _create_synthetic_pdf(path: Path) -> Path:
    """Create a synthetic searchable Unicode Vietnamese PDF with metadata and fake PII."""
    doc = pymupdf.open()
    page = doc.new_page()
    html_body = f"""
    <div style="font-family: sans-serif; font-size: 11pt; line-height: 1.5;">
      <p><b>HỢP ĐỒNG LAO ĐỘNG MẪU TỔNG HỢP</b></p>
      <p>Người sử dụng lao động: {FAKE_ORG}</p>
      <p>Đại diện: Ông {FAKE_PERSON_A}</p>
      <p>Địa chỉ: {FAKE_ADDR}</p>
      <p>Mã số thuế: {FAKE_MST}</p>
      <p>Người lao động: {FAKE_PERSON_B}</p>
      <p>Họ và tên: {FAKE_PERSON_B}</p>
      <p>Ngày sinh: {FAKE_DOB}</p>
      <p>Số CCCD: {FAKE_CCCD}</p>
      <p>Số CMND: {FAKE_CMND}</p>
      <p>Số tài khoản: {FAKE_STK}</p>
      <p>Điện thoại: {FAKE_PHONE_1} / {FAKE_PHONE_2}</p>
      <p>Email: {FAKE_EMAIL}</p>
      <p>Điều 1. Người lao động thực hiện công việc theo thỏa thuận tại địa điểm đã thống nhất.</p>
    </div>
    """
    page.insert_htmlbox(pymupdf.Rect(40, 40, 555, 780), html_body)
    doc.set_metadata({"author": "Tac Gia PDF Gia", "title": "Hop Dong Gia", "creator": "TestTool"})
    doc.save(str(path))
    doc.close()
    return path


def _create_scanned_pdf(path: Path) -> Path:
    """Create a synthetic image-only PDF with NO text layer."""
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_image(pymupdf.Rect(50, 50, 200, 200), stream=_TINY_PNG)
    doc.save(str(path))
    doc.close()
    return path


# ---------------------------------------------------------------------------
# 1. Scan tests
# ---------------------------------------------------------------------------


def test_scan_detects_all_pii_types_metadata_and_never_leaks(tmp_path: Path, capsys) -> None:
    scan_dir = tmp_path / "incoming"
    scan_dir.mkdir()

    secret_docx_name = "hop_dong_bi_mat_001.docx"
    secret_pdf_name = "hop_dong_bi_mat_002.pdf"
    docx_path = _create_synthetic_docx(scan_dir / secret_docx_name, with_image=True)
    pdf_path = _create_synthetic_pdf(scan_dir / secret_pdf_name)
    scanned_pdf = _create_scanned_pdf(scan_dir / "ban_quet_khong_chu.pdf")

    report_csv = tmp_path / "scan_report.csv"
    rc = x10.main(["scan", str(scan_dir), "--out", str(report_csv)])
    captured = capsys.readouterr()

    assert rc != 0, "scan must return non-zero when PII or metadata issues exist"
    assert report_csv.is_file()

    with report_csv.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
        header = f.seek(0) or next(csv.reader(f))

    assert header == ["file_id", "pattern", "count", "locations", "metadata_flags"]

    docx_id = x10.file_id_of(docx_path)
    pdf_id = x10.file_id_of(pdf_path)
    scanned_id = x10.file_id_of(scanned_pdf)

    docx_patterns = {r["pattern"] for r in rows if r["file_id"] == docx_id}
    pdf_patterns = {r["pattern"] for r in rows if r["file_id"] == pdf_id}

    expected_patterns = {
        "PHONE",
        "EMAIL",
        "ID_NUMBER",
        "TAX_CODE",
        "BANK_ACCOUNT",
        "DATE_OF_BIRTH",
        "LABELED_PERSON",
        "LABELED_ADDRESS",
        "LABELED_PARTY",
    }
    assert expected_patterns.issubset(docx_patterns), f"Missing DOCX patterns: {expected_patterns - docx_patterns}"
    assert expected_patterns.issubset(pdf_patterns), f"Missing PDF patterns: {expected_patterns - pdf_patterns}"

    # Verify DOCX metadata flags
    docx_flags = next(r["metadata_flags"] for r in rows if r["file_id"] == docx_id)
    for expected_flag in (
        "author",
        "last_modified_by",
        "company",
        "comments",
        "tracked_changes",
        "images:1",
        "headers_footers",
        "text_boxes:1",
    ):
        assert expected_flag in docx_flags, f"Missing DOCX metadata flag: {expected_flag} in {docx_flags}"

    # Verify PDF metadata & scanned PDF no_text_layer flags
    pdf_flags = next(r["metadata_flags"] for r in rows if r["file_id"] == pdf_id)
    assert "pdf_metadata" in pdf_flags

    scanned_flags = next(r["metadata_flags"] for r in rows if r["file_id"] == scanned_id)
    assert "no_text_layer" in scanned_flags
    assert "images:1" in scanned_flags

    # Privacy check: NEVER leak matched PII values or filenames into stdout/stderr/CSV
    all_output = captured.out + captured.err + report_csv.read_text(encoding="utf-8")
    for secret in (
        secret_docx_name,
        secret_pdf_name,
        "ban_quet_khong_chu.pdf",
        FAKE_PERSON_A,
        FAKE_PERSON_B,
        FAKE_ORG,
        FAKE_ADDR,
        FAKE_PHONE_1,
        FAKE_PHONE_2,
        FAKE_EMAIL,
        FAKE_CCCD,
        FAKE_CMND,
        FAKE_MST,
        FAKE_STK,
        FAKE_DOB,
        FAKE_DEL_PHONE,
        FAKE_INS_EMAIL,
        FAKE_COMMENT_EMAIL,
    ):
        assert secret not in all_output, f"Privacy leak detected in scan output: {secret}"


def test_scan_clean_blank_template_exits_zero(tmp_path: Path) -> None:
    clean_txt = tmp_path / "mau_trong.txt"
    clean_txt.write_text(
        "\n".join(
            [
                "HỢP ĐỒNG LAO ĐỘNG",
                "Người sử dụng lao động: ........................",
                "Đại diện: Ông/Bà: ........................",
                "Địa chỉ: ........................",
                "Người lao động: ........................",
                "Họ và tên: ........................",
                "Ngày sinh: ..../..../........",
                "Số CCCD: ........................",
                "Mã số thuế: ........................",
                "Số tài khoản: ........................",
                "Điều 1. Người lao động thực hiện công việc với mức lương 12000000 đồng.",
                "Điều 2. Người sử dụng lao động thanh toán lương vào ngày 05 hằng tháng.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    report_csv = tmp_path / "clean_report.csv"
    rc = x10.main(["scan", str(clean_txt), "--out", str(report_csv)])
    assert rc == 0


# ---------------------------------------------------------------------------
# 2. Redact DOCX tests (multi-run, metadata, tracked changes, comments, images)
# ---------------------------------------------------------------------------


def test_redact_docx_removes_all_pii_preserves_formatting_and_passes_verify(
    tmp_path: Path, capsys
) -> None:
    in_docx = _create_synthetic_docx(tmp_path / "orig.docx", with_image=True)
    out_dir = tmp_path / "redacted"
    out_docx = out_dir / "clean.docx"
    names_file = _write_names_file(tmp_path)

    orig_hash_before = x10.sha256_file(in_docx)
    rc = x10.main(
        ["redact", str(in_docx), str(out_docx), "--names", str(names_file), "--drop-images"]
    )
    captured = capsys.readouterr()
    assert rc == 0
    assert out_docx.is_file()
    assert x10.sha256_file(in_docx) == orig_hash_before, "Original file must not be modified"

    # Privacy check on redact output
    for secret in (FAKE_PERSON_A, FAKE_PERSON_B, FAKE_PHONE_1, FAKE_EMAIL, FAKE_CCCD, "orig.docx", "clean.docx"):
        assert secret not in (captured.out + captured.err)

    # Inspect both raw XML and extracted XML text nodes inside redacted DOCX archive
    with zipfile.ZipFile(out_docx, "r") as zf:
        xml_parts = [
            zf.read(name).decode("utf-8", errors="ignore")
            for name in zf.namelist()
            if name.endswith(".xml")
        ]
    xml_dump = "\n".join(xml_parts)
    xml_text_nodes = "\n".join(
        "".join(ET.fromstring(part.encode("utf-8")).itertext())
        for part in xml_parts
    )
    for secret in (
        FAKE_PERSON_A,
        FAKE_PERSON_B,
        FAKE_ORG,
        FAKE_ADDR,
        FAKE_PHONE_1,
        FAKE_PHONE_2,
        FAKE_EMAIL,
        FAKE_CCCD,
        FAKE_CMND,
        FAKE_MST,
        FAKE_STK,
        FAKE_DOB,
        FAKE_DEL_PHONE,
        FAKE_INS_EMAIL,
        FAKE_COMMENT_EMAIL,
        "Tac Gia Gia",
        "Nguoi Sua Gia",
        "Cong Ty Gia Metadata",
    ):
        assert secret not in xml_dump, f"Leftover PII/metadata in redacted DOCX XML: {secret}"
    for split_piece in ("0912", "345", "678", "987"):
        assert split_piece not in xml_text_nodes, f"Leftover split phone text node: {split_piece}"

    # Verify unified replacement tokens exist
    for token in (
        "[PHONE]",
        "[EMAIL]",
        "[ID_NUMBER]",
        "[TAX_CODE]",
        "[BANK_ACCOUNT]",
        "[DATE_OF_BIRTH]",
        "[PERSON_NAME]",
        "[ORG_NAME]",
        "[ADDRESS]",
    ):
        assert token in xml_dump, f"Missing replacement token in redacted DOCX: {token}"

    # Verify multi-run formatting preservation on surrounding runs
    red_doc = docx.Document(str(out_docx))
    multi_p = next(p for p in red_doc.paragraphs if "Số ĐT liên hệ:" in p.text)
    assert multi_p.text == "Số ĐT liên hệ: [PHONE] (giờ hành chính)"
    assert multi_p.runs[0].bold is True
    assert multi_p.runs[-1].bold is False

    multi_name_p = next(p for p in red_doc.paragraphs if "Người ký:" in p.text)
    assert multi_name_p.text == "Người ký: Bà [PERSON_NAME] xác nhận."
    assert multi_name_p.runs[0].bold is True
    assert multi_name_p.runs[-1].italic is True

    # Verify command must PASS cleanly (including --fail-on-images since --drop-images was used)
    rc_ver = x10.main(["verify", str(out_dir), "--fail-on-images"])
    ver_out = capsys.readouterr().out
    assert rc_ver == 0, f"verify failed unexpectedly: {ver_out}"
    assert f"{x10.file_id_of(out_docx)} PASS" in ver_out


# ---------------------------------------------------------------------------
# 3. Redact PDF tests (true redaction + metadata strip + scanned warning)
# ---------------------------------------------------------------------------


def test_redact_pdf_true_redaction_and_verify_pass(tmp_path: Path, capsys) -> None:
    in_pdf = _create_synthetic_pdf(tmp_path / "orig.pdf")
    out_dir = tmp_path / "redacted_pdf"
    out_pdf = out_dir / "clean.pdf"
    names_file = _write_names_file(tmp_path)

    rc = x10.main(["redact", str(in_pdf), str(out_pdf), "--names", str(names_file)])
    assert rc == 0
    assert out_pdf.is_file()

    # Extract text with PyMuPDF to confirm underlying PII text is permanently removed
    with pymupdf.open(str(out_pdf)) as doc:
        extracted = "\n".join(page.get_text("text") for page in doc)
        meta = doc.metadata or {}

    for secret in (
        FAKE_PERSON_A,
        FAKE_PERSON_B,
        FAKE_ORG,
        FAKE_ADDR,
        FAKE_PHONE_1,
        FAKE_PHONE_2,
        FAKE_EMAIL,
        FAKE_CCCD,
        FAKE_CMND,
        FAKE_MST,
        FAKE_STK,
        FAKE_DOB,
    ):
        assert secret not in extracted, f"PDF text still contains redacted PII: {secret}"

    # Verify non-PII contract clause survived
    assert "Điều 1." in extracted
    # Verify metadata cleared
    assert not meta.get("author")
    assert not meta.get("title")

    # Verify subcommand must PASS
    rc_ver = x10.main(["verify", str(out_dir)])
    ver_out = capsys.readouterr().out
    assert rc_ver == 0, f"PDF verify failed unexpectedly: {ver_out}"
    assert f"{x10.file_id_of(out_pdf)} PASS" in ver_out


def test_redact_and_verify_scanned_pdf_warns_and_fails(tmp_path: Path, capsys) -> None:
    scanned = _create_scanned_pdf(tmp_path / "scan_only.pdf")
    out_pdf = tmp_path / "out_scan.pdf"

    rc = x10.main(["redact", str(scanned), str(out_pdf)])
    captured = capsys.readouterr()
    assert rc == 0
    assert "WARNING:" in captured.err and "OCR" in captured.err

    rc_ver = x10.main(["verify", str(out_pdf)])
    ver_out = capsys.readouterr().out
    assert rc_ver == 1
    assert "FAIL" in ver_out and "no_text_layer" in ver_out


# ---------------------------------------------------------------------------
# 4. Verify mixed PASS/FAIL test
# ---------------------------------------------------------------------------


def test_verify_reports_pass_and_fail_correctly(tmp_path: Path, capsys) -> None:
    folder = tmp_path / "verify_mix"
    folder.mkdir()

    clean_file = folder / "hop_dong_sach.txt"
    clean_file.write_text(
        "HỢP ĐỒNG LAO ĐỘNG\n"
        "Người sử dụng lao động: [ORG_NAME]\n"
        "Đại diện: Ông [PERSON_NAME]\n"
        "Địa chỉ: [ADDRESS]\n"
        "Số CCCD: [ID_NUMBER]\n"
        "Email: [EMAIL]\n",
        encoding="utf-8",
    )

    dirty_file = folder / "hop_dong_con_pii.txt"
    dirty_file.write_text(
        f"HỢP ĐỒNG LAO ĐỘNG\nLiên hệ: {FAKE_PHONE_1}\nEmail: {FAKE_EMAIL}\n",
        encoding="utf-8",
    )

    rc = x10.main(["verify", str(folder)])
    out = capsys.readouterr().out

    assert rc == 1
    assert f"{x10.file_id_of(clean_file)} PASS" in out
    assert f"{x10.file_id_of(dirty_file)} FAIL" in out
    assert "hop_dong_sach.txt" not in out
    assert "hop_dong_con_pii.txt" not in out
    assert FAKE_PHONE_1 not in out
    assert FAKE_EMAIL not in out


# ---------------------------------------------------------------------------
# 5. Dedup tests (5-word Jaccard >= 0.8 vs distinct)
# ---------------------------------------------------------------------------


def test_dedup_catches_near_duplicates_and_ignores_distinct(tmp_path: Path, capsys) -> None:
    base_dir = tmp_path / "new_docs"
    ref_dir = tmp_path / "ref_docs"
    base_dir.mkdir()
    ref_dir.mkdir()

    contract_base = (
        "Hợp đồng lao động xác định thời hạn mười hai tháng giữa công ty mẫu và người lao động. "
        "Điều một quy định về vị trí công việc chuyên viên hành chính và địa điểm làm việc tại văn phòng chính. "
        "Điều hai quy định thời giờ làm việc tám giờ mỗi ngày và bốn mươi tám giờ mỗi tuần theo nội quy. "
        "Điều ba quy định mức lương chính theo thỏa thuận, hình thức trả lương chuyển khoản vào ngày năm hằng tháng. "
        "Điều bốn quy định bảo hiểm xã hội, bảo hiểm y tế và bảo hiểm thất nghiệp theo đúng quy định pháp luật."
    )
    # Near-duplicate: minor punctuation/case difference + 1 word changed at the very end
    contract_near = (
        contract_base.upper()
        .replace(".", ";")
        .replace("pháp luật", "hiện hành")
    )
    # Completely different contract text
    contract_diff = (
        "Thỏa thuận đào tạo nghề hàn điện công nghiệp ngắn hạn dành cho học viên mới tại xưởng thực hành kỹ thuật. "
        "Chương trình kéo dài sáu tuần với học phần lý thuyết an toàn điện, thực hành vận hành máy và kiểm tra tay nghề. "
        "Học viên được cấp chứng nhận hoàn thành khóa đào tạo sau khi đạt yêu cầu đánh giá của hội đồng chấm thi."
    )

    f_a = base_dir / "mau_a.txt"
    f_b = base_dir / "mau_b.txt"
    f_c = base_dir / "mau_khac.txt"
    f_ref = ref_dir / "mau_goc_ref.txt"

    f_a.write_text(contract_base, encoding="utf-8")
    f_b.write_text(contract_near, encoding="utf-8")
    f_c.write_text(contract_diff, encoding="utf-8")
    f_ref.write_text("  " + contract_base + "  ", encoding="utf-8")

    rc = x10.main(["dedup", str(base_dir), "--against", str(ref_dir)])
    out = capsys.readouterr().out
    assert rc == 0

    id_a = x10.file_id_of(f_a)
    id_b = x10.file_id_of(f_b)
    id_c = x10.file_id_of(f_c)
    id_ref = x10.file_id_of(f_ref)

    assert "DUP-001" in out
    assert id_a in out and id_b in out and id_ref in out
    assert id_c not in out, "Distinct contract must not be paired as duplicate"
    # Privacy: never print filenames or text
    for forbidden in ("mau_a.txt", "mau_b.txt", "mau_khac.txt", "mau_goc_ref.txt", "chuyên viên"):
        assert forbidden not in out


# ---------------------------------------------------------------------------
# 6. Register & Check tests
# ---------------------------------------------------------------------------


def test_register_and_check_valid_and_error_cases(tmp_path: Path, capsys) -> None:
    manifest = tmp_path / "manifest.csv"
    orig_1 = tmp_path / "src1_orig.txt"
    red_1 = tmp_path / "src1_red.txt"
    orig_1.write_text("original 1", encoding="utf-8")
    red_1.write_text("redacted 1", encoding="utf-8")

    # Initial register
    rc1 = x10.main(
        [
            "register",
            str(manifest),
            str(orig_1),
            "--candidate-id",
            "SRC-001",
            "--url",
            "https://example.invalid/src1",
            "--doc-type",
            "mẫu công khai",
            "--rights-status",
            "PUBLIC_NO_LICENSE",
            "--deid-status",
            "REDACTED_BY_EDITOR",
            "--reporter",
            "Sang",
        ]
    )
    assert rc1 == 0
    capsys.readouterr()

    # Legacy receipts have no unit_id column. They still check and can be updated.
    with manifest.open(encoding="utf-8", newline="") as handle:
        legacy_row = next(csv.DictReader(handle))
    legacy_row.pop("unit_id")
    with manifest.open("w", encoding="utf-8", newline="") as handle:
        legacy_writer = csv.DictWriter(handle, fieldnames=list(legacy_row))
        legacy_writer.writeheader()
        legacy_writer.writerow(legacy_row)
    errors, results = x10.check_manifest_csv(manifest)
    assert not errors
    assert results[0].status == "NOT_READY"

    # Upsert with redacted hash & second reviewer (verifier != reporter)
    rc2 = x10.main(
        [
            "register",
            str(manifest),
            str(orig_1),
            "--candidate-id",
            "SRC-001",
            "--redacted",
            str(red_1),
            "--deid-status",
            "VERIFIED_BY_SECOND_REVIEWER",
            "--verifier",
            "Minh",
            "--dedup-status",
            "CLEAR",
        ]
    )
    assert rc2 == 0
    capsys.readouterr()

    # Check must mark SRC-001 READY (PUBLIC_NO_LICENSE accepted per team decision)
    rc_chk = x10.main(["check", str(manifest), "--require-all-ready"])
    out_chk = capsys.readouterr().out
    assert rc_chk == 0
    assert "SRC-001 READY" in out_chk

    # Verify exact SHA-256 recorded
    with manifest.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 1
    assert rows[0]["sha256_original"] == x10.sha256_file(orig_1)
    assert rows[0]["sha256_redacted"] == x10.sha256_file(red_1)

    # Now write an error-laden CSV to test all check failures
    bad_csv = tmp_path / "bad_manifest.csv"
    valid_hash = x10.sha256_file(red_1)
    with bad_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=x10.DEFAULT_MANIFEST_COLUMNS, lineterminator="\n")
        writer.writeheader()
        # Bad enum values
        writer.writerow(
            {
                "candidate_id": "SRC-BAD-ENUM",
                "rights_status": "FREE_FOREVER",
                "deid_status": "DONE",
                "sha256_original": valid_hash,
                "sha256_redacted": valid_hash,
                "reporter": "Sang",
                "verifier": "Minh",
            }
        )
        # Same person as reporter and verifier (case-insensitive)
        writer.writerow(
            {
                "candidate_id": "SRC-SAME-PERSON",
                "rights_status": "PUBLISHED_FOR_REUSE",
                "deid_status": "VERIFIED_BY_SECOND_REVIEWER",
                "sha256_original": valid_hash,
                "sha256_redacted": valid_hash,
                "reporter": "Sang",
                "verifier": "sang",
            }
        )
        # Valid enums, but NOT_READY (UNKNOWN rights & missing redacted hash)
        writer.writerow(
            {
                "candidate_id": "SRC-NOT-READY",
                "rights_status": "UNKNOWN",
                "deid_status": "REDACTED_BY_EDITOR",
                "sha256_original": valid_hash,
                "sha256_redacted": "",
                "reporter": "Sang",
                "verifier": "",
            }
        )

    rc_bad = x10.main(["check", str(bad_csv)])
    bad_out = capsys.readouterr().out
    assert rc_bad == 1
    assert "SRC-BAD-ENUM ERROR" in bad_out
    assert "invalid_rights_status" in bad_out
    assert "invalid_deid_status" in bad_out
    assert "SRC-SAME-PERSON ERROR" in bad_out
    assert "reporter_equals_verifier" in bad_out
    assert "SRC-NOT-READY NOT_READY" in bad_out


def test_register_creates_tool_receipt_when_project_csv_tables_exist(tmp_path: Path, monkeypatch) -> None:
    scripts = tmp_path / "scripts/x10"
    docs = tmp_path / "docs/x10"
    docs.mkdir(parents=True)
    (docs / "contract_unit_review_queue.csv").write_text("unit_id,candidate_id,decision\n", encoding="utf-8")
    monkeypatch.setattr(x10, "_THIS_DIR", scripts)
    original = tmp_path / "synthetic.txt"
    original.write_text("synthetic contract", encoding="utf-8")
    receipt = tmp_path / "receipt.csv"

    assert x10.main(["register", str(receipt), str(original), "--candidate-id", "SRC-SYNTHETIC"]) == 0
    with receipt.open(encoding="utf-8", newline="") as handle:
        assert csv.DictReader(handle).fieldnames == x10.DEFAULT_MANIFEST_COLUMNS
    queue = docs / "contract_unit_review_queue.csv"
    command = ["register", str(queue), str(original), "--candidate-id", "SRC-SYNTHETIC"]
    assert x10.main(command) == 1
    assert queue.read_text(encoding="utf-8") == "unit_id,candidate_id,decision\n"


def test_check_requires_source_hash_and_dedup_evidence(tmp_path: Path) -> None:
    receipt = tmp_path / "receipt.csv"
    columns = x10.DEFAULT_MANIFEST_COLUMNS
    row = {
        "candidate_id": "SRC-SYNTHETIC", "rights_status": "PUBLIC_NO_LICENSE",
        "deid_status": "VERIFIED_BY_SECOND_REVIEWER", "sha256_redacted": "a" * 64,
        "reporter": "N5", "verifier": "N2",
    }

    def result_for(updates):
        with receipt.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns)
            writer.writeheader()
            writer.writerow({**row, **updates})
        errors, results = x10.check_manifest_csv(receipt)
        assert not errors
        return results[0]

    result = result_for({})
    assert result.status == "NOT_READY"
    assert set(result.reasons) >= {"missing_source_url", "missing_sha256_original", "dedup_status=NOT_CHECKED"}
    complete = {"url": "https://example.invalid/src", "sha256_original": "b" * 64, "dedup_status": "CLEAR"}
    assert result_for(complete).status == "READY"
    assert result_for({**complete, "url": "missing link"}).status == "NOT_READY"
    assert result_for({**complete, "dedup_status": "DUPLICATE", "dup_group": "DUP-001"}).status == "NOT_READY"

    for rights in ("GRANTED_WRITTEN", "PUBLISHED_FOR_REUSE"):
        missing_evidence = result_for({**complete, "rights_status": rights, "rights_evidence": " "})
        assert missing_evidence.status == "NOT_READY"
        assert "missing_rights_evidence" in missing_evidence.reasons
        assert result_for({**complete, "rights_status": rights, "rights_evidence": "source record"}).status == "READY"

    contradictory_dedup = result_for({**complete, "dup_group": "DUP-001"})
    assert contradictory_dedup.status == "ERROR"
    assert "clear_with_dup_group" in contradictory_dedup.reasons


def test_check_requires_at_least_one_row_for_handoff(tmp_path: Path, capsys) -> None:
    receipt = tmp_path / "empty.csv"
    receipt.write_text(",".join(x10.DEFAULT_MANIFEST_COLUMNS) + "\n", encoding="utf-8")

    assert x10.main(["check", str(receipt)]) == 0
    assert x10.main(["check", str(receipt), "--require-all-ready"]) == 1
    assert "no receipt rows" in capsys.readouterr().err.lower()



def test_register_invalidates_review_when_original_hash_changes(tmp_path: Path) -> None:
    receipt = tmp_path / "receipt.csv"
    original = tmp_path / "original.txt"
    redacted = tmp_path / "redacted.txt"
    original.write_text("first synthetic draft", encoding="utf-8")
    redacted.write_text("first synthetic draft, redacted", encoding="utf-8")
    command = ["register", str(receipt), str(original), "--candidate-id", "SRC-SYNTHETIC"]
    assert x10.main([
        *command, "--redacted", str(redacted), "--url", "https://example.invalid/src",
        "--rights-status", "PUBLIC_NO_LICENSE", "--deid-status", "VERIFIED_BY_SECOND_REVIEWER",
        "--dedup-status", "CLEAR", "--reporter", "N5", "--verifier", "N2",
    ]) == 0

    original.write_text("second synthetic draft", encoding="utf-8")
    assert x10.main(command) == 0
    with receipt.open(encoding="utf-8", newline="") as handle:
        row = next(csv.DictReader(handle))
    assert row["sha256_original"] == x10.sha256_file(original)
    assert not row["sha256_redacted"]
    assert not row["verifier"]
    assert row["dedup_status"] == "NOT_CHECKED"
    _, results = x10.check_manifest_csv(receipt)
    assert results[0].status == "NOT_READY"


def test_register_keeps_multiple_units_of_one_source_separate(tmp_path: Path) -> None:
    receipt = tmp_path / "units.csv"
    for unit in ("UNIT-A", "UNIT-B"):
        raw = tmp_path / f"{unit}.txt"
        raw.write_text(f"synthetic {unit}", encoding="utf-8")
        assert x10.main([
            "register", str(receipt), str(raw), "--candidate-id", "SRC-001", "--unit-id", unit,
            "--url", "https://example.invalid/source", "--rights-status", "PUBLIC_NO_LICENSE",
            "--deid-status", "NONE",
        ]) == 0
    ignored = tmp_path / "ignored.txt"
    ignored.write_text("synthetic source-level change", encoding="utf-8")
    before_conflict = receipt.read_bytes()
    assert x10.main(["register", str(receipt), str(ignored), "--candidate-id", "SRC-001"]) == 1
    assert receipt.read_bytes() == before_conflict

    first = tmp_path / "UNIT-A.txt"
    first.write_text("updated synthetic unit A", encoding="utf-8")
    assert x10.main([
        "register", str(receipt), str(first), "--candidate-id", "SRC-001", "--unit-id", "UNIT-A",
    ]) == 0
    with receipt.open(encoding="utf-8", newline="") as handle:
        data = list(csv.DictReader(handle))
    assert [x["unit_id"] for x in data] == ["UNIT-A", "UNIT-B"]
    assert data[0]["sha256_original"] == x10.sha256_file(first)
    assert data[1]["sha256_original"] == x10.sha256_file(tmp_path / "UNIT-B.txt")
    headers, results = x10.check_manifest_csv(receipt)
    assert not headers
    assert [r.status for r in results] == ["NOT_READY", "NOT_READY"]
    assert {r.candidate_id for r in results} == {"SRC-001/UNIT-A", "SRC-001/UNIT-B"}


def test_check_flags_ambiguous_or_repeated_unit_keys(tmp_path: Path) -> None:
    receipt = tmp_path / "bad-units.csv"
    fields = list(dict.fromkeys([*x10.DEFAULT_MANIFEST_COLUMNS, "unit_id"]))
    with receipt.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        row = {"candidate_id": "SRC-001", "unit_id": "UNIT-A", "rights_status": "UNKNOWN", "deid_status": "NONE"}
        writer.writerows([row, row, {**row, "unit_id": ""}])
    headers, results = x10.check_manifest_csv(receipt)
    assert not headers
    assert all(r.status == "ERROR" for r in results)
    assert "duplicate_receipt_key" in results[1].reasons
    assert "ambiguous_unit_scope" in results[2].reasons


def test_check_missing_columns_fails(tmp_path: Path, capsys) -> None:
    missing_csv = tmp_path / "missing_cols.csv"
    missing_csv.write_text("candidate_id,rights_status\nSRC-001,PUBLIC_NO_LICENSE\n", encoding="utf-8")
    rc = x10.main(["check", str(missing_csv)])
    out = capsys.readouterr().out
    assert rc == 1
    assert "Missing required column" in out


def test_pii_patterns_context_guards_overlap_priority_and_invalid_names(tmp_path: Path) -> None:
    # Unlabeled 9/12-digit numbers must NOT match ID_NUMBER
    unlabeled = "Số hiệu hồ sơ 123456789012 và mã lô 987654321 không phải giấy tờ."
    assert pii_patterns.find_pii_spans(unlabeled, include_labeled=True) == []

    # 10-digit MST and STK starting with 0 must take priority over PHONE
    overlap_text = "MST: 0312345678\nSTK: 0123456789\nHộ chiếu: B1234567\nSinh ngày 05 tháng 11 năm 1992"
    spans = pii_patterns.find_pii_spans(overlap_text, include_labeled=True)
    by_pat = [s.pattern for s in spans]
    assert by_pat == ["TAX_CODE", "BANK_ACCOUNT", "ID_NUMBER", "DATE_OF_BIRTH"]

    redacted, counts = pii_patterns.redact_text(overlap_text)
    assert "[TAX_CODE]" in redacted
    assert "[BANK_ACCOUNT]" in redacted
    assert "[ID_NUMBER]" in redacted
    assert "[DATE_OF_BIRTH]" in redacted
    assert "[PHONE]" not in redacted
    assert counts == {"TAX_CODE": 1, "BANK_ACCOUNT": 1, "ID_NUMBER": 1, "DATE_OF_BIRTH": 1}

    # Partially redacted address with remaining capitalized locality must still trigger scan
    partial = "Địa chỉ: [ADDRESS], Quận 1"
    partial_spans = pii_patterns.find_pii_spans(partial, include_labeled=True)
    assert [s.pattern for s in partial_spans] == ["LABELED_ADDRESS"]

    # Malformed --names file must fail without leaking the PII value in the error message
    bad_names = tmp_path / "bad_names.txt"
    bad_names.write_text("UNKNOWN_TYPE|BiMatKhongDuocLo\n", encoding="utf-8")
    with pytest.raises(ValueError) as exc_info:
        pii_patterns.load_names_file(str(bad_names))
    assert "BiMatKhongDuocLo" not in str(exc_info.value)


def test_docx_redact_without_drop_images_warns_and_strict_verify_fails(tmp_path: Path, capsys) -> None:
    in_docx = _create_synthetic_docx(tmp_path / "with_img.docx", with_image=True)
    out_docx = tmp_path / "with_img_red.docx"
    names_file = _write_names_file(tmp_path)

    rc = x10.main(["redact", str(in_docx), str(out_docx), "--names", str(names_file)])
    assert rc == 0
    capsys.readouterr()

    # Standard verify passes with image warning
    rc_v1 = x10.main(["verify", str(out_docx)])
    out_v1 = capsys.readouterr().out
    assert rc_v1 == 0
    assert "PASS" in out_v1 and "WARN: images:1" in out_v1

    # Strict --fail-on-images fails
    rc_v2 = x10.main(["verify", str(out_docx), "--fail-on-images"])
    out_v2 = capsys.readouterr().out
    assert rc_v2 == 1
    assert "FAIL" in out_v2 and "meta:images:1" in out_v2

