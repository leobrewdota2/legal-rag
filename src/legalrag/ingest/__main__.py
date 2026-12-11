"""Chạy: python -m legalrag.ingest   (từ thư mục gốc dự án)

Đọc config/documents.json, ghi data/processed/<văn bản>.json và data/processed/can_duyet.md.
"""
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

from . import versions
from .parser import parse_file

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "data" / "processed"


def load():
    cfg = json.loads((ROOT / "config/documents.json").read_text(encoding="utf-8"))
    docs = {}
    for key, c in cfg.items():
        docs[key] = parse_file(key, c, ROOT)
        versions.set_dates(docs[key], c)
    for key, c in cfg.items():
        if "amends" in c:
            docs[key].applied = versions.amend(docs[c["amends"]], docs[key], c)
    return cfg, docs


def _bare(w):
    s = unicodedata.normalize("NFD", w.replace("đ", "d"))
    return "".join(ch for ch in s if not unicodedata.combining(ch))


def ocr_suspects(target, others):
    """Cặp tiếng trong văn bản quét chưa từng gặp ở văn bản khác, nhưng có cặp chỉ khác dấu thì gặp nhiều."""
    words = lambda t: re.findall(r"[^\W\d_]+", t.lower())
    known, forms, syll = Counter(), {}, Counter()
    for t in others:
        w = words(t)
        syll.update(w)
        for pair in zip(w, w[1:]):
            known[pair] += 1
    for pair in known:
        forms.setdefault(tuple(map(_bare, pair)), []).append(pair)
    out = {}
    for line in target:
        w = words(line)
        for pair in zip(w, w[1:]):
            if pair in known:
                continue
            best = max((p for p in forms.get(tuple(map(_bare, pair)), [])), key=known.get, default=None)
            if best and known[best] >= 3 and sum(a != b for a, b in zip(pair, best)) == 1:
                out.setdefault((" ".join(pair), "có thể là: " + " ".join(best)), line)
        for x in w:
            if x not in syll and not x.isascii():
                out.setdefault((x, "tiếng không có trong văn bản khác"), line)
    return out


def main():
    cfg, docs = load()
    OUT.mkdir(parents=True, exist_ok=True)
    review = ["# Các chỗ cần người duyệt", "", "File này do `python -m legalrag.ingest` tạo ra, đừng sửa tay.", ""]
    for key, p in docs.items():
        c = cfg[key]
        rows = []
        for n in p.nodes:
            d = n.to_dict()
            d["citation"] = versions.citation(p.nodes, n, c["name"])
            d["in_force_ever"] = n.valid_to is None or n.valid_from < n.valid_to
            rows.append(d)
        meta = {k: c.get(k) for k in ("number", "name", "file", "valid_from", "valid_to", "amends")}
        (OUT / f"{key}.json").write_text(
            json.dumps({"doc": key, **meta, "nodes": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
        cnt = Counter(n.type for n in p.nodes)
        print(f"{key}: " + ", ".join(f"{v} {k}" for k, v in cnt.items()) + f" | cảnh báo {len(p.warnings)}")
        review += [f"## {c['name']}", ""]
        review += [f"- {w}" for w in p.warnings]
        review += [f"- Chưa từng có hiệu lực (bị sửa trước ngày áp dụng): {n.id}, dự kiến {n.valid_from}, bị thay {n.valid_to}"
                   for n, r in zip(p.nodes, rows) if not r["in_force_ever"]]
        if c.get("ocr"):
            sus = ocr_suspects([l for n in p.nodes for l in n.lines],
                               [l for k, q in docs.items() if k != key for n in q.nodes
                                if not (n.amended_from or "").startswith(key) for l in n.lines])
            review += [f"- Nghi lỗi quét chữ: **{w}** ({why}) — {line[:110]}" for (w, why), line in sus.items()]
        review.append("")
    (OUT / "can_duyet.md").write_text("\n".join(review), encoding="utf-8")


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    main()
