"""Chấm điểm truy hồi, dùng chung cho các thí nghiệm."""
import csv
import json
import random
from pathlib import Path

from . import chunking

ROOT = Path(__file__).resolve().parents[3]
DATE = "2026-12-11"
BUDGET = 600       # số token đưa cho LLM; so sánh công bằng khi các đoạn dài ngắn khác nhau
METRICS = ("recall@1", "recall@5", f"recall@{BUDGET}token", "mrr@10")


def questions(sizes):
    lines = (ROOT / "data/eval/dev.jsonl").read_text(encoding="utf-8").splitlines()
    qs = [json.loads(l) for l in lines if l.strip()]
    bad = [g for q in qs for g in q["gold"] if g not in sizes]
    if bad:
        raise SystemExit(f"Đáp án trỏ tới điều khoản không có trong kho: {bad}")
    return qs


def score(order, gold, chunks, tok, sizes) -> dict:
    """Điểm của một câu hỏi. order: chỉ số đoạn, xếp từ liên quan nhất."""
    ok = [any(chunking.covers(chunks[j], g, sizes) for g in gold) for j in order[:60]]
    r = next((i for i, x in enumerate(ok[:10], 1) if x), None)
    total = k = 0
    for j in order[:60]:
        total += tok[j]
        if k and total > BUDGET:
            break
        k += 1
    return {"rank": r, "recall@1": float(r == 1), "recall@5": float(bool(r and r <= 5)),
            f"recall@{BUDGET}token": float(any(ok[:k])), "mrr@10": 1 / r if r else 0.0}


def mean(scores, metric):
    return sum(s[metric] for s in scores) / len(scores)


def compare(a, b, metric, n=5000):
    """Chênh lệch trung bình a - b theo từng câu, kèm khoảng tin cậy 95% (bootstrap ghép cặp)."""
    d = [x[metric] - y[metric] for x, y in zip(a, b)]
    rng = random.Random(0)
    m = sorted(sum(rng.choices(d, k=len(d))) / len(d) for _ in range(n))
    return sum(d) / len(d), m[int(.025 * n)], m[int(.975 * n)]


def print_compare(label, a, b):
    for metric in METRICS[1:]:
        x, lo, hi = compare(a, b, metric)
        print(f"{label} {metric}: {x:+.3f} (khoảng tin cậy 95%: {lo:+.3f} đến {hi:+.3f})")


def save(name, results, qs):
    """results: {tên cấu hình: điểm từng câu}."""
    out = ROOT / "experiments/results"
    out.mkdir(parents=True, exist_ok=True)
    with open(out / f"{name}.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["cau_hinh", *METRICS])
        w.writerows([k, *(round(mean(s, m), 3) for m in METRICS)] for k, s in results.items())
    with open(out / f"{name}_tung_cau.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["cau_hoi", "dap_an", *results])
        w.writerows([q["q"], " ".join(q["gold"]), *(s[i]["rank"] or "" for s in results.values())]
                    for i, q in enumerate(qs))
    from .. import tracking
    tracking.record(name)
