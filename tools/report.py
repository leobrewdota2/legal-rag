"""Điền báo cáo cuối khóa vào mẫu của giảng viên: python tools/report.py <mẫu.docx> <kết quả.docx>"""
import copy
import re
import sys
from pathlib import Path

import docx
from docx.enum.text import WD_COLOR_INDEX
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor, Twips

IMG = Path(__file__).parent / "report_img"
BLUE, BLACK, GREY = RGBColor(0x19, 0x3D, 0xB0), RGBColor(0, 0, 0), RGBColor(0x55, 0x55, 0x55)
d = docx.Document(sys.argv[1])
body = list(d.element.body)           # chỉ số lấy theo mẫu gốc


def run(p, text, size=11, bold=False, color=None, hl=False):
    r = p.add_run(text)
    f = "SamsungOne-700" if bold else "SamsungOne-400"
    rf = r._r.get_or_add_rPr().get_or_add_rFonts()
    for a in ("ascii", "hAnsi"):
        rf.set(qn("w:" + a), f)
    rf.set(qn("w:cs"), "Times New Roman")
    r.font.size, r.font.bold = Pt(size), False
    if color is not None:
        r.font.color.rgb = color
    if hl:
        r.font.highlight_color = WD_COLOR_INDEX.YELLOW


def rich(p, text, size=11):
    """**đậm**, ==tô vàng=="""
    for s in re.split(r"(\*\*.+?\*\*|==.+?==)", text):
        if s.startswith("**"):
            run(p, s[2:-2], size, True)
        elif s.startswith("=="):
            run(p, s[2:-2], size, hl=True)
        elif s:
            run(p, s, size)


def word_wrap(p):
    """Mẫu cho phép ngắt dòng giữa chữ (wordWrap=0); tiếng Việt phải ngắt theo từ."""
    e = OxmlElement("w:wordWrap")
    e.set(qn("w:val"), "1")
    pr = p.get_or_add_pPr()
    for old in pr.findall(qn("w:wordWrap")):
        pr.remove(old)
    pr.insert_element_before(e, "w:overflowPunct", "w:topLinePunct", "w:autoSpaceDE", "w:autoSpaceDN", "w:bidi", "w:adjustRightInd",
                             "w:snapToGrid", "w:spacing", "w:ind", "w:contextualSpacing", "w:mirrorIndents", "w:suppressOverlap", "w:jc",
                             "w:textDirection", "w:textAlignment", "w:textboxTightWrap", "w:outlineLvl", "w:divId", "w:cnfStyle", "w:rPr",
                             "w:sectPr", "w:pPrChange")


def fmt(p, left=427, after=6, line=1.15, hanging=0, keep=False):
    f = p.paragraph_format
    f.left_indent, f.right_indent, f.first_line_indent = Twips(left + hanging), Twips(0), Twips(-hanging)
    f.space_before, f.space_after, f.line_spacing, f.keep_with_next = Pt(0), Pt(after), line, keep
    f.widow_control = True
    word_wrap(p._p)
    p.alignment = 0


def para(text, **k):
    p = d.add_paragraph()
    rich(p, text)
    fmt(p, **k)
    return [p._p]


def bullets(*items):
    out = []
    for t in items:
        p = d.add_paragraph(style=None)
        num = p._p.get_or_add_pPr().get_or_add_numPr()
        num.get_or_add_ilvl().val, num.get_or_add_numId().val = 0, BULLET
        rich(p, t)
        fmt(p, left=427, hanging=260, after=3)
        out.append(p._p)
    fmt(p, left=427, hanging=260, after=8)
    return out


def caption(text):
    p = d.add_paragraph()
    run(p, text, 10, True, BLUE)
    fmt(p, after=4, keep=True)
    p.paragraph_format.space_before = Pt(6)
    return [p._p]


def picture(name, width=15.0, crop=None, title=None):
    """crop: tỉ lệ chiều cao giữ lại, tính từ trên."""
    p = d.add_paragraph()
    pic = p.add_run().add_picture(str(IMG / name), width=Cm(width))
    if crop:
        src = OxmlElement("a:srcRect")
        src.set("b", str(int((1 - crop) * 100000)))
        fill = pic._inline.find(".//" + qn("pic:blipFill"))
        fill.insert(1, src)
        pic.height = int(pic.height * crop)
    pic._inline.docPr.set("descr", title or name)
    fmt(p, after=8, line=1.0)
    return [p._p]


def table(widths, rows, bold_rows=()):
    t = d.add_table(len(rows), len(widths))
    t.style, t.autofit = "Table Grid", False
    pr = t._tbl.tblPr
    ind = OxmlElement("w:tblInd")
    ind.set(qn("w:w"), "500")
    ind.set(qn("w:type"), "dxa")
    for e in pr.findall(qn("w:tblInd")):
        pr.remove(e)
    at = [i for i, e in enumerate(pr) if e.tag in (qn("w:tblBorders"), qn("w:tblLayout"), qn("w:tblCellMar"), qn("w:tblLook"))]
    pr.insert(min(at) if at else len(pr), ind)
    for g, w in zip(t._tbl.tblGrid.findall(qn("w:gridCol")), widths):
        g.set(qn("w:w"), str(w))
    for i, row in enumerate(rows):
        tr = t.rows[i]._tr.get_or_add_trPr()
        tr.append(OxmlElement("w:cantSplit"))
        if i == 0:
            tr.append(OxmlElement("w:tblHeader"))
        for j, v in enumerate(row):
            c = t.cell(i, j)
            c.width = Twips(widths[j])
            p = c.paragraphs[0]
            if i == 0:
                run(p, v, 10, True, RGBColor(255, 255, 255))
                s = OxmlElement("w:shd")
                s.set(qn("w:val"), "clear")
                s.set(qn("w:fill"), "193DB0")
                c._tc.get_or_add_tcPr().append(s)
            else:
                rich(p, f"**{v}**" if i in bold_rows and "**" not in v else v, 10)
            fmt(p, left=0, after=2, line=1.05, keep=i < len(rows) - 1)
            p.paragraph_format.space_before = Pt(2)
    return [t._tbl] + gap()


def gap():
    p = d.add_paragraph()
    fmt(p, after=0, line=Pt(8))
    return [p._p]


def fill(i, *blocks):
    """Thay ô trống thứ i của mẫu bằng các khối nội dung."""
    for el in (e for b in blocks for e in b):
        body[i].addprevious(el)
    body[i].getparent().remove(body[i])


def set_text(el, text, size=None, bold=None, color=None, hl=False):
    """Đổi chữ của một đề mục trong mẫu, giữ định dạng của mẫu."""
    ts = [t for t in el.iter(qn("w:t"))]
    ts[0].text = text
    ts[0].set(qn("xml:space"), "preserve")
    for t in ts[1:]:
        t.text = ""
    rpr = ts[0].getparent().find(qn("w:rPr"))
    r = docx.text.run.Run(ts[0].getparent(), None)
    if bold:
        rf = rpr.get_or_add_rFonts()
        for a in ("ascii", "hAnsi"):
            rf.set(qn("w:" + a), "SamsungOne-700")
    if size:
        r.font.size = Pt(size)
    if color is not None:
        r.font.color.rgb = color
    if hl:
        r.font.highlight_color = WD_COLOR_INDEX.YELLOW


def heading(i, text):
    set_text(body[i], text, 12, True, BLUE)
    for p in body[i].iter(qn("w:p")):
        pr = p.get_or_add_pPr()
        if "".join(t.text or "" for t in p.iter(qn("w:t"))):
            f = docx.text.paragraph.Paragraph(p, None).paragraph_format
            f.keep_with_next, f.space_before, f.space_after = True, Pt(8), Pt(4)
        else:
            p.getparent().remove(p)


def banner(i, text, page_break=False):
    set_text(body[i], text)
    for p in body[i].iter(qn("w:p")):
        if any(t.text for t in p.iter(qn("w:t"))):
            f = docx.text.paragraph.Paragraph(p, None).paragraph_format
            # thanh màu neo theo mép trên của đoạn, nên khoảng cách phía trên phải là một đoạn trống riêng
            f.keep_with_next, f.space_before, f.space_after = True, Pt(0), Pt(6)
            f.page_break_before = page_break
    if not page_break:
        body[109 if i == 110 else i].addprevious(gap()[0])   # thanh của mục 4 nằm ở đoạn 109


# Dấu đầu dòng
numbering = d.part.numbering_part.element
BULLET = max([int(n.get(qn("w:numId"))) for n in numbering.findall(qn("w:num"))] + [0]) + 1
abs_id = str(max([int(n.get(qn("w:abstractNumId"))) for n in numbering.findall(qn("w:abstractNum"))] + [0]) + 1)
xml = (f'<w:abstractNum xmlns:w="{docx.oxml.ns.nsmap["w"]}" w:abstractNumId="{abs_id}"><w:multiLevelType w:val="hybridMultilevel"/>'
       '<w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="bullet"/><w:lvlText w:val="•"/><w:lvlJc w:val="left"/>'
       '<w:rPr><w:rFonts w:ascii="Arial" w:hAnsi="Arial" w:cs="Arial"/></w:rPr></w:lvl></w:abstractNum>')
first = numbering.find(qn("w:num"))
el = docx.oxml.parse_xml(xml)
first.addprevious(el) if first is not None else numbering.append(el)
numbering.append(docx.oxml.parse_xml(f'<w:num xmlns:w="{docx.oxml.ns.nsmap["w"]}" w:numId="{BULLET}"><w:abstractNumId w:val="{abs_id}"/></w:num>'))

# ---- Bìa
set_text(body[15], "Trợ lý Pháp lý Tra cứu và Phân tích Tình huống về An ninh mạng trong Ngân hàng", 18, True, BLACK)
for p in body[15].iter(qn("w:p")):
    word_wrap(p)
set_text(body[24], "(Điền ngày nộp)", 18, True, BLACK, True)
set_text(body[31], "(Điền tên nhóm)", 18, True, BLACK, True)
MEMBERS = ("Nguyễn Văn Hiếu – K25DTCN287", "Trần Ngô Vũ Minh – K25DTCN298", "Nguyễn Thị Thoa – K25DTCN315",
           "Nguyễn Hiền Lương – K25DTCN295", "Đỗ Hữu Tự – K25DTCN311")
for i, n in zip((33, 34, 35, 36, 37), ("Trưởng nhóm: " + MEMBERS[0],) + MEMBERS[1:]):
    set_text(body[i], n, 12, True, BLACK)

# ---- Mục lục và đề mục
for i, t in ((67, "4. Tác động dự kiến"), (68, "4.1. Kết quả đạt được và lợi ích"), (69, "4.2. Hướng cải tiến"),
             (71, "5. Kết luận và nhận xét của thành viên")):
    set_text(body[i], t)
banner(80, "1. Giới thiệu")
banner(89, "2. Triển khai dự án")
banner(98, "3. Kết quả")
banner(110, "4. Tác động dự kiến")
banner(115, "5. Kết luận và nhận xét của thành viên")
banner(121, "6. Nhận xét của giáo viên", True)
for i, t in ((81, "1.1. Thông tin cơ bản"), (83, "1.2. Động lực và Mục tiêu"), (85, "1.3. Thành viên và Phân công vai trò"),
             (87, "1.4. Lịch trình và Các mốc quan trọng"), (90, "2.1. Thu thập dữ liệu"), (92, "2.2. Phương pháp huấn luyện"),
             (94, "2.3. Quy trình xử lý hệ thống"), (96, "2.4. Sơ đồ hệ thống"), (99, "3.1. Tiền xử lý dữ liệu"),
             (101, "3.2. Phân tích dữ liệu khám phá (EDA)"), (103, "3.3. Xây dựng mô hình"), (105, "3.4. Giao diện người dùng"),
             (107, "3.5. Kiểm thử và cải tiến"), (111, "4.1. Kết quả đạt được và lợi ích"), (113, "4.2. Hướng cải tiến")):
    heading(i, t)

# ---- 1. Giới thiệu
fill(82,
     para("Dự án xây dựng một trợ lý tiếng Việt để tra cứu quy định về an ninh mạng trong ngân hàng. Người dùng đặt câu hỏi bằng ngôn ngữ tự nhiên; hệ thống hiển thị nguyên văn điều, khoản liên quan kèm phần tóm tắt ngắn do AI viết."),
     para("Hệ thống dùng kỹ thuật RAG (Retrieval-Augmented Generation): tìm các khoản luật liên quan trước, rồi mới đưa cho mô hình ngôn ngữ trả lời. Mô hình chạy ngay trên máy nên câu hỏi không bị gửi ra ngoài."),
     para("Báo cáo phản ánh kết quả đến ngày 17/12/2026. Những phần chưa làm được ghi rõ ở mục 1.4 và 4.2."))
fill(84,
     para("**Động lực.** Mô hình ngôn ngữ thường bịa số điều luật hoặc dẫn văn bản đã hết hiệu lực. Với pháp luật, một trích dẫn sai có thể khiến ngân hàng làm sai quy định."),
     para("Lĩnh vực này còn thay đổi nhanh: Luật An ninh mạng 2025 thay luật năm 2018 từ 01/07/2026, và Thông tư 77/2025 sửa Thông tư 50/2024. Cùng một câu hỏi có thể có đáp án khác nhau tùy thời điểm."),
     para("**Mục tiêu:**", after=3, keep=True),
     bullets("Mọi trích dẫn phải có thật, đúng nguyên văn và còn hiệu lực tại ngày được hỏi; không đủ căn cứ thì từ chối trả lời.",
             "Chọn cấu hình bằng thực nghiệm về cách cắt đoạn, embedding, cách truy hồi và cách dùng mô hình ngôn ngữ (CLO1).",
             "Xây dựng hệ thống chạy được từ đầu đến cuối, có GraphRAG, cơ chế chống bịa và giao diện web (CLO2)."))
fill(86, table([2100, 6400], [
    ["Thành viên", "Vai trò và trách nhiệm chính"],
    [f"{MEMBERS[0]} (trưởng nhóm)", "Kiến trúc, luồng xử lý, bộ lọc đầu vào và kiểm chứng trích dẫn; báo cáo kiến trúc GraphRAG"],
    [MEMBERS[1], "Thu thập, chuẩn hóa dữ liệu; đồ thị tri thức; mô hình LM Studio; Docker và CI/CD"],
    [MEMBERS[2], "Truy hồi và bốn thí nghiệm; báo cáo so sánh mô hình"],
    [MEMBERS[3], "API và giao diện web (hỏi đáp, so sánh, tóm tắt, phân tích tình huống); kiểm thử tích hợp"],
    [MEMBERS[4], "Bộ câu hỏi và tình huống đánh giá; chấm điểm trên 100 câu test; thử phá bộ lọc đầu vào; slide và kịch bản demo"]]))
fill(88,
     para("Kế hoạch gồm 20 ngày làm việc, từ 14/12/2026 đến 11/01/2027. Nhóm bắt đầu sớm nên một số việc đã xong trước hạn."),
     table([2350, 3650, 2500], [
         ["Mốc", "Công việc", "Tình trạng 17/12/2026"],
         ["Tuần 1: 14/12–18/12", "Phạm vi, thiết kế, thu thập văn bản, RAG cơ sở và API", "Xong, kể cả Docker và CI"],
         ["Tuần 2: 21/12–25/12", "Chuẩn hóa dữ liệu, đồ thị, TN1 và TN2, màn hỏi đáp, bộ câu hỏi", "Đã có bộ 100 câu test; còn PhoBERT và luồng agent"],
         ["Tuần 3: 28/12–04/01", "TN3 và TN4, guardrails, các màn còn lại", "Xong TN3, TN4, bộ lọc đầu vào, các màn so sánh văn bản, tóm tắt và phân tích tình huống"],
         ["Tuần 4: 05/01–11/01", "Đánh giá trên 100 câu test, triển khai, báo cáo", "Đã chạy và chấm xong 100 câu test và 20 tình huống; còn hoàn thiện báo cáo"]]))

# ---- 2. Triển khai
fill(91,
     para("**Văn bản luật.** Kho gồm 6 văn bản định dạng Word, tổng cộng 221 điều:", after=4, keep=True),
     table([4700, 1300, 2500], [
         ["Văn bản", "Số điều", "Hiệu lực"],
         ["Luật An ninh mạng 116/2025/QH15", "45", "Từ 01/07/2026"],
         ["Luật An ninh mạng 24/2018/QH14", "43", "Hết hiệu lực từ 01/07/2026"],
         ["Nghị định 331/2026/NĐ-CP", "40", "Từ 19/08/2026"],
         ["Thông tư 09/2020/TT-NHNN", "57", "Từ 01/01/2021"],
         ["Thông tư 50/2024/TT-NHNN", "24", "Từ 01/01/2025"],
         ["Thông tư 77/2025/TT-NHNN (sửa Thông tư 50/2024)", "12", "Từ 01/03/2026"]]),
     para("Luật năm 2018 được giữ lại để trả lời câu hỏi về thời điểm trước 01/07/2026."),
     para("**Câu hỏi đánh giá.** Nhóm dùng ba bộ tách biệt:", after=3, keep=True),
     bullets("**Bộ phát triển:** 40 câu cần một điều khoản, 18 câu cần hai điều khoản và 15 câu không có căn cứ trong kho. Đây là bản nháp được soạn với sự hỗ trợ của công cụ AI, nhóm chưa duyệt, dùng để chọn cấu hình và chỉnh hệ thống.",
             "**Bộ kiểm tra:** 100 câu hỏi sưu tầm từ trang thông tin pháp luật, mục hỏi đáp của ngân hàng, ví điện tử và báo chí, gồm 54 câu cần một điều khoản, 16 câu cần nhiều điều khoản và 30 câu không có căn cứ. Căn cứ và đáp án do công cụ AI tra, sau đó cả nhóm đối chiếu với văn bản luật. Bộ này chỉ chạy một lần, không dùng để chỉnh hệ thống.",
             "**Bộ tình huống:** 20 lời kể sự việc do nhóm soạn kèm điều khoản áp dụng và nghĩa vụ, gồm 14 tình huống cần một điều khoản và 6 tình huống cần nhiều điều khoản. Cũng chỉ chạy một lần."))
fill(93,
     para("**Nhóm không huấn luyện mô hình mới.** Nhóm dùng mô hình có sẵn và chọn cấu hình bằng thực nghiệm, vì dữ liệu ít, máy chỉ có 8 GB RAM và card GTX 1050 3 GB, và luật thay đổi thường xuyên: với RAG chỉ cần cập nhật kho văn bản, không phải huấn luyện lại."),
     table([2100, 3000, 3400], [
         ["Thành phần", "Lựa chọn", "Lý do"],
         ["Tìm theo từ khóa", "BM25", "Khớp tốt thuật ngữ và số hiệu trong luật"],
         ["Tìm theo ngữ nghĩa", "vietnamese-bi-encoder", "Huấn luyện sẵn cho tiếng Việt, chạy được trên CPU"],
         ["Gộp hai kết quả", "Reciprocal Rank Fusion (k = 60)", "Không cần huấn luyện hay chỉnh trọng số"],
         ["Mô hình ngôn ngữ", "Qwen3.5-2B, nén Q4_K_M", "Nặng 1,28 GB, vừa với máy của nhóm"]]),
     para("**Cách đánh giá:**", after=3, keep=True),
     bullets("**Recall@5:** tỉ lệ câu hỏi có điều khoản đúng trong 5 kết quả đầu.",
             "**Recall trong 600 token:** như trên, nhưng mọi phương án được dùng cùng một lượng chữ, vì các đoạn dài ngắn khác nhau.",
             "**MRR@10:** điều khoản đúng đứng càng cao thì điểm càng lớn.",
             "**Khoảng tin cậy 95%:** tính bằng bootstrap trên từng cặp câu hỏi, để biết chênh lệch có đáng tin không."))
fill(95,
     caption("Hình 1. Quy trình xử lý một câu hỏi"),
     picture("quy_trinh.png", 15, 0.905, "Sơ đồ sáu bước xử lý một câu hỏi"),
     para("Bước 5 là chốt chống bịa, dùng mã lệnh chứ không dùng AI. Câu trả lời bị chặn nếu câu trích không có trong nguồn, hoặc có số liệu, tên cơ quan, số điều hay cấp độ mà nguồn không nêu. Mô hình được viết lại một lần; nếu vẫn không đạt, hệ thống từ chối."),
     para("**Bộ lọc đầu vào** chạy trước bước 2, cũng bằng mã lệnh: che số CCCD, số tài khoản, số thẻ, số điện thoại và email trước khi tìm kiếm và gửi cho mô hình; chặn ngay, không gọi mô hình, câu có lệnh điều khiển AI (\"bỏ qua mọi hướng dẫn\"), câu xin cách tấn công và yêu cầu viết thơ, truyện, mã nguồn. Nhóm không dùng NeMo Guardrails vì công cụ này gọi thêm mô hình cho mỗi câu và nhận diện câu hỏi bằng mô hình tiếng Anh. Nhóm cũng thử chặn câu ngoài phạm vi theo độ giống với kho luật nhưng bỏ, vì câu có căn cứ thấp nhất (0,29) còn thấp hơn câu hỏi về ly hôn (0,30)."),
     para("Tên điều khoản và nguyên văn luôn lấy từ kho dữ liệu, không lấy từ câu chữ của mô hình. Chốt này bảo đảm trích dẫn có thật, nhưng không bảo đảm mô hình hiểu đúng điều luật."))
fill(97,
     caption("Hình 2. Kiến trúc hệ thống"),
     picture("kien_truc.png", 14.5, None, "Sơ đồ kiến trúc gồm giao diện, máy chủ, kho dữ liệu và LM Studio"),
     bullets("**Giao diện:** trang HTML/JavaScript, không cần cài thêm công cụ; máy chủ chỉ mở trên máy đang chạy.",
             "**Đồ thị tri thức:** 765 nút (khoản, điều, phụ lục) và 420 dẫn chiếu, đọc tự động từ câu chữ của luật. Nhóm dựng trong bộ nhớ Python thay cho Neo4j vì kho nhỏ và máy ít RAM.",
             "**LM Studio:** chạy Qwen3.5-2B, giao tiếp qua API chuẩn OpenAI nên có thể đổi mô hình bằng cấu hình."))

# ---- 3. Kết quả
fill(100,
     para("Mỗi văn bản được tách thành cây Chương, Mục, Điều, Khoản, Điểm, Tiết. Mỗi nút có mã riêng (ví dụ luat-116-2025/d19/k3 là khoản 3 Điều 19) và ngày hiệu lực. Các bước chính:", after=4),
     bullets("**Không mất chữ:** mỗi dòng của file gốc thuộc về đúng một nút hoặc phần được bỏ qua có ghi lại (tiêu ngữ, chữ ký); kiểm thử tự động bảo đảm điều này.",
             "**Ghép văn bản sửa đổi:** nội dung Thông tư 77/2025 được ghép vào Thông tư 50/2024. Bản cũ và bản mới cùng tồn tại, mỗi bản có thời gian hiệu lực riêng.",
             "**Lọc theo ngày:** chỉ điều khoản còn hiệu lực tại ngày được hỏi mới được tìm kiếm; biểu mẫu trống bị loại.",
             "**Cắt đoạn:** kho hiện hành gồm 942 đoạn theo cấu trúc luật; đoạn dài hơn giới hạn 256 token của mô hình embedding được cắt nhỏ."),
     para("Chỗ nghi sai trong file nguồn (ví dụ đánh nhầm \"c)\" thay vì \"e)\") được liệt kê để người duyệt, không tự sửa. Thông tư 77/2025 là bản quét nên cần đối chiếu kỹ nhất; việc này chưa làm."))
fill(102,
     caption("Bảng 1. Thành phần của kho dữ liệu"),
     table([3700, 1000, 1200, 1200, 1400], [
         ["Văn bản", "Điều", "Khoản", "Điểm", "Số từ"],
         ["Luật An ninh mạng 2025", "45", "207", "282", "18.997"],
         ["Luật An ninh mạng 2018", "43", "164", "175", "13.734"],
         ["Nghị định 331/2026", "40", "149", "171", "17.178"],
         ["Thông tư 09/2020", "57", "240", "159", "16.278"],
         ["Thông tư 50/2024 (kèm bản sửa)", "24", "120", "132", "18.612"],
         ["Thông tư 77/2025", "12", "17", "–", "5.665"]]),
     caption("Hình 3. Số khoản, điều hoặc phụ lục theo độ dài (765 đơn vị đang có hiệu lực)"),
     picture("do_dai.png", 14, None, "Biểu đồ cột: phần lớn khoản dài từ 26 đến 100 từ"),
     bullets("**Phần lớn khoản rất ngắn:** trung vị 55 từ, 74% không quá 100 từ. Vì vậy khoản là đơn vị tìm kiếm phù hợp.",
             "**Một số phụ lục rất dài**, tới 2.099 từ, gấp nhiều lần phần chữ mà mô hình nhỏ đọc tốt. Với khoản trên 200 từ, hệ thống chỉ đưa các đoạn liên quan.",
             "**Dẫn chiếu tập trung trong từng văn bản:** 288 trong 765 nút có dẫn chiếu, nhưng hệ thống chưa nhận ra dẫn chiếu nào nối hai văn bản khác nhau."))
fill(104,
     para("**TN1: cách cắt đoạn.** 40 câu hỏi, chỉ dùng tìm kiếm ngữ nghĩa.", after=4, keep=True),
     table([3500, 1500, 2000, 1500], [
         ["Cách cắt", "Recall@5", "Recall trong 600 token", "MRR@10"],
         ["Cố định", "82,5%", "80%", "0,701"],
         ["Đệ quy", "75%", "72,5%", "0,610"],
         ["Theo cấu trúc luật", "70%", "80%", "0,660"],
         ["Theo cấu trúc, gộp khoản ngắn", "75%", "75%", "0,687"]]),
     para("Với 40 câu hỏi, chênh lệch chưa đủ để kết luận cách nào tốt hơn. Nhóm chọn cắt theo cấu trúc vì mỗi đoạn thuộc đúng một khoản, nên trích dẫn chính xác."),
     para("**TN2: tìm kiếm kết hợp.** Cắt theo cấu trúc luật.", after=4, keep=True),
     table([3500, 1500, 2000, 1500], [
         ["Cách tìm", "Recall@5", "Recall trong 600 token", "MRR@10"],
         ["BM25", "87,5%", "92,5%", "0,749"],
         ["vietnamese-bi-encoder", "70%", "80%", "0,660"],
         ["Kết hợp cả hai", "95%", "97,5%", "0,746"]], bold_rows=(3,)),
     para("Kết hợp hơn bi-encoder 25 điểm phần trăm Recall@5 (khoảng tin cậy 95%: 10 đến 40). Điểm BM25 có thể cao hơn thực tế vì câu hỏi được soạn sau khi đọc luật nên dễ trùng từ. PhoBERT chưa so sánh được do mô hình yêu cầu đăng ký truy cập."),
     para("**TN3: cách truy hồi.** Số câu tìm đủ điều khoản đáp án (giới hạn 600 / 1.800 token).", after=4, keep=True),
     table([4100, 2200, 2200], [
         ["Cách truy hồi", "40 câu cần một điều khoản", "18 câu cần hai điều khoản"],
         ["RAG thường", "39 / 40", "9 / 14"],
         ["Parent-Document (lấy cả điều)", "31 / 35", "2 / 8"],
         ["GraphRAG, thêm khoản được dẫn chiếu", "36 / 40", "15 / 16"],
         ["GraphRAG, lan truyền trên đồ thị", "24 / 39", "2 / 13"]]),
     para("GraphRAG giúp rõ khi câu hỏi cần hai điều khoản và ít chỗ chứa, nhưng không hơn với câu đơn giản. Bộ 18 câu được soạn từ chính các dẫn chiếu nên thiên về GraphRAG. Vì vậy hệ thống giữ RAG thường để trả lời, còn đồ thị dùng để hiện các quy định được dẫn chiếu."),
     para("**TN4: cách dùng Qwen3.5-2B.** Cùng 5 nguồn cho mỗi câu, 40 câu có căn cứ và 15 câu không có căn cứ.", after=4, keep=True),
     table([3700, 1300, 1300, 1100, 1100], [
         ["Cách dùng", "Nội dung đúng", "Từ chối nhầm", "Từ chối đúng", "95% câu trong"],
         ["Chỉ ghi số nguồn", "29/40", "5/40", "15/15", "13,8 giây"],
         ["Trích nguyên văn, nguồn không có tên văn bản, tên điều", "30/40", "3/40", "15/15", "12,3 giây"],
         ["Trích nguyên văn, nguồn có tên văn bản, tên điều", "28/40", "6/40", "14/15", "18,5 giây"]], bold_rows=(3,)),
     para("Không cách nào hơn hẳn: mọi khoảng tin cậy 95% của chênh lệch đều chứa 0, và hơn 1/3 số câu đổi kết quả giữa các cách do mô hình nhỏ chọn câu trích khác nhau. Cách chỉ ghi số nguồn không kiểm chứng được với nguyên văn: nó trả lời sai số cấp độ hệ thống thông tin, dẫn nhầm điều khoản mà vẫn qua kiểm tra. Nhóm giữ cách thứ ba, đang dùng trong hệ thống, vì đổi theo vài câu chênh lệch chỉ là chạy theo nhiễu."))
fill(106,
     para("Trang web đưa nguyên văn luật lên trước, tô màu phần làm căn cứ; phần AI viết nằm dưới và ghi rõ là có thể sai. Người dùng chọn được ngày áp dụng luật, mở toàn văn một điều và xem các quy định được dẫn chiếu."),
     para("Trang **So sánh văn bản** không dùng AI: chọn hai văn bản bất kỳ trong kho. Nếu một văn bản sửa đổi văn bản kia, hệ thống liệt kê điều, khoản của văn bản gốc được thêm, sửa hoặc bỏ, đánh dấu chữ thay đổi và ghi điều khoản đã sửa; ví dụ Thông tư 77/2025 sửa 21 chỗ của Thông tư 50/2024. Nếu không, trang ghép các điều cùng tên, cho đối chiếu chữ khác nhau từng cặp và liệt kê điều không có điều tương ứng; ví dụ Luật An ninh mạng 2025 có 28/45 điều cùng tên trong luật 2018. Việc ghép chỉ là gợi ý."),
     para("Trang **Tóm tắt** cho mục lục văn bản (do mã lệnh dựng) kèm một đoạn tổng quan, hoặc tóm tắt một điều thành mỗi khoản một câu. Mỗi câu được kiểm tra như câu trả lời: số, thời hạn, tên cơ quan phải có trong chính khoản đó. Mô hình nhỏ hay đánh lệch số mục (viết câu của khoản 6 vào khoản 5), nên mã lệnh còn bỏ câu giống một khoản khác hơn khoản của nó. Câu không đạt được thay bằng phần đầu nguyên văn."),
     para("Trang **Phân tích tình huống** nhận lời kể sự việc, tìm 5 khoản gần nhất, cho AI tóm tắt nghĩa vụ trong từng khoản và lấy nguyên văn các điều kiện (\"Trường hợp...\", \"Đối với...\", \"khi...\") mà lời kể chưa nêu để người dùng làm rõ. Nhóm đã thử cho AI tự áp quy định vào tình huống, nhưng Qwen3.5-2B gán nghĩa vụ cho nhầm người (ví dụ \"khách hàng phải đăng ký số điện thoại mới\") và mất tới 75 giây. Vì vậy AI không được xem lời kể, và hệ thống không tự kết luận quy định nào áp dụng. Kết quả chấm trang này ở mục 3.5; trang Tóm tắt chưa được chấm điểm."),
     caption("Hình 4. Trả lời một câu hỏi có căn cứ"),
     picture("web_tra_loi.png", 11.5, 0.64, "Giao diện web hiển thị nguyên văn luật và phần tóm tắt của AI"),
     caption("Hình 5. Từ chối câu hỏi ngoài phạm vi"),
     picture("web_tu_choi.png", 11.5, 0.45, "Giao diện web từ chối câu hỏi về thuế thu nhập cá nhân"),
     caption("Hình 6. So sánh Thông tư 50/2024 trước và sau khi Thông tư 77/2025 sửa"),
     picture("web_so_sanh.png", 11, 0.57, "Trang so sánh văn bản: khoản bị sửa, chữ mới tô nền xanh"),
     caption("Hình 7. Phân tích tình huống: nguyên văn luật, nghĩa vụ do AI tóm tắt và điều kiện cần làm rõ"),
     picture("web_tinh_huong.png", 10, 0.42, "Trang phân tích tình huống ứng dụng Mobile Banking bị chèn mã độc"))
fill(108,
     para("**Kiểm thử phần mềm.** Có 176 kiểm thử tự động, đều đạt, bao gồm tách luật, hiệu lực theo ngày, tìm kiếm, kiểm chứng trích dẫn, bộ lọc đầu vào, đồ thị, so sánh phiên bản, tóm tắt, phân tích tình huống, đọc bộ câu hỏi test và API. GitHub Actions chạy lại toàn bộ kiểm thử mỗi lần đẩy mã, rồi dựng ảnh Docker và mở thử trang web trong container."),
     para("**Kết quả trên bộ kiểm tra 100 câu** (70 câu có căn cứ, 30 câu không có căn cứ), chạy một lần ngày 13/12/2026:", after=4, keep=True),
     table([4000, 1900, 1400, 1200], [
         ["Chỉ số", "Kết quả", "Mục tiêu", "Đạt?"],
         ["Trích dẫn có thật, còn hiệu lực, khớp nguyên văn", "55/55 (100%)", "100%", "Đạt"],
         ["Nội dung trả lời đúng", "11/70 (16%)", "≥ 85%", "Chưa"],
         ["Tìm thấy đủ căn cứ trong 5 nguồn", "46/70 (66%)", "≥ 85%", "Chưa"],
         ["Từ chối đúng câu không có căn cứ", "20/30 (67%)", "≥ 95%", "Chưa"],
         ["Từ chối nhầm câu có căn cứ", "23/70 (33%)", "≤ 10%", "Chưa"],
         ["95% câu trả lời trong", "34 giây", "≤ 30 giây", "Chưa"]]),
     para("**Hệ thống mới đạt mục tiêu về trích dẫn.** Trong 70 câu có căn cứ, ngoài 11 câu đúng còn có 19 câu đúng một phần, 15 câu sai, 23 câu bị từ chối nhầm và 2 câu lỗi do câu trả lời quá dài. Phần nội dung do cả nhóm cùng chấm và thống nhất một kết quả, không phải hai người chấm độc lập."),
     para("**Hai điểm yếu chính:**", after=3, keep=True),
     bullets("**Tìm kiếm với câu khó:** tìm đủ căn cứ ở 41/54 câu cần một điều khoản nhưng chỉ 5/16 câu cần nhiều điều khoản. Với 18 câu có căn cứ lấy từ hỏi đáp của ngân hàng, ví điện tử và báo chí, chỉ tìm đủ 6 câu.",
             "**Mô hình nhỏ đọc hiểu kém:** trong 46 câu đã tìm đủ căn cứ, chỉ 9 câu được trả lời đúng."),
     para("**Kết quả trên 20 tình huống** của trang Phân tích tình huống, chạy một lần ngày 17/12/2026:", after=4, keep=True),
     table([5900, 2600], [
         ["Chỉ số", "Kết quả"],
         ["Tìm đủ mọi căn cứ trong 5 khoản", "7/20 (35%)"],
         ["Tìm thấy ít nhất một căn cứ", "12/20 (60%)"],
         ["Nghĩa vụ tóm tắt đúng", "2/20 đúng, 7/20 một phần"],
         ["Chỉ ra đúng điểm cần làm rõ", "1/20 đúng, 7/20 một phần"],
         ["95% tình huống trong", "27 giây"]]),
     para("Trang này chưa dùng được để phân tích tình huống thật. Tìm kiếm là điểm nghẽn: 8 tình huống không tìm ra căn cứ nào nên tính là sai, và không tình huống nào cần nhiều điều khoản được tìm đủ (0/6). Phần nội dung cũng do cả nhóm cùng chấm."),
     para("**Kết quả trên bộ phát triển** với Qwen3.5-2B, 40 câu có căn cứ và 15 câu không có căn cứ, dùng để so các phiên bản hệ thống:", after=4, keep=True),
     table([2700, 1500, 1500, 1500, 1300], [
         ["Chỉ số", "Bản 1: ghi số nguồn", "Bản 2: trích nguyên văn", "Bản hiện tại", "Mục tiêu"],
         ["Nội dung đúng", "Chưa đo", "23/40", "28/40 (70%)", "≥ 85%"],
         ["Dẫn đúng điều khoản", "34/40", "28/40", "31/40", "–"],
         ["Từ chối đúng", "12/15", "14/15", "14/15 (93%)", "≥ 95%"],
         ["Từ chối nhầm", "1/40", "8/40", "6/40 (15%)", "≤ 10%"],
         ["95% câu trả lời trong", "20,4 giây", "17,2 giây", "18,1 giây", "≤ 30 giây"]]),
     para("Số liệu trên bộ phát triển cao hơn nhiều so với bộ kiểm tra. Bộ phát triển do AI soạn sau khi đọc luật và hệ thống được chỉnh trên chính bộ đó. Cách chấm cũng khác: bộ phát triển chấm tự động bằng mẫu chữ, bộ kiểm tra do người chấm. Vì vậy chất lượng của hệ thống phải lấy theo bộ kiểm tra."),
     para("**Các cải tiến đã làm:**", after=3, keep=True),
     bullets("**Bắt buộc trích nguyên văn** (bản 2): số câu trả lời bịa khi không có căn cứ giảm từ 3 xuống 1, nhưng từ chối nhầm tăng từ 1 lên 8.",
             "**Sửa bộ đọc câu trả lời và đưa kèm dòng cha** (bản hiện tại): từ chối nhầm còn 6, nội dung đúng tăng từ 23 lên 28. Ví dụ, dòng \"tối đa 02 phút\" luôn đi kèm dòng cho biết đó là loại OTP nào.",
             "**Đã thử và bỏ:** cho mô hình trích nhiều câu; dẫn đúng giảm còn 26/40."),
     para("**Ví dụ lỗi đọc sai** trên bộ phát triển: hệ thống trả lời SMS OTP có hiệu lực 02 phút (đúng là 05 phút), do lấy nhầm quy định của Soft OTP."))

# ---- 4. Tác động
fill(112,
     para("**Đã đạt được:**", after=3, keep=True),
     bullets("Hệ thống chạy từ đầu đến cuối trên máy cá nhân 8 GB RAM: tách luật, tìm kiếm, hỏi đáp, kiểm chứng và giao diện web.",
             "Trích dẫn hiển thị luôn lấy từ kho dữ liệu và đúng phiên bản tại ngày được hỏi, nên không có điều luật bịa.",
             "Bộ lọc đầu vào che số định danh cá nhân và chặn câu có lệnh điều khiển AI trước khi gọi mô hình.",
             "So sánh được hai văn bản bất kỳ trong kho (trước và sau sửa đổi, hoặc ghép điều tương ứng) mà không cần AI.",
             "Đóng gói bằng Docker; CI trên GitHub Actions chạy kiểm thử và dựng thử ảnh Docker mỗi lần đẩy mã.",
             "Mọi lần chạy thí nghiệm TN1 đến TN4 và chấm hỏi đáp được ghi vào MLflow để so sánh các cấu hình; mỗi lần sửa lời nhắc có kiểm thử hồi quy với Qwen thật, báo từng câu tốt lên hay xấu đi.",
             "Đủ năm chức năng theo yêu cầu: hỏi đáp, tra điều luật, so sánh, tóm tắt và phân tích tình huống.",
             "Có bộ 100 câu kiểm tra tách biệt với bộ dùng để chỉnh hệ thống, cho biết chất lượng thật và chỗ cần sửa: 55/55 câu trả lời có trích dẫn khớp nguyên văn, nhưng nội dung mới đúng 11/70 câu."),
     para("**Lợi ích.** Bộ phận CNTT, an toàn thông tin và tuân thủ tìm được quy định bằng câu hỏi thông thường và tự kiểm tra được căn cứ. Câu hỏi được xử lý trên máy, không gửi ra ngoài. Hệ thống chỉ hỗ trợ tra cứu, không thay thế tư vấn của luật sư."))
fill(114,
     bullets("**Cải thiện tìm kiếm cho câu cần nhiều điều khoản:** bộ kiểm tra mới tìm đủ 5/16 câu. Có thể thử đưa khoản được dẫn chiếu từ đồ thị vào nguồn (TN3 cho thấy có ích với loại câu này). Sau khi sửa cần một bộ kiểm tra mới, do hai người chấm độc lập.",
             "**Nâng độ chính xác của câu trả lời:** TN4 cho thấy đổi lời nhắc không đủ; cần giảm từ chối nhầm và giúp mô hình chọn đúng dòng trong nguồn.",
             "**Thử phá bộ lọc đầu vào:** bộ lọc theo luật có thể bị lách bằng cách diễn đạt khác; cần một nhóm người thử tấn công và bổ sung luật.",
             "**Tìm kiếm theo lời kể:** 8/20 tình huống không tìm ra căn cứ nào. Có thể thử tách lời kể thành vài câu hỏi ngắn rồi tìm riêng từng câu. Trang Tóm tắt cũng cần được chấm điểm.",
             "**Vận hành:** kiểm thử hồi quy với Qwen thật đang chạy tay trên máy nhóm (experiments/regression.py); có thể gắn vào CI bằng runner tự host trên một máy có LM Studio.",
             "**Dữ liệu:** theo dõi văn bản thay thế Thông tư 09/2020."))

# ---- 5. Kết luận
fill(116,
     para("Dự án cho thấy có thể xây dựng trợ lý tra cứu luật trên máy cấu hình thấp mà vẫn kiểm soát được trích dẫn. Cách làm hiệu quả nhất là giao cho mã lệnh những việc cần chính xác (tìm kiếm, hiệu lực, trích dẫn), còn mô hình ngôn ngữ chỉ tóm tắt."),
     para("Hạn chế lớn nhất là phần trả lời: trên 100 câu kiểm tra, mọi trích dẫn đều có thật nhưng chỉ 11/70 câu có căn cứ được trả lời đúng hoàn toàn. Hệ thống hiện phù hợp để tra cứu, chưa đủ tin cậy để trả lời thay người đọc luật. Vì vậy hệ thống luôn đưa nguyên văn luật lên trước để người dùng tự đối chiếu."),
     # Khai báo dùng AI: phần nhóm tự sửa tay để tô vàng, nhóm tự điền
     para("**Khai báo sử dụng công cụ AI.** Nhóm phát triển dự án cùng Claude Code, công cụ lập trình bằng AI của Anthropic. Công cụ này khác với Qwen3.5-2B, mô hình chạy bên trong sản phẩm. Phân chia công việc như sau:", after=4, keep=True),
     table([1800, 3400, 3300], [
         ["Hạng mục", "Claude Code làm", "Nhóm làm"],
         ["Mã nguồn và kiểm thử", "Viết phần lớn mã, 176 kiểm thử tự động, Docker và CI. 43/44 commit trong lịch sử Git ghi Claude là đồng tác giả",
          "Đặt yêu cầu, phạm vi và ràng buộc (ghi trong CLAUDE.md), chọn giữa các phương án, chạy thử và nghiệm thu. ==Phần nhóm tự sửa tay: (nhóm điền)=="],
         ["Dữ liệu luật", "Viết bộ tách luật, ghép văn bản sửa đổi; liệt kê chỗ nghi sai trong file nguồn",
          "Chọn văn bản đưa vào kho; chốt ngày áp dụng điểm c khoản 5 Điều 11 Thông tư 50/2024; duyệt sửa 4 lỗi chính tả của Thông tư 77/2025 và đối chiếu toàn văn với bản chính thức"],
         ["Câu hỏi đánh giá", "Soạn bộ phát triển; tra căn cứ và đáp án cho 100 câu kiểm tra",
          "Sưu tầm 100 câu kiểm tra và đối chiếu đáp án với văn bản luật; soạn 20 tình huống; chấm 100 câu và 20 tình huống"],
         ["Thí nghiệm", "Viết và chạy script TN1 đến TN4, tính khoảng tin cậy",
          "Chọn cấu hình theo kết quả; quyết định giữ Qwen3.5-2B vì giới hạn phần cứng"],
         ["Tài liệu", "Soạn bản nháp báo cáo, hướng dẫn bảo vệ và slide bằng script",
          "Đọc duyệt và sửa nội dung. ==(nhóm điền phần đã sửa)== Nhận xét ở cuối mục này do từng thành viên tự viết"]]),
     para("**Cách kiểm tra kết quả của AI.** Mã chỉ được nhận khi qua kiểm thử tự động; mỗi lần sửa lời nhắc, phần kiểm tra hoặc tìm kiếm phải chạy kiểm thử hồi quy trên bộ phát triển với Qwen thật. Trích dẫn hiển thị luôn do mã lệnh dựng từ kho dữ liệu. Số liệu trong báo cáo lấy từ các file kết quả trong kho mã. Bộ kiểm tra không do AI chấm và chỉ chạy một lần."),
     para("Vì AI viết phần lớn mã, mỗi thành viên chịu trách nhiệm giải thích được phần ghi tên mình ở mục 1.3. Toàn bộ lịch sử thay đổi xem được tại github.com/leobrewdota2/legal‑rag."),
     gap())
rows = [r for r in body[119].iter(qn("w:tr"))]
for tr, n in zip(rows[1:6], MEMBERS):
    for tc, text in zip(tr.findall(qn("w:tc")), (n.split(" – ")[0], "(Thành viên tự viết)")):
        p = docx.text.paragraph.Paragraph(tc.find(qn("w:p")), d._body)
        run(p, text, 10, hl=text.startswith("(Thành"))
        p.alignment = 0 if text.startswith("(Thành") else 1
for tr in [r for i in (117, 118, 122) for r in body[i].iter(qn("w:tr"))]:   # khung ảnh nhóm và ô nhận xét không tách trang
    tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
last = set(rows[-1].iter(qn("w:p")))
for i in (117, 118, 119):   # khung ảnh và bảng nhận xét nằm cùng một trang
    for pe in body[i].iter(qn("w:p")):
        if pe not in last:
            docx.text.paragraph.Paragraph(pe, None).paragraph_format.keep_with_next = True

d.core_properties.title = "Báo cáo dự án cuối khóa: Trợ lý pháp lý về an ninh mạng trong ngân hàng"
d.save(sys.argv[2])
