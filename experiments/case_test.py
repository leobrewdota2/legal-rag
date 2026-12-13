"""Chấm trang Phân tích tình huống trên bộ tình huống của nhóm (data/eval/tinh_huong.xlsx).

  python experiments/case_test.py kiem-tra   kiểm tra file tình huống, không cần LM Studio
  python experiments/case_test.py chay       phân tích từng tình huống, ghi file chấm experiments/results/case_test.xlsx (cần LM Studio)
  python experiments/case_test.py tong-hop   đọc file chấm sau khi hai người đã chấm, tính các chỉ số

Chỉ chạy một lần, ở cuối dự án: chỉnh hệ thống theo kết quả thì số liệu không còn khách quan.
"""
import argparse
import json
import sys
import time
from pathlib import Path

from legalrag import case, case_set, eval_set, llm
from legalrag.ingest.__main__ import load

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data/eval/tinh_huong.xlsx"
OUT = ROOT / "experiments/results/case_test.xlsx"
RAW = ROOT / "experiments/results/case_test.jsonl"
GRADES = ("Đúng", "Một phần", "Sai")
NOT_GRADED = "—"
# cột của file chấm: (khóa, tiêu đề, độ rộng); khóa None là cột người chấm điền
SHEET = [("stt", "STT", 6), ("desc", "Tình huống", 45), ("date", "Ngày", 11), ("basis", "Căn cứ nhóm ghi", 26),
         ("duties", "Nghĩa vụ nhóm ghi", 34), ("clarify", "Cần làm rõ nhóm ghi", 26),
         ("system", "Hệ thống phân tích", 70), ("found", "Tìm đủ căn cứ", 9), ("found_n", "Số căn cứ tìm thấy", 9),
         ("rank", "Căn cứ đầu tiên ở vị trí", 9), ("sec", "Giây", 7),
         (None, "Nghĩa vụ: Chấm 1", 11), (None, "Nghĩa vụ: Chấm 2", 11), (None, "Nghĩa vụ: Thống nhất", 11),
         (None, "Làm rõ: Chấm 1", 11), (None, "Làm rõ: Chấm 2", 11), (None, "Làm rõ: Thống nhất", 11), (None, "Ghi chú", 24)]
HOW = (
    "Chỉ chấm các ô nền vàng. Hàng có dấu — (hệ thống không tìm ra căn cứ nào của nhóm, hoặc bị lỗi) thì không chấm; máy đã tính là sai.",
    "Hai người chấm độc lập: người 1 điền các cột Chấm 1, người 2 điền các cột Chấm 2, không xem cột của nhau.",
    "Nghĩa vụ: chỉ xét các khoản có dấu ✓ (khoản nhóm ghi). Đúng: phần tóm tắt nêu đúng ai phải làm gì như cột Nghĩa vụ nhóm ghi. "
    "Một phần: đúng nhưng thiếu ý quan trọng, hoặc chỉ hiện nguyên văn mà không có tóm tắt. Sai: sai chủ thể, sai việc phải làm, sai con số.",
    "Làm rõ: xét các dòng \"Cần làm rõ\" của hệ thống. Đúng: có điểm nhóm ghi (hoặc điểm tương đương), không có dòng gây hiểu sai. "
    "Một phần: có ích nhưng thiếu điểm quan trọng hoặc có dòng thừa. Sai: không có điểm nào dùng được trong khi nhóm có ghi. "
    "Nhóm không ghi gì và hệ thống cũng không hỏi gì thì chấm Đúng.",
    "Khi hai người chấm khác nhau, cùng xem lại và ghi kết luận vào cột Thống nhất.",
)


def cases():
    if not SRC.exists():
        sys.exit(f"Chưa có {SRC}. Tạo file mẫu: .venv\\Scripts\\python.exe tools\\case_template.py")
    cfg, docs = load()
    return case_set.check(case_set.read(SRC), cfg, docs)


def kiem_tra():
    cs, errors = cases()
    for e in errors:
        print(e)
    kinds = {k: sum(c["kind"] == k for c in cs) for k in case_set.KINDS}
    print(f"\n{len(cs)} tình huống hợp lệ: " + ", ".join(f"{k} {v}" for k, v in kinds.items()) + f"; {len(errors)} lỗi.")
    if len(cs) < 15:
        print("Cần ít nhất 15 tình huống.")
    print(f"{sum(c['date'] < '2026-07-01' for c in cs)} tình huống xảy ra trước 01/07/2026; "
          f"{sum(bool(c['clarify']) for c in cs)} tình huống có thông tin cần làm rõ.")
    return 1 if errors else 0


def score(c, gold):
    """(tìm đủ, số căn cứ tìm thấy, vị trí đầu tiên) từ kết quả phân tích."""
    nodes = [f.source.node for f in c.findings]
    got = eval_set.covered(nodes, gold)
    rank = next((i for i, n in enumerate(nodes, 1) if eval_set.covered([n], gold)), None)
    return int(got == set(gold)), f"{len(got)}/{len(gold)}", rank or NOT_GRADED


def describe(c, gold):
    """Kết quả của hệ thống dạng chữ, đánh dấu ✓ các khoản trùng căn cứ nhóm ghi."""
    out = []
    for i, f in enumerate(c.findings, 1):
        mark = " ✓" if eval_set.covered([f.source.node], gold) else ""
        out.append(f"[{i}]{mark} {f.source.citation}")
        out.append(f"  Nghĩa vụ (AI): {f.duty}" if f.duty else f"  Nguyên văn: {f.lead}")
        out += [f"  Cần làm rõ: {x}" for x in f.conditions]
    return "\n".join(out)


def run(cs, index_for, chat=llm.chat):
    """Phân tích từng tình huống; index_for(ngày) trả về kho tìm kiếm của ngày đó."""
    rows, raw = [], []
    for i, x in enumerate(cs, 1):
        index = index_for(x["date"])         # dựng kho cho ngày mới không tính vào thời gian
        t, err, c = time.time(), "", None
        try:
            c = case.analyze(index, x["desc"], chat=chat)
            if c.blocked:
                err = f"bộ lọc đầu vào chặn ({c.blocked})"
        except llm.LLMError as e:
            err = str(e)
        sec = round(time.time() - t, 1)
        ok = c is not None and not err
        found, found_n, rank = score(c, x["gold"]) if ok else (0, f"0/{len(x['gold'])}", NOT_GRADED)
        rows.append({**x, "system": describe(c, x["gold"]) if ok else f"LỖI: {err}", "found": found, "found_n": found_n,
                     "rank": rank, "sec": sec, "grade": ok and rank != NOT_GRADED})
        raw.append({**x, "seconds": sec, "error": err,
                    "findings": [{"node": f.source.node, "duty": f.duty, "conditions": f.conditions} for f in c.findings] if ok else []})
        print(f"{i:3}/{len(cs)} {sec:5}s tìm {found_n} | {x['desc'][:80]}", flush=True)
    return rows, raw


def chay(overwrite=False):
    if OUT.exists() and not overwrite:
        sys.exit(f"{OUT} đã có, có thể đã được chấm. Không chạy lại; nếu thật sự cần thì thêm --ghi-de.")
    cs, errors = cases()
    if errors:
        sys.exit(f"File tình huống còn {len(errors)} lỗi; chạy kiem-tra để xem.")
    from legalrag.web import Library
    lib = Library()
    rows, raw = run(cs, lib.index)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in raw) + "\n", encoding="utf-8")
    write_sheet(rows, OUT)
    print(f"\nĐã ghi {OUT}. Hai người chấm độc lập các cột Chấm 1 và Chấm 2, rồi chạy: experiments\\case_test.py tong-hop")


def write_sheet(rows, path):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.worksheet.datavalidation import DataValidation
    font, white = Font(name="Arial", size=10), Font(name="Arial", size=10, bold=True, color="FFFFFF")
    line = Side(style="thin", color="BFBFBF")
    box, wrap = Border(left=line, right=line, top=line, bottom=line), Alignment(wrap_text=True, vertical="top")
    grey, todo = PatternFill("solid", fgColor="EDEDED"), PatternFill("solid", fgColor="FFF9DB")
    wb = Workbook()
    g = wb.active
    g.title = "Cách chấm"
    for i, t in enumerate(HOW, 1):
        g.cell(i, 1, t).font = font
        g.cell(i, 1).alignment = wrap
    g.column_dimensions["A"].width = 130
    ws = wb.create_sheet("Chấm")
    wb.active = 1
    for j, (_, t, w) in enumerate(SHEET, 1):
        c = ws.cell(1, j, t)
        c.font, c.fill, c.border, c.alignment = white, PatternFill("solid", fgColor="193DB0"), box, Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[c.column_letter].width = w
    ws.row_dimensions[1].height = 45
    graded = [j for j, (k, t, _) in enumerate(SHEET, 1) if k is None and t != "Ghi chú"]
    for i, r in enumerate(rows, 2):
        for j, (k, _, _) in enumerate(SHEET, 1):
            v = r[k] if k else (None if r["grade"] or j not in graded else NOT_GRADED)
            c = ws.cell(i, j, v)
            c.font, c.border, c.alignment = font, box, wrap
            if j in graded:
                c.fill = todo if r["grade"] else grey
    last = len(rows) + 1
    first, end = ws.cell(1, graded[0]).column_letter, ws.cell(1, graded[-1]).column_letter
    dv = DataValidation(type="list", formula1='"' + ",".join(GRADES + (NOT_GRADED,)) + '"', allow_blank=True,
                        error="Chọn Đúng, Một phần hoặc Sai", showErrorMessage=True)
    dv.add(f"{first}2:{end}{last}")
    ws.add_data_validation(dv)
    ws.freeze_panes = "C2"
    wb.save(path)


def summarize(path):
    """Các chỉ số từ file đã chấm, dạng dòng chữ."""
    import openpyxl
    ws = openpyxl.load_workbook(path, data_only=True)["Chấm"]
    head = [c.value for c in ws[1]]
    rows = [dict(zip(head, r)) for r in ws.iter_rows(min_row=2, values_only=True) if r[head.index("Tình huống")]]
    n = len(rows)
    pct = lambda x, m: f"{x}/{m} ({x / m:.0%})" if m else "không có"
    out, missing = [f"Kết quả trên {n} tình huống"], set()
    out.append(f"- Tìm đủ mọi căn cứ trong 5 khoản: {pct(sum(r['Tìm đủ căn cứ'] == 1 for r in rows), n)}")
    out.append(f"- Tìm thấy ít nhất một căn cứ: {pct(sum(r['Căn cứ đầu tiên ở vị trí'] != NOT_GRADED for r in rows), n)}")
    for part in ("Nghĩa vụ", "Làm rõ"):
        final, agree, both = [], 0, 0
        for r in rows:
            a, b, c = r[f"{part}: Chấm 1"], r[f"{part}: Chấm 2"], r[f"{part}: Thống nhất"]
            if a == NOT_GRADED:
                final.append("Sai")          # không tìm ra căn cứ: tính là sai
                continue
            if a in GRADES and b in GRADES:
                both += 1
                agree += a == b
            grade = a if a in GRADES and a == b else c if c in GRADES else None
            if grade is None:
                missing.add(r["STT"])
            final.append(grade)
        out.append(f"- {part} đúng: {pct(final.count('Đúng'), n)}, một phần {final.count('Một phần')}, "
                   f"hai người chấm giống nhau {pct(agree, both)}")
    secs = sorted(r["Giây"] for r in rows)
    if secs:
        out.append(f"- 95% tình huống trong {secs[int(.95 * (len(secs) - 1))]} giây (lâu nhất {secs[-1]})")
    if missing:
        out.insert(1, f"Còn tình huống chưa có kết luận (thiếu điểm hoặc hai người chấm khác nhau mà chưa thống nhất): "
                      + ", ".join(map(str, sorted(missing, key=str))))
    return out


def tong_hop():
    if not OUT.exists():
        sys.exit(f"Chưa có {OUT}; chạy lệnh chay trước.")
    print("\n".join(summarize(OUT)))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("lenh", choices=["kiem-tra", "chay", "tong-hop"])
    p.add_argument("--ghi-de", action="store_true", help="chạy lại dù đã có file chấm (mất kết quả chấm cũ)")
    a = p.parse_args()
    if a.lenh == "kiem-tra":
        sys.exit(kiem_tra())
    chay(a.ghi_de) if a.lenh == "chay" else tong_hop()


if __name__ == "__main__":
    main()
