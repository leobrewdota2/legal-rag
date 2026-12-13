"""Tạo file Excel trống để nhóm soạn bộ tình huống: python tools/case_template.py [đường dẫn]

Mặc định ghi data/eval/tinh_huong.xlsx và không ghi đè nếu file đã có, vì nhóm sẽ điền vào đó.
"""
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.worksheet.datavalidation import DataValidation

from legalrag.case_set import COLUMNS, KINDS, MAX_CHARS, MIN_CHARS, SHEET
from legalrag.eval_set import DEFAULT_DATE, EXAMPLE, MANY, ONE
from test_template import BOLD, BOX, FONT, GREY, HEAD, INPUT, WHITE, WRAP, ROOT

ROWS = 20
GUIDE = [
    ("Mục đích", "Chấm trang Phân tích tình huống một lần, ở cuối dự án: hệ thống có tìm ra điều khoản áp dụng, tóm tắt đúng nghĩa vụ "
                 "và chỉ ra điểm cần hỏi lại không. Cần 15 đến 20 tình huống."),
    ("Ô cần điền", "Chỉ điền ô nền vàng ở trang \"Tình huống\". Dòng VD là ví dụ, không được tính."),
    ("Không dùng AI", "Không dùng ChatGPT, Claude hay chính hệ thống này để viết tình huống hoặc tra đáp án. Không chạy thử tình huống trên hệ thống trước khi chấm."),
    ("Mô tả", f"3 đến 6 câu kể sự việc giả định, như nhân viên ngân hàng kể lại ({MIN_CHARS} đến {MAX_CHARS} ký tự). "
              "Không nêu số điều luật và không chép câu chữ của luật: hệ thống phải tự tìm."),
    ("Tỉ lệ gợi ý", f"Khoảng 13 tình huống \"{ONE}\" và 5 tình huống \"{MANY}\" (cần hai khoản trở lên, ví dụ khoản này dẫn sang khoản kia)."),
    ("Ngày xảy ra", f"Để trống nghĩa là {DEFAULT_DATE[8:]}/{DEFAULT_DATE[5:7]}/{DEFAULT_DATE[:4]}. "
                    "Nên có 2 đến 3 tình huống xảy ra trước một mốc sửa đổi (01/03/2026, 01/07/2026) để thử chọn đúng phiên bản luật."),
    ("Chủ đề", "Trải đều: Mobile Banking, OTP và sinh trắc học, sự cố hoặc bị tấn công, cấp độ hệ thống thông tin, thuê ngoài, "
               "dữ liệu khách hàng, báo cáo sự cố, giám sát an ninh mạng."),
    ("Điều khoản áp dụng", "Ghi như bộ câu hỏi test: \"Khoản 4 Điều 8 Thông tư 50/2024\". Nhiều điều khoản thì cách nhau bằng dấu chấm phẩy. "
                           "Nội dung do Thông tư 77/2025 sửa thì ghi điều khoản của Thông tư 50/2024."),
    ("Nghĩa vụ chính", "Với mỗi điều khoản, một đến hai câu: ai phải làm gì. Người chấm so phần tóm tắt của hệ thống với cột này."),
    ("Thông tin cần làm rõ", "Điều mô tả chưa nói mà luật chia trường hợp, ví dụ \"Khách hàng là cá nhân hay tổ chức?\". Không có thì để trống."),
    ("Không có loại \"không có căn cứ\"", "Trang này luôn liệt kê các khoản gần nhất và không tự kết luận khoản nào áp dụng, nên không chấm được "
                                         "tình huống luật không quy định. Loại câu đó đã có trong bộ 100 câu."),
    ("Kiểm tra", "Chạy: .venv\\Scripts\\python.exe experiments\\case_test.py kiem-tra. Lệnh báo dòng nào ghi sai điều khoản hoặc thiếu thông tin."),
]


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data/eval/tinh_huong.xlsx"
    if out.exists():
        sys.exit(f"{out} đã có; không ghi đè. Muốn tạo lại thì ghi ra chỗ khác hoặc tự xóa file cũ.")
    wb = Workbook()
    g = wb.active
    g.title = "Hướng dẫn"
    g["A1"], g["A1"].font = "Bộ tình huống của LegalRAG", Font(name="Arial", size=14, bold=True, color="193DB0")
    for i, (k, v) in enumerate(GUIDE, 3):
        g.cell(i, 1, k).font, g.cell(i, 2, v).font = BOLD, FONT
        g.cell(i, 1).alignment = g.cell(i, 2).alignment = WRAP
    g.column_dimensions["A"].width, g.column_dimensions["B"].width = 24, 110

    ws = wb.create_sheet(SHEET)
    wb.active = 1
    keys = list(COLUMNS)
    widths = {"stt": 6, "desc": 60, "author": 16, "date": 13, "kind": 18, "basis": 34, "duties": 45, "clarify": 32, "checker": 16, "note": 22}
    for j, k in enumerate(keys, 1):
        c = ws.cell(1, j, COLUMNS[k])
        c.font, c.fill, c.alignment, c.border = WHITE, HEAD, Alignment(wrap_text=True, vertical="center"), BOX
        ws.column_dimensions[c.column_letter].width = widths[k]
    ws.row_dimensions[1].height = 30
    # Ví dụ chỉ để minh họa cách ghi; lấy từ kịch bản demo trong hướng dẫn bảo vệ, không tính vào bộ chấm
    example = {"stt": EXAMPLE, "author": "Nguyễn Văn A", "date": None, "kind": ONE, "checker": "Trần Thị B", "note": "Dòng ví dụ, không tính",
               "desc": "Ngân hàng A phát hiện ứng dụng Mobile Banking trên điện thoại của một khách hàng bị chèn mã độc khi đang chạy. "
                       "Ngân hàng muốn biết ứng dụng phải xử lý thế nào.",
               "basis": "Khoản 4 Điều 8 Thông tư 50/2024",
               "duties": "Ứng dụng phải tự động thoát hoặc dừng hoạt động và thông báo lý do cho khách hàng.",
               "clarify": ""}
    for i in range(2, ROWS + 3):
        for j, k in enumerate(keys, 1):
            c = ws.cell(i, j, example[k] if i == 2 else (i - 2 if k == "stt" else None))
            c.font, c.alignment, c.border = FONT, WRAP, BOX
            c.fill = GREY if i == 2 or k == "stt" else INPUT
            if k == "date":
                c.number_format = "DD/MM/YYYY"
        ws.row_dimensions[i].height = 75
    col = {k: ws.cell(1, j).column_letter for j, k in enumerate(keys, 1)}
    last = ROWS + 2
    dv = DataValidation(type="list", formula1='"' + ",".join(KINDS) + '"', allow_blank=True,
                        error="Chọn trong danh sách", showErrorMessage=True)
    dv.add(f"{col['kind']}3:{col['kind']}{last}")
    ws.add_data_validation(dv)
    dv = DataValidation(type="date", operator="greaterThan", formula1="DATE(2018,1,1)", allow_blank=True,
                        error="Nhập ngày, ví dụ 12/12/2026", showErrorMessage=True)
    dv.add(f"{col['date']}3:{col['date']}{last}")
    ws.add_data_validation(dv)
    ws.freeze_panes = "C2"
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    print(f"Đã tạo {out}")


if __name__ == "__main__":
    main()
