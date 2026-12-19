"""Synthetic privacy regressions. Never emit request bodies in diagnostics."""

import asyncio
import json
import random
import unicodedata
from dataclasses import replace

import pytest
from app.privacy.masker import mask
from app.privacy.pii_types import PiiType

from scripts import run_ms3_offline_harness as harness


@pytest.mark.parametrize("kind", [PiiType.EMAIL, PiiType.PHONE, PiiType.NATIONAL_ID_OR_PASSPORT])
def test_each_leak_blocks_harness(monkeypatch, kind):
    def leak_one(text):
        result = mask(text)
        chars = list(result.masked_text)
        for span in result.pii_spans:
            if span.type == kind:
                chars[span.start:span.end] = text[span.start:span.end]
        return replace(result, masked_text="".join(chars))

    monkeypatch.setattr(harness, "mask", leak_one)
    report = harness.run_harness(allow_missing_submodule=True)
    assert report["privacy_inv01"]["length_preserved"]
    assert not report["privacy_inv01"]["pii_removed"]
    assert not report["all_offline_gates_green"]


def test_generated_masking_and_partial_leaks():
    rng = random.Random(8371)
    for _ in range(500):
        prefix = unicodedata.normalize("NFC", rng.choice(["𠀀 ", "😀 ", "a\u0301 "]) + "Điều 17. Lương 5.000.000 đồng. ")
        value = f"u{rng.getrandbits(48):x}@example.org"
        text = prefix
        gold = []
        for _ in range(rng.randint(1, 3)):
            text += "Email: "
            gold.append(harness.PrivacySpan("EMAIL", len(text), len(text) + len(value)))
            text += value + rng.choice(["; ", ". ", "\n"])
        masked = mask(text)
        keep = [harness.PreserveSpan(0, len(prefix))]
        score = harness.check_masking(text, masked, gold, keep)
        assert score["pii_removed"] and score["fields_preserved"]
        pos = gold[-1].end - 3
        partial = replace(masked, masked_text=masked.masked_text[:pos] + text[pos:])
        assert not harness.check_masking(text, partial, gold, keep)["pii_removed"]


def test_length_and_preservation_are_independent():
    text = "😀 Thời hạn 30 ngày"
    masked = mask(text)
    keep = [harness.PreserveSpan(0, len(text))]
    assert harness.check_masking(text, masked, [], keep)["fields_preserved"]
    for changed in ("*" * len(text), text[:-1]):
        score = harness.check_masking(text, replace(masked, masked_text=changed), [], keep)
        assert not score["fields_preserved"]
        assert score["length_preserved"] == (len(changed) == len(text))


@pytest.mark.parametrize("stage,related", [("clause_classification", False), ("risk_analysis", False),
                                           ("risk_analysis", True)])
def test_probe_blocks_raw_fields_without_logging(stage, related, caplog):
    token = "độc-lập@example.org"
    probe = harness.PrivacyProbe((token,))
    field = {"masked_text": token}
    item = {"related_clauses": [field]} if related else field
    body = {"schema_version": stage + "_request_v1", "items": [item]}
    with pytest.raises(ValueError, match="provider boundary") as error:
        asyncio.run(probe.generate_structured(messages=[{}, {"content": json.dumps(body)}]))
    assert probe.leaked
    assert token not in str(error.value) + caplog.text


def test_provider_violation_blocks_gate(monkeypatch):
    dual = harness._run_dual_role_pipeline_m3a_m4()
    assert all(role["provider_privacy_ok"] for role in dual["roles"].values())
    dual["roles"]["EMPLOYER"]["provider_privacy_ok"] = False
    monkeypatch.setattr(harness, "_run_dual_role_pipeline_m3a_m4", lambda: dual)
    report = harness.run_harness(allow_missing_submodule=True)
    assert not report["privacy_inv01"]["passed"]
    assert not report["all_offline_gates_green"]
    assert harness.CONTACT not in json.dumps(report)
