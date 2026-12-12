"""Tạo file Excel trống để nhóm soạn bộ câu hỏi test: python tools/test_template.py [đường dẫn]

Mặc định ghi data/eval/test.xlsx và không ghi đè nếu file đã có, vì nhóm sẽ điền vào đó.
"""
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation

from legalrag.eval_set import COLUMNS, DEFAULT_DATE, EXAMPLE, KINDS, MANY, NONE, ONE, SHEET
from legalrag.ingest.__main__ import load

ROOT = Path(__file__).resolve().parents[1]
ROWS = 100
FONT, BOLD = Font(name="Arial", size=10), Font(name="Arial", size=10, bold=True)
WHITE = Font(name="Arial", size=10, bold=True, color="FFFFFF")
HEAD = PatternFill("solid", fgColor="193DB0")
INPUT = PatternFill("solid", fgColor="FFF9DB")      # ô nhóm điền
GREY = PatternFill("solid", fgColor="EDEDED")
LINE = Side(style="thin", color="BFBFBF")
BOX = Border(left=LINE, right=LINE, top=LINE, bottom=LINE)
WRAP = Alignment(wrap_text=True, vertical="top")

GUIDE = [
    ("Mục đích", "Bộ 100 câu này dùng để chấm hệ thống một lần, ở cuối dự án. Nó phải độc lập với các câu đã dùng khi phát triển (data/eval/dev*.jsonl)."),
    ("Ô cần điền", "Chỉ điền vào các ô nền vàng ở trang \"Câu hỏi\". Dòng VD là ví dụ, không được tính; giữ nguyên hoặc xóa đều được."),
    ("Người đặt câu", "Tốt nhất là người chưa đọc các văn bản luật, hỏi như nhân viên ngân hàng hỏi thật. Ghi tên và chọn Có/Không ở cột \"đã đọc luật\"."),
    ("Không dùng AI", "Không dùng ChatGPT, Claude hay chính hệ thống này để đặt câu hỏi hoặc tra đáp án. Không hỏi thử hệ thống bằng câu test trước khi chấm."),
    ("Tỉ lệ gợi ý", f"Khoảng 65 câu \"{ONE}\", 10 câu \"{MANY}\" và 25 câu \"{NONE}\"."),
    ("Câu không có căn cứ", "Nên có cả câu gần chủ đề (ngân hàng, công nghệ, xử phạt) mà 6 văn bản không quy định, chứ không chỉ câu lạc đề. Tra kỹ trước khi kết luận là không có."),
    ("Ngày áp dụng", f"Để trống nghĩa là {DEFAULT_DATE[8:]}/{DEFAULT_DATE[5:7]}/{DEFAULT_DATE[:4]}. Nên có khoảng 10 câu hỏi theo ngày trước 01/07/2026, khi Luật An ninh mạng 2018 còn hiệu lực."),
    ("Cách ghi căn cứ", "Ghi như trong luật: \"Khoản 3 Điều 19 Luật 116/2025\", \"Điểm d khoản 9 Điều 7 Thông tư 50/2024\", \"Phụ lục 01 Thông tư 50/2024\". "
                        "Nhiều căn cứ thì cách nhau bằng dấu chấm phẩy. Ghi đến mức nhỏ nhất đủ để trả lời; cần cả điều thì ghi \"Điều 8 Thông tư 50/2024\"."),
    ("Văn bản sửa đổi", "Nội dung do Thông tư 77/2025 sửa thì ghi điều khoản của Thông tư 50/2024 (ví dụ \"Khoản 1a Điều 8 Thông tư 50/2024\")."),
    ("Đáp án ngắn", "Một câu nêu đúng ý cần có, để người chấm so với câu trả lời của hệ thống."),
    ("Kiểm tra", "Chạy: .venv\\Scripts\\python.exe experiments\\qa_test.py kiem-tra. Lệnh báo dòng nào ghi sai căn cứ hoặc thiếu thông tin."),
]


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data/eval/test.xlsx"
    if out.exists():
        sys.exit(f"{out} đã có; không ghi đè. Muốn tạo lại thì ghi ra chỗ khác hoặc tự xóa file cũ.")
    cfg, _ = load()
    wb = Workbook()

    g = wb.active
    g.title = "Hướng dẫn"
    g["A1"], g["A1"].font = "Bộ câu hỏi test của LegalRAG", Font(name="Arial", size=14, bold=True, color="193DB0")
    for i, (k, v) in enumerate(GUIDE, 3):
        g.cell(i, 1, k).font, g.cell(i, 2, v).font = BOLD, FONT
        g.cell(i, 1).alignment = g.cell(i, 2).alignment = WRAP
    g.column_dimensions["A"].width, g.column_dimensions["B"].width = 22, 110

    ws = wb.create_sheet(SHEET)
    wb.active = 1
    keys = list(COLUMNS)
    widths = {"stt": 6, "q": 50, "author": 16, "read_law": 12, "kind": 18, "date": 13, "basis": 38, "answer": 40, "checker": 16, "note": 24}
    for j, k in enumerate(keys, 1):
        c = ws.cell(1, j, COLUMNS[k])
        c.font, c.fill, c.alignment, c.border = WHITE, HEAD, Alignment(wrap_text=True, vertical="center"), BOX
        ws.column_dimensions[c.column_letter].width = widths[k]
    ws.row_dimensions[1].height = 30
    example = {"stt": EXAMPLE, "q": "Phát hiện dấu hiệu khủng bố mạng thì phải báo cho ai?", "author": "Nguyễn Văn A", "read_law": "Không",
               "kind": ONE, "date": None, "basis": "Khoản 3 Điều 19 Luật 116/2025", "answer": "Báo cho lực lượng bảo vệ an ninh mạng.",
               "checker": "Trần Thị B", "note": "Dòng ví dụ, không tính"}
    for i in range(2, ROWS + 3):
        for j, k in enumerate(keys, 1):
            c = ws.cell(i, j, example[k] if i == 2 else (i - 2 if k == "stt" else None))
            c.font, c.alignment, c.border = FONT, WRAP, BOX
            c.fill = GREY if i == 2 or k == "stt" else INPUT
            if k == "date":
                c.number_format = "DD/MM/YYYY"
    col = {k: ws.cell(1, j).column_letter for j, k in enumerate(keys, 1)}
    last = ROWS + 2
    for k, values in (("kind", KINDS), ("read_law", ("Có", "Không"))):
        dv = DataValidation(type="list", formula1='"' + ",".join(values) + '"', allow_blank=True,
                            error="Chọn trong danh sách", showErrorMessage=True)
        dv.add(f"{col[k]}3:{col[k]}{last}")
        ws.add_data_validation(dv)
    dv = DataValidation(type="date", operator="greaterThan", formula1="DATE(2018,1,1)", allow_blank=True,
                        error="Nhập ngày, ví dụ 12/12/2026", showErrorMessage=True)
    dv.add(f"{col['date']}3:{col['date']}{last}")
    ws.add_data_validation(dv)
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = f"A1:{col['note']}{last}"

    d = wb.create_sheet("Văn bản")
    head = ("Văn bản", "Ghi căn cứ như", "Hiệu lực từ", "Hết hiệu lực", "Ghi chú")
    for j, t in enumerate(head, 1):
        c = d.cell(1, j, t)
        c.font, c.fill, c.border = WHITE, HEAD, BOX
    for i, c in enumerate(cfg.values(), 2):
        num = "/".join(c["number"].split("/")[:2])
        kind = c["name"].split()[0] if c["name"].startswith(("Luật", "Nghị")) else "Thông tư"
        kind = "Nghị định" if kind == "Nghị" else kind
        note = "Sửa đổi Thông tư 50/2024: ghi căn cứ theo Thông tư 50/2024" if c.get("amends") else ""
        fmt = lambda s: f"{s[8:]}/{s[5:7]}/{s[:4]}" if s else "Còn hiệu lực"
        for j, v in enumerate((c["name"], f"Khoản 1 Điều 5 {kind} {num}", fmt(c["valid_from"]), fmt(c["valid_to"]), note), 1):
            x = d.cell(i, j, v)
            x.font, x.border, x.alignment = FONT, BOX, WRAP
    for j, w in enumerate((28, 32, 13, 14, 45), 1):
        d.column_dimensions[d.cell(1, j).column_letter].width = w

    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    print(f"Đã tạo {out}")


if __name__ == "__main__":
    main()
