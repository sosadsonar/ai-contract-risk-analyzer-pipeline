"""A08: local classification only, fixed masked Dev50 vignettes."""

import asyncio
import json
from urllib.request import urlopen

from app.ai.clause_adapter import ClauseMasked, classify_clauses
from app.ai.dev_local_client import DevLocalClient
from app.ai.prompts.clause_v1 import prompt_pin
from app.ai.provider import InMemoryLedger
from app.core.config import Settings

from ai_pipeline.evaluation.retrieval_benchmark import dev50, pins
from ai_pipeline.evaluation.retrieval_benchmark import milestone_a as a

MODEL = "qwen2.5:7b-instruct"
URL = "http://127.0.0.1:11434"


async def classify():
    lock, spec, _ = dev50.inputs()
    with urlopen(URL + "/api/tags", timeout=10) as resp:
        digest = next(x["digest"] for x in json.load(resp)["models"] if x["name"] == MODEL)
    cfg = Settings(
        _env_file=None,
        APP_ENV="dev",
        DEV_LLM_PROVIDER="local",
        GEMINI_MODEL_ID=MODEL,
        CLAUSE_BATCH_SIZE=2,
        LLM_PARALLELISM=1,
        LLM_TIMEOUT_SECONDS=180,
        TEMPERATURE=0,
    )
    provider = DevLocalClient(app_env="dev", base_url=URL)
    ledger = InMemoryLedger()
    items = [ClauseMasked(f"cl_{i:04}", x["query"]) for i, x in enumerate(spec["cases"], 1)]
    labels = {}
    for i in range(0, len(items), 2):
        batch = items[i : i + 2]
        result = await classify_clauses(batch, provider, ledger, cfg)
        labels.update({x.clause_id: x.clause_labels for x in result.items})
    corpus = a.load_corpus(a.V2)
    queries, texts = a.roster(spec, "AI_ASSIGNED")
    predicted = tuple(pins.Query(q.case_id, q.source_group_id, "PREDICTED", tuple(labels[x.clause_id])) for q, x in zip(queries, items, strict=True))
    obs = a.observe(corpus, predicted, texts, a.environment())
    ref = json.loads(dev50.checked(dev50.ROOT / "references.json", lock["reference_sha256"]))
    targets = {x["case"]: x["citation_id"] for x in ref["annotations"]}
    traces, _ = a.diagnose(corpus, predicted, texts, obs, targets)
    rows = []
    for q in predicted:
        k = q.case_id
        ranks = []
        for attempts in obs[k].values():
            ids = attempts[0].ids
            if any(x.error_code or x.fallback_reason or x.ids != ids for x in attempts):
                raise ValueError("unstable run")
            ranks.append(ids.index(targets[k]) + 1 if targets[k] in ids else None)
        rows.append(
            dict(
                case=k,
                labels=q.labels,
                ranks=ranks,
                weight=traces[k]["label_score"] if len(q.labels) == 1 else max(corpus.label_map.get(t, {}).get(targets[k], 0) for t in q.labels),
            )
        )
    return dict(
        model=MODEL, digest=digest, prompt=prompt_pin(), calls=ledger.calls, batch_size=2, temperature=0, query_sha256=lock["query_sha256"], rows=rows
    )


if __name__ == "__main__":
    from uuid import uuid4

    dest = pins.REPORTS / f"A08_{uuid4().hex}.json"
    data = asyncio.run(classify())
    with dest.open("x", encoding="utf8") as stream:
        json.dump(data, stream, indent=2)
    print(dest.name)
