"""Generate only synthetic test inputs. Expected sources are for evaluation, never for prediction."""

import argparse
import hashlib
import json
from pathlib import Path

import pymupdf as fitz
from app.document.extractor import extract_bytes
from app.privacy.masker import mask
from docx import Document

cli = argparse.ArgumentParser(description="Generate synthetic boundary cases in a NEW private folder outside Git")
cli.add_argument("out", type=Path)
cli.add_argument("--font", required=True, type=Path, help="Local Vietnamese-capable TrueType font")
args = cli.parse_args()
s = args.out.resolve()
if Path(__file__).resolve().parents[1] in (s, *s.parents) or not args.font.is_file():
    cli.error("Use a new output directory outside this repository and an existing font")
s.mkdir(parents=True, exist_ok=False)


def digest(data):
    return hashlib.sha256(data).hexdigest()


title = "HỢP ĐỒNG LAO ĐỘNG"
intro = (
    "Bên A và Bên B giao kết hợp đồng lao động xác định thời hạn 24 tháng. Bên B làm "
    "chuyên viên vận hành kho tại văn phòng chính. Thư điện tử liên lạc của Bên B là golden16@example.invalid."
)
entry = "Bên A yêu cầu Bên B nộp bản chính bằng tốt nghiệp để Bên A giữ trong suốt thời gian thực hiện hợp đồng lao động."
fine = "Nếu Bên B đi làm muộn, Bên A phạt tiền Bên B 230.000 đồng cho mỗi lần vi phạm để xử lý kỷ luật lao động."
items = [
    "kiểm tra kho",
    "nhận hàng",
    "kiểm định kiện hàng",
    "đóng gói",
    "xuất kho",
    "lưu trữ",
    "điều phối giao nhận",
    "thu hồi bao bì",
    "theo dõi vật tư",
    "cập nhật sổ kho",
    "bảo quản thiết bị",
    "bàn giao ca",
]


def task(topic, i):
    return (
        f"Đối với công việc {topic}, người lao động đối chiếu thông tin trên biểu mẫu "
        f"với tình trạng thực tế tại khu vực phụ trách, ghi nhận chênh lệch và báo trưởng ca nếu cần phối hợp. "
        f"Nhân viên tại khu vực {i} cùng kiểm tra hồ sơ liên quan và xác nhận nội dung "
        f"đã hoàn tất. Hồ sơ thể hiện tên công việc, tình trạng bàn giao và ghi chú của người nhận. "
    )


def make_pdf():
    path = s / "limit.pdf"
    pdf = fitz.open()
    for i, block in enumerate([intro, entry] + [task(a, i) + task(a, i + 1) for i, a in enumerate(items)] + [fine], 1):
        page = pdf.new_page()
        page.insert_font(fontname="arial", fontfile=str(args.font))
        head = (title + "\n" if i == 1 else "") + f"Điều {i}. " + ["Giao kết", "Giấy tờ", *items, "Kỷ luật"][i - 1].capitalize() + "\n"
        assert page.insert_textbox((55, 120, 525, 725), head + block, fontsize=12, fontname="arial") >= 0
    pdf.save(path)
    pdf.close()
    return path


def make_docx():
    path = s / "limit.docx"
    doc = Document()
    doc.add_heading(title, 0)
    doc.add_paragraph("Điều 1. " + intro)
    doc.add_paragraph("Điều 2. " + entry)
    for i in range(44):
        doc.add_paragraph(f"Điều {i + 3}. " + "".join(task(items[(i + j) % len(items)], i * 3 + j + 1) for j in range(3)))
    doc.add_paragraph("Điều 47. " + fine)

    def size():
        doc.save(path)
        return len(extract_bytes(path.read_bytes(), "docx").canonical_text)

    n = size()
    print(n)
    diff = 50000 - n
    while diff < 100:
        p = doc.paragraphs[-2]
        p.text = p.text[: p.text.rfind("Đối với")].rstrip()
        if not p.text.startswith("Điều") or len(p.text) < 20:
            raise ValueError("adjust count")
        diff = 50000 - size()
    phrase = " Biên bản giao nhận được lập thành hai bản và các bên cùng xác nhận."
    p = doc.paragraphs[-2]
    p.text += phrase * ((diff - 30) // len(phrase))
    diff = 50000 - size()
    p.text += " Ghi chú: " + "." * (diff - 10)
    assert size() == 50000
    return path


lock = {}
for f in [make_pdf(), make_docx()]:
    art = extract_bytes(f.read_bytes(), f.suffix[1:])
    t = art.canonical_text
    masked = mask(t, preserve_notice_duration=True).masked_text
    print(f.name, len(t), art.page_count)
    assert "230.000 đồng" in t and "bản chính" in t and "golden16@example.invalid" in t
    assert "golden16@example.invalid" not in masked and len(t) == len(masked)
    assert art.page_count == 15 if f.suffix == ".pdf" else len(t) == 50000
    lock[f.name] = dict(
        source=digest(f.read_bytes()),
        canonical=digest(t.encode()),
        size=len(t),
        pages=art.page_count,
        expected=[["bản chính", "BLLD2019:art17:cl1"], ["230.000 đồng", "BLLD2019:art127:cl2"]],
    )
(s / "lock.json").write_text(json.dumps(lock, ensure_ascii=False, indent=2), "utf8")
