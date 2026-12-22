from types import SimpleNamespace

import pytest
from app.legal.topic_candidates import focus_topics


@pytest.mark.parametrize("text,key", [
    ("Xét thưởng theo kết quả", "BLLD2019:art104:cl1"),
    ("Giờ làm việc bình thường", "BLLD2019:art105:cl1"),
    ("Nghỉ phép năm", "BLLD2019:art113:cl1:pta"),
    ("Hợp đồng xác định thời hạn", "BLLD2019:art20:cl1:ptb"),
    ("Xử lý dữ liệu cá nhân", "BVDLCN2025:art25:cl2"),
])
def test_topic_only_adds_active_sources(text, key):
    pool = tuple(SimpleNamespace(citation_id=str(i)) for i in range(8))
    active = {key: SimpleNamespace(citation_id=key)}
    assert focus_topics(pool, "Chấm công bằng thẻ.", active) == pool
    assert focus_topics(pool, text, {}) == pool
    results = focus_topics(pool, text, active)
    assert results[:3] == pool[:3] and results[3] == active[key]
    assert len(results) == len({p.citation_id for p in results}) == 8
    assert focus_topics(results, text, active) == results
    assert focus_topics(pool[:3], text, active) == pool[:3]
