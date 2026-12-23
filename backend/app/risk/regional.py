"""Local Dev. Compare declared regional monthly or hourly pay only when both rules were retrieved."""

import re
from dataclasses import dataclass
from datetime import date

from app.risk.local_bounds import norm, single_term

_TABLES = {
    "ND141_2017:art3:cl1",
    "ND157_2018:art3:cl1",
    "ND90_2019:art3:cl1",
    "ND38_2022:art3:cl1",
    "ND74_2024:art3:cl1",
    "ND293_2025:art3:cl1",
    "ND399_2026:art3:cl1",
}
_GROSS_MONTHLY = re.compile(
    r"(?:\d+(?:\.\d+)*[.:)] )?mức lương (?:của công việc|theo công việc|theo chức danh|cơ bản) là "
    r"(\d{1,3}(?:\.\d{3}){1,3}) đồng/tháng trước khi trừ (?:thuế|bảo hiểm)(?: và (?:thuế|bảo hiểm))?\.?",
)


def gross_amount(text):
    match = _GROSS_MONTHLY.fullmatch(norm(text))
    return int(match[1].replace(".", "")) if match else None


_MONTHLY = re.compile(
    r"(?:người lao động|nhân viên|bên b) làm việc tại vùng (iv|iii|ii|i), (?:hưởng|nhận) lương theo tháng\. "
    r"mức lương theo (?:chức danh|công việc) là ([1-9]\d{0,2}(?:\.\d{3}){1,3}) đồng/tháng "
    r"khi làm đủ thời giờ làm việc bình thường trong tháng và hoàn thành (?:công việc|định mức lao động) đã thỏa thuận"
)
_APPLIES = re.compile(
    r"(?:điều 4\. áp dụng mức lương tối thiểu )?(?:1\. )?mức lương tối thiểu tháng là mức lương thấp nhất làm cơ sở "
    r"để thỏa thuận và trả lương đối với người lao động áp dụng hình thức trả lương theo tháng, bảo đảm mức lương theo "
    r"công việc hoặc chức danh của người lao động làm việc đủ thời giờ làm việc bình thường trong tháng và hoàn thành "
    r"định mức lao động hoặc công việc đã thỏa thuận không được thấp hơn mức lương tối thiểu tháng\.?"
)


@dataclass(frozen=True)
class RegionalPay:
    ids: tuple[str, ...]
    region: str
    amount: str
    minimum: int
    unit: str
    section: int = 0

    @property
    def question(self):
        if self.section:
            return f"Chép nguyên văn mức tiền kèm đồng/{self.unit} từ target vào quote. Để previous rỗng."
        return (f"Trích nguyên văn một đoạn từ chữ ‘vùng’ đến hết ‘đồng/{self.unit}’ trong target vào quote. "
                "Giữ cả hai câu liên tiếp và số tiền, để previous rỗng.")

    label = "WAGE_AMOUNT_COMPONENTS"

    @property
    def violation(self):
        return int(self.amount.replace(".", "")) < self.minimum

    @property
    def floor(self):
        return f"{self.minimum:,}".replace(",", ".")

    @property
    def reason(self):
        prefix = f"Theo địa điểm làm việc và mục {self.section} của phụ lục địa bàn, áp dụng vùng {self.region.upper()}. " if self.section else ""
        return prefix + self._comparison_reason()

    def _comparison_reason(self):
        if self.unit == "giờ":
            return (f"Mức lương {self.amount} đồng/giờ thấp hơn mức tối thiểu vùng {self.region.upper()} là {self.floor} đồng/giờ "
                    "khi làm việc trong một giờ và hoàn thành công việc hoặc định mức đã thỏa thuận.")
        return (f"Mức lương {self.amount} đồng/tháng thấp hơn mức tối thiểu vùng {self.region.upper()} là {self.floor} đồng/tháng "
                "khi làm đủ thời giờ bình thường và hoàn thành công việc hoặc định mức đã thỏa thuận.")

    def matches(self, text, data):
        if not isinstance(data, dict) or set(data) != {"quote", "previous"} or data["previous"] != "" or not isinstance(data["quote"], str):
            return False
        quote = norm(data["quote"])
        if self.section:
            return quote in norm(text) and f"{self.amount} đồng/{self.unit}" in quote
        return quote in norm(text) and f"vùng {self.region}," in quote and f"{self.amount} đồng/{self.unit}" in quote


_HOURLY = re.compile(
    r"(?:người lao động|nhân viên|bên b) làm việc tại vùng (iv|iii|ii|i), (?:hưởng|nhận) lương theo giờ\. "
    r"mức lương theo (?:chức danh|công việc) là ([1-9]\d{0,2}(?:\.\d{3}){1,2}) đồng/giờ "
    r"khi làm việc trong một giờ và hoàn thành (?:công việc|định mức lao động) đã thỏa thuận"
)
_HOUR_RULE = re.compile(
    r"(?:điều 4\. áp dụng mức lương tối thiểu )?2\. mức lương tối thiểu giờ là mức lương thấp nhất làm cơ sở "
    r"để thỏa thuận và trả lương đối với người lao động áp dụng hình thức trả lương theo giờ, bảo đảm mức lương theo "
    r"công việc hoặc chức danh của người lao động làm việc trong một giờ và hoàn thành định mức lao động hoặc công việc "
    r"đã thỏa thuận không được thấp hơn mức lương tối thiểu giờ\.?"
)


def _pay_text(text):
    return single_term(text, {"tiền lương", "mức lương", "lương giờ", "thỏa thuận về tiền lương", "tiền lương và phụ cấp"})


_NO_ZONE = re.compile(r"^((?:người lao động|bên b|nhân viên)) ((?:hưởng|nhận) lương theo (giờ|tháng)\. .+)$")


def _unstated(text):
    m = _NO_ZONE.fullmatch(_pay_text(text))
    if m:
        pattern = _HOURLY if m[3] == "giờ" else _MONTHLY
        tail = pattern.pattern.split(", ", 1)[1]
        offer = re.fullmatch(tail, m[2])
        if offer:
            return m[3], offer[1]
    return None


def inferred_unit(text):
    match = _unstated(text)
    return match[0] if match else None


def _verified_area(area):
    if not isinstance(area, dict) or area.get("status") != "table_only":
        return False
    try:
        year = date.fromisoformat(area["as_of"]).year
    except (KeyError, TypeError, ValueError):
        return False
    decree = {2026: "ND293_2025", 2027: "ND399_2026"}.get(year)
    return (
        decree is not None and area.get("ids") == [f"{decree}:art3:cl{i}" for i in range(1, 4)]
        and area.get("region") in ("I", "II", "III", "IV")
        and type(area.get("section")) is int and area["section"] > 0
    )


def area_conflict(pay, area):
    """Keep declared-only checks when no worksite was supplied. Never override a hold."""
    if area is None or area == {"status": "no_site"}:
        return False
    return (
        not _verified_area(area) or area["region"] != pay.region.upper()
        or area["ids"][0] != pay.ids[0] or area.get("hour" if pay.unit == "giờ" else "month") != pay.minimum
    )


def workplace_pay(text, area, ids, catalog):
    fact = _unstated(text)
    if not fact or not _verified_area(area):
        return None
    unit, amount = fact
    hourly = unit == "giờ"
    key = area["ids"][0].split(":")[0] + (":art4:cl2" if hourly else ":art4:cl1")
    required = (*area["ids"], key)
    if any(k not in ids or k not in catalog for k in required):
        return None
    rule = _HOUR_RULE if hourly else _APPLIES
    if not rule.fullmatch(norm(catalog[key].content)):
        return None
    rates = regional_rates(ids, catalog)
    region = area["region"].lower()
    if region not in rates or rates[region][int(hourly)] != area.get("hour" if hourly else "month"):
        return None
    return RegionalPay(required, region, amount, rates[region][int(hourly)], unit, area["section"])


def hourly_target(text):
    return bool(_HOURLY.fullmatch(_pay_text(text)))


def declared_region(text):
    target = _pay_text(text)
    match = _HOURLY.fullmatch(target) or _MONTHLY.fullmatch(target)
    return match[1].upper() if match else None


def explicit_regional_pay(text):
    return declared_region(text) is not None


def monthly_comparison(text, ids, catalog):
    return _comparison(_MONTHLY.fullmatch(_pay_text(text)), ids, catalog, _APPLIES, 0, "tháng")


def hourly_comparison(text, ids, catalog):
    return _comparison(_HOURLY.fullmatch(_pay_text(text)), ids, catalog, _HOUR_RULE, 1, "giờ")


def _comparison(fact, ids, catalog, rule, column, unit):
    if not fact:
        return None
    table_ids = [k for k in ids if k in _TABLES]
    if len(table_ids) != 1:
        return None
    table = table_ids[0]
    applies = table.split(":")[0] + f":art4:cl{column + 1}"
    if applies not in ids or table not in catalog or applies not in catalog:
        return None
    if not rule.fullmatch(norm(catalog[applies].content)):
        return None
    rates = regional_rates(ids, catalog)
    if not rates:
        return None
    return RegionalPay((table, applies), fact[1], fact[2], rates[fact[1]][column], unit)


def regional_rates(ids, catalog):
    """Read one retrieved table in source order. Columns are monthly, then hourly."""
    tables = [key for key in ids if key in _TABLES]
    if len(tables) != 1 or tables[0] not in catalog:
        return {}
    header = "Vùng | Mức lương tối thiểu tháng (Đơn vị: đồng/tháng) | Mức lương tối thiểu giờ (Đơn vị: đồng/giờ)"
    if header not in catalog[tables[0]].content.splitlines():
        return {}
    rows = re.findall(
        r"^Vùng ([IV]+) \| ([1-9]\d{0,2}(?:\.\d{3}){1,3}) \| ([1-9]\d{0,2}(?:\.\d{3}){1,3})$",
        catalog[tables[0]].content, re.MULTILINE,
    )
    if [z for z, _, _ in rows] != ["I", "II", "III", "IV"]:
        return {}
    rates = {z.lower(): (int(m.replace(".", "")), int(h.replace(".", ""))) for z, m, h in rows}
    return rates if all(m > h for m, h in rates.values()) else {}


def wrong_regional_rate(item, effective):
    """A numeric minimum must match both the region and the unit of the cited table."""
    if "WAGE_AMOUNT_COMPONENTS" not in item.risk_labels:
        return False
    claim = norm(item.explanation)
    rates = regional_rates(item.citation_ids, effective)
    for zone, amount, unit in re.findall(
        r"tối thiểu vùng (iv|iii|ii|i)(?:(?: là|:| bằng)? |\s*\(\s*)(\d{1,3}(?:\.\d{3}){1,3}) đồng/(tháng|giờ)\b", claim,
    ):
        if zone not in rates or rates[zone][int(unit == "giờ")] != int(amount.replace(".", "")):
            return True
    return False
