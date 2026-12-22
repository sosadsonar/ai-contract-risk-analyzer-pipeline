"""Dev-only wage appendix. Keep raw worksite and personal addresses out of derived evidence."""

import json
import re
from datetime import date
from hashlib import sha256
from pathlib import Path

from app.legal.wage_areas import ANNEX_SHA256, annex_matches, resolve
from app.risk.local_bounds import norm

_SITE = re.compile(
    r"(?:\d+(?:\.\d+)*[.):] )?"
    r"(?:(?P<activity>(?:công ty|doanh nghiệp|người sử dụng lao động|bên a) (?:chỉ )?hoạt động tại )"
    r"|(?:địa điểm|nơi) làm việc(?: của (?:bên b|người lao động))?(?: là|:| tại) "
    r"|(?:bên b|nhân viên|người lao động) làm việc (?:tại|ở) )"
    r"(?P<branch>(?:cơ sở|chi nhánh|nhà máy|văn phòng)(?: duy nhất)? của (?:công ty|bên a) (?:tại|ở) )?"
    r"(?P<unit>(?:phường|xã|đặc khu) [^,.;]{1,75}), (?P<province>(?:thành phố|tỉnh) [^,.;]{1,64})\.?"
)
_SPECIAL = re.compile(
    r"\b(?:khu (?:công nghiệp|chế xuất|công nghệ cao|công nghệ số tập trung)|kcn|kcx|kcnc|"
    r"luân chuyển|điều chuyển|nhiều (?:tỉnh|địa bàn|địa điểm|chi nhánh)|"
    r"từ xa|lưu động|(?:tại|ở) nhà(?! máy)|remote|hybrid|wfh|work from home|trực tuyến|"
    r"sáp nhập|chia tách|đổi tên|địa giới|điều chỉnh địa bàn|địa bàn (?:mới|được thành lập|bị chia|thành lập mới)|"
    r"bảo lưu|có lợi hơn|giữ nguyên (?:mức )?lương|(?:thỏa|thoả) ước lao động tập thể|"
    r"qua đào tạo nghề|nặng nhọc|độc hại|ví dụ|minh họa|giả định|không áp dụng|đã bị bãi bỏ)\b"
)
_OTHER_SITE = re.compile(
    r"(?:địa điểm|nơi) làm việc[: ]|hoạt động (?:tại|ở) |làm việc (?:tại|ở) (?!vùng )|"
    r"\b(?:chi nhánh|nhà máy|cơ sở (?:thứ|khác|tại|ở|\d+)|văn phòng (?:tại|ở|khác)|trụ sở (?:tại|ở)|"
    r"làm (?:tại|ở)|địa điểm khác|được phân công (?:tại|ở)|địa chỉ làm việc)\b"
)
_HIRE = re.compile(r"\b(?:tuyển dụng|được tuyển|vào làm|nhận việc|bắt đầu làm việc|làm việc từ|thâm niên)\b")
_CHANGED = {"đồng nai": date(2026, 4, 30), "quảng ninh": date(2026, 9, 1), "bắc ninh": date(2026, 9, 20)}
# NQ 388/NQ-UBTVQH16, art. 1–3. The substitution only covers earlier instruments.
_BAC_NINH = {
    "yên phong", "tiên du", "chi lăng", "phù lãng", "lương tài", "gia bình",
    "nhân thắng", "hiệp hòa", "bố hạ", "lạng giang", "kép", "lục nam",
}


def _unit_key(day, province, unit):
    kind, _, name = unit.partition(" ")
    if province in {"tỉnh bắc ninh", "thành phố bắc ninh"} and name in _BAC_NINH and day >= _CHANGED["bắc ninh"]:
        if day.year != 2026 or kind not in {"xã", "phường"}:
            return None
        return "xã " + name
    return unit


def _prior_hire(line):
    line = norm(line)
    # ND293 art. 5(5). A hire date alone cannot prove a reduction in the local floor.
    assertion = re.search(
        r"(?:ngày|thời điểm|thời gian|năm) (?:được )?(?:tuyển dụng|nhận việc|vào làm|bắt đầu làm việc)"
        r"|(?:đã |được )?(?:tuyển(?: dụng)?|vào làm|nhận việc|bắt đầu làm việc|làm việc) (?:từ|trước|kể từ|vào|năm|ngày)"
        r"|thâm niên",
        line,
    )
    if not assertion or not _HIRE.search(line):
        return False
    years = re.findall(r"\b(?:19|20)\d{2}\b", line)
    return not years or any(int(year) <= 2025 for year in years) or "trước" in line


def load_annex(root):
    if not root:
        return None
    root = Path(root)
    path = root.parent / "areas.json"
    if not path.is_file():
        return None
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != ANNEX_SHA256:
        raise ValueError("Unverified wage annex")
    data = json.loads(raw)
    if not annex_matches(data, (root / "manifest.yaml").read_bytes()):
        return None
    return data["documents"]


def province_key(day, province):
    province = norm(province)
    for name, start in _CHANGED.items():
        if province == "thành phố " + name and start <= day < date(2027, 1, 1):
            return "tỉnh " + name
    return province


def locate(annex, catalog, day, text):
    if not annex:
        return {"status": "no_annex"}
    sites = set()
    activity = False
    normalized = norm(text)
    zones = set(re.findall(r"\bvùng ([ivx]+|\d+)\b", normalized))
    if len(zones) > 1 or _SPECIAL.search(normalized):
        return {"status": "manual_review"}
    for line in text.splitlines():
        line = norm(line)
        if day.year == 2026 and _prior_hire(line):
            return {"status": "manual_review"}
        match = _SITE.fullmatch(line)
        if match:
            province = province_key(day, match["province"])
            unit = _unit_key(day, province, match["unit"])
            if not unit:
                return {"status": "manual_review"}
            sites.add((province, unit))
            activity |= bool(match["activity"] or match["branch"])
        elif _OTHER_SITE.search(line) or line.endswith(("làm việc tại", "làm việc ở", "hoạt động tại")):
            return {"status": "manual_review"}
    if len(sites) != 1 or not activity:
        return {"status": "manual_review" if sites else "no_site"}
    province, unit = sites.pop()
    info = resolve(annex, catalog, day, province, unit)
    if info["status"] != "table_only":
        return {"status": info["status"]}
    row = info["appendix"]
    if zones and row["zone"].lower() not in zones:
        return {"status": "manual_review"}
    return dict(status="table_only", region=row["zone"], code=info["code"], month=info["month"], hour=info["hour"],
                ids=info["ids"], section=row["number"], pages=[row["first"], row["last"]], as_of=day.isoformat())
