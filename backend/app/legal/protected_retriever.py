"""B + protected seeds. Only law data and the encoder survive a retrieval call."""

import logging
import sys
from collections import Counter
from pathlib import Path
from threading import Lock

from app.legal.baseline_retriever import BaselineRetriever
from app.legal.ranking import CANDIDATE_FAST, Hybrid, RankedRetriever
from app.legal.semantic import REV, Encoder, Index

log = logging.getLogger(__name__)


def load_encoder(folder: Path, gpu_packages: Path, cuda: bool):
    # Prefer the optional isolated GPU wheels on this installation. In a normal
    # deployment the selected ONNX Runtime is already in site-packages.
    add_path = cuda and (gpu_packages / "onnxruntime").is_dir() and "onnxruntime" not in sys.modules
    if add_path:
        sys.path.insert(0, str(gpu_packages))
    try:
        return Encoder(folder, cuda=cuda)
    finally:
        if add_path:
            sys.path.remove(str(gpu_packages))


class ProtectedRetriever:
    """One shared model per backend instance. B09 is always available on a valid corpus."""

    def __init__(self, corpus, cfg, root):
        if (cfg.RETRIEVAL_SEED_K, cfg.RETRIEVAL_FINAL_K) != (3, 8):
            raise ValueError("B + Top đầu requires RETRIEVAL_SEED_K=3 and RETRIEVAL_FINAL_K=8")
        allow_draft = cfg.APP_ENV == "dev"
        n2 = BaselineRetriever(corpus, other_parent_bm25=True, allow_draft=allow_draft)
        self.base = RankedRetriever(corpus, CANDIDATE_FAST, n2, allow_draft=allow_draft)
        self.final_k = self.base.final_k
        self.has_active = self.base.has_active
        self.batch_size = cfg.EMBEDDING_BATCH_SIZE
        self._folder = root / (cfg.EMBEDDING_MODEL_DIR or f"runtime/ait-{REV}")
        self._packages = root / "runtime/ort-gpu"
        self._lock = Lock()
        self.release_between_stages = (
            allow_draft and getattr(cfg, "DEV_QWEN_LOW_MEMORY", False)
            and getattr(cfg, "DEV_QWEN_BATCH", 128) > 128 and cfg.EMBEDDING_DEVICE == "cpu"
        )
        self.device = None
        self._encoder = None
        self._auto = cfg.EMBEDDING_DEVICE == "auto"
        self.error = None
        try:
            self._index = Index(root / cfg.EMBEDDING_CACHE_PATH, corpus)
        except Exception:
            self.error = "CACHE_ERROR"
        else:
            if not self._load(cfg.EMBEDDING_DEVICE != "cpu") and self._auto:
                self._load(False)
            if self._encoder is None:
                self.error = "MODEL_ERROR"
        if self.error:
            log.warning("retrieval=B09 reason=%s", self.error)
        else:
            log.info("retrieval=protected device=%s batch_size=%d", self.device, self.batch_size)

    def _load(self, cuda):
        self._encoder = None
        self.device = None
        try:
            self._encoder = load_encoder(self._folder, self._packages, cuda)
        except Exception:
            return False
        self.device = "cuda" if cuda else "cpu"
        return True

    def release_cpu_encoder(self):
        """Keep the index and prepared rankers, free the CPU model before generation."""
        with self._lock:
            if self.release_between_stages and self.device == "cpu":
                self._encoder = None

    def _encode(self, texts):
        # Avoid competing model loads when a CUDA session fails mid-request.
        with self._lock:
            if self._encoder is None:
                if not self.release_between_stages or self.device != "cpu":
                    return None
                if not self._load(False):
                    self.error = "MODEL_ERROR"
                    return None
                self.error = None
            try:
                return self._encoder.encode(texts)
            except ValueError as exc:
                # Over-length input is a batch-level limit, not a CUDA session fault.
                if str(exc) == "TOKEN_LIMIT" or self.device != "cuda" or not self._auto:
                    return None
            except Exception:
                if self.device != "cuda" or not self._auto:
                    return None
            log.warning("embedding CUDA failure, retrying batch on CPU")
            if not self._load(False):
                self.error = "MODEL_ERROR"
                return None
            try:
                return self._encoder.encode(texts)
            except Exception:
                return None

    def prepare(self, texts, day, allowed_doc_ids=None):
        """Return per-query rankers (IDs and scores only) and sanitized fallback counts."""
        counts = Counter()
        rankers = []
        for start in range(0, len(texts), self.batch_size):
            batch = texts[start : start + self.batch_size]
            vectors = self._encode(batch)
            if vectors is None or len(vectors) != len(batch):
                counts[self.error or "ENCODE_ERROR"] += len(batch)
                fallback_ranker = (
                    self.base if allowed_doc_ids is None
                    else Hybrid(self.base, "protected", [], "FALLBACK", allowed_doc_ids=allowed_doc_ids)
                )
                rankers.extend([fallback_ranker] * len(batch))
                continue
            for vector in vectors:
                try:
                    hits = (
                        self._index.search(vector, day)
                        if allowed_doc_ids is None
                        else self._index.search(vector, day, allowed_doc_ids=allowed_doc_ids)
                    )
                except Exception:
                    counts["COSINE_ERROR"] += 1
                    fallback_ranker = (
                        self.base if allowed_doc_ids is None
                        else Hybrid(self.base, "protected", [], "COSINE_ERROR", allowed_doc_ids=allowed_doc_ids)
                    )
                    rankers.append(fallback_ranker)
                else:
                    rankers.append(Hybrid(self.base, "protected", hits, None, allowed_doc_ids=allowed_doc_ids))
        if counts:
            log.warning("retrieval=B09 fallback_counts=%s", dict(counts))
        return rankers, counts

    def retrieve(self, text, clause_labels, *, as_of, allowed_doc_ids=None):
        rankers, _ = self.prepare([text], as_of, allowed_doc_ids=allowed_doc_ids)
        return rankers[0].retrieve(text, clause_labels, as_of=as_of)
