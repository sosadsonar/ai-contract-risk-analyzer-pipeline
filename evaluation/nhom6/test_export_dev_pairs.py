import json

import pytest


def sample():
    a = {"rank": 1, "ids":["law1","law2"], "fallback":None}
    b = {"rank": None, "ids":["law2"], "fallback":None}
    first = {"rows":{"D1":{"1.1":[a,a], "1.2":[b,b]}, "IGNORED":{"private":"secret"}}}
    stats = {"hits":1,"saved":["1.2"],"lost":["1.1"]}
    check = {"n":2,"rank_changes":["1.1","1.2"],"5":stats.copy(),"8":stats.copy()}
    second = {"rows":{"D1":{"1.1":[[],["law2"]], "1.2":[[],["law1"]]}}, "quality":{"D1":[{},check]}}
    return first, second, (2,[1,1],[1,1],[[1,1],[1,1]])


def test_outputs_anonymous_ranks_only():
    from export_dev_pairs import extract
    before, after, counts = sample()
    result = extract(before,after,"D1",counts,{"1.2":1})
    assert result == {"1.1":[1,None],"1.2":[None,1]}
    assert "law" not in json.dumps(result)


@pytest.mark.parametrize("issue", ["missing","fallback","wrong","extra","badpool","drift","bool"])
def test_reject_drift_or_guessing(issue):
    from export_dev_pairs import extract
    before, after, counts = sample()
    manual = {"1.2":1}
    if issue=="missing":
        manual = {}
    if issue=="extra":
        manual["1.1"]=1
    if issue=="wrong":
        manual["1.2"]=3
    if issue=="fallback":
        before["rows"]["D1"]["1.1"][1]["fallback"]="GRAPH_ERROR"
    if issue=="bool":
        manual["1.2"]=True
    if issue=="badpool":
        after["rows"]["D1"]["1.2"][1]=["x","x"]
    if issue=="drift":
        after["quality"]["D1"][1]["5"]["lost"]=[]
    with pytest.raises(ValueError):
        extract(before, after, "D1", counts, manual)


def test_duplicate_keys_are_not_collapsed():
    from export_dev_pairs import decode
    with pytest.raises(ValueError):
        decode(b'{"1.1": 1, "1.1": 2}')
