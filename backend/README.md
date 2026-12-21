# Backend development

Use Python 3.12 from the repository root:

```sh
python -m pip install -e '.[dev]'
APP_ENV=dev uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
python -m pytest
```

Check `GET /api/v1/runtime-info` before uploading a synthetic contract. The API returns
a sample if Dev lacks a configured provider. The fake provider is for offline integration tests.
Demo and eval require their own provider credentials, a single worker, quota settings and
an approved corpus. Dev results do not establish release readiness.

### Local Ollama in Dev

Set the following in the repository root environment file. The model name uses the shared
setting even with Ollama. The local provider accepts only a loopback origin. Check the model
is installed and the server is running before sending synthetic documents.

```ini
APP_ENV=dev
DEV_LLM_PROVIDER=local
GEMINI_MODEL_ID=qwen3.5:4b
OLLAMA_BASE_URL=http://127.0.0.1:11434
DEV_QWEN_LOW_MEMORY=true
DEV_LOCAL_PROTECTED=true
RISK_BATCH_SIZE=1
CLAUSE_BATCH_SIZE=2
LLM_PARALLELISM=1
LLM_TIMEOUT_SECONDS=180
EMBEDDING_DEVICE=cpu
EMBEDDING_BATCH_SIZE=2
```

Point `LEGAL_CORPUS_DIR` at the verified local corpus. Set the matching
`EMBEDDING_MODEL_DIR` and `EMBEDDING_CACHE_PATH` for protected retrieval. Check retrieval
diagnostics separately. Mode alone gives no assurance the expected corpus or encoder loaded.

#### Long contracts and evidence checks

With the low-memory profile, the local client requests an untruncated prompt at 6144
tokens. A recognized local context rejection splits a classification batch into smaller
groups of whole clauses. This can increase the call count even when automatic retries
are disabled. Every request consumes an admission from the same ledger. An isolated
clause can use its one retry to request 8192 tokens when the server reports 6145–7680
input tokens. A sequential Risk analysis retains the larger window until that analysis
ends. Other sessions start at the normal size. A prompt that still cannot fit, a shifted
context or incomplete output must not be treated as a complete assessment. Inspect the
session status and provider error before deciding whether to use a larger machine.

Local Dev uses rules_v1.7_dev for repeated or skipped numeric items under one
article. For an incomplete sequence such as 1–1 or 1–3, require matching
indentation and delimiters plus sentence evidence. Short fragments, mixed
styles or weak unpunctuated headings can remain grouped. Printed numbers are
preserved. Join results on clause_id and canonical offsets. Ambiguous references
do not create a link. For an inherited prohibition, example or superseded section,
an isolated quote may still require manual review. Render needs_review before
severity or legal basis. Never display a suggestion as an approved amendment.

Session creation fixes the analysis day in Asia/Ho_Chi_Minh across providers,
including when the UTC date differs. Expiry still uses the original instant.
Local Dev v20 checks a narrowly phrased monthly or hourly wage only when a
region, amount and the relevant work conditions are explicit. The evidence
must include both the applicable table and the corresponding monthly or hourly
rule from one active decree. Without that pair the comparison requires review.
The model must quote the region and amount together. A single numbered term
can follow a neutral title on a separate line. Conditional headings and
multiple terms stay outside this shortcut. A separate check for paid leave on
24 November requires the active resolution and a quote from the contract.

### Offline wage appendix

With a matching Dev snapshot and the pinned appendix, run from `backend/`

```sh
python -m app.legal.wage_areas /path/to/review444 /path/to/areas.json 2026-12-21 "Thành phố Hà Nội" "Phường Hoàn Kiếm"
```

Use the confirmed location of employer activity, including both administrative
types. The command reads local files only. Optional `--result FILE` compares
explicit wage regions from the same analysis day and corpus version. An empty
comparison list means no comparison was established. A discrepancy needs review.
A table lookup alone does not establish individual entitlement. Check changes to
boundaries, branches, multi-region parks and preserved rights separately.
Use `--special-case` to defer these cases. Only use `--unchanged` for an
independently confirmed unchanged unit in a residual group of the 2025 register.
The CLI supports the 2026 and 2027 snapshots. It verifies the annex and corpus
manifest before lookup. No location is inferred from personal addresses.
The application default corpus and release settings are unchanged.

### Recovering a lost upload response

Dev accepts replay keys. The single-worker demo and eval profiles require
`UPLOAD_REPLAY_ENABLED=true` to opt in. They ignore this header by default.

Clients can send a fresh random UUIDv4 in the `Idempotency-Key` header on the initial
POST and reuse it after a lost response with the same role, filename and bytes. Keep the
key private and in memory only. A successful replay returns the initial 201 receipt and
`Idempotency-Replayed: true`. Fetch status for the current state. Replay does not refresh
the session timer. While the original upload is arriving, wait on a 409 SYSTEM_BUSY.
A mismatched or incomplete body can return 409 IDEMPOTENCY_CONFLICT. A retired key returns
410. Use a fresh key for a deliberate new analysis. Without the header every POST is a new
attempt. Recovery is local to one running worker. Restarting the worker loses the
receipts. End and expiry erase the file tag, retaining only a keyed digest of the random key
for the configured tombstone interval, bounded to the most recent 8192 retired keys.

For local PDF/DOCX validation (no API session, LLM call, persistent artifacts, or final result),
call `app.session.local_validation.validate_local(path, display_name, Settings())` from
Python with `backend/` on the import path. It returns extraction, scope, masking, and
segmentation artifacts in memory; invalid inputs raise `ValidationReject`. The caller
owns and removes the input document. Exercise both document formats with
`python -m pytest tests/integration/test_local_validation.py tests/unit/test_docx_extraction.py`.
The dev sample API is separate and must not be treated as analysis of an uploaded file.

`RunLogWriter(db).record_stage(...)` records only typed stage metadata in SQLite.
`DailyQuota(db, quota, reserve)` increments the UTC-day counter before each
actual provider request; admission alone checks whether enough calls remain
for a new session, so retries may exceed the quota for an admitted session.
`EvalCostLedger(path_to_csv, app_env="eval")` records attempts and completion
costs separately from the product database; `summary()` reports call/token/cost
totals, including unfinished attempts. Neither ledger accepts contract text.
The real pipeline records stages through SessionLedger. The sample runner skips stage logging.

For provisional D1 *local-only* timing, from `backend/` run
`python -m app.ops.benchmark_d1 --data-root ../ai_pipeline/data --repeats 5`.
This checks the four input hashes in release v06-rc1 and prints metadata-only
per-stage p50/p90, clause counts, and planned calls; it never calls a provider.
HDLD001–003 use canonicalized Word text snapshots, not `.doc` upload extraction;
HDLD004 runs the actual DOCX extractor. Read `docs/D1_LOCAL_BENCHMARK_W4.md`
for measured results and missing stages before sizing quota or making NFR claims.
The benchmark's data-independent tests live in `tests/unit/test_benchmark_d1.py`.
Its D1 receipt and stage tests live in `tests/integration/test_benchmark_d1_data.py`:
they skip without the pinned submodule, and CI's data job runs them with it.
