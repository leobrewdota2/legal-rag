"""Thí nghiệm 3: RAG thường, Parent-Document Retriever, GraphRAG. Chạy: python experiments/tn3_retrieval.py

Các tham số được chốt trước khi xem điểm, không chỉnh theo bộ dev.
"""
import csv
import json
import sys
from collections import Counter

from legalrag import tracking
from legalrag.ingest.__main__ import load
from legalrag.retrieval import chunking, embed, graph
from legalrag.retrieval.bm25 import BM25, rank, rrf
from legalrag.retrieval.evaluate import DATE, ROOT, compare, questions

sys.stdout.reconfigure(encoding="utf-8")
BUDGETS = (600, 1800)    # token; 1800 gần bằng phần hệ thống đang dành cho các nguồn
SEEDS, PER_SEED = 5, 2   # GraphRAG: mở rộng từ 5 khoản đầu, mỗi khoản tối đa 2 khoản có dẫn chiếu
RESTART = 0.5            # GraphRAG lan truyền: xác suất quay về kết quả tìm kiếm


def main():
    cfg, docs = load()
    sizes = chunking.gold_sizes(cfg, docs, DATE)
    chunks = chunking.build("cau_truc", cfg, docs, DATE)
    texts = [c.text for c in chunks]
    g = graph.build(cfg, docs, DATE, dict.fromkeys(c.node for c in chunks))
    tok, bm, vec = embed.token_lengths(texts), BM25(texts), embed.encode_cached(texts)

    # Tài liệu cha: cả điều (hoặc phụ lục)
    parent_of, parents, ptok = [], {}, Counter()
    for c, t in zip(chunks, tok):
        p = "/".join(c.node.split("/")[:2]).split("@")[0]
        parent_of.append(p)
        parents.setdefault(p, chunking.Chunk(p, c.doc, "", Counter(), p)).chars.update(c.chars)
        ptok[p] += t

    def near(u):
        return list(g.out.get(u, {})) + list(g.inn.get(u, {}))

    def first_chunks(order):
        """Đoạn đứng cao nhất của từng khoản, theo thứ hạng."""
        best = {}
        for j in order:
            best.setdefault(chunks[j].node, j)
        return best

    def rag(order):
        return order

    def graph_near(order):
        best, pos = first_chunks(order), {}
        for i, j in enumerate(order):
            pos.setdefault(chunks[j].node, i)
        out, units = [], list(best)
        for u in units[:SEEDS]:
            out += [best[u]] + [best[v] for v in sorted(near(u), key=pos.get)[:PER_SEED]]
        return list(dict.fromkeys(out + order))

    def graph_walk(order):
        best = first_chunks(order)
        seed = {u: 1 / (60 + i) for i, u in enumerate(list(best)[:20])}
        total = sum(seed.values())
        seed = {u: s / total for u, s in seed.items()}
        p = dict(seed)
        for _ in range(30):
            q = Counter({u: RESTART * s for u, s in seed.items()})
            for u, s in p.items():
                n = near(u) or [u]
                for v in n:
                    q[v] += (1 - RESTART) * s / len(n)
            p = q
        return list(dict.fromkeys([best[u] for u in sorted(p, key=lambda u: (-p[u], list(best).index(u)))] + order))

    def found(items, cost, gold, budget):
        """Các điều khoản đáp án nằm trong phần vừa ngân sách token."""
        total, got = 0, set()
        for i, c in enumerate(items):
            total += cost[i]
            if i and total > budget:
                break
            got |= {x for x in gold if chunking.covers(c, x, sizes)}
        return got

    two = [json.loads(l) for l in (ROOT / "data/eval/dev_hai_buoc.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    bad = [x for q in two for x in q["gold"] if x not in sizes]
    if bad:
        raise SystemExit(f"Đáp án trỏ tới điều khoản không có trong kho: {bad}")
    rows, res = [], {}
    for setname, qs in (("mot_buoc", questions(sizes)), ("hai_buoc", two)):
        qv = embed.encode([q["q"] for q in qs])
        for q, v in zip(qs, qv):
            order = [int(j) for j in rrf([rank(bm.scores(q["q"])), rank(vec @ v)])]
            runs = {n: ([chunks[j] for j in o[:200]], [tok[j] for j in o[:200]])
                    for n, o in (("rag", rag(order)), ("graph_ke", graph_near(order)), ("graph_lan", graph_walk(order)))}
            ps = list(dict.fromkeys(parent_of[j] for j in order[:200]))
            runs["cha"] = ([parents[p] for p in ps], [ptok[p] for p in ps])
            row = {"bo": setname, "cau_hoi": q["q"], "dap_an": " ".join(q["gold"])}
            for n, (items, cost) in runs.items():
                for b in BUDGETS:
                    got = found(items, cost, q["gold"], b)
                    # bộ một bước: các đáp án là phương án thay nhau; bộ hai bước: cần đủ cả hai
                    ok = float(bool(got)) if setname == "mot_buoc" else float(len(got) == len(q["gold"]))
                    res.setdefault((setname, n, b), []).append({"x": ok})
                    row[f"{n}@{b}"] = int(ok)
            rows.append(row)
    out = ROOT / "experiments/results/tn3_retrieval.csv"
    with open(out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, rows[0])
        w.writeheader()
        w.writerows(rows)
    tracking.record("tn3_retrieval")
    print(f"Đồ thị: {len({c.node for c in chunks})} nút, {sum(map(len, g.out.values()))} dẫn chiếu")
    strip = lambda vs: {chunking.base_id(v) for v in vs}
    linked = sum(any(q["gold"][1] in strip(near(u)) for u in g.out if chunking.base_id(u) == q["gold"][0]) for q in two)
    print(f"Bộ hai bước: {linked}/{len(two)} cặp có cạnh trực tiếp trong đồ thị")
    for (s, n, b), xs in res.items():
        print(f"{s:9} {n:10} {b:5} token: {sum(x['x'] for x in xs):.0f}/{len(xs)}")
    for s in ("mot_buoc", "hai_buoc"):
        for n in ("cha", "graph_ke", "graph_lan"):
            for b in BUDGETS:
                d, lo, hi = compare(res[s, n, b], res[s, "rag", b], "x")
                print(f"{s} {n} - rag @{b}: {d:+.3f} (khoảng tin cậy 95%: {lo:+.3f} đến {hi:+.3f})")


if __name__ == "__main__":
    main()
