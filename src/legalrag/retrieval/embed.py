"""Embedding tiếng Việt. vietnamese-bi-encoder cần tách từ trước (pyvi).

Cần khoảng 1 GB bộ nhớ trống; lỗi 1455 "paging file is too small" nghĩa là phải tắt bớt ứng dụng.
"""
import os
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
os.environ.setdefault("HF_HOME", str(ROOT / "models"))
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
MODEL = "bkai-foundation-models/vietnamese-bi-encoder"
MAX_TOKENS = 256


@lru_cache(1)
def load(name=MODEL):
    from sentence_transformers import SentenceTransformer
    m = SentenceTransformer(name, device="cpu", local_files_only=True)
    m.max_seq_length = MAX_TOKENS
    return m


def segment(text: str) -> str:
    from pyvi import ViTokenizer
    return ViTokenizer.tokenize(text)


def encode(texts, name=MODEL):
    return load(name).encode([segment(t) for t in texts], batch_size=8, normalize_embeddings=True,
                             show_progress_bar=False)


def token_lengths(texts, name=MODEL):
    tok = load(name).tokenizer
    return [len(tok(segment(t))["input_ids"]) for t in texts]


def encode_cached(texts, name=MODEL):
    """Như encode, nhưng lưu vector của từng đoạn vào models/cache: đổi ngày áp dụng chỉ phải tính đoạn mới."""
    import hashlib

    import numpy as np
    sha = lambda *parts: hashlib.sha256("\x00".join(parts).encode()).hexdigest()[:20]
    folder = ROOT / "models" / "cache"
    path = folder / f"doan-{sha(name, str(MAX_TOKENS))}.npz"
    keys, store = [sha(t) for t in texts], {}
    if path.exists():
        with np.load(path) as z:
            store = dict(zip(z["keys"].tolist(), z["vectors"]))
    size = len(store)
    old = folder / f"{sha(name, str(MAX_TOKENS), *texts)}.npy"     # kiểu lưu trước đây: cả bộ một tệp
    if old.exists():
        store.update(zip(keys, np.load(old)))
    missing = {k: t for k, t in zip(keys, texts) if k not in store}
    if missing:
        store.update(zip(missing, encode(list(missing.values()), name)))
    if len(store) > size:
        folder.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp.npz")
        np.savez(tmp, keys=np.array(list(store)), vectors=np.stack(list(store.values())))
        os.replace(tmp, path)
    return np.stack([store[k] for k in keys])
