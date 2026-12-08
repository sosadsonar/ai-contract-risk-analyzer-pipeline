"""Opt-in localhost demo for the published N2 synthetic fixtures."""

import argparse
import hashlib
import io
import json
import os
import time
from dataclasses import replace
from datetime import date, datetime
from functools import partial
from pathlib import Path
from unicodedata import normalize
from zipfile import ZipFile

import requests
import uvicorn
from app.ai.dev_local_client import DevLocalClient
from app.ai.provider import ProviderFailure
from app.core.config import Settings
from app.legal.baseline_retriever import BaselineRetriever
from app.legal.corpus_loader import LegalProvision, load_corpus
from dev_topic_retriever import DevTopicRetriever
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FIXTURES = HERE / "fixtures"
BASE_URL = "http://127.0.0.1:11434"
SESSIONS = "/api/v1/sessions"
MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
ROLES = ("EMPLOYEE", "EMPLOYER")


def read(path):
    return json.loads(path.read_bytes())


def save(path, record):
    path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def request(method, path, **kwargs):
    with requests.Session() as session:
        session.trust_env = False
        return session.request(method, BASE_URL + path, allow_redirects=False, **kwargs)


def ollama_transport(url, body, timeout, *, model):
    if url != BASE_URL + "/api/chat" or body["model"] != model:
        raise ValueError("Unexpected model or provider destination.")
    payload = {**body, "think": False, "options": {**body["options"], "num_ctx": 8192}}
    try:
        response = request("POST", "/api/chat", json=payload, timeout=timeout)
    except requests.Timeout:
        raise ProviderFailure("timeout") from None
    except requests.RequestException:
        raise ProviderFailure("network") from None
    try:
        return response.status_code, response.json()
    except ValueError:
        return response.status_code, None


def create_app(out, pin):
    os.environ["APP_ENV"] = "dev"
    from app import main as api

    tags = request("GET", "/api/tags", timeout=10)
    tags.raise_for_status()
    if [m["digest"] for m in tags.json()["models"] if m["name"] == pin["model"]] != [pin["model_digest"]]:
        raise ValueError(f"Expected local Ollama model {pin['model']} with digest {pin['model_digest']}.")

    base = load_corpus(ROOT / "data/legal_corpus")
    overlay = read(HERE / "DEV_ONLY_PROVISIONS.json")
    topics = read(HERE / "DEV_RETRIEVAL_TOPICS.json")
    matrix = read(FIXTURES / "DEV_CASE_EVIDENCE.json")
    if (overlay["scope"] != "SYNTHETIC_DEV_ONLY_NOT_RUNTIME" or topics["scope"] != overlay["scope"]
            or overlay["pdf_sha256"] != matrix["source"]["pdf_sha256"]):
        raise ValueError("Unexpected evidence scope or source.")
    provisions = []
    for cid, text in overlay["provisions"].items():
        parts = tuple(cid.split(":"))
        doc, article, *clause = parts
        provisions.append(LegalProvision(
            cid, doc, "Bộ luật Lao động 2019, đối chiếu Dev theo VBHN 18", "45/2019/QH14",
            article[3:], clause[0][2:] if clause else None, None, parts, text,
            date.fromisoformat(matrix["source"]["original_effective_from"]), None,
        ))
    index = {topic: set(ids) for topic, ids in topics["topics"].items()}
    if set().union(*index.values()) != set(overlay["provisions"]):
        raise ValueError("Topic index differs from Dev provisions.")
    corpus = replace(base, corpus_version=base.corpus_version + "_n2_demo",
                     release_status="DRAFT", provisions=base.provisions + tuple(provisions))
    cfg = Settings(_env_file=None, APP_ENV="dev", DEV_LLM_PROVIDER="local", GEMINI_MODEL_ID=pin["model"],
                   CLAUSE_GRAPH_ENABLED=False, DATA_GRAPH_ENABLED=False, CLAUSE_BATCH_SIZE=2,
                   RISK_BATCH_SIZE=1, LLM_PARALLELISM=1, LLM_TIMEOUT_SECONDS=90, LLM_AUTO_RETRY=1,
                   OPS_DB_PATH=str(out / "ops.sqlite3"), RATE_LIMIT_UPLOADS=30)
    full = BaselineRetriever(corpus, final_k=len(corpus.provisions), seed_k=cfg.RETRIEVAL_SEED_K, allow_draft=True)
    retriever = DevTopicRetriever(full, final_k=cfg.RETRIEVAL_FINAL_K, seed_k=cfg.RETRIEVAL_SEED_K, topic_index=index)
    fixture_hashes = frozenset(fixture["sha256"] for fixture in pin["fixtures"].values())
    api.build_runner = partial(api.build_runner, synthetic_fixture_hashes=fixture_hashes)
    api.settings = cfg
    api.load_legal = lambda _: (corpus, retriever, None)
    api.make_provider = lambda _: DevLocalClient(
        app_env="dev", base_url=BASE_URL, temperature=0,
        transport=partial(ollama_transport, model=pin["model"]),
    )
    return api.app


def upload_and_read(client, case, role, raw, export):
    result = client.post(SESSIONS, data={"role": role}, files={"file": (f"{case}.docx", raw, MIME)})
    result.raise_for_status()
    path = SESSIONS + "/" + result.json()["session_id"]
    try:
        end = time.monotonic() + 260
        while time.monotonic() < end:
            status = client.get(path + "/status").json()
            if status["status"] == "COMPLETED":
                break
            if status["status"] in ("FAILED", "REJECTED", "EXPIRED"):
                raise RuntimeError(f"{case}/{role}: {status['status']} ({status.get('error_code')})")
            time.sleep(0.25)
        else:
            raise RuntimeError(f"{case}/{role}: session timed out")
        response = client.get(path + "/result")
        response.raise_for_status()
        if not export:
            return response.json(), None
        report = client.get(path + "/export?format=docx")
        report.raise_for_status()
        with ZipFile(io.BytesIO(report.content)) as document:
            if "word/document.xml" not in document.namelist() or document.testzip():
                raise ValueError(f"Invalid DOCX for {case}/{role}.")
        return response.json(), report.content
    finally:
        client.delete(path)


def check_result(result, phrase, fixture):
    targets = [clause for clause in result["clauses"] if phrase in clause["original_text"]]
    if len(targets) != 1:
        return False
    target = targets[0]
    if result["canonical_text"][target["start_char"]:target["end_char"]] != target["original_text"]:
        return False
    target_risks = [r for r in result["risks"] if r["clause_id"] == target["clause_id"]]
    if fixture["expected"] == "CONTROL":
        return not target_risks
    if len(target_risks) != 1:
        return False
    risk = target_risks[0]
    if (risk["clause_id"] != target["clause_id"] or risk["risk_labels"] != [fixture["label"]]
            or risk["citation_ids"] != fixture["support"] or risk["evidence_status"] != "SUPPORTED"
            or risk.get("needs_review")):
        return False
    if fixture["label"] == "DEPOSIT_DOCUMENT_HELD":
        # The pinned BRD03 case is about a diploma, even though this label covers other documents.
        explanation = normalize("NFC", " ".join(risk["explanation"].casefold().split()))
        if "bằng tốt nghiệp" not in explanation or any(
            phrase in explanation for phrase in ("giấy tờ tùy thân", "giấy tờ tuỳ thân")
        ):
            return False
    if not all(fragment in risk["explanation"] for fragment in fixture.get("required_explanation", [])):
        return False
    return not any(fragment in risk["explanation"].casefold() for fragment in fixture.get("exclude_explanation", []))


def run(app, mode, out, pin, focus=None):
    schema = Draft202012Validator(read(ROOT / "ai_pipeline/schemas/final_result_v1.json"))
    matrix = read(FIXTURES / "DEV_CASE_EVIDENCE.json")
    cases = {c["case_id"]: c for c in matrix["cases"] if c["expected"] != "HOLD"}
    cases["BRD03"] = {"expected": "RISK", "label": "DEPOSIT_DOCUMENT_HELD", "support": ["BLLD2019:art17:cl1"]}
    cases["TERM-01"]["required_explanation"] = ["03 ngày làm việc", "30 ngày"]
    cases["PROB-01"]["required_explanation"] = ["70%", "85%"]
    cases["PEN-01"]["required_explanation"] = ["200.000 đồng", "đi muộn"]
    cases["PEN-01"]["exclude_explanation"] = ["khấu trừ", "cắt lương"]
    selected = ["BRD03"] if mode == "demo" else [case for case in cases if case != "BRD03"]
    if focus is not None:
        if focus not in selected:
            raise ValueError(f"Fixture {focus} is not available in mode {mode}.")
        selected = [focus]
    rows = []
    with TestClient(app) as client:
        for case in selected:
            subject = pin["fixtures"][case]
            raw = (FIXTURES / f"{case}_input.docx").read_bytes()
            if hashlib.sha256(raw).hexdigest() != subject["sha256"]:
                raise ValueError(f"Synthetic DOCX hash changed: {case}")
            for role in ROLES:
                result, docx = upload_and_read(client, case, role, raw, export=mode == "demo")
                schema.validate(result)
                target_ok = check_result(result, subject["text"], cases[case])
                expected_risks = 0 if cases[case]["expected"] == "CONTROL" else 1
                check = "PASS" if target_ok and len(result["risks"]) == expected_risks else "HOLD"
                save(out / f"{case}_{role}_result.json", result)
                if docx is not None:
                    (out / f"{case}_{role}_export.docx").write_bytes(docx)
                rows.append({"case": case, "role": role, "status": check,
                             "target": "PASS" if target_ok else "HOLD", "risk_count": len(result["risks"])})
                print(case, role, check, flush=True)
    held = [c["case_id"] for c in matrix["cases"] if c["expected"] == "HOLD"]
    save(out / "VERIFICATION.json", {"rows": rows, "held_missing_facts_not_rerun": held, "C5": "NOT_MEASURED"})
    print("Outputs:", out, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("demo", "serve", "verify"), default="demo")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--case", help="Check one synthetic fixture instead of the whole selected mode")
    args = parser.parse_args()
    pins = read(FIXTURES / "PINS.json")
    if not pins["synthetic_only"]:
        raise ValueError("Synthetic fixtures only.")
    target = args.out or ROOT / "runtime" / ("n2-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    target.mkdir(parents=True, exist_ok=False)
    application = create_app(target, pins)
    if args.mode == "serve":
        uvicorn.run(application, host="127.0.0.1", port=args.port, workers=1)
    else:
        run(application, args.mode, target, pins, args.case)
