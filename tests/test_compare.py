import pytest
from fastapi.testclient import TestClient

from legalrag import compare, web
from legalrag.ingest.__main__ import load


@pytest.fixture(scope="module")
def kho():
    return load()


def by_node(changes):
    return {c["node"]: c for c in changes}


def test_thong_tu_77_sua_thong_tu_50(kho):
    c = by_node(compare.diff(*kho, "tt-50-2024", "2026-02-28", "2026-03-01"))
    them = c["tt-50-2024/d8/k1a"]
    assert them["kind"] == compare.ADDED and them["by"].startswith("Khoản 1 Điều 5 Thông tư 77/2025")
    assert them["from"] == "2026-03-01" and not them["old"] and them["new"]
    sua = c["tt-50-2024/d1/k1"]
    assert sua["kind"] == compare.CHANGED and ("+", "\nd) Hoạt động cung ứng dịch vụ Tiền di động;") in sua["diff"]
    # nối lại phần giữ nguyên và phần thêm thì ra đúng nguyên văn mới
    assert "".join(t for op, t in sua["diff"] if op != "-") == "\n".join(sua["new"])
    assert "".join(t for op, t in sua["diff"] if op != "+") == "\n".join(sua["old"])
    # khoản có từ 01/01/2025, nhưng phần được thêm chỉ áp dụng từ 01/03/2026
    assert sua["from"] == "2026-03-01"
    assert by_node(compare.diff(*kho, "tt-50-2024", "2025-01-01", "2026-12-12"))["tt-50-2024/d3/k3"]["from"] == "2026-07-01"


def test_khong_doi_thi_khong_liet_ke(kho):
    assert compare.diff(*kho, "tt-50-2024", "2026-03-01", "2026-03-02") == []
    assert compare.diff(*kho, "luat-116-2025", "2026-07-01", "2026-12-12") == []


def test_bai_bo_va_lo_trinh(kho):
    bo = by_node(compare.diff(*kho, "tt-09-2020", "2024-12-31", "2025-01-01"))
    assert list(bo) == ["tt-09-2020/d25"] and bo["tt-09-2020/d25"]["kind"] == compare.REMOVED
    assert "Thông tư 50/2024" in bo["tt-09-2020/d25"]["note"]
    lo_trinh = by_node(compare.diff(*kho, "tt-50-2024", "2025-06-30", "2025-07-01"))
    assert lo_trinh["tt-50-2024/d8/k3"]["kind"] == compare.ADDED and lo_trinh["tt-50-2024/d8/k3"]["by"] == compare.SCHEDULED


def test_ca_van_ban_moi_chi_liet_ke_tung_dieu(kho):
    c = compare.diff(*kho, "tt-50-2024", "2024-12-31", "2025-01-01")
    assert c and all(x["type"] in ("dieu", "phu_luc") and x["kind"] == compare.ADDED for x in c)


def test_van_ban_sua_doi_khong_so_sanh_rieng(kho):
    with pytest.raises(ValueError, match="Thông tư 50/2024"):
        compare.diff(*kho, "tt-77-2025", "2026-02-28", "2026-03-01")


def test_ghep_dieu_theo_ten(kho):
    p = {x["new"]["number"]: x["old"] and x["old"]["number"] for x in compare.pairs(*kho, "luat-24-2018", "luat-116-2025")}
    assert p["2"] == "2" and p["18"] == "19" and p["19"] == "20" and p["1"] == "1"
    assert p["16"] is None          # "Phòng, chống xâm hại trẻ em" không phải "Phòng, chống tấn công mạng"
    assert p["11"] is None          # "Trách nhiệm ..." không phải "Thẩm định ..."


def test_api_so_sanh():
    c = TestClient(web.create_app(web.Library(use_embedding=False), lambda m: ""), base_url="http://127.0.0.1")
    d = c.get("/api/compare", params={"doc": "tt-50-2024", "old": "2026-02-28", "new": "2026-07-01"}).json()
    assert d["name"] == "Thông tư 50/2024/TT-NHNN" and any(x["node"] == "tt-50-2024/d8/k1a" for x in d["changes"])
    assert c.get("/api/compare", params={"doc": "khong-co", "old": "2026-01-01", "new": "2026-02-01"}).status_code == 404
    assert c.get("/api/compare", params={"doc": "tt-77-2025", "old": "2026-01-01", "new": "2026-07-01"}).status_code == 400
    g = c.get("/api/pairs", params={"old": "luat-24-2018", "new": "luat-116-2025"}).json()
    assert g["pairs"][1]["new"]["citation"] == "Điều 2 Luật An ninh mạng 2025"
    assert g["pairs"][1]["old"]["citation"] == "Điều 2 Luật An ninh mạng 2018"
    docs = c.get("/api/documents").json()
    assert next(v for v in docs if v["id"] == "tt-77-2025")["amends"] == "tt-50-2024"
