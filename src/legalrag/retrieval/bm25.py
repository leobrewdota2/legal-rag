"""Tìm theo từ khóa (BM25) và gộp nhiều bảng xếp hạng (RRF)."""
import re
from collections import Counter, defaultdict

import numpy as np

from .embed import segment


def tokens(text: str) -> list[str]:
    """Vừa lấy từ ghép (mật_khẩu) vừa lấy từng tiếng, để cách ghép từ khác nhau vẫn khớp."""
    words = re.findall(r"\w+", segment(text).lower())
    return words + [s for w in words if "_" in w for s in w.split("_") if s]


class BM25:
    def __init__(self, texts, k1=1.5, b=0.75):
        docs = [Counter(tokens(t)) for t in texts]
        self.n = len(docs)
        length = np.array([sum(d.values()) for d in docs], dtype=float)
        norm = k1 * (1 - b + b * length / length.mean())
        postings = defaultdict(list)
        for i, d in enumerate(docs):
            for w, f in d.items():
                postings[w].append((i, f))
        self.index = {}
        for w, p in postings.items():
            ids = np.array([i for i, _ in p])
            f = np.array([x for _, x in p], dtype=float)
            idf = np.log(1 + (self.n - len(p) + 0.5) / (len(p) + 0.5))
            self.index[w] = (ids, idf * f * (k1 + 1) / (f + norm[ids]))

    def scores(self, query: str) -> np.ndarray:
        out = np.zeros(self.n)
        for w in set(tokens(query)):
            if w in self.index:
                ids, s = self.index[w]
                out[ids] += s
        return out


def rank(scores) -> np.ndarray:
    return np.argsort(-np.asarray(scores), kind="stable")


def rrf(rankings, k=60) -> np.ndarray:
    """Reciprocal Rank Fusion: cộng 1/(k + hạng). k=60 là giá trị thông dụng, không chỉnh theo bộ dev."""
    total = np.zeros(len(rankings[0]))
    for order in rankings:
        total[order] += 1 / (k + 1 + np.arange(len(order)))
    return rank(total)
