from datetime import datetime

import pytest
from app.core.enums import Role
from app.session.store import InMemorySessionStore


@pytest.mark.parametrize(("instant", "day"), [
    ("2026-12-31T16:59:59+00:00", "2026-12-31"),
    ("2026-12-31T17:00:00+00:00", "2027-01-01"),
    ("2027-01-01T00:01:00+09:00", "2026-12-31"),
])
def test_legal_day_follows_corpus_zone_without_changing_session_clock(instant, day):
    store = InMemorySessionStore()
    moment = datetime.fromisoformat(instant)
    session = store.create(Role.EMPLOYEE, moment)
    assert session.created_at == moment == session.last_activity_at
    store.touch(session.session_id, datetime.fromisoformat("2027-01-02T00:05:00+00:00"))
    assert session.analysis_date == day
