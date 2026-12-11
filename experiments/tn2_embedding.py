"""Thí nghiệm 2: embedding và tìm kiếm kết hợp. Chạy: python experiments/tn2_embedding.py"""
import sys

from legalrag.ingest.__main__ import load
from legalrag.retrieval import chunking, embed
from legalrag.retrieval.bm25 import BM25, rank, rrf
from legalrag.retrieval.evaluate import DATE, METRICS, mean, print_compare, questions, save, score

sys.stdout.reconfigure(encoding="utf-8")
MODELS = {"bi-encoder": embed.MODEL, "phobert": "vinai/phobert-base-v2"}


def main():
    cfg, docs = load()
    sizes = chunking.gold_sizes(cfg, docs, DATE)
    qs = questions(sizes)
    queries = [q["q"] for q in qs]
    results, dense = {}, {}
    data = {s: [c for c in chunking.build(s, cfg, docs, DATE)] for s in ("cau_truc", "co_dinh")}
    for mname, model in list(MODELS.items()):           # lần lượt từng model cho đỡ tốn bộ nhớ
        try:
            qv = embed.encode_cached(queries, model)
        except OSError as e:
            print(f"BỎ QUA {model}: chưa tải được về máy ({type(e).__name__})")
            del MODELS[mname]
            continue
        for s, chunks in data.items():
            dense[s, mname] = qv @ embed.encode_cached([c.text for c in chunks], model).T
        embed.load.cache_clear()
    for s, chunks in data.items():
        texts = [c.text for c in chunks]
        tok = embed.token_lengths(texts)
        bm = BM25(texts)
        kw = [rank(bm.scores(q)) for q in queries]
        vec = {m: [rank(x) for x in dense[s, m]] for m in MODELS}
        runs = {"bm25": kw, **vec, **{f"bm25+{m}": [rrf([a, b]) for a, b in zip(kw, vec[m])] for m in MODELS}}
        for name, orders in runs.items():
            sc = [score(o, q["gold"], chunks, tok, sizes) for o, q in zip(orders, qs)]
            results[f"{s}/{name}"] = sc
            print(f"{s}/{name:16}", {m: round(mean(sc, m), 3) for m in METRICS}, flush=True)
    save("tn2_embedding", results, qs)
    for s in data:
        if "phobert" in MODELS:
            print_compare(f"{s}: bi-encoder - phobert", results[f"{s}/bi-encoder"], results[f"{s}/phobert"])
        print_compare(f"{s}: bm25+bi-encoder - bi-encoder", results[f"{s}/bm25+bi-encoder"], results[f"{s}/bi-encoder"])
    for q, sc in zip(qs, results["cau_truc/bm25+bi-encoder"]):
        if not sc["recall@5"]:
            print("TRƯỢT", sc["rank"], q["q"], q["gold"])


if __name__ == "__main__":
    main()
