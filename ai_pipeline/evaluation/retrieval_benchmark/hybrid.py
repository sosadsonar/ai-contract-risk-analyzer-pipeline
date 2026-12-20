"""Fixed Dev fusion rules. No query or embedding retained after the caller releases the result."""

from time import perf_counter

from app.legal.ranking import Hybrid
from app.legal.semantic import Encoder, Index

__all__ = ["Branch", "Hybrid"]


class Branch:
    def __init__(self, corpus, path, folder):
        self.error = "CACHE_ERROR"
        start = perf_counter()
        try:
            self.index = Index(path, corpus)
            self.load_ms = (perf_counter() - start) * 1000
            self.error = "MODEL_ERROR"
            start = perf_counter()
            self.encoder = Encoder(folder)
            self.model_ms = (perf_counter() - start) * 1000
            self.error = None
        except Exception:
            # Do not propagate provider messages that could include input text.
            return

    def query(self, masked, day):
        if self.error:
            return (), self.error, 0.0, 0.0
        start = perf_counter()
        try:
            vector = self.encoder.encode([masked])[0]
        except Exception:
            return (), "ENCODE_ERROR", (perf_counter() - start) * 1000, 0.0
        middle = perf_counter()
        try:
            hits = self.index.search(vector, day)
        except Exception:
            return (), "COSINE_ERROR", (middle - start) * 1000, (perf_counter() - middle) * 1000
        return hits, None, (middle - start) * 1000, (perf_counter() - middle) * 1000
