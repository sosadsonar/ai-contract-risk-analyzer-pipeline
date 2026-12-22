"""Two search topics in one masked clause. Use fabricated candidates, never benchmark IDs."""
from dataclasses import dataclass
from types import SimpleNamespace

import pytest
from app.ai.schedule_query import include_schedule, schedule_topic

MIX = "Thời gian làm việc và tăng ca theo yêu cầu hoạt động của tổ sản xuất."


@dataclass(frozen=True)
class Hit:
    citation_id: str
    content: str
    rank: int
    version: str = "demo"


SCHEDULE = Hit("context", "g) Thời giờ làm việc, thời giờ nghỉ ngơi;", 1)
POOL = tuple(Hit(f"ref{i}", "Giờ làm thêm và giới hạn" if i != 6 else "Biên bản giao nhận vật tư", i) for i in range(1, 9))


@pytest.mark.parametrize("text", [
    MIX, "2.4. Thời giờ làm việc, làm thêm giờ do quản lý bố trí.",
    "Thời gian làm việc, tăng ca được sắp xếp theo từng giai đoạn.",
])
def test_mixed_schedule_with_overtime(text):
    assert schedule_topic(text, ["WORKING_TIME"])


@pytest.mark.parametrize("text", [
    "Thời gian làm việc được thông báo trước.", "Tăng ca theo quy định.",
    "Tiền lương trong thời gian làm việc và tăng ca theo yêu cầu.",
    "Thời gian làm việc và tăng ca từ 23h đến 02h.",
    "Thời gian làm việc và tăng ca. Nếu không đồng ý thì bị phạt.",
    "Thời gian làm việc đã hết. Bên B bắt buộc tăng ca.",
    "Thời gian làm việc và tăng ca phải có sự đồng ý của người lao động.",
    "Thời gian làm việc và tăng ca khi chấm dứt hợp đồng.",
])
def test_keep_primary_topic(text):
    assert not schedule_topic(text, ["WORKING_TIME"])


@pytest.mark.parametrize("labels", [[], ["OTHER"], ["LEAVE"], ["WORKING_TIME", "TERMINATION"]])
def test_do_not_override_specialized_classification(labels):
    assert not schedule_topic(MIX, labels)


def test_include_only_a_retrieved_active_topic_and_keep_the_highest_four():
    new = include_schedule(POOL, SCHEDULE, {"context": SCHEDULE})
    assert [x.citation_id for x in new] == ["ref1", "ref2", "ref3", "ref4", "context", "ref5", "ref7", "ref8"]
    assert [x.rank for x in new] == list(range(1, 9))
    assert include_schedule(new, SCHEDULE, {"context": SCHEDULE}) == new
    assert include_schedule(POOL, SCHEDULE, {}) == POOL
    assert include_schedule(POOL, None, {}) == POOL
    assert include_schedule(POOL, SCHEDULE, {"context": Hit("context", SCHEDULE.content, 1, "old")}) == POOL
    wrong = Hit("new", "Trợ cấp thôi việc.", 1)
    assert include_schedule(POOL, wrong, {"new": wrong}) == POOL
    assert include_schedule(POOL, SCHEDULE, {"context": SimpleNamespace(version="demo", content="Different")}) == POOL


def test_no_capacity_without_displacing_working_time():
    full = tuple(Hit(f"id{i}", "Thời giờ nghỉ ngơi, ca làm việc", i) for i in range(1, 9))
    assert include_schedule(full, SCHEDULE, {"context": SCHEDULE}) == full
    assert include_schedule(POOL[:4], SCHEDULE, {"context": SCHEDULE}) == POOL[:4]


def test_sector_specific_delegation_is_not_a_general_hours_limit():
    special = "Các bộ quy định cụ thể thời giờ làm việc đối với công việc có tính chất đặc biệt."
    work = tuple(Hit(f"id{i}", "Giờ làm thêm trong ngày", i) for i in range(1, 9))
    pool = (*work[:6], Hit("sector", special, 7), work[-1])
    merged = include_schedule(pool, SCHEDULE, {"context": SCHEDULE})
    assert [x.citation_id for x in merged] == ["id1", "id2", "id3", "id4", "context", "id5", "id6", "id8"]
    assert not schedule_topic(MIX + " Đây là công việc có tính chất đặc biệt.", ["WORKING_TIME"])
    assert not schedule_topic(MIX + " Áp dụng cho lao động làm việc ngoài khơi.", ["WORKING_TIME"])
