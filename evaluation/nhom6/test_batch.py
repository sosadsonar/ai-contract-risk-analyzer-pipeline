import json
import os
from pathlib import Path

import pytest
from app.legal.corpus_loader import load_corpus
from batch import batch
from compare import INPUTS, digest
from probe import DAY, run


@pytest.mark.skipif(not os.getenv("N6_SPEC"), reason="verified external inputs required")
def test_four_controlled_runs_reject_cross_session(tmp_path):
    spec = Path(os.environ["N6_SPEC"])
    folder = Path("data/legal_corpus_v2_draft")
    corpus = load_corpus(folder)
    for case in INPUTS:
        raw = (spec / "moc-quay" / f"HDLD-{case}-2026.docx").read_bytes()
        for role in ["EMPLOYEE", "EMPLOYER"]:
            dest = tmp_path / f"{case}_{role}"
            dest.mkdir()
            d, _, _ = run(raw, "renamed.docx", role, corpus)
            data = json.dumps(d).encode()
            (dest / "result.json").write_bytes(data)
            receipt = dict(
                case=case,
                role=role,
                analysis_date=str(DAY),
                mode="SYNTHETIC",
                source_sha256=digest(raw),
                result_sha256=digest(data),
                session_id=d["session_id"],
            )
            (dest / "receipt.json").write_text(json.dumps(receipt))
    protocol = dict(
        version_pins=d["version_pins"], mode="SYNTHETIC", analysis_date=str(DAY), manifest_sha256=digest((folder / "manifest.yaml").read_bytes())
    )
    (tmp_path / "protocol.json").write_text(json.dumps(protocol))
    diff = batch(spec, folder, tmp_path)
    assert sum("missing" in row["diff"] for result in diff["results"].values() for row in result["rows"]) == 23
    assert sum("input_context" in row["diff"] for result in diff["results"].values() for row in result["rows"]) == 10
    receipt["session_id"] = json.loads((tmp_path / "042_EMPLOYEE/receipt.json").read_bytes())["session_id"]
    (dest / "receipt.json").write_text(json.dumps(receipt))
    with pytest.raises(ValueError, match="reused session"):
        batch(spec, folder, tmp_path)
