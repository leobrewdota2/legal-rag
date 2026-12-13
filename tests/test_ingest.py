import pytest

from legalrag.ingest.__main__ import ROOT, load
from legalrag.ingest.parser import Line, Parser, parse_file, read_docx
from legalrag.ingest.versions import citation, in_force, render

CFG, DOCS = load()
T50 = DOCS["tt-50-2024"].nodes


def node(doc, path):
    return next(n for n in DOCS[doc].nodes if n.id == f"{doc}/{path}")


@pytest.mark.parametrize("key", CFG)
def test_khong_mat_dong_nao(key):
    """Mỗi dòng trong file Word nằm ở đúng một nút hoặc trong phần bỏ qua có chủ đích."""
    p = parse_file(key, CFG[key], ROOT)
    lines = read_docx(ROOT / CFG[key]["file"])
    used = sorted([i for n in p.nodes for i in n.line_nos] + [l.n for l in p.skipped])
    assert used == [l.n for l in lines]
    assert [l for n in p.nodes for l in n.lines] == [l.text for l in lines if l.n not in {s.n for s in p.skipped}] or \
        sorted(l for n in p.nodes for l in n.lines) == sorted(l.text for l in lines if l.n not in {s.n for s in p.skipped})


@pytest.mark.parametrize("key", CFG)
def test_phan_bo_qua_khong_chua_dieu_khoan(key):
    p = parse_file(key, CFG[key], ROOT)
    assert not [l.text for l in p.skipped if l.text.startswith(("Điều ", "Chương ", "PHỤ LỤC"))]


@pytest.mark.parametrize("key", CFG)
def test_du_dieu_va_dung_thu_tu(key):
    nums = [n.number for n in DOCS[key].nodes if n.type == "dieu" and "@" not in n.id]
    assert nums == [str(i) for i in range(1, CFG[key]["articles"] + 1)]
    assert all(n.title for n in DOCS[key].nodes if n.type in ("chuong", "muc", "dieu"))


@pytest.mark.parametrize("key", CFG)
def test_id_duy_nhat_va_cha_ton_tai(key):
    ids = [n.id for n in DOCS[key].nodes]
    assert len(ids) == len(set(ids))
    assert all(n.parent is None or n.parent in ids for n in DOCS[key].nodes)


@pytest.mark.parametrize("key", CFG)
def test_moi_thoi_diem_chi_mot_phien_ban(key):
    for date in ("2019-06-01", "2021-06-01", "2025-03-01", "2025-08-01", "2026-03-01", "2026-06-30", "2026-07-01", "2026-12-11"):
        live = [n.id.split("@")[0] for n in DOCS[key].nodes if in_force(n, date)]
        assert len(live) == len(set(live)), date


def test_ngay_hieu_luc_luat_moi_va_cu():
    new, old = node("luat-116-2025", "d1"), node("luat-24-2018", "d1")
    assert (in_force(old, "2026-06-30"), in_force(new, "2026-06-30")) == (True, False)
    assert (in_force(old, "2026-07-01"), in_force(new, "2026-07-01")) == (False, True)


def test_ngay_hieu_luc_khop_loi_van_trong_luat():
    vn = lambda d: "ngày {2} tháng {1} năm {0}".format(*d.split("-"))
    for key, path in (("luat-24-2018", "d43/k1"), ("nd-331-2026", "d38"), ("tt-09-2020", "d56"), ("tt-50-2024", "d22")):
        text = render(DOCS[key].nodes, f"{key}/{path}") if any(n.id == f"{key}/{path}" for n in DOCS[key].nodes) else ""
        if key == "tt-09-2020" and "hiệu lực" not in text:
            text = "\n".join(l for n in DOCS[key].nodes for l in n.lines)
        want = vn(CFG[key]["valid_from"])
        assert want in text or want.replace("tháng 0", "tháng ") in text, key


def test_dieu_bi_bai_bo():
    d25 = node("tt-09-2020", "d25")
    assert in_force(d25, "2024-12-31") and not in_force(d25, "2025-01-01")
    assert all(not in_force(n, "2025-01-01") for n in DOCS["tt-09-2020"].nodes if n.id.startswith("tt-09-2020/d25/"))


def test_so_lenh_sua_doi():
    # TT 77: Đ1(2) Đ2(1) Đ3(1) Đ4(3) Đ5(3) Đ6(3) Đ7(3) Đ8(1) Đ9(1) + 3 phụ lục
    assert DOCS["tt-77-2025"].applied == 21


def test_diem_c_khoan_5_dieu_11_tt50_ap_dung_tu_01_07_2026():
    """Nhóm quyết định 13/12/2026: bản sửa của TT 77 áp dụng theo lộ trình của TT 50, không từ 01/03/2026."""
    live = lambda d: [n.id for n in T50 if n.id.startswith("tt-50-2024/d11/k5/c") and in_force(n, d)]
    assert live("2026-03-01") == live("2026-06-30") == []
    assert live("2026-07-01") == ["tt-50-2024/d11/k5/c@2026-07-01"]


def test_tra_loi_theo_thoi_diem():
    old, new = render(T50, "tt-50-2024/d8", "2026-02-28"), render(T50, "tt-50-2024/d8", "2026-03-01")
    assert "1a. Kiểm soát phiên bản" not in old and "1a. Kiểm soát phiên bản" in new
    assert new.index("1a. Kiểm soát") < new.index("\n2. ")
    assert "Tiền di động" not in render(T50, "tt-50-2024/d1", "2026-02-28")
    assert "Tiền di động" in render(T50, "tt-50-2024/d1", "2026-03-01")
    assert "chi nhánh tỉnh, thành phố" in render(T50, "tt-50-2024/d21", "2026-02-28")
    assert "C2" not in render(T50, "tt-50-2024/pl01", "2026-06-30")
    assert "C2" in render(T50, "tt-50-2024/pl01@2026-07-01", "2026-07-01")


def test_noi_dung_moi_khong_con_ngoac_kep_thua():
    for n in T50:
        if n.amended_from and n.type != "phu_luc":
            t = "\n".join(n.lines)
            assert t.count("“") == t.count("”"), n.id


def test_trich_dan():
    n = node("luat-116-2025", "d15/k4/e")
    assert citation(DOCS["luat-116-2025"].nodes, n, "Luật An ninh mạng 2025") == "Điểm e khoản 4 Điều 15 Luật An ninh mạng 2025"


def test_bieu_mau_khong_la_can_cu():
    assert not any(n.normative for n in DOCS["nd-331-2026"].nodes if n.id.startswith("nd-331-2026/pl"))
    assert all(n.normative for n in T50)


def test_so_khong_noi_tiep_khong_thanh_khoan():
    p = Parser("x").run([Line(0, "Điều 1. A"), Line(1, "1. Một"), Line(2, "10. Không phải khoản"), Line(3, "2. Hai")])
    assert [n.id for n in p.nodes] == ["x/d1", "x/d1/k1", "x/d1/k2"]
    assert p.warnings
