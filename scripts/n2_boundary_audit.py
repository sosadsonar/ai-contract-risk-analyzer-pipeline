"""Compare annotation conventions, without changing scoring or emitting contract text."""

import json
import re
from collections import Counter, defaultdict

_PREFIX = re.compile(r"^(?:[-+–•]|[a-zđ]\))[ \t]+(?=\S)", re.I)


def _markers(text, intervals):
    end = 0
    for a, b in intervals:
        if not end <= a < b <= len(text):
            raise ValueError("Invalid intervals")
        end = b

    def owner(offset):
        return next((i for i, (a, b) in enumerate(intervals) if a <= offset < b), None)

    lines = defaultdict(list)
    pos = 0
    for line in text.splitlines(keepends=True):
        key = line.strip()
        match = _PREFIX.match(key)
        if match:
            start = pos + len(line) - len(line.lstrip())
            prefix = owner(start)
            content = owner(start + match.end())
            lines[key].append(None if None in (prefix, content) else prefix != content)
        pos += len(line)
    return {k: v[0] for k, v in lines.items() if len(v) == 1}


def compare_lists(left, left_spans, right, right_spans):
    """Pairs require an exact unique trimmed line within the same source family."""
    first, second = _markers(left, left_spans), _markers(right, right_spans)
    shared = first.keys() & second.keys()
    pairs = [(first[k], second[k]) for k in shared if None not in (first[k], second[k])]
    return dict(shared_unique=len(shared), comparable=len(pairs),
                left_separate=sum(a for a, b in pairs), right_separate=sum(b for a, b in pairs),
                different=sum(a != b for a, b in pairs))


def run():
    from scripts import a07_dev as dev

    digest = dev.verify()
    base = dev.PACKAGE / "data/intake/restricted"

    def load(doc, folder, ext, labels):
        gold = dev.m._json(base / labels / f"{doc}.gold_segmentation.json")
        text = dev.m._source(base / folder / f"{doc}.{ext}", gold["source_sha256"])
        return text, [(r["start_char"], r["end_char"]) for r in gold["segments"]]

    totals = Counter()
    for doc in dev.m._source_clusters(base):
        d1 = load(doc, "D1_m1_runtime_predictions_v01", "canonical_nfc.txt", "D1_m1_gold_v01")
        d2 = load(doc, "D2_candidate_v02", "d2_candidate.txt", "D2_segmentation_gold_v02")
        totals.update(compare_lists(*d1, *d2))
        totals["documents"] += 1
    if not totals["comparable"]:
        raise ValueError("No comparable list lines")
    return dict(package_sha256=digest, left="D1", right="D2", counts=totals)


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
