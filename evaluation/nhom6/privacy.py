"""Synthetic-only PII canary. No request body, raw identity or document is saved."""

import asyncio
import io
import json
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

from app.ai.provider import InMemoryLedger
from app.pipeline import PipelineDeps, analyze
from compare import INPUTS, digest, require
from docx import Document
from probe import DAY, Sink, offline_config


class Inspect(Sink):
    counts = None

    async def generate_structured(self, **kwargs):
        messages = kwargs["messages"]
        req = json.loads(messages[1]["content"])
        stage = "classify" if req["schema_version"].startswith("clause_") else "risk"
        body = json.dumps(messages, ensure_ascii=False).casefold()
        require(not any(term.casefold() in body for term in self.terms), "unmasked marker")
        self.counts[stage] += 1
        if "liên lạc khi đổi ca" in body:
            require("<addr>" in body and "lương 19 triệu" in body, "masked context")
            self.canary.add(stage)
        return await super().generate_structured(**kwargs)


def inspect(spec, out):
    rows = []
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    raw = (spec / "moc-quay/HDLD-043-2026.docx").read_bytes()
    require(digest(raw) == INPUTS["043"], "wrong input")
    doc = Document(io.BytesIO(raw))
    (line,) = [p.text for p in doc.paragraphs if "Địa chỉ cư trú tại" in p.text]
    address = line.split("Địa chỉ cư trú tại ")[1].split(". Email")[0]
    para = next(p for p in doc.paragraphs if p.text.startswith("3.2."))
    para.insert_paragraph_before(f"3.1a. Liên lạc khi đổi ca. Địa chỉ cư trú tại {address}. Lương 19 triệu đồng.")
    tmp = io.BytesIO()
    doc.save(tmp)
    for key, data in [("043", raw), ("relocated", tmp.getvalue())]:
        for role in ("EMPLOYEE", "EMPLOYER"):
            sink = Inspect(role)
            sink.terms = [address, "căn hộ 305", "phố Ánh Dương", "chung cư Bình Minh"]
            sink.canary = set()
            sink.counts = dict(classify=0, risk=0)
            deps = PipelineDeps(offline_config(), sink, InMemoryLedger(), app_commit=commit)
            art = asyncio.run(analyze(data, "generic.docx", role, session_id=str(uuid4()), analysis_date=DAY, deps=deps))
            masked = art.masking.masked_text
            require(all(v.casefold() not in masked.casefold() for v in sink.terms), "mask missing")
            require(len(masked) == len(art.extraction.canonical_text) and all(sink.counts.values()), "offset")
            if key == "relocated":
                require(len(sink.canary) == 2, "not sent to both mock stages")
            rows.append(
                dict(
                    case=key,
                    role=role,
                    spans=len(art.masking.pii_spans),
                    calls=sink.counts,
                    canary_in_masked_context=sorted(sink.canary),
                    raw_marker_hits=0,
                )
            )
    out.write_text(json.dumps(dict(commit=commit, mode="fake_no_retrieval", records=rows), indent=2), "utf8")
    print(rows)


if __name__ == "__main__":
    inspect(*map(Path, sys.argv[1:]))
