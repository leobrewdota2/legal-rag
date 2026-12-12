import io

import pytest
from openpyxl import Workbook

from legalrag import eval_set
from legalrag.eval_set import COLUMNS, MANY, NONE, ONE, to_id
from legalrag.ingest.__main__ import load


@pytest.fixture(scope="module")
def kho():
    return load()


@pytest.mark.parametrize("text, node", [
    ("Khoản 3 Điều 19 Luật 116/2025", "luat-116-2025/d19/k3"),
    ("khoản 3 điều 19 Luật An ninh mạng 2025", "luat-116-2025/d19/k3"),
    ("Điểm d khoản 9 Điều 7 Thông tư 50/2024", "tt-50-2024/d7/k9/d"),
    ("Khoản 1a Điều 8 Thông tư 50/2024/TT-NHNN", "tt-50-2024/d8/k1a"),
    ("Điều 8 TT 50/2024", "tt-50-2024/d8"),
    ("Phụ lục 01 Thông tư 50/2024", "tt-50-2024/pl01"),
    ("Khoản 2 Điều 31 Nghị định 331/2026", "nd-331-2026/d31/k2"),
    ("Điều 5 Thông tư 9/2020", "tt-09-2020/d5"),
])
def test_doc_can_cu_thanh_ma(kho, text, node):
    assert to_id(text, *kho, "2026-12-12") == (node, "")


@pytest.mark.parametrize("text, date, why", [
    ("Khoản 3 Điều 19 Luật 116/2025", "2026-06-30", "không có hiệu lực"),
    ("Khoản 1 Điều 5 Luật 24/2018", "2026-12-12", "không có hiệu lực"),
    ("Khoản 1a Điều 8 Thông tư 50/2024", "2026-02-28", "không có hiệu lực"),
    ("Khoản 99 Điều 19 Luật 116/2025", "2026-12-12", "không có"),
    ("Khoản 3 Điều 19", "2026-12-12", "không rõ văn bản"),
    ("Khoản 3 Luật 116/2025", "2026-12-12", "thiếu số Điều"),
    ("Mẫu số 01 Phụ lục Nghị định 331/2026", "2026-12-12", "thiếu số Điều"),
    ("Điều 1 Thông tư 77/2025", "2026-12-12", "điều sửa đổi"),
])
def test_bao_loi_can_cu_sai(kho, text, date, why):
    node, err = to_id(text, *kho, date)
    assert node == "" and why in err


def _file(*rows):
    wb = Workbook()
    ws = wb.active
    ws.title = eval_set.SHEET
    ws.append(list(COLUMNS.values()))
    for r in rows:
        ws.append([r.get(k) for k in COLUMNS])
    f = io.BytesIO()
    wb.save(f)
    f.seek(0)
    return f


def test_doc_file_bo_dong_vi_du_va_bao_loi_theo_dong(kho):
    f = _file({"stt": "VD", "q": "Ví dụ", "kind": ONE, "basis": "Khoản 3 Điều 19 Luật 116/2025", "answer": "x"},
              {"stt": 1, "q": "Phải báo cho ai?", "kind": ONE, "basis": "Khoản 3 Điều 19 Luật 116/2025", "answer": "Lực lượng"},
              {"stt": 2, "q": "Thuế  thu nhập?", "kind": NONE},
              {"stt": 3, "q": "Câu thiếu căn cứ", "kind": ONE, "answer": "x"},
              {"stt": 4, "q": "Hai bước", "kind": MANY, "basis": "Khoản 4 Điều 14 Luật 116/2025", "answer": "x"},
              {"stt": 5, "q": "Phải báo cho ai?", "kind": ONE, "basis": "Khoản 3 Điều 19 Luật 116/2025", "answer": "x"},
              {"stt": 6, "q": "Theo luật cũ", "kind": ONE, "date": "30/06/2026", "basis": "Khoản 1 Điều 5 Luật 24/2018", "answer": "x"},
              {"stt": 7},
              )
    qs, errors = eval_set.check(eval_set.read(f), *kho)
    assert [(q["stt"], q["q"], q["gold"], q["date"]) for q in qs] == [
        (1, "Phải báo cho ai?", ["luat-116-2025/d19/k3"], eval_set.DEFAULT_DATE),
        (2, "Thuế thu nhập?", [], eval_set.DEFAULT_DATE),
        (6, "Theo luật cũ", ["luat-24-2018/d5/k1"], "2026-06-30")]
    assert errors == ["Dòng 5: thiếu căn cứ", "Dòng 6: loại nhiều điều khoản cần ít nhất hai căn cứ",
                      "Dòng 7: trùng câu hỏi ở dòng 3"]
