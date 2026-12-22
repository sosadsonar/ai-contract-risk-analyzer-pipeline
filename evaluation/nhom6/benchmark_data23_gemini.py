"""Dev only. python -m evaluation.nhom6.benchmark_data23_gemini HANDOFF RUN [BASELINE_RUN]"""

import hashlib
import io
import json
import os
import runpy
import sys
import time
from contextlib import redirect_stdout
from dataclasses import asdict
from pathlib import Path
from tempfile import gettempdir
from unittest.mock import patch

from app import main, pipeline
from app.ai import clause_adapter as clauses
from app.ai import gemini_client
from app.legal.semantic import REV
from app.ops.session_ledger import SessionLedger
from fastapi.testclient import TestClient

API = "/api/v1/sessions"
STAGES = {"CLAUSE_CLASSIFICATION", "RISK_ANALYSIS"}


def valid(audit, model):
    cached = audit.get("clause_cache")
    return (
        set(audit["starts"]) == ({"RISK_ANALYSIS"} if cached else STAGES)
        and audit["starts"] == audit["ends"]
        and len(audit["http"]) == len(audit["starts"]) == len(audit["errors"])
        and all(tuple(pair) == (200, model) for pair in audit["http"])
        and not any(audit["errors"])
    )


def fingerprint(items, cfg):
    material = [
        cfg.GEMINI_MODEL_ID,
        cfg.TEMPERATURE,
        cfg.CLAUSE_BATCH_SIZE,
        clauses.prompt_pin(),
        clauses.DATA_TAXONOMY_VERSION,
        [(i.clause_id, i.masked_text) for i in items],
    ]
    return hashlib.sha256(json.dumps(material).encode()).hexdigest()


class ClauseCache:
    def __init__(self, folder, readonly=False):
        self.folder = folder / "clause_cache"
        self.readonly = readonly
        if not readonly:
            self.folder.mkdir(exist_ok=True)

    def save(self, items, cfg, labels):
        key = fingerprint(items, cfg)
        path = self.folder / (key + ".json")
        clauses.validate_batch_response({"items": labels}, [i.clause_id for i in items])
        if path.exists():
            return self.load(items, cfg).items == [clauses.ClauseLabelItem(**i) for i in labels]
        if self.readonly:
            raise ValueError("baseline classification missing")
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(labels))
        tmp.replace(path)
        return True

    def load(self, items, cfg):
        path = self.folder / (fingerprint(items, cfg) + ".json")
        if not path.exists() and not self.readonly:
            return None
        ids = [i.clause_id for i in items]
        labels = clauses.validate_batch_response({"items": json.loads(path.read_bytes())}, ids)
        return clauses.ClauseOutput(
            [clauses.ClauseLabelItem(k, labels[k]) for k in ids], cfg.GEMINI_MODEL_ID, clauses.prompt_pin(), clauses.DATA_TAXONOMY_VERSION
        )

    def restore(self, results, done, cfg):
        conflicts = 0
        for key in sorted(done):
            raw = json.loads((results / (key + ".json")).read_bytes())
            result = raw.get("result", raw)
            pins = result["version_pins"]
            if (
                pins["clause_prompt_version"] != clauses.prompt_pin()
                or pins["model_id"] != cfg.GEMINI_MODEL_ID
                or pins["clause_taxonomy_version"] != clauses.DATA_TAXONOMY_VERSION
            ):
                raise ValueError("incompatible classifier")
            text = result["canonical_text"]
            masked = pipeline.mask(text)
            seg = pipeline.segment(
                text,
                masked.masked_text,
                masked.pii_spans,
                max_clauses=cfg.MAX_CLAUSES,
                enable_plus_lists=True,
                enable_blank_line_paragraphs=True,
                enable_irregular_numbers=False,
            )
            spans = {c["clause_id"]: (c["start_char"], c["end_char"]) for c in result["clauses"]}
            labels = {c["clause_id"]: c["clause_labels"] for c in result["clauses"]}
            projected = pipeline._result_clauses(seg.clauses, text, labels)
            if spans != {c["clause_id"]: (c["start_char"], c["end_char"]) for c in projected}:
                raise ValueError("changed segmentation")
            items = clauses.masked_items_from_segmentation(seg, masked.masked_text)
            conflicts += not self.save(items, cfg, [dict(clause_id=i.clause_id, clause_labels=labels[i.clause_id]) for i in items])
        return conflicts


def capture(client, provider, file, role, seen, audit, cache):
    analyze = pipeline.analyze_risks
    original = {}

    async def first_pass(*args, **kwargs):
        result = await analyze(*args, **kwargs)
        original.update({r.clause_id: r for r in result.items})
        return result
    transport = provider._transport
    before, after = SessionLedger.before_call, SessionLedger.after_call
    validate = pipeline.validate_citations
    audit.update(starts=[], ends=[], http=[], errors=[], cost=0.0)

    async def classify(items, provider, ledger, cfg, cancel=None):
        try:
            hit = cache.load(items, cfg)
        except (OSError, ValueError):
            audit["invalid_cache"] = True
            raise
        if hit is not None:
            audit["clause_cache"] = fingerprint(items, cfg)
            return hit
        result = await clauses.classify_clauses(items, provider, ledger, cfg, cancel=cancel)
        if (
            audit["starts"]
            and audit["starts"] == audit["ends"]
            and not any(audit["errors"])
            and audit["http"] == [(200, cfg.GEMINI_MODEL_ID)] * len(audit["starts"])
        ):
            cache.save(items, cfg, result.to_dict()["items"])
        return result

    def verify(items, candidates, effective, **kwargs):
        rows, stats = validate(items, candidates, effective, **kwargs)
        if client.app.state.settings.DEV_EVIDENCE_FOLLOWUP:
            before, _ = validate(list(original.values()), candidates, effective, **kwargs)
            if [(r.clause_id, r.risk_labels, r.basis_type) for r in before] != [(r.clause_id, r.risk_labels, r.basis_type) for r in rows]:
                raise ValueError("changed findings")
            audit["added_sources"] = [r.clause_id for old, r in zip(before, rows) if not old.citation_ids and r.citation_ids]
            audit["missing_before"] = sum(not r.citation_ids for r in before)
        audit["citations"] = asdict(stats)
        audit["citations"]["retained"] = sum(len(row.citation_ids) for row in rows)
        audit["citations"]["invalid_retained"] = sum(
            ref not in candidates.get(row.clause_id, ()) or ref not in effective for row in rows for ref in row.citation_ids
        )
        return rows, stats

    def request(*args):
        delay = client.next_call - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        client.next_call = time.monotonic() + 4.05
        code, payload = transport(*args)
        if code != 200 and isinstance(payload, dict):
            error = payload.get("error", {})
            if isinstance(error, dict):
                message = str(error.get("message", "")).casefold()
                audit["reason"] = [k for k in ("demand", "capacity", "quota", "overloaded", "unavailable") if k in message]
        version = payload.get("modelVersion") if isinstance(payload, dict) else None
        audit["http"].append((code, version))
        return code, payload

    def start(ledger):
        before(ledger)
        audit["starts"].append(ledger._stage.value)

    def end(ledger, in_tokens, out_tokens, cost, error_code=None):
        audit["ends"].append(ledger._stage.value)
        audit["errors"].append(error_code)
        audit["cost"] += cost
        after(ledger, in_tokens, out_tokens, cost, error_code)

    with (
        patch.object(provider, "_transport", request),
        patch.object(SessionLedger, "before_call", start),
        patch.object(SessionLedger, "after_call", end),
        patch.object(pipeline, "validate_citations", verify),
        patch.object(pipeline, "classify_clauses", classify),
        patch.object(pipeline, "analyze_risks", first_pass),
    ):
        response = client.post(API, data={"role": role}, files={"file": ("input.docx", file.read_bytes())})
        response.raise_for_status()
        sid = response.json()["session_id"]
        url = f"{API}/{sid}"
        try:
            if sid in seen:
                raise ValueError("duplicate")
            seen.add(sid)
            deadline = time.monotonic() + 300
            while time.monotonic() < deadline:
                status = client.get(url + "/status").raise_for_status().json()
                audit["status"] = status["status"]
                audit["error"] = status.get("error_code")
                if status["status"] not in ("UPLOADED", "VALIDATING", "PROCESSING"):
                    break
                time.sleep(0.25)
            if audit["status"] != "COMPLETED" or audit["error"] or not valid(audit, client.app.state.settings.GEMINI_MODEL_ID):
                return None
            response = client.get(url + "/result").raise_for_status()
            raw = response.json()
            result = raw.get("result", raw)
            if result["role"] != role or result["status"] != "COMPLETED":
                raise ValueError("invalid result")
            audit["pins"] = result["version_pins"]
            audit["day"] = result.get("analysis_date")
            audit["unsupported"] = sum(r["evidence_status"] != "SUPPORTED" for r in result["risks"])
            draft = client.get(url + "/result?view=draft").raise_for_status().json()
            audit["drafts"] = sum("recommendation" in r for r in draft["risks"])
            return response.content
        finally:
            client.delete(url).raise_for_status()


def prior_supported(rec, risks, audit):
    """N2 emits actual pairs in card/label order, including unaligned clauses."""
    added = set(audit["added_sources"])
    before, after = [], []
    seen = set()
    pairs = iter(rec["actual"])
    for risk in risks:
        cid = risk["clause_id"]
        supported = risk["evidence_status"] == "SUPPORTED" and risk["citation_ids"]
        if cid in seen or (cid in added and not supported):
            raise ValueError("ambiguous followup")
        seen.add(cid)
        for label in risk["risk_labels"]:
            pair = next(pairs, None)
            if not pair or pair[1] != label:
                raise ValueError("unexpected N2 alignment")
            if supported:
                after.append(pair)
                if cid not in added:
                    before.append(pair)
    if next(pairs, None) or after != rec["supported"] or not added <= seen:
        raise ValueError("inconsistent followup")
    if (len(added) != len(audit["added_sources"]) or audit["citations"]["invalid_retained"]
            or audit["missing_before"] != audit["unsupported"] + len(added)):
        raise ValueError("invalid evidence counts")
    return before


def score(data, results, output):
    """Only after inference. Use N2's own alignment for both metrics and private error review."""
    script = data / "score.py"
    report = io.StringIO()
    with patch.object(sys, "argv", [str(script), str(results)]), redirect_stdout(report):
        scorer = runpy.run_path(str(script), run_name="__main__")
    records = scorer["records"]
    audits = {}
    config = output / "config.json"
    if config.exists() and json.loads(config.read_bytes()).get("followup"):
        for line in (output / "calls.jsonl").read_bytes().splitlines():
            row = json.loads(line)
            if row["status"] == "COMPLETED" and row.get("sha256"):
                audits[row["key"]] = row
        if set(audits) != {r["key"] for r in records}:
            raise ValueError("incomplete followup")
    prior = []
    metrics = json.loads(report.getvalue())
    errors = []
    ballots = []
    for rec in records:
        raw = json.loads((results / (rec["key"] + ".json")).read_bytes())
        result = raw.get("result", raw)
        if audits:
            audit = audits[rec["key"]]
            prior.append(dict(rec, supported=prior_supported(rec, result["risks"], audit)))
        for index, risk in enumerate(result["risks"], start=1):
            ballots.append(
                dict(
                    output=f"{rec['key']}_{index}",
                    role=rec["role"],
                    clause=risk["clause_id"],
                    added=bool(audits and risk["clause_id"] in audit["added_sources"]),
                    citations=[dict(id=c, relevant=None) for c in risk["citation_ids"]],
                    explanation=None,
                    draft_error=None,
                    reason=None,
                    arbitration=None,
                )
            )
        gold = set(map(tuple, rec["expected"]))
        for mode in ("actual", "supported"):
            predictions = set(map(tuple, rec[mode]))
            for kind, pairs in (("FP", predictions - gold), ("FN", gold - predictions)):
                for pos, label in sorted(pairs, key=str):
                    errors.append(dict(key=rec["key"], mode=mode, pos=pos, label=label, kind=kind))
    if prior:
        before = {}
        for role in metrics:
            sample = [r for r in prior if role == "all" or r["role"] == role]
            before[role] = {mode: scorer["metrics"](sample, mode) for mode in ("actual", "supported")}
            if before[role]["actual"] != metrics[role]["actual"]:
                raise ValueError("actual changed")
        (output / "metrics_before.json").write_text(json.dumps(before, indent=2))
    (output / "errors.json").write_text(json.dumps(errors, indent=2))
    (output / "review_template.json").write_text(json.dumps(ballots, indent=2))
    (output / "metrics.json").write_text(json.dumps(metrics, indent=2))


def checkpoint(output, config):
    """Keep only validated responses under the user's TEMP until N2 scores the full run."""
    marker = output / "config.json"
    token = hashlib.sha256(str(output.resolve()).encode()).hexdigest()[:20]
    results = Path(gettempdir()) / ("data23-" + token)
    if (output / "metrics.json").exists():
        raise ValueError("already scored")
    if marker.exists():
        if json.loads(marker.read_bytes()) != config or not results.is_dir():
            raise ValueError("run configuration or temporary directory changed")
    else:
        output.mkdir(parents=True, exist_ok=False)
        results.mkdir(mode=0o700)
        marker.write_text(json.dumps(config))
    ledger = output / "calls.jsonl"
    records = [json.loads(line) for line in ledger.read_bytes().splitlines()] if ledger.exists() else []
    done = set()
    for row in records:
        if "sha256" in row:
            key = row["key"]
            if (
                key not in {f"X{i:02}_{role}" for i in range(1, 19) for role in ("EMPLOYEE", "EMPLOYER")}
                or key in done
                or row["status"] != "COMPLETED"
                or row["error"]
                or not valid(row, config["GEMINI_MODEL_ID"])
                or hashlib.sha256((results / (key + ".json")).read_bytes()).hexdigest() != row["sha256"]
            ):
                raise ValueError("invalid checkpoint")
            done.add(key)
    return results, done


def run(data, output, baseline=None, *, guidance=False, pilot=False):
    seen = set()
    with patch.object(main, "_ROOT", Path.cwd()):
        cfg = main.Settings(
            APP_ENV="dev",
            DEV_LLM_PROVIDER="gemini",
            DEV_QWEN_LOW_MEMORY=False,
            DEV_QWEN_COMPACT=False,
            DEV_LOCAL_PROTECTED=False,
            LLM_TIMEOUT_SECONDS=90,
            LLM_PARALLELISM=1,
            LLM_AUTO_RETRY=0,
            EMBEDDING_DEVICE="cpu",
            OPS_DB_PATH=":memory:",
            RATE_LIMIT_UPLOADS=108,
        )
        if not cfg.GEMINI_MODEL_ID or not cfg.GEMINI_API_KEY:
            raise ValueError("missing key")
        if not cfg.LEGAL_CORPUS_DIR:
            raise SystemExit("Set LEGAL_CORPUS_DIR in the environment or .env")
        provider = main.make_provider(cfg)
        if not isinstance(provider, gemini_client.GeminiProductClient):
            raise ValueError("expected Gemini")
        legal = main.load_legal(cfg)
        if cfg.DEV_EVIDENCE_FOLLOWUP:
            primary = cfg.model_copy(update=dict(LEGAL_CORPUS_DIR=os.environ["PRIMARY_CORPUS_DIR"],
                                                 EMBEDDING_CACHE_PATH=os.environ["PRIMARY_EMBEDDING_CACHE"]))
            source, ranker, graph = main.load_legal(primary)
            if not source or not legal[0] or ranker.error:
                raise SystemExit("missing primary index")
            from datetime import date

            active = pipeline.effective_provisions(legal[0], date.today())
            if any(k not in active or active[k].content != p.content for k,p in pipeline.effective_provisions(source,date.today()).items()):
                raise SystemExit("incompatible primary corpus")
            legal = (legal[0], ranker, graph)
        if not legal[0] or legal[1].error:
            raise SystemExit("missing corpus or encoder")
        if guidance and legal[0].corpus_version != "n2_guidance_graph_20261219":
            raise SystemExit("--guidance requires the archived guidance corpus and its matching EMBEDDING_CACHE_PATH")
        config = cfg.model_dump(
            include=set(
                "GEMINI_MODEL_ID CLAUSE_BATCH_SIZE RISK_BATCH_SIZE LLM_AUTO_RETRY LLM_PARALLELISM "
                "DATA_GRAPH_ENABLED CLAUSE_GRAPH_ENABLED LLM_TIMEOUT_SECONDS TEMPERATURE LEGAL_CORPUS_DIR".split()
            )
        )
        app_root = Path(main.__file__).parent
        if cfg.DEV_EVIDENCE_FOLLOWUP:
            config.update(primary=primary.LEGAL_CORPUS_DIR, primary_cache=primary.EMBEDDING_CACHE_PATH, followup=True)
        digest = hashlib.sha256()
        for source in sorted(app_root.rglob("*.py")):
            digest.update(source.read_bytes().replace(b"\r\n", b"\n"))
        results, done = checkpoint(output, dict(config, encoder=REV, priced=provider.price is not None, source=digest.hexdigest()))
        cache = ClauseCache(baseline or output, readonly=baseline is not None)
        conflicts = cache.restore(results, done, cfg)
        if conflicts:
            print("Prior sessions with divergent labels, keeping first classification:", conflicts)
        with (
            patch.object(main, "settings", cfg),
            patch.object(main, "make_provider", return_value=provider),
            patch.object(main, "load_legal", return_value=legal),
            TestClient(main.app) as client,
        ):
            client.next_call = 0
            for i in range(1, 19):
                if pilot and i not in (3, 5, 11, 14):
                    continue
                for role in ("EMPLOYEE", "EMPLOYER"):
                    key = f"X{i:02}_{role}"
                    if key in done:
                        continue
                    backoff = (60, 120, 240, 480)
                    for attempt in range(len(backoff) + 1):
                        audit = dict(key=key, attempt=attempt + 1)
                        t = time.monotonic()
                        content = capture(client, provider, data / "inputs" / f"X{i:02}.docx", role, seen, audit, cache)
                        audit["seconds"] = round(time.monotonic() - t, 2)
                        if content:
                            audit["sha256"] = hashlib.sha256(content).hexdigest()
                            (results / (key + ".json")).write_bytes(content)
                        with (output / "calls.jsonl").open("a") as log:
                            print(json.dumps(audit), file=log)
                        print(key, audit["status"], audit["errors"], audit["http"], flush=True)
                        if content:
                            break
                        if any(code in (400, 401, 403, 404, 429) for code, _ in audit["http"]):
                            raise SystemExit("provider refused request")
                        if any(code == 200 and model != cfg.GEMINI_MODEL_ID for code, model in audit["http"]):
                            raise SystemExit("wrong model")
                        if attempt == len(backoff) or audit.get("invalid_cache") or not audit["starts"] or "quota" in audit["errors"]:
                            raise SystemExit("incomplete")
                        time.sleep(backoff[attempt])
        if pilot:
            return
        score(data, results, output)
        for i in range(1, 19):
            for role in ("EMPLOYEE", "EMPLOYER"):
                (results / f"X{i:02}_{role}.json").unlink()
        results.rmdir()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("data", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("baseline", nargs="?", type=Path)
    parser.add_argument("--guidance", action="store_true")
    parser.add_argument("--pilot", action="store_true")
    run(**vars(parser.parse_args()))
