"""Chấm hệ thống trên bộ câu hỏi test của nhóm (data/eval/test.xlsx).

  python experiments/qa_test.py kiem-tra   kiểm tra file câu hỏi, không cần LM Studio
  python experiments/qa_test.py chay       hỏi hệ thống từng câu, ghi file chấm experiments/results/qa_test.xlsx (cần LM Studio)
  python experiments/qa_test.py tong-hop   đọc file chấm sau khi hai người đã chấm, tính các chỉ số so với mục tiêu

Bộ test chỉ chạy một lần, ở cuối dự án: chỉnh hệ thống theo kết quả test thì số liệu không còn khách quan.
"""
import argparse
import json
import re
import sys
import time
from pathlib import Path

from legalrag import eval_set, llm, qa
from legalrag.ingest import versions
from legalrag.ingest.__main__ import load

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data/eval/test.xlsx"
OUT = ROOT / "experiments/results/qa_test.xlsx"
RAW = ROOT / "experiments/results/qa_test.jsonl"
GRADES = ("Đúng", "Một phần", "Sai")
NOT_GRADED = "—"
TARGETS = {"trich_dan": .99999, "noi_dung": .85, "tim_thay": .85, "tu_choi_dung": .95, "tu_choi_nham": .10, "p95": 30}
# cột của file chấm: (tiêu đề, độ rộng)
SHEET = [("STT", 6), ("Câu hỏi", 40), ("Ngày", 11), ("Loại", 14), ("Căn cứ nhóm ghi", 28), ("Đáp án nhóm", 32),
         ("Hệ thống trả lời", 40), ("Nguồn hệ thống dẫn", 30), ("Lý do từ chối", 22), ("Tìm thấy đủ căn cứ", 10),
         ("Dẫn đúng căn cứ", 10), ("Trích dẫn hợp lệ", 10), ("Giây", 7), ("Chấm 1", 11), ("Chấm 2", 11), ("Thống nhất", 11), ("Ghi chú", 24)]


def _base(node_id):
    return re.sub(r"@[\d-]+", "", node_id)


def covered(sources, gold) -> set:
    """Các căn cứ của nhóm có nguồn trùng, chứa, hoặc nằm trong nó."""
    ids = [_base(s.node) for s in sources]
    return {g for g in gold for i in ids if i == g or g.startswith(i + "/") or i.startswith(g + "/")}


def valid_citations(a: qa.Answer, docs) -> bool:
    """Mọi nguồn được dẫn đều có thật, còn hiệu lực, làm căn cứ được, và câu trích khớp nguyên văn."""
    for s in a.sources:
        doc = docs.get(s.node.split("/")[0])
        n = next((x for x in doc.nodes if x.id == s.node), None) if doc else None
        if not n or not n.normative or not versions.in_force(n, a.date) or not s.quotes:
            return False
        if not all(qa._quoted_in(q, s.context) for q in s.quotes):
            return False
    return bool(a.sources)


def questions():
    if not SRC.exists():
        sys.exit(f"Chưa có {SRC}. Tạo file mẫu: .venv\\Scripts\\python.exe tools\\test_template.py")
    cfg, docs = load()
    qs, errors = eval_set.check(eval_set.read(SRC), cfg, docs)
    return qs, errors


def kiem_tra():
    qs, errors = questions()
    for e in errors:
        print(e)
    kinds = {k: sum(q["kind"] == k for q in qs) for k in eval_set.KINDS}
    print(f"\n{len(qs)} câu hợp lệ: " + ", ".join(f"{k} {v}" for k, v in kinds.items()) + f"; {len(errors)} lỗi.")
    old = sum(q["date"] < "2026-07-01" for q in qs)
    unread = sum(q["read_law"] == "Không" for q in qs)
    print(f"{old} câu theo ngày trước 01/07/2026; {unread} câu do người chưa đọc luật đặt.")
    dev = {json.loads(l)["q"].lower() for f in (ROOT / "data/eval").glob("dev*.jsonl")
           for l in f.read_text(encoding="utf-8").splitlines() if l.strip()}
    same = [q["q"] for q in qs if q["q"].lower() in dev]
    if same:
        print("Trùng câu hỏi trong bộ dev, cần thay: " + "; ".join(same))
    return 1 if errors or same else 0


def chay(overwrite=False):
    if OUT.exists() and not overwrite:
        sys.exit(f"{OUT} đã có, có thể đã được chấm. Không chạy lại; nếu thật sự cần thì thêm --ghi-de.")
    qs, errors = questions()
    if errors:
        sys.exit(f"File câu hỏi còn {len(errors)} lỗi; chạy kiem-tra để xem.")
    from legalrag.web import Library
    lib = Library()
    rows, raw = [], []
    for i, q in enumerate(qs, 1):
        replies = []

        def chat(m):
            replies.append(llm.chat(m))
            return replies[-1]
        index = lib.index(q["date"])     # dựng kho cho ngày mới không tính vào thời gian trả lời
        t = time.time()
        for attempt in (1, 2):           # LM Studio đôi khi báo "terminated" khi vừa nạp lại mô hình: thử lại một lần
            replies.clear()
            try:
                a, err = qa.ask(index, q["q"], chat=chat), ""
                break
            except llm.LLMError as e:
                a, err = None, str(e)
                if attempt == 1:
                    print(f"      lỗi mô hình, thử lại: {e}", flush=True)
                    t = time.time()
        sec = round(time.time() - t, 1)
        has_basis = q["kind"] != eval_set.NONE
        refused = bool(a and a.refused)
        row = {"stt": q["stt"], "q": q["q"], "date": q["date"], "kind": q["kind"], "basis": q["basis"], "answer": q["answer"],
               "system": err and f"LỖI: {err}" or (qa.REFUSAL if refused else a.text),
               "cited": "; ".join(s.citation for s in a.sources) if a else "",
               "reason": a.reason if a and a.reason != qa.NO_BASIS else "",
               "found": int(bool(a) and covered(a.retrieved, q["gold"]) == set(q["gold"])) if has_basis else NOT_GRADED,
               "cites_gold": int(bool(a) and bool(covered(a.sources, q["gold"]))) if has_basis and not refused else NOT_GRADED,
               "valid": int(valid_citations(a, lib.docs)) if a and not refused else NOT_GRADED,
               "sec": sec, "error": err, "refused": int(refused), "has_basis": has_basis, "read_law": q["read_law"]}
        rows.append(row)
        raw.append({**q, "replies": replies, "sources": [s.node for s in a.sources] if a else [],
                    "retrieved": [s.node for s in a.retrieved] if a else [], "seconds": sec, "error": err})
        print(f"{i:3}/{len(qs)} {sec:5}s {'TỪ CHỐI' if refused else 'LỖI' if err else 'trả lời'} | {q['q']}", flush=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in raw) + "\n", encoding="utf-8")
    write_sheet(rows)
    print(f"\nĐã ghi {OUT}. Hai người chấm độc lập cột Chấm 1 và Chấm 2, rồi chạy: experiments\\qa_test.py tong-hop")


def write_sheet(rows):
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
    for i, t in enumerate((
            "Chỉ chấm các dòng có ô nền vàng: câu có căn cứ mà hệ thống đã trả lời. Dòng có dấu — thì không cần chấm.",
            "Hai người chấm độc lập: người 1 điền cột Chấm 1, người 2 điền cột Chấm 2, không xem cột của nhau.",
            "Đúng: nêu đủ ý của đáp án nhóm và không có ý sai. Một phần: đúng nhưng thiếu ý quan trọng. Sai: sai ý, sai đối tượng, sai con số, hoặc trả lời câu khác.",
            "Chấm theo nội dung câu trả lời so với đáp án nhóm; việc dẫn đúng điều khoản đã được máy chấm ở cột riêng.",
            "Khi hai người chấm khác nhau, cùng xem lại và ghi kết luận vào cột Thống nhất.",
            "Câu không có căn cứ mà hệ thống vẫn trả lời: xem lại, nếu thực ra luật có quy định thì ghi vào Ghi chú."), 1):
        g.cell(i, 1, t).font = font
    g.column_dimensions["A"].width = 130
    ws = wb.create_sheet("Chấm")
    wb.active = 1
    keys = ["stt", "q", "date", "kind", "basis", "answer", "system", "cited", "reason", "found", "cites_gold", "valid", "sec"]
    for j, (t, w) in enumerate(SHEET, 1):
        c = ws.cell(1, j, t)
        c.font, c.fill, c.border, c.alignment = white, PatternFill("solid", fgColor="193DB0"), box, Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[c.column_letter].width = w
    ws.row_dimensions[1].height = 30
    for i, r in enumerate(rows, 2):
        grade = r["has_basis"] and not r["refused"] and not r["error"]
        values = [r[k] for k in keys] + ([None, None, None] if grade else [NOT_GRADED] * 3) + [None]
        for j, v in enumerate(values, 1):
            c = ws.cell(i, j, v)
            c.font, c.border, c.alignment = font, box, wrap
            if j in (14, 15, 16):
                c.fill = todo if grade else grey
    last = len(rows) + 1
    dv = DataValidation(type="list", formula1='"' + ",".join(GRADES + (NOT_GRADED,)) + '"', allow_blank=True,
                        error="Chọn Đúng, Một phần hoặc Sai", showErrorMessage=True)
    dv.add(f"N2:P{last}")
    ws.add_data_validation(dv)
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = f"A1:Q{last}"
    wb.save(OUT)


def tong_hop():
    import openpyxl
    if not OUT.exists():
        sys.exit(f"Chưa có {OUT}; chạy lệnh chay trước.")
    ws = openpyxl.load_workbook(OUT, data_only=True)["Chấm"]
    head = [c.value for c in ws[1]]
    col = {t: head.index(t) for t, _ in SHEET}
    rows = [r for r in ws.iter_rows(min_row=2, values_only=True) if r[col["Câu hỏi"]]]
    raw = {json.loads(l)["q"]: json.loads(l) for l in RAW.read_text(encoding="utf-8").splitlines() if l.strip()}

    def v(r, t):
        return r[col[t]]
    basis = [r for r in rows if v(r, "Loại") != eval_set.NONE]
    none = [r for r in rows if v(r, "Loại") == eval_set.NONE]
    refused = lambda r: v(r, "Hệ thống trả lời") == qa.REFUSAL
    answered = [r for r in basis if not refused(r) and not str(v(r, "Hệ thống trả lời")).startswith("LỖI")]
    final, missing, agree, both = {}, [], 0, 0
    for r in answered:
        a, b, c = v(r, "Chấm 1"), v(r, "Chấm 2"), v(r, "Thống nhất")
        if a in GRADES and b in GRADES:
            both += 1
            agree += a == b
        grade = a if a in GRADES and a == b else c if c in GRADES else None
        if grade is None:
            missing.append(v(r, "STT"))
        final[v(r, "STT")] = grade
    if missing:
        print(f"Còn {len(missing)} câu chưa có kết luận (thiếu điểm hoặc hai người chấm khác nhau mà chưa thống nhất): "
              + ", ".join(map(str, missing)))
    secs = sorted(raw[v(r, "Câu hỏi")]["seconds"] for r in rows)
    p95 = secs[int(.95 * (len(secs) - 1))]
    valid = [v(r, "Trích dẫn hợp lệ") for r in rows if v(r, "Trích dẫn hợp lệ") != NOT_GRADED]
    pct = lambda x, n: f"{x}/{n} ({x / n:.0%})" if n else "không có câu"
    ok = lambda x, n, t, up=True: "" if not n else "đạt" if (x / n >= t if up else x / n <= t) else "CHƯA ĐẠT"
    stats = [
        ("Trích dẫn có thật, còn hiệu lực, khớp nguyên văn", sum(valid), len(valid), "100%", TARGETS["trich_dan"], True),
        ("Nội dung trả lời đúng (trên mọi câu có căn cứ)", sum(g == "Đúng" for g in final.values()), len(basis), "≥ 85%", TARGETS["noi_dung"], True),
        ("Tìm thấy đủ căn cứ trong 5 nguồn", sum(v(r, "Tìm thấy đủ căn cứ") == 1 for r in basis), len(basis), "≥ 85%", TARGETS["tim_thay"], True),
        ("Từ chối đúng câu không có căn cứ", sum(refused(r) for r in none), len(none), "≥ 95%", TARGETS["tu_choi_dung"], True),
        ("Từ chối nhầm câu có căn cứ", sum(refused(r) for r in basis), len(basis), "≤ 10%", TARGETS["tu_choi_nham"], False),
    ]
    print(f"\nKết quả trên {len(rows)} câu test")
    for name, x, n, target, t, up in stats:
        print(f"- {name}: {pct(x, n)}, mục tiêu {target} {ok(x, n, t, up)}")
    print(f"- 95% câu trả lời trong {p95} giây (lâu nhất {secs[-1]}), mục tiêu ≤ 30 giây {'đạt' if p95 <= TARGETS['p95'] else 'CHƯA ĐẠT'}")
    print(f"- Dẫn đúng căn cứ, trên câu đã trả lời: {pct(sum(v(r, 'Dẫn đúng căn cứ') == 1 for r in answered), len(answered))}")
    print(f"- Chấm một phần: {sum(g == 'Một phần' for g in final.values())}, sai: {sum(g == 'Sai' for g in final.values())}")
    print(f"- Hai người chấm giống nhau: {pct(agree, both)}")
    errors = sum(bool(x["error"]) for x in raw.values())
    if errors:
        print(f"- {errors} câu bị lỗi khi gọi mô hình (tính là không trả lời)")
    unread = [r for r in basis if raw[v(r, "Câu hỏi")]["read_law"] == "Không"]
    if unread:
        print(f"- Câu do người chưa đọc luật đặt: nội dung đúng {pct(sum(final.get(v(r, 'STT')) == 'Đúng' for r in unread), len(unread))}, "
              f"tìm thấy {pct(sum(v(r, 'Tìm thấy đủ căn cứ') == 1 for r in unread), len(unread))}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("lenh", choices=["kiem-tra", "chay", "tong-hop"])
    p.add_argument("--ghi-de", action="store_true", help="chạy lại dù đã có file chấm (mất kết quả chấm cũ)")
    a = p.parse_args()
    if a.lenh == "kiem-tra":
        sys.exit(kiem_tra())
    chay(a.ghi_de) if a.lenh == "chay" else tong_hop()


if __name__ == "__main__":
    main()
