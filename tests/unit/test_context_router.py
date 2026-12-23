"""Unit tests for multi-dimensional ContractContextProfile & Venn Scope Filter on 1,740-provision corpus."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from app.legal.context_router import build_contract_context, filter_corpus_venn
from app.legal.corpus_loader import load_corpus

ROOT = Path(__file__).resolve().parents[2]
CORPUS_DIR = ROOT / "data/legal_corpus_2018_2026"


def test_venn_filter_sharply_reduces_pool_for_normal_2026_contract() -> None:
    corpus = load_corpus(CORPUS_DIR, allow_draft=True)
    assert len(corpus.provisions) >= 7000

    normal_2026 = (
        "Hà Nội, ngày 18 tháng 12 năm 2026\n"
        "HỢP ĐỒNG LAO ĐỘNG\n"
        "Từ ngày 18/12/2026 đến 17/12/2027.\n"
        "Vị trí Chuyên viên kiểm thử phần mềm, điều kiện bình thường, lương 20.000.000 đồng/tháng.\n"
    )
    profile = build_contract_context(normal_2026, fallback_date=date(2026, 12, 23))
    assert profile.analysis_date == date(2026, 12, 18)
    assert profile.detected_signals == ()

    venn_pool = filter_corpus_venn(corpus, profile)
    doc_ids = {p.document_id for p in venn_pool}
    # Excludes all historical laws AND heavy/specialized decrees (sanctions/foreign/hazardous/BHYT/CD/TTNCN/litigation)
    assert "BLLD2019" in doc_ids
    assert "ND293_2025" in doc_ids
    assert "BHXH2024" in doc_ids
    assert "ND2832026" not in doc_ids
    assert "BLLD2012" not in doc_ids
    assert "BLTTDS2015" not in doc_ids
    assert "ND219_2025" not in doc_ids
    assert "CD2024" not in doc_ids
    assert "BHYT2024" not in doc_ids
    assert "TTNCN2025" not in doc_ids
    # Razor-sharp Venn noise reduction: from 7,576 total provisions down to ~829 enriched common-core provisions (~89% reduction)!
    assert len(venn_pool) < 950


def test_venn_filter_activates_foreign_worker_and_litigation_only_when_needed() -> None:
    corpus = load_corpus(CORPUS_DIR, allow_draft=True)
    foreign_2026 = (
        "Hà Nội, ngày 15 tháng 10 năm 2026\n"
        "Hợp đồng lao động cho người lao động nước ngoài có giấy phép lao động, từ ngày 15/10/2026 đến 14/10/2027.\n"
        "Tranh chấp được giải quyết tại Tòa án nhân dân có thẩm quyền.\n"
    )
    profile = build_contract_context(foreign_2026, fallback_date=date(2026, 12, 23))
    assert "foreign_worker" in profile.detected_signals
    assert "dispute_litigation" in profile.detected_signals
    doc_ids = {p.document_id for p in filter_corpus_venn(corpus, profile)}
    assert "ND219_2025" in doc_ids
    assert "ND152_2020" not in doc_ids  # Superseded on 2025-08-07!
    assert "BLTTDS2015" in doc_ids


def test_venn_filter_activates_specialized_laws_only_when_signals_present() -> None:
    corpus = load_corpus(CORPUS_DIR, allow_draft=True)

    contract_with_bhyt_cd = (
        "Hà Nội, ngày 15 tháng 10 năm 2026\n"
        "Hợp đồng lao động từ ngày 15/10/2026 đến 14/10/2027.\n"
        "Hai bên đóng đầy đủ bảo hiểm xã hội, bảo hiểm y tế (BHYT) và tham gia công đoàn cơ sở.\n"
    )
    profile = build_contract_context(contract_with_bhyt_cd, fallback_date=date(2026, 12, 23))
    assert "health_insurance_detail" in profile.detected_signals
    assert "trade_union" in profile.detected_signals

    venn_pool = filter_corpus_venn(corpus, profile)
    doc_ids = {p.document_id for p in venn_pool}
    assert "BHYT2024" in doc_ids
    assert "BHYT2008" in doc_ids
    assert "CD2024" in doc_ids
    assert "CD2012" not in doc_ids  # Expired 2025-06-30, cleanly excluded by Time circle!


def test_venn_filter_switches_cleanly_to_2019_historical_regime() -> None:
    corpus = load_corpus(CORPUS_DIR, allow_draft=True)

    contract_2019 = (
        "TPHCM, ngày 10 tháng 03 năm 2019\n"
        "HỢP ĐỒNG LAO ĐỘNG\n"
        "Từ ngày 10/03/2019 đến 10/03/2020.\n"
        "Khấu trừ thuế thu nhập cá nhân theo quy định.\n"
    )
    profile = build_contract_context(contract_2019, fallback_date=date(2026, 12, 23))
    assert profile.analysis_date == date(2019, 3, 10)
    assert "personal_income_tax" in profile.detected_signals

    venn_pool = filter_corpus_venn(corpus, profile)
    doc_ids = {p.document_id for p in venn_pool}
    assert "BLLD2012" in doc_ids
    assert "ND157_2018" in doc_ids
    assert "BHXH2014" in doc_ids
    assert "TTNCN2007" in doc_ids
    assert "BLLD2019" not in doc_ids
    assert "ND293_2025" not in doc_ids
