"""Thí nghiệm 1: so sánh cách cắt đoạn. Chạy: python experiments/tn1_chunking.py"""
import sys

from legalrag.ingest.__main__ import load
from legalrag.retrieval import chunking, embed
from legalrag.retrieval.bm25 import rank
from legalrag.retrieval.evaluate import DATE, METRICS, mean, print_compare, questions, save, score

sys.stdout.reconfigure(encoding="utf-8")


def main():
    cfg, docs = load()
    sizes = chunking.gold_sizes(cfg, docs, DATE)
    qs = questions(sizes)
    qv = embed.encode_cached([q["q"] for q in qs])
    results = {}
    for name in chunking.STRATEGIES:
        chunks = chunking.build(name, cfg, docs, DATE)
        texts = [c.text for c in chunks]
        tok = embed.token_lengths(texts)
        sims = qv @ embed.encode_cached(texts).T
        results[name] = [score(rank(x), q["gold"], chunks, tok, sizes) for x, q in zip(sims, qs)]
        print(name, {"so_doan": len(chunks), "token_tb": sum(tok) // len(tok), "qua_256_token": sum(t > 256 for t in tok),
                     **{m: round(mean(results[name], m), 3) for m in METRICS}}, flush=True)
    save("tn1_chunking", results, qs)
    for a in ("cau_truc", "cau_truc_gop"):
        for b in ("co_dinh", "de_quy"):
            print_compare(f"{a} - {b}", results[a], results[b])


if __name__ == "__main__":
    main()
