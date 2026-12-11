import json
from collections import Counter

import pytest

from legalrag.ingest.__main__ import ROOT, load
from legalrag.retrieval import chunking as ch

CFG, DOCS = load()
DATE = "2026-12-11"
CORPUS = ch.corpus(CFG, DOCS, DATE)


def test_kho_chi_gom_phan_con_hieu_luc():
    ids = {n.id for ns in CORPUS.values() for n in ns}
    assert "luat-24-2018" not in CORPUS
    assert not any(i.startswith(("tt-09-2020/d25", "nd-331-2026/pl")) for i in ids)
    assert "tt-50-2024/d8/k4" not in ids and "tt-50-2024/d8/k4@2026-03-01" in ids
    assert {n.id for n in CORPUS["tt-77-2025"] if n.type == "dieu"} == {"tt-77-2025/d11", "tt-77-2025/d12"}


@pytest.mark.parametrize("name", ch.STRATEGIES)
def test_khong_mat_noi_dung(name):
    """Mọi tiếng trong kho đều xuất hiện ở các đoạn, ít nhất bằng số lần trong văn bản."""
    for key, nodes in CORPUS.items():
        need = Counter(w for n in nodes if not (name.startswith("cau_truc") and n.type in ("chuong", "muc", "dieu"))
                       for l in n.lines for w in l.split())
        have = Counter(w for c in ch.STRATEGIES[name](key, nodes, CFG) for w in c.text.split())
        assert not need - have, (key, list((need - have).items())[:5])


@pytest.mark.parametrize("name", ch.STRATEGIES)
def test_doan_khong_qua_dai(name):
    for c in ch.build(name, CFG, DOCS, DATE):
        body = c.text.split("\n", 1)[-1] if name.startswith("cau_truc") else c.text
        assert len(body.split()) <= ch.MAX_WORDS + 60, c.id


def test_dap_an_trong_bo_dev_ton_tai_va_tim_duoc():
    sizes = ch.gold_sizes(CFG, DOCS, DATE)
    chunks = ch.build("cau_truc", CFG, DOCS, DATE)
    for line in (ROOT / "data/eval/dev.jsonl").read_text(encoding="utf-8").splitlines():
        q = json.loads(line)
        for g in q["gold"]:
            assert g in sizes, g
            assert any(ch.covers(c, g, sizes) for c in chunks), g
