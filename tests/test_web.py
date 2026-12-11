import pytest
from fastapi.testclient import TestClient

from legalrag import llm, qa, web


@pytest.fixture(scope="module")
def lib():
    return web.Library(use_embedding=False)


def client(lib, reply):
    def chat(messages):
        if isinstance(reply, Exception):
            raise reply
        return reply(messages) if callable(reply) else reply
    return TestClient(web.create_app(lib, chat), base_url="http://127.0.0.1")


Q = "Báo cáo nguyên nhân sự cố an ninh mạng trong thời hạn bao nhiêu giờ?"


def dung(messages):
    blocks = messages[1]["content"].split("\n\n")[1:]
    n = next(i for i, b in enumerate(blocks, 1) if "72 giờ" in b)
    return f'TRÍCH [{n}]: "biện pháp khắc phục trong thời hạn 72 giờ"\nTRẢ LỜI: 72 giờ.'


def test_tra_loi_co_nguyen_van_va_dong_can_cu(lib):
    d = client(lib, dung).post("/api/ask", json={"question": Q, "date": "2026-12-12"}).json()
    assert not d["refused"] and d["date"] == "2026-12-12"
    assert any(l["hot"] and "72 giờ" in l["text"] for s in d["sources"] for l in s["lines"])


def test_tu_choi_kem_goi_y(lib):
    d = client(lib, qa.REFUSAL).post("/api/ask", json={"question": Q}).json()
    assert d["refused"] and not d["sources"] and not d["summary"] and len(d["related"]) == qa.RELATED


def test_loi_llm_va_du_lieu_vao(lib):
    assert client(lib, llm.LLMError("hỏng")).post("/api/ask", json={"question": Q}).status_code == 503
    c = client(lib, "")
    for bad in ({"question": ""}, {"question": "     "}, {"question": "x" * 501}, {"question": Q, "date": "hôm nay"}):
        assert c.post("/api/ask", json=bad).status_code == 422
    assert c.post("/api/ask", json={"question": Q, "date": "1990-01-01"}).status_code == 404
    assert c.get("/", headers={"Host": "la.example"}).status_code == 400


def test_xem_ca_dieu_dung_ngay(lib):
    c = client(lib, "")
    get = lambda node, date: c.get("/api/article", params={"node": node, "date": date})
    d = get("nd-331-2026/d31/k2", "2026-12-12").json()
    assert d["citation"] == "Điều 31 Nghị định 331/2026/NĐ-CP" and len(d["lines"]) > 3
    assert get("nd-331-2026/d31/k2", "2025-01-01").status_code == 404
    assert get("khong-co/d1", "2026-12-12").status_code == 404
    old, new = (" ".join(get("tt-50-2024/d8", x).json()["lines"]) for x in ("2026-02-28", "2026-03-01"))
    assert old != new


def test_van_ban_theo_ngay(lib):
    c = client(lib, "")
    at = lambda day: {d["id"] for d in c.get("/api/documents", params={"date": day}).json() if d["in_force"]}
    assert "luat-24-2018" in at("2026-06-30") and "luat-116-2025" not in at("2026-06-30")
    assert "luat-24-2018" not in at("2026-07-01") and "luat-116-2025" in at("2026-07-01")


def test_chung_kho_khi_luat_khong_doi(lib):
    assert lib.index("2026-12-11") is lib.index("2026-12-12")
    assert lib.index("2026-02-28") is not lib.index("2026-03-01")


def test_trang_chu(lib):
    r = client(lib, "").get("/")
    assert r.status_code == 200 and "innerHTML" not in r.text and "https://" not in r.text


def test_quy_dinh_duoc_dan_chieu(lib):
    from legalrag.retrieval.graph import cited
    ids = lambda node, date="2026-12-12": [n.id for _, n in cited(lib.cfg, lib.docs, node, date)]
    assert ids("luat-116-2025/d14/k4") == ["luat-116-2025/d13/k1", "luat-116-2025/d13/k2", "luat-116-2025/d13/k3"]
    assert "tt-50-2024/d10/k2@2026-03-01" in ids("tt-50-2024/d23/k1")        # đúng phiên bản tại ngày hỏi
    assert "tt-50-2024/d10/k2" in ids("tt-50-2024/d23/k1", "2026-02-28")
    c = client(lib, "")
    d = c.get("/api/article", params={"node": "luat-116-2025/d13/k1", "date": "2026-12-12", "exact": True}).json()
    assert d["citation"].startswith("Khoản 1 Điều 13") and d["lines"][0].startswith("1. ")
    d = client(lib, qa.REFUSAL).post("/api/ask", json={"question": "gỡ bỏ thông tin khi có yêu cầu của lực lượng chuyên trách"}).json()
    assert any(s["cites"] for s in d["related"])
