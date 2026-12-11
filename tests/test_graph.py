import pytest

from legalrag.ingest.__main__ import load
from legalrag.retrieval import chunking, graph

NUM = {"50/2024/TT-NHNN": "tt-50-2024"}


@pytest.mark.parametrize("line, node, want", [
    ("theo khoản 1, 2 và khoản 4 Điều 13 của Luật này", "l/d1/k1", ["l/d13/k1", "l/d13/k2", "l/d13/k4"]),
    ("quy định tại khoản 5 và khoản 6 Điều này", "l/d15/k4", ["l/d15/k5", "l/d15/k6"]),
    ("từ khoản 1 đến khoản 3 Điều 5 Luật này", "l/d1", ["l/d5/k1", "l/d5/k2", "l/d5/k3"]),
    ("điểm b và điểm c khoản 2 Điều này", "l/d10/k4", ["l/d10/k2/b", "l/d10/k2/c"]),
    ("tại các điểm a, đ khoản này", "l/d9/k2/e", ["l/d9/k2/a", "l/d9/k2/đ"]),
    ("Điều 29 và Điều 30 Nghị định này", "l/d1", ["l/d29", "l/d30"]),
    ("khoản 1 Điều 4, Điều 7 Thông tư số 50/2024/TT-NHNN", "l/d1", ["tt-50-2024/d4/k1", "tt-50-2024/d7"]),
    ("khoản 1 Điều 66 của Luật Bầu cử đại biểu Quốc hội", "l/d1", []),
    ("Điều 7 Thông tư số 99/2019/TT-NHNN", "l/d1", []),
    ("theo Phụ lục 01 ban hành kèm theo Thông tư này", "l/d1", ["l/pl01"]),
])
def test_doc_dan_chieu(line, node, want):
    assert graph.references(line, node, NUM) == want


def test_do_thi_tren_kho_that():
    cfg, docs = load()
    units = list(dict.fromkeys(c.node for c in chunking.build("cau_truc", cfg, docs, "2026-12-11")))
    g = graph.build(cfg, docs, "2026-12-11", units)
    assert "luat-116-2025/d13/k1" in g.out["luat-116-2025/d14/k4"]
    assert "luat-116-2025/d14/k4" in g.inn["luat-116-2025/d13/k1"]
    assert all(v in units for vs in g.out.values() for v in vs) and set(g.out) <= set(units)
    assert not any(u.startswith("luat-116-2025/d43") for u in g.out)      # điều sửa đổi các luật khác
    assert not any(u in vs for u, vs in g.out.items())
