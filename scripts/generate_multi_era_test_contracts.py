"""Generate 3 realistic multi-era Vietnamese labor contracts (.docx) for testing & demoing
historical vs current legal regimes (2019 BLLD 2012, 2024-2026 transition, 2026 specialized).
"""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.shared import Pt

OUT_DIR = Path(__file__).resolve().parents[1] / "data" / "demo_contracts_multi_era"

CONTRACTS: dict[str, tuple[str, list[str]]] = {
    "01_HDLD_2019_LichSu_BLLD2012.docx": (
        "HỢP ĐỒNG LAO ĐỘNG",
        [
            "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM",
            "Độc lập - Tự do - Hạnh phúc",
            "Hà Nội, ngày 15 tháng 06 năm 2019",
            "HỢP ĐỒNG LAO ĐỘNG",
            "Số: 1506/2019/HĐLĐ-MĐ",
            "Bên A (Người sử dụng lao động): Công ty Cổ phần Sản xuất Thiết bị Minh Đức",
            "Địa chỉ: Số 45 Đường Giải Phóng, Quận Hai Bà Trưng, Thành phố Hà Nội",
            "Đại diện: Ông Phạm Quốc Tuấn — Chức vụ: Tổng Giám đốc",
            "Bên B: Nguyễn Minh Quân",
            "Sinh ngày: 12/04/1990 — CCCD số: 001090012345 — Điện thoại: 0912345678",
            "Địa chỉ thường trú: Số 18 Ngõ 102 Phố Trường Chinh, Quận Đống Đa, Thành phố Hà Nội",
            "Hai bên thỏa thuận ký kết hợp đồng lao động với các điều khoản sau:",
            "Điều 1. Loại hợp đồng và thời hạn hợp đồng",
            "1.1. Hai bên ký kết hợp đồng lao động theo mùa vụ hoặc theo một công việc nhất định có thời hạn dưới 12 tháng, sau đó gia hạn thực hiện từ ngày 15/06/2019 đến ngày 14/06/2021.",
            "1.2. Địa điểm làm việc: Trụ sở chính tại Quận Hai Bà Trưng, Thành phố Hà Nội (thuộc địa bàn Vùng I).",
            "Điều 2. Chức danh công việc và thời gian thử việc",
            "2.1. Bên B đảm nhiệm vị trí Giám đốc điều hành khối dự án (người quản lý doanh nghiệp theo Luật Doanh nghiệp).",
            "2.2. Hai bên thỏa thuận thời gian thử việc là 120 ngày kể từ ngày nhận việc. Mức lương trong thời gian thử việc bằng 85% mức lương chính thức của công việc.",
            "Điều 3. Tiền lương và hình thức trả lương",
            "3.1. Mức lương theo công việc của Bên B tại địa bàn Vùng I là 4.300.000 đồng/tháng khi làm đủ thời giờ làm việc bình thường trong tháng và hoàn thành công việc đã thỏa thuận.",
            "3.2. Tiền lương được trả mỗi tháng một lần vào ngày 05 của tháng kế tiếp bằng chuyển khoản ngân hàng.",
            "Điều 4. Thời giờ làm việc, nghỉ ngơi và bảo hiểm xã hội",
            "4.1. Thời giờ làm việc bình thường là 08 giờ/ngày và 48 giờ/tuần. Nghỉ hằng năm 12 ngày làm việc hưởng nguyên lương khi làm đủ 12 tháng trong điều kiện bình thường.",
            "4.2. Hai bên tham gia đóng bảo hiểm xã hội, bảo hiểm y tế, bảo hiểm thất nghiệp theo Luật Bảo hiểm xã hội 2014 và các văn bản hướng dẫn hiện hành.",
            "Điều 5. Thu thập thông tin nhân sự và bảo mật",
            "5.1. Công ty được quyền thu thập, lưu trữ dữ liệu cá nhân, dấu vân tay chấm công và chia sẻ hồ sơ nhân sự của Bên B cho các đối tác cung cấp dịch vụ của Công ty phục vụ mục đích quản lý chung mà không giới hạn thời hạn lưu giữ sau khi chấm dứt hợp đồng.",
            "Điều 6. Hồ sơ nhân sự và kỷ luật lao động",
            "6.1. Khi nhận việc, Bên B phải nộp bản chính bằng tốt nghiệp đại học cho phòng Nhân sự Công ty giữ trong suốt thời gian làm việc để bảo đảm cam kết gắn bó.",
            "6.2. Trường hợp Bên B đi làm muộn không có lý do chính đáng sẽ bị phạt tiền 500.000 đồng cho mỗi lần vi phạm và trừ trực tiếp vào tiền lương hằng tháng thay cho việc xử lý kỷ luật.",
            "ĐẠI DIỆN BÊN A                                  ĐẠI DIỆN BÊN B",
        ],
    ),
    "02_HDLD_2024_GiaoThoi_2024_2026.docx": (
        "HỢP ĐỒNG LAO ĐỘNG",
        [
            "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM",
            "Độc lập - Tự do - Hạnh phúc",
            "TP. Hồ Chí Minh, ngày 01 tháng 08 năm 2024",
            "HỢP ĐỒNG LAO ĐỘNG",
            "Số: 0824/2024/HĐLĐ-AP",
            "Bên A (Người sử dụng lao động): Công ty TNHH Thương mại Dịch vụ An Phát",
            "Địa chỉ: Số 120 Đường Nguyễn Thị Minh Khai, Quận 3, TP. Hồ Chí Minh",
            "Đại diện: Bà Lê Thị Thu Hà — Chức vụ: Giám đốc",
            "Bên B: Trần Hoàng Nam",
            "Sinh ngày: 20/08/1995 — CCCD số: 079095054321 — Điện thoại: 0987654321",
            "Địa chỉ thường trú: Số 22 Đường Lê Văn Sỹ, Quận Phú Nhuận, TP. Hồ Chí Minh",
            "Điều 1. Thời hạn và địa điểm làm việc",
            "1.1. Hợp đồng lao động xác định thời hạn 24 tháng, có hiệu lực từ ngày 01/08/2024 đến ngày 31/07/2026.",
            "1.2. Địa điểm làm việc: Văn phòng Quận 3, TP. Hồ Chí Minh (Vùng I). Chức danh: Chuyên viên kinh doanh (yêu cầu trình độ đại học).",
            "Điều 2. Tiền lương, thưởng và chế độ thanh toán",
            "2.1. Mức lương theo chức danh là 5.050.000 đồng/tháng khi làm đủ thời giờ làm việc bình thường trong tháng và hoàn thành công việc đã thỏa thuận.",
            "2.2. Tiền thưởng cuối năm do Giám đốc toàn quyền xem xét quyết định tùy theo tình hình thực tế, không dựa trên tiêu chí cố định.",
            "Điều 3. Thời giờ làm việc và làm thêm giờ",
            "3.1. Thời giờ làm việc bình thường 08 giờ/ngày, 44 giờ/tuần.",
            "3.2. Vào các đợt cao điểm bán hàng, trưởng phòng có quyền yêu cầu Bên B ở lại làm thêm giờ vào buổi tối và cuối tuần; Bên B bắt buộc tham gia theo phân công kể cả khi không đồng ý.",
            "Điều 4. Bảo hiểm xã hội, bảo hiểm y tế và bảo hiểm thất nghiệp",
            "4.1. Hai bên tham gia đóng bảo hiểm xã hội bắt buộc theo Luật Bảo hiểm xã hội 2014, bảo hiểm y tế theo Luật BHYT 2008 và bảo hiểm thất nghiệp theo Luật Việc làm 2013.",
            "Điều 5. Bảo vệ dữ liệu cá nhân",
            "5.1. Việc xử lý dữ liệu cá nhân của Bên B thực hiện theo Nghị định 13/2023/NĐ-CP; tuy nhiên Công ty được quyền giám sát camera, thu thập dữ liệu sinh trắc học và chuyển thông tin nhân sự cho bên thứ ba phục vụ mục đích thương mại khác chưa xác định trước.",
            "Điều 6. Chấm dứt hợp đồng và bàn giao",
            "6.1. Nếu Bên B đơn phương chấm dứt hợp đồng lao động trước thời hạn thì phải bồi thường một khoản tiền bằng 02 tháng lương bất kể có báo trước đúng hạn hay không.",
            "ĐẠI DIỆN BÊN A                                  ĐẠI DIỆN BÊN B",
        ],
    ),
    "03_HDLD_2026_ChuyenBiet_NuocNgoai_TNCN.docx": (
        "HỢP ĐỒNG LAO ĐỘNG",
        [
            "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM",
            "Độc lập - Tự do - Hạnh phúc",
            "Hà Nội, ngày 15 tháng 08 năm 2026",
            "HỢP ĐỒNG LAO ĐỘNG",
            "Số: 1508/2026/HĐLĐ-TECH",
            "Bên A (Người sử dụng lao động): Công ty TNHH Công nghệ Toàn Cầu Việt Nam",
            "Địa chỉ: Tầng 12 Tòa nhà Cầu Giấy, Quận Cầu Giấy, Thành phố Hà Nội",
            "Đại diện: Ông Vũ Minh Hoàng — Chức vụ: Tổng Giám đốc",
            "Bên B (Người lao động): David Kenji Takahashi",
            "Quốc tịch: Nhật Bản — Số hộ chiếu: TK9845123 — Giấy phép lao động số: 1234/2026/GPLĐ (thời hạn 24 tháng đến 14/08/2028)",
            "Điều 1. Thời hạn hợp đồng và giấy phép lao động",
            "1.1. Hai bên giao kết hợp đồng lao động xác định thời hạn 36 tháng kể từ ngày 15/08/2026 đến ngày 14/08/2029 cho người lao động nước ngoài làm việc tại Việt Nam, dài hơn thời hạn 24 tháng của giấy phép lao động đã được cấp.",
            "Điều 2. Thử việc",
            "2.1. Chức danh: Kiến trúc sư hệ thống (yêu cầu trình độ đại học). Thời gian thử việc 60 ngày, tiền lương trong thời gian thử việc bằng 75% mức lương chính thức của công việc.",
            "Điều 3. Tiền lương và thuế thu nhập cá nhân",
            "3.1. Mức lương hàng tháng là 45.000.000 đồng/tháng. Hợp đồng không quy định rõ đây là lương Gross hay Net; Bên B tự chịu mọi khoản thuế thu nhập cá nhân phát sinh và Công ty có quyền khấu trừ thuế theo tỷ lệ nội bộ mà không cần cung cấp chứng từ khấu trừ thuế TNCN.",
            "Điều 4. An toàn lao động, bảo hiểm y tế và công đoàn",
            "4.1. Công ty trang cấp phương tiện bảo vệ cá nhân khi làm việc tại phòng máy chủ, nhưng Bên B phải tự thanh toán 50% chi phí mua thiết bị bảo hộ cá nhân này.",
            "4.2. Hai bên đóng bảo hiểm y tế (BHYT) theo quy định hiện hành. Trong suốt thời gian làm việc, Bên B không được tham gia hoặc thành lập tổ chức công đoàn cơ sở tại doanh nghiệp.",
            "Điều 5. Bảo vệ dữ liệu cá nhân",
            "5.1. Dữ liệu cá nhân nhạy cảm và dữ liệu sinh trắc học của Bên B được Công ty chuyển ra nước ngoài cho tập đoàn mẹ mà không cần thông báo mục đích cụ thể hay đánh giá tác động chuyển dữ liệu ra nước ngoài.",
            "ĐẠI DIỆN BÊN A                                  ĐẠI DIỆN BÊN B",
        ],
    ),
}


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for filename, (_, paragraphs) in CONTRACTS.items():
        doc = Document()
        doc.styles["Normal"].font.name = "Times New Roman"
        doc.styles["Normal"].font.size = Pt(12)
        for line in paragraphs:
            doc.add_paragraph(line)
        target = OUT_DIR / filename
        doc.save(target)
        print(f"Created: {target}")

    readme = OUT_DIR / "README_HOP_DONG_TEST.md"
    readme.write_text(
        """# Bộ 3 Hợp Đồng Giả Định Kiểm Thử Đa Thời Kỳ (2019 · 2024→2026 · 2026 Chuyên Biệt)

Mục đích: Kiểm chứng trực tiếp khả năng tự nhận diện mốc pháp lý, đối chiếu văn bản đã hết hiệu lực vs hiện hành, và bấm 1 nút **"Đối chiếu luật hiện hành (2026)"** trên giao diện.

## 1. `01_HDLD_2019_LichSu_BLLD2012.docx` (Ký 15/06/2019, hiệu lực 15/06/2019 – 14/06/2021)
- **Mốc tự nhận:** `15/06/2019` (áp dụng **Bộ luật Lao động 2012**, **Nghị định 157/2018/NĐ-CP**, **Luật BHXH 2014** — đều đã hết hiệu lực ở năm 2026).
- **Điểm đối lập 2019 vs 2026:**
  - *Điều 1.1 (HĐ mùa vụ dưới 12 tháng):* **Hợp pháp tại 2019** (Điều 22 BLLĐ 2012), nhưng **đã bị bãi bỏ từ 01/01/2021** (Điều 20 BLLĐ 2019).
  - *Điều 2.2 (Thử việc 120 ngày cho Quản lý doanh nghiệp):* **Trái luật tại 2019** (Điều 27 BLLĐ 2012 trần tối đa 60 ngày), nhưng **hợp pháp ở 2026** (Khoản 1 Điều 25 BLLĐ 2019 cho phép tới 180 ngày).
  - *Điều 3.1 (Lương Vùng I 4.300.000 đ/tháng):* **Hợp pháp tại 06/2019** (trên sàn 4.180.000 đ của NĐ 157/2018), nhưng **vi phạm nặng ở 2026** (dưới sàn 5.310.000 đ của NĐ 293/2025).
  - *Điều 5.1 (Dữ liệu cá nhân/vân tay):* Năm 2019 chưa có NĐ 13/2023 và Luật BVDLCN 2025; ở 2026 bị siết chặt bởi **Luật BVDLCN 91/2025/QH15**.
  - *Điều 6.1 & 6.2 (Giữ bản chính bằng đại học + Phạt tiền 500.000đ):* Vi phạm xuyên suốt cả 2019 (`BLLĐ 2012`) và 2026 (`BLLĐ 2019`).
  - *PII:* Dòng `Bên B: Nguyễn Minh Quân` kiểm chứng đã vá sạch Failure Case 1.

## 2. `02_HDLD_2024_GiaoThoi_2024_2026.docx` (Ký 01/08/2024, hiệu lực 01/08/2024 – 31/07/2026)
- **Mốc tự nhận:** `01/08/2024` (vắt qua mốc `01/07/2025` Luật BHXH/BHYT/Công đoàn 2024 và mốc `01/01/2026` NĐ 293/2025 + Luật BVDLCN 2025 + Luật Việc làm 2025).
- **Điểm đối lập 2024 vs 2026:**
  - *Điều 2.1 (Lương Vùng I 5.050.000 đ/tháng):* **Hợp pháp tại 08/2024** (trên sàn 4.960.000 đ của NĐ 74/2024), nhưng **trái luật từ 01/01/2026** (dưới sàn 5.310.000 đ của NĐ 293/2025).
  - *Điều 4.1 & 5.1:* Viện dẫn Luật BHXH 2014 & NĐ 13/2023 (đều đã được thay thế từ 07/2025 và 01/2026).
  - *Điều 3.2 & 6.1:* Bắt buộc làm thêm giờ + phạt 2 tháng lương khi nghỉ việc (vi phạm ở cả 2024 & 2026).

## 3. `03_HDLD_2026_ChuyenBiet_NuocNgoai_TNCN.docx` (Ký 15/08/2026, hiệu lực 15/08/2026 – 14/08/2029)
- **Mốc tự nhận:** `15/08/2026` (kích hoạt tự động **NĐ 219/2025** lao động nước ngoài, **Luật Thuế TNCN 2025**, **Luật BHYT 2024**, **Luật Công đoàn 2024**, **Luật BVDLCN 2025**, **NĐ 293/2025**).
- **Các lỗi thực tế để kiểm chứng:** Thời hạn HĐ 36 tháng > thời hạn GPLĐ 24 tháng; lương thử việc 75% (< 85%); mơ hồ lương Gross/Net & khấu trừ thuế TNCN; thu 50% tiền bảo hộ cá nhân; cấm tham gia công đoàn; chuyển dữ liệu nhạy cảm ra nước ngoài không đánh giá tác động.
""",
        encoding="utf-8",
    )
    print(f"Created: {readme}")


if __name__ == "__main__":
    main()
