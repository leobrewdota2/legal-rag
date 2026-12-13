import copy

from legalrag import regression, tracking

BASE = tracking.RESULTS / "qa_dev.csv"


def row(q, gold="d1/k1", **kw):
    r = {"cau_hoi": q, "dap_an": gold, "giay": "5.0", "tu_choi": "0", "loi": "", "tim_thay": "1",
         "dan_dung": "1", "noi_dung_dung": "1", "nguon_dan": "Khoản 1 Điều 1", "ly_do": "", "tra_loi": "TRẢ LỜI: a"}
    r.update(kw)
    return r


def test_so_voi_chinh_no_khong_doi():
    rows = regression.read(BASE)
    rep = regression.compare(rows, copy.deepcopy(rows))
    assert rep.compared == len(rows) and not rep.changes and rep.answer_changed == 0
    assert rep.old_totals["noi_dung_dung"] == 28 and rep.old_totals["tu_choi_dung"] == 14    # như experiments/README.md


def test_phat_hien_cau_xau_di_va_tot_len():
    old = [row("a"), row("b", noi_dung_dung="0"), row("c", gold="")]
    new = [row("a", dan_dung="0", tra_loi="khác"), row("b"), row("c", gold="", tu_choi="1")]
    rep = regression.compare(old, new)
    assert [(c.question, c.worse) for c in rep.worse] == [("a", ["dan_dung"])]
    assert {c.question for c in rep.better} == {"b", "c"}
    assert rep.answer_changed == 1
    text = regression.format_report(rep)
    assert "1 câu xấu đi, 2 câu tốt lên" in text and "dẫn đúng điều khoản: 2 -> 1 (-1)" in text


def test_tu_choi_nham_va_loi_la_xau_di():
    rep = regression.compare([row("a"), row("b")], [row("a", tu_choi="1", ly_do="x"), row("b", loi="hết giờ")])
    assert {c.question: c.worse for c in rep.worse} == {"a": ["khong_tu_choi"], "b": ["khong_loi"]}


def test_chay_mot_phan_khong_bao_thieu_cau():
    old = [row("a"), row("b")]
    assert regression.compare(old, [row("a")], partial=True).missing == []
    assert regression.compare(old, [row("a")]).missing == ["b"]


def test_cot_thieu_o_ban_cu_thi_khong_so():
    old = row("a")
    del old["noi_dung_dung"]
    rep = regression.compare([old], [row("a")])
    assert not rep.changes and "noi_dung_dung" not in rep.old_totals


def test_ghi_roi_doc_lai(tmp_path):
    p = tmp_path / "x.csv"
    regression.save([row("a")], p)
    assert regression.read(p) == [row("a")]
