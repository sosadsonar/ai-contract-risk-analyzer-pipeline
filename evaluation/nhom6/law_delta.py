"""Offline Dev only. Test a larger body of law against unchanged manual edges and label weights."""

import json
import os
import re
import shutil
import sqlite3
from contextlib import closing
from dataclasses import asdict, replace
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml
from app.legal.corpus_loader import load_corpus
from app.legal.semantic import CONFIG, Index, build, identity, metadata


def _unchanged(base, trial):
    if base.timezone != trial.timezone or trial.release_status != "DRAFT" or base.release_status != "DRAFT":
        raise ValueError("only matching Dev snapshots")
    old = {p.citation_id: p for p in base.provisions}
    new = {p.citation_id: p for p in trial.provisions}
    if len(old) != len(base.provisions) or len(new) != len(trial.provisions):
        raise ValueError("expected one version per ID")
    if not old.keys() < new.keys() or any(new[k] != p for k, p in old.items()):
        raise ValueError("trial removed or changed existing provisions")
    return [new[k] for k in sorted(new.keys() - old.keys())]


def additions(base, trial, proof):
    """Bind rows to trusted receipts. The caller verifies source PDFs and page matches before use."""
    extra = _unchanged(base, trial)
    if set(proof) != {p.citation_id for p in extra}:
        raise ValueError("mismatched evidence set")
    for p in extra:
        entry = proof[p.citation_id]
        if (
            type(entry.get("page")) is not int
            or entry["page"] < 1
            or not isinstance(entry.get("source"), str)
            or not entry["source"].strip()
            or not isinstance(entry.get("digest"), str)
            or not re.fullmatch(r"[a-f0-9]{64}", entry["digest"])
            or entry.get("provision_digest") != identity(p)[2]
        ):
            raise ValueError("invalid source or provision receipt")
        if entry.get("match") not in {"verbatim_whitespace", "footnote_verified"}:
            raise ValueError("unresolved source match")
        if entry.get("content_digest") != sha256(p.content.encode()).hexdigest():
            raise ValueError("unverified source text")
    return extra


def content_trial(original: Path, donor: Path, proof: dict, out: Path):
    """Accept only verified additions. Ignore the donor's mapping and edges."""
    base = load_corpus(original, allow_draft=True)
    other = load_corpus(donor, allow_draft=True)
    extra = additions(base, other, proof)
    if out.exists():
        raise FileExistsError(out)
    with TemporaryDirectory(dir=out.parent) as staging:
        folder = Path(staging) / "candidate"
        folder.mkdir()
        for name in ("edges.jsonl", "label_map.yaml"):
            shutil.copyfile(original / name, folder / name)
        rows = (original / "provisions.jsonl").read_bytes().rstrip(b"\r\n") + b"\n"
        rows += b"".join((json.dumps(asdict(p), ensure_ascii=False, default=str) + "\n").encode() for p in extra)
        (folder / "provisions.jsonl").write_bytes(rows)
        digests = {f.name: sha256(f.read_bytes()).hexdigest() for f in folder.iterdir()}
        manifest = dict(
            corpus_version=base.corpus_version + "_dev_" + digests["provisions.jsonl"][:12],
            graph_version=base.graph_version,
            timezone=base.timezone,
            release_status="DRAFT",
            checksums=digests,
        )
        # A new content hash no longer matches the legacy policy tables. Carry
        # the resolved restrictions of both inputs, including implicit ones.
        if base.research_only or other.research_only:
            manifest["runtime_policy"] = "research_only"
        starts = [c.analysis_from for c in (base, other) if c.analysis_from]
        ends = [c.analysis_until for c in (base, other) if c.analysis_until]
        if starts and ends and max(starts) > min(ends):
            raise ValueError("disjoint analysis windows")
        if starts:
            manifest["analysis_from"] = max(starts).isoformat()
        if ends:
            manifest["analysis_until"] = min(ends).isoformat()
        (folder / "manifest.yaml").write_text(yaml.safe_dump(manifest), encoding="utf8", newline="\n")
        result = load_corpus(folder, allow_draft=True)
        if result.edges != base.edges or result.label_map != base.label_map or result.provisions != (*base.provisions, *extra):
            raise ValueError("candidate failed isolation check")
        folder.rename(out)
        return result


def extend_index(src, base, trial, encoder, dst):
    """Validate the source cache, encode just the delta and reopen the full result before publication."""
    if dst.exists():
        raise FileExistsError(dst)
    extra = _unchanged(base, trial)
    checked = Index(src, base)
    with TemporaryDirectory(dir=dst.parent) as staging:
        tmp = Path(staging) / "dev.sqlite3"
        build(tmp, replace(trial, provisions=tuple(extra)), encoder)
        with closing(sqlite3.connect(tmp)) as db, db:
            for p, vector in zip(checked.provisions, checked.matrix, strict=True):
                raw = vector.astype("<f4").tobytes()
                db.execute("INSERT INTO law VALUES(?,?,?,?,?,?,?)", (metadata(trial, CONFIG), *identity(p), raw, sha256(raw).hexdigest()))
        Index(tmp, trial)
        # Both paths share a volume. Publish atomically and never overwrite a competing writer.
        os.link(tmp, dst)
    return len(extra)
