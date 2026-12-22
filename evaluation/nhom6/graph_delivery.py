"""Check the private MS-C delivery in memory. Only counts leave the process."""

import argparse
import hashlib
import json
from pathlib import Path

from export_dev_pairs import checked_pool, decode, require
from rank_transitions import GROUPS, identify

ROW = {"dataset", "case_id", "v2_graph_on_rank", "v3_graph_on_rank"}
DETAIL = ROW | {"gold_citation_id", "V2", "V3"}


def _bucket(rank):
    # Ordered bucket, never report this as an observed rank.
    require(rank is None or type(rank) is int and 1 <= rank <= 8)
    return 9 if rank is None else rank


def _positions(version, target):
    require(isinstance(version, dict) and set(version) == {"graph_off", "graph_on"})
    result = []
    for name in ("graph_off", "graph_on"):
        ids = checked_pool(version[name])
        require(len(ids) == 8 and all(x == x.strip() for x in ids))
        result.append(ids.index(target) + 1 if target in ids else None)
    return result


def summarize(delivery, metrics):
    require(isinstance(delivery, dict) and set(delivery) == {"graph_on_ranks", "regressions"})
    require(metrics["columns"][-2:] == ["C V2", "C V3"])
    ranks, details = delivery["graph_on_ranks"], delivery["regressions"]
    require(isinstance(ranks, list) and isinstance(details, list))
    pairs = {g: {} for g in GROUPS}
    drops = []
    for row in ranks:
        require(isinstance(row, dict) and set(row) == ROW)
        group, key = row["dataset"], row["case_id"]
        require(group in GROUPS and isinstance(key, str) and key not in pairs[group])
        a, b = row["v2_graph_on_rank"], row["v3_graph_on_rank"]
        if _bucket(a) < _bucket(b):
            drops.append(row)
        pairs[group][key] = [a, b]
    require(len(drops) == len(details))
    for group in ("D1", "D2"):
        require(pairs[group].keys() == pairs[group + "_runtime"].keys())

    result = {}
    for group, rows in pairs.items():
        ref = metrics["counts_at5_at8"][group]
        require(rows)
        params = ref["n"], *ref["values"][-2:], metrics["gained_lost_at5_at8"][group]
        transitions = identify(rows, params)
        result[group] = dict(
            n=len(rows),
            improved=sum(_bucket(a) > _bucket(b) for a, b in rows.values()),
            declined=sum(_bucket(a) < _bucket(b) for a, b in rows.values()),
            stable_in_top8=sum(a == b and a is not None for a, b in rows.values()),
            both_out=sum(a is None and b is None for a, b in rows.values()),
            already_lower_off=0, lost8_off=0, worse_after_graph_v3=0,
            **{name: len(keys) for name, keys in transitions.items()},
        )

    targets = {}
    for row, detail in zip(drops, details):
        require(isinstance(detail, dict) and set(detail) == DETAIL)
        require(all(row[k] == detail[k] and type(row[k]) is type(detail[k]) for k in ROW))
        group = row["dataset"]
        target = detail["gold_citation_id"]
        require(isinstance(target, str) and target and target == target.strip())
        key = (group.removesuffix("_runtime"), row["case_id"])
        require(targets.setdefault(key, target) == target)
        old_off, old_on = _positions(detail["V2"], target)
        new_off, new_on = _positions(detail["V3"], target)
        require([old_on, new_on] == pairs[group][row["case_id"]])
        result[group]["already_lower_off"] += int(_bucket(old_off) < _bucket(new_off))
        result[group]["lost8_off"] += int(old_off is not None and new_off is None)
        result[group]["worse_after_graph_v3"] += int(_bucket(new_off) < _bucket(new_on))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("delivery", type=Path)
    parser.add_argument("metrics", type=Path)
    args = parser.parse_args()
    try:
        raw = args.metrics.read_bytes()
        require(hashlib.sha256(raw).hexdigest() == "408d203da19904267e3136d8328dcb232692ded2337d44bd09f3b973c896fd2b")
        result = summarize(decode(args.delivery.read_bytes()), decode(raw))
    except (ValueError, OSError, KeyError, TypeError, IndexError, AttributeError):
        parser.error("Unexpected delivery or reference. Check ranks, targets, order and benchmark totals locally.")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
