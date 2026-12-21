import pytest
from rank_transitions import identify, possibilities

D2 = (30, [24, 24], [24, 25], [[1, 1], [1, 0]])
D1 = (14, [7, 8], [6, 7], [[0, 1], [0, 1]])


def test_runtime_d2_unique_transition():
    assert possibilities(*D2) == [[[23, 1, 0], [0, 0, 0], [1, 0, 5]]]


def test_d1_ambiguous():
    rows = possibilities(*D1)
    assert len(rows) == 2 and {x[0][2] for x in rows} == {0, 1}


def test_invalid_counts():
    with pytest.raises(ValueError):
        possibilities(30, [24, 24], [24, 25], [[1, 0], [1, 0]])


def test_check_paired_ranks():
    params = (3, [1, 2], [1, 2], [[1, 1], [0, 0]])
    rows = {"1.1": [1, 8], "1.2": [6, 2], "1.3": [None, None]}
    assert identify(rows, params) == {"lost5": ["1.1"], "lost8": [], "saved5": ["1.2"], "saved8": []}
    for change in [{"1.2": [0, 2]}, {"1.1": [1, 9]}, {"1.1": [True, 8]}, {"1.3": [1, 1]}, {"raw text": [1, 2]}]:
        with pytest.raises(ValueError):
            identify({**rows, **change}, params)


@pytest.mark.parametrize("key", ["1.0", "1.01", "1.999", "2.2"])
def test_invalid_roster(key):
    with pytest.raises(ValueError):
        identify({key: [1, 1]}, (1, [1, 1], [1, 1], [[0, 0], [0, 0]]))


def test_rank_file_must_not_silently_drop_cases_or_fields(tmp_path):
    from rank_transitions import load_pairs

    path = tmp_path / "paired.json"
    for payload in [
        '{"D1":{"1.1":[2,1],"1.1":[6,null]}}',
        '{"D2":{},"D2":{"1.1":[7,6]}}',
        '{"D1":{"1.1":[3,2]},"query":"do not ingest"}',
        '{"D1":null}',
        "{}",
        "[]",
    ]:
        path.write_text(payload, encoding="utf8")
        with pytest.raises(ValueError):
            load_pairs(path)
    path.write_text('{"D1_runtime":{"1.1":[4,null]}}', encoding="utf-8-sig")
    assert load_pairs(path) == {"D1_runtime": {"1.1": [4, None]}}
