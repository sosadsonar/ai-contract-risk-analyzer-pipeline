"""Infer possible V2→V3 rank movements. No query, annotation, model or raw contract required."""

import json
import re
import sys
from pathlib import Path


def possibilities(n, before, after, changes):
    """Rows = V2, columns = V3, buckets 1–5, 6–8 and absent."""
    a, b = before
    c, d = after
    (save5, lost5), (save8, lost8) = changes
    if not (0 <= a <= b <= n and 0 <= c <= d <= n and a + save5 - lost5 == c and b + save8 - lost8 == d):
        raise ValueError("inconsistent hit totals")
    variants = []
    for deep_loss in range(min(lost5, lost8) + 1):
        for deep_gain in range(min(save5, save8) + 1):
            mid_loss = lost8 - deep_loss
            mid_gain = save5 - deep_gain
            matrix = [
                [a - lost5, lost5 - deep_loss, deep_loss],
                [mid_gain, b - a - mid_gain - mid_loss, mid_loss],
                [deep_gain, save8 - deep_gain, n - b - save8],
            ]
            if min(map(min, matrix)) >= 0:
                variants.append(matrix)
    if not variants:
        raise ValueError("no feasible transition")
    return variants


def identify(rows, params):
    """Accept only anonymous Dev case IDs and two ranks. Check numbering and totals, not case identity."""
    if len(rows) != params[0]:
        raise ValueError("wrong case count")
    if params[0] == 30 and set(rows) != {f"{doc}.{i}" for doc, n in enumerate((8, 8, 7, 7), 1) for i in range(1, n + 1)}:
        raise ValueError("unexpected D2 case keys")
    buckets = [[0] * 3 for _ in range(3)]
    result = {"lost5": [], "saved5": [], "lost8": [], "saved8": []}
    for key, pair in sorted(rows.items()):
        if not re.fullmatch(r"[1-4]\.[1-9][0-9]?", key) or not isinstance(pair, list) or len(pair) != 2:
            raise ValueError("expected anonymous case and two ranks")
        doc, index = key.split(".")
        if int(index) > len(rows) or (int(index) > 1 and f"{doc}.{int(index) - 1}" not in rows):
            raise ValueError("case numbering has gaps")
        if any(v is not None and (type(v) is not int or not 1 <= v <= 8) for v in pair):
            raise ValueError("outside Top 8 must be null")
        old, new = [2 if v is None else int(v > 5) for v in pair]
        buckets[old][new] += 1
        for idx, k in enumerate(["5", "8"]):
            if old <= idx < new:
                result["lost" + k].append(key)
            if new <= idx < old:
                result["saved" + k].append(key)
    if buckets not in possibilities(*params):
        raise ValueError("rank transitions differ from benchmark")
    return result


GROUPS = ("D1", "D1_runtime", "D2", "D2_runtime")


def load_pairs(path):
    """Accept partial group deliveries. Never collapse duplicate cases or ignore unknown groups."""
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate rank group or case identifier")
            result[key] = value
        return result

    data = json.loads(path.read_text("utf-8-sig"), object_pairs_hook=unique)
    if not isinstance(data, dict) or not data or set(data).difference(GROUPS):
        raise ValueError("expected one or more anonymous rank groups")
    if any(not isinstance(rows, dict) or not rows for rows in data.values()):
        raise ValueError("expected a non-empty case mapping for each provided group")
    return data


if __name__ == "__main__":
    source = json.loads(Path(sys.argv[1]).read_text("utf-8-sig"))
    ranks = load_pairs(Path(sys.argv[2])) if len(sys.argv) > 2 else None
    if source["columns"][-2:] != ["C V2", "C V3"]:
        raise ValueError("expected V2 and V3 in order")
    report = {}
    for group in GROUPS:
        row = source["counts_at5_at8"][group]
        params = (row["n"], *row["values"][-2:], source["gained_lost_at5_at8"][group])
        report[group] = dict(matrices=possibilities(*params), cases=identify(ranks[group], params) if ranks is not None and group in ranks else None)
    print(json.dumps(report))
