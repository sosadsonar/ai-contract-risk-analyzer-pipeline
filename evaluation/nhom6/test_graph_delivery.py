"""Fabricated case keys and pools only. No protected benchmark artefacts."""

from copy import deepcopy

import pytest
from graph_delivery import summarize
from rank_transitions import GROUPS


def fixture():
    # Two anonymous examples per group. Keep the target 4th before, 6th after.
    fixture = {"graph_on_ranks": [], "regressions": []}
    metrics = {"columns": ["C V2", "C V3"], "counts_at5_at8": {}, "gained_lost_at5_at8": {}}
    ids = [f"private_id_{i}" for i in range(8)]
    moved = [ids[i] for i in (0, 1, 2, 4, 5, 3, 6, 7)]
    for g in GROUPS:
        metrics["counts_at5_at8"][g] = {"n": 2, "values": [[1, 1], [1, 2]]}
        metrics["gained_lost_at5_at8"][g] = [[1, 1], [1, 0]]
        row = dict(dataset=g, case_id="1.1", v2_graph_on_rank=4, v3_graph_on_rank=6)
        fixture["graph_on_ranks"].extend([row, dict(dataset=g, case_id="1.2", v2_graph_on_rank=None, v3_graph_on_rank=2)])
        fixture["regressions"].append(dict(
            row, gold_citation_id=ids[3],
            V2=dict(graph_off=ids.copy(), graph_on=ids.copy()),
            V3=dict(graph_off=ids.copy(), graph_on=moved.copy()),
        ))
    return fixture, metrics


def test_machine_summary_preserves_slices_without_ids():
    sample, ref = fixture()
    before = deepcopy(sample)
    stats = summarize(sample, ref)
    assert sample == before
    assert "private_id" not in str(stats) and "1.1" not in str(stats)
    for g in GROUPS:
        assert stats[g] == dict(n=2, improved=1, declined=1, both_out=0, stable_in_top8=0,
                                saved5=1, lost5=1, saved8=1, lost8=0,
                                already_lower_off=0, lost8_off=0, worse_after_graph_v3=1)


def test_off_loss_is_a_subset_of_declines_even_when_graph_restores_target():
    sample, ref = fixture()
    row = sample["regressions"][0]
    row["V3"]["graph_off"][3] = "other"
    stats = summarize(sample, ref)[row["dataset"]]
    assert stats["declined"] == stats["already_lower_off"] == stats["lost8_off"] == 1
    assert stats["worse_after_graph_v3"] == 0


@pytest.mark.parametrize("problem", [
    "duplicate", "missing_detail", "wrong_rank", "out_of_order", "extra", "case_omitted", "wrong_target",
    "false_decline", "duplicate_pool", "invalid_rank", "ragged", "group_drift", "wrong_counts", "raw",
])
def test_invalid_handoff_rejected(problem):
    s, ref = fixture()
    detail, ranks = s["regressions"], s["graph_on_ranks"]
    row = detail[0]
    if problem == "duplicate":
        ranks.append(ranks[0])
    elif problem == "missing_detail":
        detail.pop()
    elif problem == "wrong_rank":
        row["V3"]["graph_on"].reverse()
    elif problem == "out_of_order":
        detail.reverse()
    elif problem == "extra":
        detail.append(row)
    elif problem == "case_omitted":
        ranks.pop()
    elif problem == "wrong_target":
        row["gold_citation_id"] = "not_present"
    elif problem == "false_decline":
        detail.append(ranks[1])
    elif problem == "duplicate_pool":
        row["V2"]["graph_off"][0] = row["V2"]["graph_off"][1]
    elif problem == "invalid_rank":
        ranks[0]["v2_graph_on_rank"] = True
    elif problem == "ragged":
        row["V2"]["graph_off"].pop()
    elif problem == "group_drift":
        ranks[1]["case_id"] = "2.1"
    elif problem == "wrong_counts":
        ref["counts_at5_at8"]["D1"]["n"] = 3
    elif problem == "raw":
        row["contract"] = "private content"
    with pytest.raises(ValueError):
        summarize(s, ref)
