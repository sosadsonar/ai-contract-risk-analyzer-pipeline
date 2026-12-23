"""Local ONNX encoder and immutable law index. Only the offline builder writes SQLite."""

import json
import sqlite3
from contextlib import closing
from dataclasses import asdict
from hashlib import sha256
from tempfile import NamedTemporaryFile

import numpy as np

REV = "dea33aa1ab339f38d66ae0a40e6c40e0a9249568"
FILES = {
    "model.onnx": "8abc48c79bda16d715a7ea838f91b21a97bf22c8f80ad1d11d7701f78ecbad1d",
    "model.onnx_data": "f4de2a8bc780de9b4f6dda97e2f403ea93a40b29db05ebee065a92ccf69884bf",
    "tokenizer.json": "8bf8afbfd11306bd872018c53bfdf2e160a56f8edbcf49933324404791c148d3",
}
CONFIG = dict(
    model="AITeamVN/Vietnamese_Embedding", revision=REV, files=FILES, dim=1024, dtype="<f4", pooling="CLS", norm="L2", prefix="", template=1
)


def normalize(values, count, dim):
    x = np.asarray(values, dtype="<f4")
    if x.shape != (count, dim) or not np.isfinite(x).all():
        raise ValueError("VECTOR")
    norms = np.linalg.norm(x, axis=1, keepdims=True)
    if not np.isfinite(norms).all() or (norms == 0).any():
        raise ValueError("NORM")
    return x / norms


class Encoder:
    def __init__(self, folder, *, cuda=False):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        providers = ["CPUExecutionProvider"]
        if cuda:
            if "CUDAExecutionProvider" not in ort.get_available_providers():
                raise RuntimeError("CUDA_UNAVAILABLE")
            ort.preload_dlls(directory="")
            providers = [("CUDAExecutionProvider", {"device_id": 0, "use_tf32": 0})]
        for name, expected in FILES.items():
            with (folder / name).open("rb") as f:
                digest = sha256()
                for chunk in iter(lambda: f.read(1024 * 1024), b""):
                    digest.update(chunk)
                if digest.hexdigest() != expected:
                    raise ValueError("MODEL_HASH")
        self.tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self.tokenizer.no_truncation()
        self.tokenizer.enable_padding(pad_id=1, pad_token="<pad>")
        options = ort.SessionOptions()
        options.intra_op_num_threads = 6
        options.log_severity_level = 4
        self.session = ort.InferenceSession(str(folder / "model.onnx"), options, providers=providers)
        if cuda:
            self.session.disable_fallback()
            if self.session.get_providers()[0] != "CUDAExecutionProvider":
                raise RuntimeError("CUDA_FALLBACK")

    def lengths(self, texts):
        return [len(self.tokenizer.encode(t).ids) for t in texts]

    def encode(self, texts):
        batch = self.tokenizer.encode_batch(texts)
        ids = np.array([t.ids for t in batch], dtype=np.int64)
        if ids.shape[1] > 8192:
            raise ValueError("TOKEN_LIMIT")
        feed = dict(input_ids=ids, attention_mask=np.array([t.attention_mask for t in batch], dtype=np.int64), token_type_ids=np.zeros_like(ids))
        result = self.session.run(None, {x.name: feed[x.name] for x in self.session.get_inputs()})[0]
        return result[:, 0, :] if result.ndim == 3 else result


def passage(p):
    parts = [p.document_name, f"Điều {p.article}"]
    if p.clause:
        parts.append(f"khoản {p.clause}")
    if p.point:
        parts.append(f"điểm {p.point}")
    return ", ".join(parts) + ": " + p.content


def identity(p):
    source = json.dumps(asdict(p), sort_keys=True, default=str).encode()
    return p.citation_id, p.version, sha256(source).hexdigest(), sha256(passage(p).encode()).hexdigest()


def metadata(corpus, config):
    return json.dumps(dict(corpus=corpus.corpus_version, **config), sort_keys=True)


def build(path, corpus, encoder, config=CONFIG):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, prefix=path.name, delete=False) as f:
        tmp = type(path)(f.name)
    try:
        with closing(sqlite3.connect(tmp)) as db:
            db.execute("""CREATE TABLE law(config TEXT,id TEXT,version TEXT,source TEXT,indexed TEXT,
                       vector BLOB,checksum TEXT,PRIMARY KEY(config,id,version))""")
            provisions = sorted(corpus.provisions, key=lambda p: len(p.content))
            for i in range(0, len(provisions), 4):
                batch = provisions[i : i + 4]
                matrix = normalize(encoder.encode([passage(p) for p in batch]), len(batch), config["dim"])
                for p, row in zip(batch, matrix, strict=True):
                    blob = row.astype("<f4").tobytes()
                    db.execute("INSERT INTO law VALUES(?,?,?,?,?,?,?)", (metadata(corpus, config), *identity(p), blob, sha256(blob).hexdigest()))
            db.commit()
        Index(tmp, corpus, config)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


class Index:
    def __init__(self, path, corpus, config=CONFIG):
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            rows = db.execute("SELECT config,id,version,source,indexed,vector,checksum FROM law ORDER BY id,version").fetchall()
        self.provisions = sorted(corpus.provisions, key=lambda p: (p.citation_id, p.version))
        vectors = []
        seen = set()
        for p, (meta, key, version, source, indexed, blob, checksum) in zip(self.provisions, rows, strict=True):
            if meta != metadata(corpus, config) or identity(p) != (key, version, source, indexed) or (key, version) in seen:
                raise ValueError("STALE")
            seen.add((key, version))
            if len(blob) != 4 * config["dim"] or sha256(blob).hexdigest() != checksum:
                raise ValueError("BLOB")
            vectors.append(np.frombuffer(blob, dtype="<f4"))
        self.matrix = np.stack(vectors)
        if not np.allclose(np.linalg.norm(self.matrix, axis=1), 1, atol=1e-5):
            raise ValueError("NORM")

    def search(self, query, day, k=8, allowed_doc_ids=None):
        q = normalize([query], 1, self.matrix.shape[1])[0]
        valid = [
            i for i, p in enumerate(self.provisions)
            if p.effective_from <= day
            and (p.effective_to is None or day <= p.effective_to)
            and (allowed_doc_ids is None or p.document_id in allowed_doc_ids)
        ]
        if not valid:
            return []
        scores = self.matrix[valid] @ q
        pairs = [(self.provisions[i].citation_id, float(score)) for i, score in zip(valid, scores, strict=True)]
        return sorted(pairs, key=lambda x: (-x[1], x[0]))[:k]
