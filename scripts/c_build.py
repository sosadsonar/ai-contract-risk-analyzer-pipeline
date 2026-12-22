"""Build the law-only cache offline, independently of restricted benchmark data."""

import argparse
import os
import sys
from time import perf_counter

if __name__ == "__main__":
    from retrieval_env import bootstrap

    bootstrap()

from ai_pipeline.evaluation.retrieval_benchmark import milestone_a as a
from ai_pipeline.evaluation.retrieval_benchmark import pins
from ai_pipeline.evaluation.retrieval_benchmark import semantic as s

CACHE = pins.ROOT / "runtime/legal_embeddings.sqlite3"
MODEL = CACHE.parent / f"ait-{s.REV}"
V3_CACHE = CACHE.with_name("legal_embeddings_v3.sqlite3")
V3 = pins.ROOT / "data/legal_corpus_v3_draft"


def n2_inputs(root):
    from app.legal.n2_profile import require_n2_372

    from scripts.retrieval_env import setting

    folder = root / "data/legal_corpus_n2_372_draft"
    corpus = a.load_corpus(folder, allow_draft=True)
    require_n2_372(folder, corpus)
    model = os.environ.get("EMBEDDING_MODEL_DIR") or setting(root, "EMBEDDING_MODEL_DIR") or f"runtime/ait-{s.REV}"
    return corpus, root / "runtime/legal_embeddings_372.sqlite3", root / model


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    variant = parser.add_mutually_exclusive_group()
    variant.add_argument("--n2-372", action="store_true", help="Use the pinned N2 372/71 Dev corpus")
    parser.add_argument("--verify-only", action="store_true", help="Check the selected SQLite index without rebuilding it")
    variant.add_argument("--v3", action="store_true", help="Use the V3 draft in a separate Dev cache")
    parser.add_argument("--cuda", action="store_true")
    args = parser.parse_args()
    if args.cuda:
        sys.path.insert(0, str(CACHE.parent / "ort-gpu"))
    if args.n2_372:
        corpus, path, MODEL = n2_inputs(pins.ROOT)
    else:
        corpus = a.load_corpus(V3 if args.v3 else a.V2, allow_draft=args.v3)
        path = V3_CACHE if args.v3 else CACHE
    if args.verify_only:
        index = s.Index(path, corpus)
        print(corpus.corpus_version, len(index.provisions), "vectors,", len(corpus.edges), "edges")
        sys.exit(0)
    start = perf_counter()
    encoder = s.Encoder(MODEL, cuda=args.cuda)
    print("model_s", perf_counter() - start, flush=True)
    lengths = encoder.lengths([s.passage(p) for p in corpus.provisions])
    print("laws, max_tokens, >256, >512", len(lengths), max(lengths), sum(n > 256 for n in lengths), sum(n > 512 for n in lengths), flush=True)
    start = perf_counter()
    s.build(path, corpus, encoder)
    print("build_s", perf_counter() - start, "bytes", path.stat().st_size)
