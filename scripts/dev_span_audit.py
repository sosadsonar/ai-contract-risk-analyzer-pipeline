"""Aggregate M1 on the pinned A10 Dev input only. Keep every reference, including separators."""

import argparse
import json
import re

from ai_pipeline.evaluation.metrics.segmentation import CharacterSpan, evaluate_segmentation


def _rows(positions, length):
    previous = 0
    for start, end in positions:
        if not (type(start) is type(end) is int and previous <= start < end <= length):
            raise ValueError("nonmonotonic, overlapping or invalid span")
        previous = end
        yield CharacterSpan(start, end)


def reference_slices(text, positions, references, matched):
    """Classify adjudicated D1 rows after scoring. No text or reference IDs leave this function."""
    rows = list(_rows(positions, len(text)))
    if len(rows) != len(references):
        raise ValueError("incomplete D1 references")
    result = {}
    for i, (row, ref) in enumerate(zip(rows, references, strict=True)):
        label = isinstance(ref, str) and re.fullmatch(r".+_(CONTEXT_\d+|C\d+[A-Z]?)", ref)
        if not label:
            raise ValueError("unknown D1 reference format")
        group = "context" if label[1].startswith("CONTEXT_") else "clause"
        part = text[row.start:row.end].strip()
        kind = "text" if any(c.isalnum() for c in part) else "marker" if part in {"-", "–", "+", "•"} else "other"
        counts = result.setdefault(f"{group}_{kind}", {"gold": 0, "fn": 0})
        counts["gold"] += 1
        counts["fn"] += int(i not in matched)
    return result


def summarize(documents, *, with_references=False):
    tp = fp = fn = separators = missed = count = 0
    slices = {}
    for document in documents:
        if with_references:
            canonical, reference, predicted, refs = document
        else:
            canonical, reference, predicted = document
        gold = list(_rows(reference, len(canonical)))
        result = evaluate_segmentation(gold, _rows(predicted, len(canonical)), iou_threshold=0.80)
        matched = {m.gold_index for m in result.matches}
        if with_references:
            positions = [(r.start, r.end) for r in gold]
            for name, counts in reference_slices(canonical, positions, refs, matched).items():
                bucket = slices.setdefault(name, {"gold": 0, "fn": 0})
                for key, value in counts.items():
                    bucket[key] += value
        for i, span in enumerate(gold):
            if not any(c.isalnum() for c in canonical[span.start:span.end]):
                separators += 1
                missed += i not in matched
        count += 1
        tp += result.tp
        fp += result.fp
        fn += result.fn
    if not count:
        raise ValueError("empty Dev set")
    return dict(documents=count, tp=tp, fp=fp, fn=fn, gold=tp + fn, predicted=tp + fp, iou=0.80,
                f1=2 * tp / (2 * tp + fp + fn), fnr=fn / (tp + fn), no_alnum=separators, no_alnum_fn=missed,
                **({"reference_slices": slices} if with_references else {}))


def run(*, d1_only=False, letter_restarts=False):
    from app.privacy.masker import PII_MASKING_VERSION, mask

    from scripts import a07_dev as dev

    digest = dev.verify()
    base = dev.PACKAGE / "data/intake/restricted"
    families = dev.m._source_clusters(base)
    versions = set()

    def load(folder, extension, reference, *, include_refs=False):
        for doc in families:
            gold = dev.m._json(base / reference / f"{doc}.gold_segmentation.json")
            text = dev.m._source(base / folder / f"{doc}.{extension}", gold["source_sha256"])
            masked = mask(text, preserve_notice_duration=True)
            prediction = dev.segment(text, masked.masked_text, masked.pii_spans, enable_plus_lists=True,
                                     enable_blank_line_paragraphs=True, enable_irregular_numbers=True,
                                     enable_letter_restarts=letter_restarts)
            versions.add(prediction.segmentation_version)
            row = (text, [(r["start_char"], r["end_char"]) for r in gold["segments"]],
                   [(c.start_char, c.end_char) for c in prediction.clauses])

            yield (*row, [r["gold_clause_ref"] for r in gold["segments"]]) if include_refs else row

    d1 = summarize(load("D1_m1_runtime_predictions_v01", "canonical_nfc.txt", "D1_m1_gold_v01",
                        include_refs=True), with_references=True)
    d2 = None if d1_only else summarize(load("D2_candidate_v02", "d2_candidate.txt", "D2_segmentation_gold_v02"))
    if len(versions) != 1:
        raise ValueError("mixed segmentation versions")
    return dict(scope="Dev only, overlapping document families", package_sha256=digest, masking=PII_MASKING_VERSION,
                segmentation=versions.pop(), D1=d1, D2=d2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--d1-only", action="store_true", help="Skip D2 when investigating D1 boundaries")
    parser.add_argument("--letter-restarts", action="store_true", help="Evaluate complete letter runs (v1.8 Dev)")
    print(json.dumps(run(**vars(parser.parse_args())), indent=2))
