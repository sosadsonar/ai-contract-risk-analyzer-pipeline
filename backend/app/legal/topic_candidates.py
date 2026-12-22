"""Direct topic lookups for the Dev guidance snapshot, never a finding or automatic citation."""
import re
from unicodedata import normalize

_TOPICS = (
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


def focus_topics(pool, text, effective):
    text = " ".join(normalize("NFC", text).casefold().split())
    preferred = []
    for pattern, keys in _TOPICS:
        if re.search(pattern, text):
            preferred.extend("BLLD2019:art" + k for k in keys)
    if re.search(r"dữ liệu cá nhân|giám sát|sinh trắc học", text):
        preferred.extend(("BVDLCN2025:art25:cl2", "BVDLCN2025:art25:cl3"))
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
