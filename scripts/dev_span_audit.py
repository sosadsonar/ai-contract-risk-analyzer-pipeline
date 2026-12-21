"""Aggregate M1 on the pinned A10 Dev input only. Keep every reference, including separators."""

import json

from ai_pipeline.evaluation.metrics.segmentation import CharacterSpan, evaluate_segmentation


def _rows(positions, length):
    previous = 0
    for start, end in positions:
        if not (type(start) is type(end) is int and previous <= start < end <= length):
            raise ValueError("nonmonotonic, overlapping or invalid span")
        previous = end
        yield CharacterSpan(start, end)


def summarize(documents):
    tp = fp = fn = separators = missed = count = 0
    for canonical, reference, predicted in documents:
        gold = list(_rows(reference, len(canonical)))
        result = evaluate_segmentation(gold, _rows(predicted, len(canonical)), iou_threshold=0.80)
        matched = {m.gold_index for m in result.matches}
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
                f1=2 * tp / (2 * tp + fp + fn), fnr=fn / (tp + fn), no_alnum=separators, no_alnum_fn=missed)


def run():
    from app.privacy.masker import PII_MASKING_VERSION, mask

    from scripts import a07_dev as dev

    digest = dev.verify()
    base = dev.PACKAGE / "data/intake/restricted"
    families = dev.m._source_clusters(base)
    versions = set()

    def load(folder, extension, reference):
        for doc in families:
            gold = dev.m._json(base / reference / f"{doc}.gold_segmentation.json")
            text = dev.m._source(base / folder / f"{doc}.{extension}", gold["source_sha256"])
            masked = mask(text, preserve_notice_duration=True)
            prediction = dev.segment(text, masked.masked_text, masked.pii_spans, enable_plus_lists=True,
                                     enable_blank_line_paragraphs=True, enable_irregular_numbers=True)
            versions.add(prediction.segmentation_version)
            yield (text, [(r["start_char"], r["end_char"]) for r in gold["segments"]],
                   [(c.start_char, c.end_char) for c in prediction.clauses])

    d1 = summarize(load("D1_m1_runtime_predictions_v01", "canonical_nfc.txt", "D1_m1_gold_v01"))
    d2 = summarize(load("D2_candidate_v02", "d2_candidate.txt", "D2_segmentation_gold_v02"))
    if len(versions) != 1:
        raise ValueError("mixed segmentation versions")
    return dict(scope="Dev only, overlapping document families", package_sha256=digest, masking=PII_MASKING_VERSION,
                segmentation=versions.pop(), D1=d1, D2=d2)


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
