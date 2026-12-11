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
    """Như encode, nhưng lưu vector vào models/cache để lần sau khỏi tính lại."""
    import hashlib

    import numpy as np
    key = hashlib.sha256("\x00".join([name, str(MAX_TOKENS), *texts]).encode()).hexdigest()[:20]
    path = ROOT / "models" / "cache" / f"{key}.npy"
    if path.exists():
        return np.load(path)
    v = encode(texts, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.save(path, v)
    return v
