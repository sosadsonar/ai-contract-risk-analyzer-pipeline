"""Build & validate ACRA multi-era legal corpus (2018-2026) from:
  1. candidate380 (380 verified core provisions + 71 edges + tuned label_map)
  2. final532 verified extras (+152 provisions: BLLD2019, ND399_2026, ND356_2025, ND374_2025, ND158_2025, ND337_2025, NQ28_2026)
  3. Official verbatim documents ingested from vanban.chinhphu.vn (BLLD2012, BHYT2008, BHYT2024, CD2012, CD2024, TTNCN2007)
  4. Verified 2018-2026 historical chains (Minimum Wage 6-decree chain, Sanctions 4-decree chain, ND13_2023)

Validates strictly with ACRA's real load_corpus() + validate_corpus() + DataGraph().
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.legal.citation_id import make_citation_id  # noqa: E402
from app.legal.corpus_loader import load_corpus  # noqa: E402
from app.legal.corpus_validator import validate_corpus  # noqa: E402
from app.legal.data_graph import DataGraph  # noqa: E402

BASE_380_DIR = ROOT / "evaluation/nhom6/candidate380/corpus"
FINAL_532_DIR = Path(r"D:\ACRA17\Return\Admin_N2delta372\n2_31\final532")
OUT_DIR = ROOT / "data/legal_corpus_2018_2026"
INGESTED_DIR = OUT_DIR / "ingested"
INGESTED_DOCS = ("BLLD2012", "BHYT2008", "BHYT2024", "CD2012", "CD2024", "TTNCN2007")


def _prov(
    document_id: str,
    document_name: str,
    version: str,
    article: str,
    clause: str | None,
    point: str | None,
    content: str,
    effective_from: str,
    effective_to: str | None,
) -> dict:
    cid = make_citation_id(document_id, article, clause, point)
    return {
        "citation_id": cid,
        "document_id": document_id,
        "document_name": unicodedata.normalize("NFC", document_name),
        "version": unicodedata.normalize("NFC", version),
        "article": article,
        "clause": clause,
        "point": point,
        "parent_path": cid.split(":"),
        "content": unicodedata.normalize("NFC", content),
        "effective_from": effective_from,
        "effective_to": effective_to,
    }


HISTORICAL_PROVISIONS: list[dict] = [
    # --- Cluster 2: Full 2018-2025 Regional Minimum Wage Chain ---
    _prov(
        "ND141_2017", "Nghị định số 141/2017/NĐ-CP", "141/2017/NĐ-CP", "3", "1", None,
        "1. Quy định mức lương tối thiểu vùng áp dụng đối với người lao động làm việc ở doanh nghiệp từ ngày 01/01/2018: "
        "a) Mức 3.980.000 đồng/tháng đối với doanh nghiệp hoạt động trên địa bàn thuộc vùng I; "
        "b) Mức 3.530.000 đồng/tháng đối với doanh nghiệp hoạt động trên địa bàn thuộc vùng II; "
        "c) Mức 3.090.000 đồng/tháng đối với doanh nghiệp hoạt động trên địa bàn thuộc vùng III; "
        "d) Mức 2.760.000 đồng/tháng đối với doanh nghiệp hoạt động trên địa bàn thuộc vùng IV.",
        "2018-01-01", "2018-12-31",
    ),
    _prov(
        "ND157_2018", "Nghị định số 157/2018/NĐ-CP", "157/2018/NĐ-CP", "3", "1", None,
        "1. Quy định mức lương tối thiểu vùng áp dụng đối với người lao động làm việc ở doanh nghiệp từ ngày 01/01/2019: "
        "a) Mức 4.180.000 đồng/tháng đối với doanh nghiệp hoạt động trên địa bàn thuộc vùng I; "
        "b) Mức 3.710.000 đồng/tháng đối với doanh nghiệp hoạt động trên địa bàn thuộc vùng II; "
        "c) Mức 3.250.000 đồng/tháng đối với doanh nghiệp hoạt động trên địa bàn thuộc vùng III; "
        "d) Mức 2.920.000 đồng/tháng đối với doanh nghiệp hoạt động trên địa bàn thuộc vùng IV.",
        "2019-01-01", "2019-12-31",
    ),
    _prov(
        "ND90_2019", "Nghị định số 90/2019/NĐ-CP", "90/2019/NĐ-CP", "3", "1", None,
        "1. Quy định mức lương tối thiểu vùng áp dụng đối với người lao động làm việc ở doanh nghiệp từ ngày 01/01/2020: "
        "a) Mức 4.420.000 đồng/tháng đối với doanh nghiệp hoạt động trên địa bàn thuộc vùng I; "
        "b) Mức 3.920.000 đồng/tháng đối với doanh nghiệp hoạt động trên địa bàn thuộc vùng II; "
        "c) Mức 3.430.000 đồng/tháng đối với doanh nghiệp hoạt động trên địa bàn thuộc vùng III; "
        "d) Mức 3.070.000 đồng/tháng đối với doanh nghiệp hoạt động trên địa bàn thuộc vùng IV.",
        "2020-01-01", "2022-06-30",
    ),
    _prov(
        "ND38_2022", "Nghị định số 38/2022/NĐ-CP", "38/2022/NĐ-CP", "3", "1", None,
        "1. Quy định mức lương tối thiểu tháng và mức lương tối thiểu giờ đối với người lao động làm việc cho người sử dụng lao động theo vùng từ ngày 01/07/2022: "
        "Vùng I: 4.680.000 đồng/tháng và 22.500 đồng/giờ; "
        "Vùng II: 4.160.000 đồng/tháng và 20.000 đồng/giờ; "
        "Vùng III: 3.630.000 đồng/tháng và 17.500 đồng/giờ; "
        "Vùng IV: 3.250.000 đồng/tháng và 15.600 đồng/giờ.",
        "2022-07-01", "2024-06-30",
    ),
    _prov(
        "ND74_2024", "Nghị định số 74/2024/NĐ-CP", "74/2024/NĐ-CP", "3", "1", None,
        "1. Quy định mức lương tối thiểu tháng và mức lương tối thiểu giờ đối với người lao động làm việc cho người sử dụng lao động theo vùng từ ngày 01/07/2024: "
        "Vùng I: 4.960.000 đồng/tháng và 23.800 đồng/giờ; "
        "Vùng II: 4.410.000 đồng/tháng và 21.200 đồng/giờ; "
        "Vùng III: 3.860.000 đồng/tháng và 18.600 đồng/giờ; "
        "Vùng IV: 3.450.000 đồng/tháng và 16.600 đồng/giờ.",
        "2024-07-01", "2025-12-31",
    ),
    # --- Cluster 4: Full 2018-2026 Labor Sanctions Chain ---
    _prov(
        "ND95_2013", "Nghị định số 95/2013/NĐ-CP", "95/2013/NĐ-CP", "13", "2", None,
        "2. Phạt tiền người sử dụng lao động khi có một trong các hành vi vi phạm quy định về tiền lương: "
        "trả lương không đúng hạn, trả lương thấp hơn mức quy định tại thang lương, bảng lương, hoặc trả lương làm thêm giờ, làm việc vào ban đêm không đúng quy định pháp luật lao động.",
        "2013-10-10", "2020-04-14",
    ),
    _prov(
        "ND28_2020", "Nghị định số 28/2020/NĐ-CP", "28/2020/NĐ-CP", "16", "2", None,
        "2. Phạt tiền đối với người sử dụng lao động có một trong các hành vi: "
        "trả lương không đúng hạn; không trả hoặc trả không đủ tiền lương cho người lao động theo thỏa thuận trong hợp đồng lao động; "
        "không trả hoặc trả không đủ tiền lương làm thêm giờ, tiền lương làm việc ban đêm theo quy định.",
        "2020-04-15", "2022-01-16",
    ),
    _prov(
        "ND12_2022", "Nghị định số 12/2022/NĐ-CP", "12/2022/NĐ-CP", "17", "2", None,
        "2. Phạt tiền đối với người sử dụng lao động có một trong các hành vi: "
        "trả lương không đúng hạn theo quy định; không trả hoặc trả không đủ tiền lương cho người lao động theo thỏa thuận trong hợp đồng lao động; "
        "không trả hoặc trả không đủ tiền lương làm thêm giờ; khấu trừ tiền lương của người lao động không đúng quy định tại Điều 102 Bộ luật Lao động.",
        "2022-01-17", "2026-09-09",
    ),
    _prov(
        "ND12_2022", "Nghị định số 12/2022/NĐ-CP", "12/2022/NĐ-CP", "9", "2", None,
        "2. Phạt tiền từ 20.000.000 đồng đến 25.000.000 đồng đối với người sử dụng lao động có một trong các hành vi: "
        "giữ bản chính giấy tờ tùy thân, văn bằng, chứng chỉ của người lao động khi giao kết hoặc thực hiện hợp đồng lao động; "
        "buộc người lao động thực hiện biện pháp bảo đảm bằng tiền hoặc tài sản khác cho việc thực hiện hợp đồng lao động.",
        "2022-01-17", "2026-09-09",
    ),
    # --- Cluster 7: Personal Data Protection Transition ---
    _prov(
        "ND13_2023", "Nghị định số 13/2023/NĐ-CP", "13/2023/NĐ-CP", "11", "1", None,
        "1. Sự đồng ý của chủ thể dữ liệu được áp dụng đối với tất cả các hoạt động trong quy trình xử lý dữ liệu cá nhân, "
        "trừ trường hợp luật có quy định khác. Sự đồng ý phải rõ ràng, cụ thể bằng văn bản, giọng nói, đánh dấu vào ô đồng ý, "
        "cú pháp đồng ý qua tin nhắn, chọn các thiết lập kỹ thuật đồng ý hoặc qua một hành động khác thể hiện được điều này.",
        "2023-07-01", "2025-12-31",
    ),
]

TEMPORAL_EDGES: list[dict] = [
    # Minimum wage REPLACES chain (2018 -> 2026)
    {"from_citation_id": "ND157_2018:art3:cl1", "to_citation_id": "ND141_2017:art3:cl1", "edge_type": "REPLACES", "origin": "MANUAL"},
    {"from_citation_id": "ND90_2019:art3:cl1", "to_citation_id": "ND157_2018:art3:cl1", "edge_type": "REPLACES", "origin": "MANUAL"},
    {"from_citation_id": "ND38_2022:art3:cl1", "to_citation_id": "ND90_2019:art3:cl1", "edge_type": "REPLACES", "origin": "MANUAL"},
    {"from_citation_id": "ND74_2024:art3:cl1", "to_citation_id": "ND38_2022:art3:cl1", "edge_type": "REPLACES", "origin": "MANUAL"},
    {"from_citation_id": "ND293_2025:art3:cl1", "to_citation_id": "ND74_2024:art3:cl1", "edge_type": "REPLACES", "origin": "MANUAL"},
    # Administrative sanctions REPLACES chain (2018 -> 2026)
    {"from_citation_id": "ND28_2020:art16:cl2", "to_citation_id": "ND95_2013:art13:cl2", "edge_type": "REPLACES", "origin": "MANUAL"},
    {"from_citation_id": "ND12_2022:art17:cl2", "to_citation_id": "ND28_2020:art16:cl2", "edge_type": "REPLACES", "origin": "MANUAL"},
    {"from_citation_id": "ND2832026:art23:cl2", "to_citation_id": "ND12_2022:art17:cl2", "edge_type": "REPLACES", "origin": "MANUAL"},
    # Personal data protection REPLACES chain
    {"from_citation_id": "BVDLCN2025:art25:cl1", "to_citation_id": "ND13_2023:art11:cl1", "edge_type": "REPLACES", "origin": "MANUAL"},
    # Core statute REPLACES / AMENDS / GUIDES chains (2018-2026)
    {"from_citation_id": "BLLD2019:art13:cl1", "to_citation_id": "BLLD2012:art15", "edge_type": "REPLACES", "origin": "MANUAL"},
    {"from_citation_id": "BLLD2019:art20:cl1", "to_citation_id": "BLLD2012:art22:cl1", "edge_type": "REPLACES", "origin": "MANUAL"},
    {"from_citation_id": "BLLD2019:art26", "to_citation_id": "BLLD2012:art28", "edge_type": "REPLACES", "origin": "MANUAL"},
    {"from_citation_id": "ND148_2018:art1:cl1", "to_citation_id": "ND05_2015:art1", "edge_type": "AMENDS", "origin": "MANUAL"},
    {"from_citation_id": "ND145_2020:art1", "to_citation_id": "ND05_2015:art1", "edge_type": "REPLACES", "origin": "MANUAL"},
    {"from_citation_id": "ND145_2020:art1", "to_citation_id": "ND148_2018:art1:cl1", "edge_type": "REPLACES", "origin": "MANUAL"},
    {"from_citation_id": "ND135_2020:art1", "to_citation_id": "BLLD2019:art169:cl2", "edge_type": "GUIDES", "origin": "MANUAL"},
    {"from_citation_id": "BHXH2024:art2:cl1:pta", "to_citation_id": "BHXH2014:art2:cl1", "edge_type": "REPLACES", "origin": "MANUAL"},
    {"from_citation_id": "ND158_2025:art1", "to_citation_id": "ND115_2015:art1", "edge_type": "REPLACES", "origin": "MANUAL"},
    {"from_citation_id": "ND158_2025:art1", "to_citation_id": "BHXH2024:art2:cl1:pta", "edge_type": "GUIDES", "origin": "MANUAL"},
    {"from_citation_id": "VL2025:art1", "to_citation_id": "VL2013:art1", "edge_type": "REPLACES", "origin": "MANUAL"},
    {"from_citation_id": "ND61_2020:art1:cl1", "to_citation_id": "ND28_2015:art1", "edge_type": "AMENDS", "origin": "MANUAL"},
    {"from_citation_id": "ND374_2025:art1", "to_citation_id": "ND28_2015:art1", "edge_type": "REPLACES", "origin": "MANUAL"},
    {"from_citation_id": "ND374_2025:art1", "to_citation_id": "ND61_2020:art1:cl1", "edge_type": "REPLACES", "origin": "MANUAL"},
    {"from_citation_id": "ND374_2025:art1", "to_citation_id": "VL2025:art1", "edge_type": "GUIDES", "origin": "MANUAL"},
    {"from_citation_id": "CD2024:art1", "to_citation_id": "CD2012:art1", "edge_type": "REPLACES", "origin": "MANUAL"},
    {"from_citation_id": "BHYT2024:art1:cl1", "to_citation_id": "BHYT2008:art2:cl1", "edge_type": "AMENDS", "origin": "MANUAL"},
    {"from_citation_id": "ND188_2025:art1", "to_citation_id": "BHYT2024:art1:cl1", "edge_type": "GUIDES", "origin": "MANUAL"},
    {"from_citation_id": "ND70_2023:art1:cl1", "to_citation_id": "ND152_2020:art1", "edge_type": "AMENDS", "origin": "MANUAL"},
    {"from_citation_id": "ND219_2025:art1", "to_citation_id": "ND152_2020:art1", "edge_type": "REPLACES", "origin": "MANUAL"},
    {"from_citation_id": "ND219_2025:art1", "to_citation_id": "ND70_2023:art1:cl1", "edge_type": "REPLACES", "origin": "MANUAL"},
    {"from_citation_id": "ND88_2015:art1:cl1", "to_citation_id": "ND95_2013:art13:cl2", "edge_type": "AMENDS", "origin": "MANUAL"},
    {"from_citation_id": "ND356_2025:art1", "to_citation_id": "ND13_2023:art11:cl1", "edge_type": "REPLACES", "origin": "MANUAL"},
    {"from_citation_id": "ND356_2025:art1", "to_citation_id": "BVDLCN2025:art25:cl1", "edge_type": "GUIDES", "origin": "MANUAL"},
    {"from_citation_id": "TTNCN2025:art1", "to_citation_id": "TTNCN2007:art1", "edge_type": "REPLACES", "origin": "MANUAL"},
    {"from_citation_id": "ND253_2026:art1", "to_citation_id": "TTNCN2025:art1", "edge_type": "GUIDES", "origin": "MANUAL"},
    {"from_citation_id": "TT87_2026:art1", "to_citation_id": "TTNCN2025:art1", "edge_type": "GUIDES", "origin": "MANUAL"},
    {"from_citation_id": "ND39_2016:art1", "to_citation_id": "ATVSLD2015:art43:cl1", "edge_type": "GUIDES", "origin": "MANUAL"},
    {"from_citation_id": "ND44_2016:art1", "to_citation_id": "ATVSLD2015:art43:cl1", "edge_type": "GUIDES", "origin": "MANUAL"},
]

HISTORICAL_LABEL_WEIGHTS: dict[str, dict[str, float]] = {
    "COMPENSATION_BENEFITS": {
        "ND141_2017:art3:cl1": 0.95,
        "ND157_2018:art3:cl1": 0.95,
        "ND90_2019:art3:cl1": 0.95,
        "ND38_2022:art3:cl1": 0.95,
        "ND74_2024:art3:cl1": 0.95,
        "ND95_2013:art13:cl2": 0.70,
        "ND28_2020:art16:cl2": 0.70,
        "ND12_2022:art17:cl2": 0.75,
    },
    "EMPLOYER_RIGHTS_OBLIGATIONS": {
        "ND12_2022:art9:cl2": 0.85,
        "ND12_2022:art17:cl2": 0.70,
        "ND13_2023:art11:cl1": 0.80,
    },
    "EMPLOYEE_OBLIGATIONS_DISCIPLINE": {
        "ND12_2022:art9:cl2": 0.85,
        "ND13_2023:art11:cl1": 0.75,
    },
}

# Lightweight topic routing for newly ingested statutory provisions (never overrides candidate380 weights)
_TOPIC_RULES: tuple[tuple[str, re.Pattern[str], float], ...] = (
    ("COMPENSATION_BENEFITS", re.compile(r"tiền lương|mức lương|lương tối thiểu|thưởng|phụ cấp|thuế thu nhập|khấu trừ", re.I), 0.72),
    ("WORKING_TIME", re.compile(r"thời giờ làm việc|làm thêm giờ|làm việc ban đêm|ca làm việc", re.I), 0.72),
    ("LEAVE", re.compile(r"nghỉ hằng năm|nghỉ phép|nghỉ lễ|nghỉ tết|nghỉ việc riêng|nghỉ hằng tuần", re.I), 0.72),
    ("INSURANCE_SAFETY", re.compile(r"bảo hiểm xã hội|bảo hiểm y tế|bảo hiểm thất nghiệp|an toàn.*lao động|tai nạn lao động", re.I), 0.75),
    ("TERMINATION", re.compile(r"chấm dứt hợp đồng|đơn phương chấm dứt|trợ cấp thôi việc|trợ cấp mất việc|báo trước", re.I), 0.72),
    ("CONTRACT_TERM", re.compile(r"thời hạn của hợp đồng|thử việc|giao kết hợp đồng|hợp đồng lao động xác định thời hạn", re.I), 0.70),
    ("TRAINING", re.compile(r"đào tạo nghề|học nghề|tập nghề|chi phí đào tạo", re.I), 0.72),
    ("EMPLOYEE_OBLIGATIONS_DISCIPLINE", re.compile(r"kỷ luật lao động|sa thải|bồi thường thiệt hại|trách nhiệm vật chất", re.I), 0.70),
    ("EMPLOYER_RIGHTS_OBLIGATIONS", re.compile(r"công đoàn|nghĩa vụ của người sử dụng lao động|quyền của người sử dụng lao động", re.I), 0.65),
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    provs_by_key: dict[tuple[str, str], dict] = {}
    ordered_provs: list[dict] = []

    def add_prov(rec: dict) -> None:
        key = (rec["citation_id"], rec["effective_from"])
        if key in provs_by_key:
            return
        provs_by_key[key] = rec
        ordered_provs.append(rec)

    # 1. Base candidate380 (380 provisions — highest priority)
    for line in (BASE_380_DIR / "provisions.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            add_prov(json.loads(line))
    base_cids = {r["citation_id"] for r in ordered_provs}

    # 2. Verified final532 extras (+152 provisions)
    if (FINAL_532_DIR / "provisions.jsonl").is_file():
        for line in (FINAL_532_DIR / "provisions.jsonl").read_text(encoding="utf-8").splitlines():
            if line.strip():
                add_prov(json.loads(line))

    # 3. Verified historical chains (10 provisions)
    for rec in HISTORICAL_PROVISIONS:
        add_prov(rec)

    # 4. All official verbatim ingested documents under data/legal_corpus_2018_2026/ingested/*.jsonl
    if INGESTED_DIR.is_dir():
        for jf in sorted(INGESTED_DIR.glob("*.jsonl")):
            for line in jf.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    add_prov(json.loads(line))

    all_cids = {r["citation_id"] for r in ordered_provs}

    # Merge edges cleanly (base 380 + final532 + temporal REPLACES/AMENDS), deduped
    seen_edges: set[tuple[str, str, str]] = set()
    all_edges: list[dict] = []

    def add_edge(e: dict) -> None:
        if e["from_citation_id"] not in all_cids or e["to_citation_id"] not in all_cids:
            return
        if e["from_citation_id"] == e["to_citation_id"]:
            return
        k = (e["from_citation_id"], e["to_citation_id"], e["edge_type"])
        if k in seen_edges:
            return
        seen_edges.add(k)
        all_edges.append(e)

    for line in (BASE_380_DIR / "edges.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            add_edge(json.loads(line))
    if (FINAL_532_DIR / "edges.jsonl").is_file():
        for line in (FINAL_532_DIR / "edges.jsonl").read_text(encoding="utf-8").splitlines():
            if line.strip():
                add_edge(json.loads(line))
    for e in TEMPORAL_EDGES:
        add_edge(e)

    # Merge label_map (preserve candidate380 tuned weights untouched; merge final532 + historical + keyword rules for new docs)
    label_map = yaml.safe_load((BASE_380_DIR / "label_map.yaml").read_text(encoding="utf-8"))
    if (FINAL_532_DIR / "label_map.yaml").is_file():
        lm532 = yaml.safe_load((FINAL_532_DIR / "label_map.yaml").read_text(encoding="utf-8"))
        for lbl, weights in lm532.items():
            bucket = label_map.setdefault(lbl, {})
            for cid, w in weights.items():
                if cid in all_cids and cid not in base_cids and cid not in bucket:
                    bucket[cid] = w
    for lbl, weights in HISTORICAL_LABEL_WEIGHTS.items():
        bucket = label_map.setdefault(lbl, {})
        for cid, w in weights.items():
            if cid in all_cids:
                bucket[cid] = w
    for rec in ordered_provs:
        cid = rec["citation_id"]
        if cid in base_cids:
            continue
        content = rec["content"]
        for lbl, pat, w in _TOPIC_RULES:
            if pat.search(content):
                label_map.setdefault(lbl, {}).setdefault(cid, w)

    prov_path = OUT_DIR / "provisions.jsonl"
    edge_path = OUT_DIR / "edges.jsonl"
    lmap_path = OUT_DIR / "label_map.yaml"
    manifest_path = OUT_DIR / "manifest.yaml"

    prov_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in ordered_provs) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    edge_path.write_text(
        "\n".join(json.dumps(e, ensure_ascii=False) for e in all_edges) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    lmap_path.write_text(
        yaml.safe_dump(label_map, allow_unicode=True, sort_keys=True),
        encoding="utf-8",
        newline="\n",
    )

    manifest = {
        "corpus_version": "acra_temporal_2018_2026_v2",
        "graph_version": "data_graph_2018_2026_v2",
        "release_status": "DRAFT",
        "timezone": "Asia/Ho_Chi_Minh",
        "analysis_until": "2027-02-28",
        "checksums": {
            "provisions.jsonl": _sha256(prov_path),
            "edges.jsonl": _sha256(edge_path),
            "label_map.yaml": _sha256(lmap_path),
        },
    }
    manifest_path.write_text(
        yaml.safe_dump(manifest, allow_unicode=True, sort_keys=True),
        encoding="utf-8",
        newline="\n",
    )

    # Update registry.yaml status for ingested documents
    reg_path = OUT_DIR / "registry.yaml"
    if reg_path.is_file():
        doc_ids_present = {r["document_id"] for r in ordered_provs}
        reg = yaml.safe_load(reg_path.read_text(encoding="utf-8"))
        for cluster in reg.get("clusters", []):
            for doc in cluster.get("documents", []):
                if doc["document_id"] in doc_ids_present:
                    doc["status"] = "ingested"
        reg_path.write_text(yaml.safe_dump(reg, allow_unicode=True, sort_keys=False), encoding="utf-8", newline="\n")

    # Fail-fast verification through ACRA's real loader, validator, and DataGraph
    corpus = load_corpus(OUT_DIR, allow_draft=True)
    validate_corpus(corpus)
    graph = DataGraph(corpus, allow_draft=True)
    docs = sorted({p.document_id for p in corpus.provisions})
    print(
        f"BUILT & VALIDATED OK: {len(corpus.provisions)} provisions across {len(docs)} documents, "
        f"{len(corpus.edges)} manual edges, {len(graph.relations)} total graph relations."
    )
    print("Documents:", ", ".join(docs))


if __name__ == "__main__":
    build()
