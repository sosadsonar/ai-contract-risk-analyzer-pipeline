"""Direct topic lookups for Dev guidance and multi-era snapshots, never a finding or automatic citation."""
import re
from unicodedata import normalize

_TOPICS_BLLD2019 = (
    (r"\bthưởng\b", ("104:cl1", "104:cl2")),
    (r"thời hạn hợp đồng|hợp đồng (?:lao động )?(?:xác định thời hạn|có thời hạn)|ký tiếp hợp đồng",
     ("20:cl1:ptb", "20:cl2:ptc")),
    (r"giờ làm việc bình thường|giờ làm bình thường|giờ (?:mỗi|một|trong|/)\s*(?:ngày|tuần)|giờ/(?:tuần|ngày)",
     ("105:cl1", "105:cl2")),
    (r"phép năm|nghỉ (?:hằng |hàng )?năm", ("113:cl1", "113:cl1:pta")),
    (r"nghỉ (?:hằng |hàng |mỗi )tuần", ("111:cl1",)),
    (r"tạm (?:thời )?(?:điều chuyển|chuyển)|làm công việc khác", ("29:cl1", "29:cl2")),
    (r"bí mật kinh doanh|bí mật công nghệ", ("21:cl2",)),
    (r"làm (?:việc )?(?:vào )?ban đêm", ("98:cl2",)),
)

_TOPICS_MULTI_ERA: tuple[tuple[str, tuple[str, ...]], ...] = (
    # Historical BLLD 2012 core topics (only fire when BLLD2012 is in `effective`, i.e. 2018-2020)
    (r"thử việc", ("BLLD2012:art27:cl1", "BLLD2012:art27:cl2", "BLLD2012:art28", "BLLD2012:art29:cl2")),
    (r"bản chính|giấy tờ tùy thân|văn bằng|đặt cọc|ký quỹ|tiền bảo đảm", ("BLLD2012:art20:cl1", "BLLD2012:art20:cl2")),
    (r"phạt tiền|cắt lương|trừ lương", ("BLLD2012:art128:cl2", "BLLD2012:art101:cl1")),
    (r"mùa vụ|thời hạn hợp đồng|hợp đồng (?:lao động )?(?:xác định thời hạn|có thời hạn)", ("BLLD2012:art22:cl1", "BLLD2012:art22:cl2")),
    (r"làm thêm giờ|tăng ca", ("BLLD2012:art106:cl2", "BLLD2012:art97:cl1")),
    (r"phép năm|nghỉ (?:hằng |hàng )?năm", ("BLLD2012:art111:cl1",)),
    (r"đơn phương chấm dứt|báo trước|nghỉ việc", ("BLLD2012:art37:cl1", "BLLD2012:art37:cl2", "BLLD2012:art38:cl1")),
    (r"\bthưởng\b", ("BLLD2012:art103:cl1", "BLLD2012:art103:cl2")),
    # Personal data protection (2023-2025 ND13_2023 & 2026+ BVDLCN2025)
    (r"dữ liệu cá nhân|giám sát|camera|ghi âm|ghi hình|sinh trắc học|vân tay|xuyên biên giới",
     ("BVDLCN2025:art25:cl2", "BVDLCN2025:art25:cl3", "BVDLCN2025:art9:cl1", "BVDLCN2025:art20:cl1", "BVDLCN2025:art32:cl1", "ND13_2023:art11:cl1", "ND13_2023:art9:cl1")),
    # Specialized domains (only fire when active in `effective`)
    (r"giấy phép lao động|lao động nước ngoài", ("BLLD2019:art151:cl2", "ND219_2025:art7:cl1", "ND219_2025:art9:cl1", "ND152_2020:art9:cl1")),
    (r"thuế thu nhập cá nhân|thuế tncn|khấu trừ thuế|gross|net", ("TTNCN2025:art3:cl1", "TTNCN2007:art3:cl1")),
    (r"công đoàn|kinh phí công đoàn|đoàn phí", ("CD2024:art5:cl1", "CD2024:art29:cl1", "BLLD2019:art170:cl1", "CD2012:art5:cl1")),
    # Special worker groups (maternity, minor, elderly, disabled, domestic)
    (r"thai sản|sinh con|sinh đôi|mang thai|khám thai|đi làm lại.*thai sản|nghỉ.*sinh",
     ("BLLD2019:art139:cl1", "BLLD2019:art139:cl4", "BLLD2019:art140", "BHXH2024:art53:cl1", "BHXH2024:art53:cl2", "BHXH2024:art51:cl1")),
    (r"ốm đau|nghỉ ốm|chăm sóc con ốm",
     ("BHXH2024:art42:cl1", "BHXH2024:art43:cl1", "BHXH2024:art45:cl1")),
    (r"lương hưu|hưu trí|bảo hiểm xã hội một lần|bhxh một lần",
     ("BHXH2024:art64:cl1", "BHXH2024:art66:cl1", "BHXH2024:art70:cl1")),
    (r"lao động cao tuổi|đủ tuổi nghỉ hưu|nghỉ hưu",
     ("BLLD2019:art149:cl1", "BLLD2019:art148:cl2", "BLLD2019:art149:cl2")),
    (r"chưa thành niên|dưới 18 tuổi|chưa đủ 18 tuổi|chưa đủ 15 tuổi",
     ("BLLD2019:art146:cl1", "BLLD2019:art146:cl2", "BLLD2019:art145:cl1")),
    (r"người khuyết tật|khuyết tật",
     ("BLLD2019:art160:cl1", "BLLD2019:art159:cl1")),
    (r"giúp việc gia đình",
     ("BLLD2019:art162:cl1", "BLLD2019:art162:cl2", "BLLD2019:art163:cl1")),
    # Labor leasing, work rules, disputes & OSH primary statutes
    (r"cho thuê lại lao động|thuê lại lao động",
     ("BLLD2019:art52:cl1", "BLLD2019:art53:cl1", "BLLD2019:art55:cl1", "BLLD2019:art58:cl1")),
    (r"nội quy lao động|đăng ký nội quy",
     ("BLLD2019:art118:cl1", "BLLD2019:art119:cl1")),
    (r"tranh chấp lao động|hòa giải viên|khởi kiện|thời hiệu.*tranh chấp",
     ("BLLD2019:art188:cl1", "BLLD2019:art190:cl1", "BLLD2019:art187:cl1")),
    (r"an toàn.*vệ sinh lao động|huấn luyện an toàn|phương tiện bảo vệ cá nhân|tai nạn lao động|khám sức khỏe định kỳ",
     ("ATVSLD2015:art14:cl1", "ATVSLD2015:art21:cl1", "ATVSLD2015:art23:cl1", "ATVSLD2015:art38:cl1", "ATVSLD2015:art39:cl1")),
)


def focus_topics(pool, text, effective):
    text = " ".join(normalize("NFC", text).casefold().split())
    preferred = []
    for pattern, keys in _TOPICS_BLLD2019:
        if re.search(pattern, text):
            preferred.extend("BLLD2019:art" + k for k in keys)
    for pattern, keys in _TOPICS_MULTI_ERA:
        if re.search(pattern, text):
            preferred.extend(keys)
    # Preserve all three seeds. Make room only in the tail and never expand K.
    seeds = list(pool[:3])
    used = {p.citation_id for p in seeds}
    for key in preferred:
        if len(seeds) >= min(6, len(pool)):
            break
        if key not in used and key in effective:
            seeds.append(effective[key])
            used.add(key)
    return tuple((seeds + [p for p in pool[3:] if p.citation_id not in used])[:len(pool)])
