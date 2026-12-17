"""Tạo bản nháp slide bảo vệ: python tools/slides.py <kết quả.pptx>

Khung bảy phần, 15 phút, theo góp ý của giảng viên (phần 2 của hướng dẫn bảo vệ).
Số liệu gõ tay: sửa ở đây khi experiments/README.md thay đổi.
"""
import re
import sys
import uuid
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_TICK_MARK
from pptx.enum.dml import MSO_THEME_COLOR as T
from pptx.enum.shapes import MSO_SHAPE, PP_PLACEHOLDER as PH
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

IMG = Path(__file__).parent / "report_img"
# màu lấy theo trang web của hệ thống: xanh lục đậm, vàng tô căn cứ, đỏ gạch cho phần chưa đạt
COLORS = dict(dk1="1B2624", lt1="FFFFFF", dk2="0B5D52", lt2="EAF1EF", accent1="0B5D52", accent2="FDEBB8",
              accent3="B4472E", accent4="5B6F6A", accent5="9CC5BC", accent6="D9A441", hlink="0B5D52", folHlink="5B6F6A")
INK, PAPER, GREEN, MIST = T.TEXT_1, T.BACKGROUND_1, T.ACCENT_1, T.BACKGROUND_2
YELLOW, RED, GREY, SOFT = T.ACCENT_2, T.ACCENT_3, T.ACCENT_4, T.ACCENT_5
HEAD = "+mj-lt"                       # phông tiêu đề của giao diện
L, WIDE = 0.6, 12.13                  # lề trái và bề rộng phần nội dung (inch)

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
master = prs.slide_master

theme = master.part.part_related_by(RT.THEME)
xml = theme.blob.decode("utf-8")
for k, v in COLORS.items():
    xml = re.sub(rf"<a:{k}>.*?</a:{k}>", f'<a:{k}><a:srgbClr val="{v}"/></a:{k}>', xml, flags=re.S)
for tag, font in (("majorFont", "Cambria"), ("minorFont", "Calibri")):
    xml = re.sub(rf'(<a:{tag}>\s*<a:latin typeface=")[^"]*', rf"\g<1>{font}", xml)
theme._blob = xml.encode("utf-8")

# chỉ giữ hai bố cục: trang bìa và trang nội dung
keep = {"Title Slide": "Trang bìa", "Title Only": "Trang nội dung"}
for lay in list(prs.slide_layouts):
    if lay.name in keep:
        lay._element.cSld.set("name", keep[lay.name])
    else:
        prs.slide_layouts.remove(lay)
COVER, PAGE = prs.slide_layouts


def place(sh, x, y, w, h):
    sh.left, sh.top, sh.width, sh.height = (Inches(v) for v in (x, y, w, h))


for holder in (master, COVER, PAGE):
    for ph in list(holder.placeholders):
        kind = ph.placeholder_format.type
        if kind in (PH.SLIDE_NUMBER, PH.FOOTER, PH.DATE):       # dùng ô riêng bên dưới
            ph._element.getparent().remove(ph._element)
        elif kind == PH.BODY:
            place(ph, L, 1.7, WIDE, 4.9)
        elif kind == PH.TITLE:
            place(ph, L, 0.4, WIDE, 1.05)
            ph.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
            ph.text_frame.margin_left = ph.text_frame.margin_right = 0
pr = master._element.find(".//" + qn("p:titleStyle")).find(qn("a:lvl1pPr"))
pr.set("algn", "l")
rp = pr.find(qn("a:defRPr"))
rp.set("sz", "3000")
rp.set("b", "1")
rp.find(qn("a:solidFill"))[0].set("val", "accent1")


def color(obj, c):
    obj.fill.solid()
    obj.fill.fore_color.theme_color = c


def write(tf, text, size=16, c=INK, bold=False, align=None, after=4, font=None):
    """Mỗi dòng của text là một đoạn; **đậm**, ==tô vàng để nhóm điền==."""
    tf.word_wrap = True
    for i, line in enumerate(text.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(after)
        if align:
            p.alignment = align
        for t in re.split(r"(\*\*.+?\*\*|==.+?==)", line):
            if not t:
                continue
            mark = t[:2] if t[:2] in ("**", "==") else ""
            r = p.add_run()
            r.text = t[2:-2] if mark else t
            r.font.size, r.font.bold = Pt(size), bold or mark == "**"
            r.font.color.theme_color = c
            if mark == "==":
                r.font.color.rgb = RGBColor(0, 0, 0)
                h = etree.Element(qn("a:highlight"))
                etree.SubElement(h, qn("a:srgbClr")).set("val", "FFFF00")
                r._r.rPr.find(qn("a:solidFill")).addnext(h)
            if font:
                r.font.name = font


def text(s, x, y, w, h, t, size=16, c=INK, name="Chữ", anchor=MSO_ANCHOR.TOP, **kw):
    b = s.shapes.add_textbox(*(Inches(v) for v in (x, y, w, h)))
    b.name = name
    f = b.text_frame
    f.margin_left = f.margin_right = f.margin_top = f.margin_bottom = 0
    f.vertical_anchor = anchor
    write(f, t, size, c, **kw)
    return b


def card(s, x, y, w, h, fill=MIST, t="", size=16, c=INK, name="Ô", anchor=MSO_ANCHOR.MIDDLE,
         shape=MSO_SHAPE.ROUNDED_RECTANGLE, pad=0.18, align=PP_ALIGN.LEFT, **kw):
    b = s.shapes.add_shape(shape, *(Inches(v) for v in (x, y, w, h)))
    b.name = name
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        b.adjustments[0] = min(0.1 / min(w, h), 0.5)
    color(b, fill)
    b.line.fill.background()
    b.shadow.inherit = False
    f = b.text_frame
    f.margin_left = f.margin_right = Inches(pad)
    f.margin_top = f.margin_bottom = Inches(0.05)
    f.vertical_anchor = anchor
    if t:
        write(f, t, size, c, align=align, **kw)
    return b


def table(s, x, y, widths, rows, size=16, row_h=0.5, paint=None):
    t = s.shapes.add_table(len(rows), len(widths), Inches(x), Inches(y), Inches(sum(widths)), Inches(row_h * len(rows)))
    t.name = "Bảng"
    t._element.find(".//" + qn("a:tableStyleId")).text = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"     # không kẻ, không tô
    for i, w in enumerate(widths):
        t.table.columns[i].width = Inches(w)
    for i, row in enumerate(rows):
        t.table.rows[i].height = Inches(row_h)
        for j, v in enumerate(row):
            c = t.table.cell(i, j)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            color(c, GREEN if i == 0 else MIST if i % 2 else PAPER)
            write(c.text_frame, v, size, PAPER if i == 0 else (paint(i, j) if paint else INK), bold=i == 0, after=0)
    return t


PARTS = ["1. Vấn đề", "2. Người dùng và mục tiêu", "3. Ý tưởng giải pháp", "4. Demo", "5. Kết quả",
         "6. Cách làm với AI", "7. Hạn chế và hướng tiếp", "Dự phòng cho hỏi đáp"]
sections = {p: [] for p in PARTS}

# số trang nằm trên bố cục, tự cập nhật. python-pptx không thêm ô chữ vào bố cục được: tạo trên slide đầu rồi chuyển sang
cover = prs.slides.add_slide(COVER)
x = text(cover, 11.73, 7.02, 1, 0.3, "#", 12, GREY, "Số trang", align=PP_ALIGN.RIGHT)._element
run = x.find(".//" + qn("a:r"))
fld = etree.Element(qn("a:fld"), id="{" + str(uuid.uuid4()).upper() + "}", type="slidenum")
for child in list(run):
    fld.append(child)
run.getparent().replace(run, fld)
PAGE.shapes._spTree.append(x)


def slide(part, title, notes, s=None):
    if s is None:
        s = prs.slides.add_slide(PAGE)
        text(s, L, 7.02, 6, 0.3, PARTS[part - 1], 12, GREY, "Tên phần")
    s.shapes.title.text = title
    s.notes_slide.notes_text_frame.text = notes.strip()
    sections[PARTS[part - 1]].append(s.slide_id)
    return s


# ------------------------------------------------------------------ phần 1
s = slide(1, "Trợ lý tra cứu luật an ninh mạng cho ngân hàng", """
Người nói: Hiếu. Khoảng 20 giây.
Gợi ý: Chào hội đồng, giới thiệu tên nhóm và năm thành viên, nói một câu về đề tài rồi sang slide sau.
Cần điền: tên nhóm, ngày bảo vệ. Đây là bản nháp, mỗi người sửa lại bằng lời của mình.
""", cover)
s.background.fill.solid()
s.background.fill.fore_color.theme_color = GREEN
place(s.shapes.title, 0.9, 1.3, 10.6, 2.1)
s.shapes.title.text_frame.vertical_anchor = MSO_ANCHOR.BOTTOM
s.shapes.title.text_frame.margin_left = 0
for r in s.shapes.title.text_frame.paragraphs[0].runs:
    r.font.size, r.font.color.theme_color = Pt(46), PAPER
sub = s.placeholders[1]
place(sub, 0.9, 3.65, 10.6, 0.8)
sub.text_frame.margin_left = 0
write(sub.text_frame, "LegalRAG: mã lệnh giữ phần chính xác, AI chỉ diễn đạt", 24, YELLOW, align=PP_ALIGN.LEFT)
text(s, 0.9, 5.3, 11.5, 0.5, "Nguyễn Văn Hiếu  ·  Trần Ngô Vũ Minh  ·  Nguyễn Thị Thoa  ·  Nguyễn Hiền Lương  ·  Đỗ Hữu Tự", 18, PAPER, "Thành viên")
text(s, 0.9, 5.9, 11.5, 0.5, "==[Tên nhóm]==  ==[Ngày bảo vệ]==", 16, PAPER, "Tên nhóm và ngày")

s = slide(1, "Cùng một câu hỏi, khác ngày thì luật trả lời khác", """
Người nói: Hiếu. Khoảng 1 phút 40 giây.
Gợi ý: Quy định ngân hàng thay đổi liên tục. Trước ngày 01/03/2026, luật chưa nêu thời hạn cho việc này; Thông tư 77 mới thêm Khoản 1a với mức tối thiểu 03 tháng một lần. (Nếu bị hỏi: điểm a khoản 2 Điều 7 Thông tư 50 từ trước đã yêu cầu kiểm tra mã nguồn định kỳ, nhưng không nêu bao lâu.) Hỏi AI thông thường thì khó biết nó đang dùng luật của thời điểm nào, và nó có thể bịa điều khoản. Với ngân hàng, dẫn sai là làm sai quy định.
Chuyển ý: Ai cần công cụ này, và thế nào là đạt? Mời Tự.
""")
card(s, L, 1.65, WIDE, 0.95, GREEN, "Ngân hàng phải đánh giá an toàn các phiên bản app Mobile Banking bao lâu một lần?", 22, PAPER, "Câu hỏi", align=PP_ALIGN.CENTER, font=HEAD)
for x, day, big, small, fill in (
        (L, "Hỏi cho ngày 28/02/2026", "Chưa quy định thời hạn", "Thông tư 50/2024 lúc này yêu cầu kiểm tra mã nguồn định kỳ, nhưng không nêu bao lâu một lần.", MIST),
        (6.82, "Hỏi cho ngày 12/12/2026", "Tối thiểu 03 tháng một lần", "Khoản 1a Điều 8 Thông tư 50/2024, do Thông tư 77/2025 bổ sung, áp dụng từ 01/03/2026.", YELLOW)):
    card(s, x, 2.9, 5.91, 2.2, fill, name="Nền " + day)
    text(s, x + .25, 3.05, 5.4, 0.4, day, 16, INK, "Ngày")
    text(s, x + .25, 3.45, 5.4, 0.6, big, 28, GREEN, "Kết quả", bold=True, font=HEAD)
    text(s, x + .25, 4.15, 5.4, 0.85, small, 16, INK, "Căn cứ")
text(s, L, 5.5, WIDE, 1.2, "**AI thông thường có hai rủi ro:** bịa ra điều luật, và dẫn văn bản đã hết hiệu lực.\nVới ngân hàng, dẫn sai là làm sai quy định.", 20, INK, "Rủi ro", after=6)

# ------------------------------------------------------------------ phần 2
s = slide(2, "Cán bộ ngân hàng cần tra nhanh và tự kiểm được căn cứ", """
Người nói: Tự. 1 phút.
Gợi ý: Người dùng là cán bộ tuân thủ và an toàn thông tin. Họ cần câu trả lời kèm điều khoản để tự kiểm tra. Nhóm đặt sáu tiêu chí trước khi đo. Ở phần 5 sẽ cho biết đạt bao nhiêu.
Chuyển ý: Làm sao để máy không bịa điều luật? Mời Minh.
""")
text(s, L, 1.75, 3.9, 0.4, "Người dùng", 20, GREEN, "Đầu mục", bold=True)
card(s, L, 2.3, 3.9, 1.5, MIST, "**Cán bộ tuân thủ**\nTìm đúng quy định đang áp dụng", 18, name="Người dùng 1")
card(s, L, 4.05, 3.9, 1.5, MIST, "**Cán bộ an toàn thông tin**\nBiết phải làm gì, báo cho ai", 18, name="Người dùng 2")
text(s, 5.0, 1.75, 7.7, 0.4, "Sáu tiêu chí nghiệm thu", 20, GREEN, "Đầu mục", bold=True)
for i, (big, small) in enumerate((("100%", "trích dẫn có thật, khớp nguyên văn"), ("≥ 85%", "nội dung trả lời đúng"), ("≥ 85%", "tìm đủ căn cứ trong 5 nguồn"),
                                  ("≥ 95%", "từ chối đúng câu không có căn cứ"), ("≤ 10%", "từ chối nhầm câu có căn cứ"), ("≤ 30 giây", "cho 95% số câu hỏi"))):
    x, y = 5.0 + i % 3 * 2.615, 2.3 + i // 3 * 1.75
    card(s, x, y, 2.5, 1.5, MIST, name="Nền tiêu chí")
    text(s, x + .18, y + .15, 2.2, 0.55, big, 26, GREEN, "Mức", bold=True, font=HEAD)
    text(s, x + .18, y + .74, 2.2, 0.7, small, 15, INK, "Tiêu chí")
text(s, L, 6.0, WIDE, 0.5, "Các tiêu chí được đo trên 100 câu hỏi không dùng để chỉnh hệ thống.", 18, GREY, "Cách đo")

# ------------------------------------------------------------------ phần 3
s = slide(3, "Việc cần chính xác giao cho mã lệnh, AI chỉ diễn đạt", """
Người nói: Minh. Khoảng 1 phút 45 giây.
Gợi ý: Đi theo một câu hỏi qua sáu bước. Chỉ bước 4 là AI. AI phải chép nguyên văn một câu làm căn cứ rồi mới trả lời. Bước 5, mã lệnh so câu chép với văn bản và so các con số, tên cơ quan. Không khớp thì từ chối.
Nói cho đúng: kiểm tra này bảo đảm câu trích có thật, không bảo đảm AI hiểu đúng câu đó. Bước 2 cũng dùng một mô hình nhỏ để so nghĩa, nhưng mô hình đó không viết chữ nào.
Nếu hội đồng hỏi kỹ thuật: tìm kiếm kết hợp BM25 và bi-encoder, gộp bằng RRF; mô hình Qwen3.5-2B chạy trong LM Studio.
""")
for x, fill, t in ((L, GREEN, "Mã lệnh làm"), (2.9, YELLOW, "AI viết")):
    card(s, x, 1.7, 0.26, 0.26, fill, name="Chú giải")
    text(s, x + .36, 1.67, 1.8, 0.32, t, 15, INK, "Chú giải")
steps = (("Nhận câu hỏi", "kèm ngày áp dụng luật"), ("Tìm kiếm", "chỉ trong luật còn hiệu lực ngày đó"), ("Chọn nguồn", "tối đa 5 khoản gần nhất"),
         ("AI trả lời", "chép một câu luật rồi tóm tắt"), ("Kiểm chứng", "câu chép có thật không, số liệu có trong nguồn không"), ("Hiển thị", "luật ở trên, tóm tắt ở dưới; hoặc từ chối"))
for i, (a, b) in enumerate(steps):
    x = L + i * 2.05
    ai = i == 3
    ink = INK if ai else PAPER
    card(s, x, 2.15, 1.88, 2.85, YELLOW if ai else GREEN, name=f"Bước {i + 1}")
    text(s, x + .15, 2.28, 1.6, 0.55, str(i + 1), 28, ink, "Số bước", bold=True, font=HEAD)
    text(s, x + .15, 2.85, 1.65, 0.4, a, 18, ink, "Tên bước", bold=True)
    text(s, x + .15, 3.28, 1.6, 1.6, b, 15, ink, "Mô tả bước")
card(s, L, 5.35, WIDE, 1.2, MIST, "Tên điều khoản và nguyên văn luật luôn lấy từ kho văn bản, không lấy từ chữ AI viết.\n**Câu AI chép không khớp với luật thì hệ thống từ chối trả lời.**", 20, name="Điểm chốt")

s = slide(3, "Mỗi khoản luật có ngày bắt đầu và ngày hết hiệu lực", """
Người nói: Minh. Khoảng 1 phút 15 giây.
Gợi ý: Kho gồm 6 văn bản, 221 điều, tách thành 2.135 đơn vị như chương, điều, khoản, điểm. Mỗi đơn vị có ngày hiệu lực. Luật 2025 thay Luật 2018 từ 01/07/2026. Thông tư 77 sửa Thông tư 50, nên cả bản cũ và bản mới cùng được giữ.
Ngày hiệu lực do người nhập tay từ văn bản, vì sai ngày là sai luật.
Chuyển ý: Xem hệ thống chạy thật. Mời Lương.
""")
X0, SPAN = 4.1, 8.63 / 8              # trục thời gian từ đầu 2019 đến hết 2026
END = X0 + 8 * SPAN


def pos(y, m, d=1):
    return X0 + (y - 2019 + (m - 1 + (d - 1) / 31) / 12) * SPAN


for y in range(2019, 2027):
    text(s, pos(y, 1), 1.65, SPAN, 0.3, str(y), 14, GREY, "Năm")
bars = (("Luật An ninh mạng 2018", pos(2019, 1), pos(2026, 7), "hết hiệu lực từ 01/07/2026", ""),
        ("Luật An ninh mạng 2025", pos(2026, 7), END, "", "từ 01/07/2026"),
        ("Nghị định 331/2026", pos(2026, 8, 19), END, "", "từ 19/08/2026"),
        ("Thông tư 09/2020", pos(2021, 1), END, "từ 01/01/2021", ""),
        ("Thông tư 50/2024", pos(2025, 1), END, "từ 01/01/2025", ""),
        ("Thông tư 77/2025 (sửa TT 50)", pos(2026, 3), END, "", "từ 01/03/2026"))
for i, (name, a, b, inside, beside) in enumerate(bars):
    y = 2.1 + i * 0.55
    text(s, L, y, 3.4, 0.4, name, 17, INK, "Văn bản", anchor=MSO_ANCHOR.MIDDLE, after=0)
    card(s, a, y, b - a, 0.4, GREEN if i else SOFT, inside, 14, PAPER if i else INK, "Thời gian " + name, pad=0.1, after=0)
    if beside:
        text(s, a - 1.65, y, 1.55, 0.4, beside, 14, GREY, "Ngày", anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.RIGHT, after=0)
for i, (big, small, gap) in enumerate((("6", "văn bản luật", .55), ("221", "điều", 1.0), ("2.135", "đơn vị có ngày hiệu lực", 1.4))):
    x = L + i * 4.11
    card(s, x, 5.65, 3.91, 1.05, MIST, name="Nền số liệu")
    text(s, x + .2, 5.65, 1.4, 1.05, big, 30, GREEN, "Số", bold=True, font=HEAD, anchor=MSO_ANCHOR.MIDDLE, after=0)
    text(s, x + .2 + gap, 5.65, 2.3, 1.05, small, 16, INK, "Nhãn", anchor=MSO_ANCHOR.MIDDLE, after=0)

# ------------------------------------------------------------------ phần 4
s = slide(4, "Luật hiện trước, AI tóm tắt sau, và có lúc hệ thống từ chối", """
Người nói: Lương. 3 phút, chuyển sang trang web thật. Slide này để dẫn vào demo và dự phòng khi máy hỏng.
1. Phát hiện dấu hiệu khủng bố mạng thì phải báo cho ai? Ngày 12/12/2026. Kết quả: lực lượng bảo vệ an ninh mạng, Khoản 3 Điều 19 Luật An ninh mạng 2025.
2. Ngân hàng phải đánh giá an toàn các phiên bản app Mobile Banking bao lâu một lần? Ngày 12/12/2026: tối thiểu 03 tháng một lần. Đổi ngày sang 28/02/2026: từ chối.
3. Thuế thu nhập cá nhân tính thế nào? Từ chối vì ngoài kho luật.
Mỗi câu mất khoảng 10 đến 30 giây: dùng lúc chờ để nói. Hỏi trước cả ba câu, kể cả ngày thứ hai, trước khi vào phòng.
Chuyển ý: Demo chạy tốt, nhưng đo trên 100 câu thì sao? Mời Thoa.
""")
for f, cap, top, (a, b) in (("web_tra_loi.png", "Trả lời: nguyên văn luật ở trên, tóm tắt của AI ở dưới", 1.65, (470, 1250)),
                            ("web_tu_choi.png", "Từ chối: câu hỏi nằm ngoài kho luật", 5.05, (470, 855))):
    h = (b - a) / 1570 * 5.6
    pic = s.shapes.add_picture(str(IMG / f), Inches(L), Inches(top))
    pic.crop_left = pic.crop_right = 115 / 1800
    pic.crop_top, pic.crop_bottom = a / 2000, 1 - b / 2000
    place(pic, L, top, 5.6, h)
    pic.name = cap
    pic._element.nvPicPr.cNvPr.set("descr", cap)
    text(s, L, top + h + .05, 5.6, 0.3, cap, 14, GREY, "Chú thích ảnh")
text(s, 6.8, 1.65, 5.9, 0.4, "Ba câu demo", 20, GREEN, "Đầu mục", bold=True)
for i, (a, b) in enumerate((("Một câu trả lời", "Phát hiện dấu hiệu khủng bố mạng thì phải báo cho ai?"),
                            ("Một câu hỏi ở hai ngày", "Ngân hàng phải đánh giá an toàn các phiên bản app bao lâu một lần? Hỏi ngày 12/12/2026, rồi 28/02/2026."),
                            ("Một câu bị từ chối", "Thuế thu nhập cá nhân tính thế nào?"))):
    y = 2.2 + i * 1.5
    card(s, 6.8, y, 5.93, 1.35, MIST, name="Nền câu demo")
    card(s, 7.0, y + .4, 0.55, 0.55, GREEN, str(i + 1), 18, PAPER, "Số câu", shape=MSO_SHAPE.OVAL, pad=0, align=PP_ALIGN.CENTER, bold=True, after=0)
    text(s, 7.8, y + .05, 4.75, 1.25, f"**{a}**\n{b}", 16, INK, "Câu demo", anchor=MSO_ANCHOR.MIDDLE, after=2)

# ------------------------------------------------------------------ phần 5
s = slide(5, "Trên 100 câu kiểm tra, hệ thống đạt 1 trong 6 tiêu chí", """
Người nói: Thoa. 1 phút.
Gợi ý: Chỉ tiêu chí trích dẫn đạt: cả 55 câu trả lời đều có trích dẫn thật. Trong 70 câu có căn cứ: 11 đúng, 19 đúng một phần, 15 sai, 23 từ chối nhầm, 2 lỗi.
Nguồn gốc bộ câu hỏi: câu hỏi sưu tầm từ trang pháp luật, hỏi đáp của ngân hàng và báo chí. Căn cứ và đáp án do AI tra trước, nhóm đối chiếu với văn bản luật sau. Cả nhóm cùng chấm và thống nhất, không phải hai người chấm độc lập. Chỉ chạy một lần.
""")
rows = [("Tiêu chí", "Kết quả", "Mục tiêu", "Đạt?"), ("Trích dẫn có thật, khớp nguyên văn", "55/55 (100%)", "100%", "✓ Đạt"),
        ("Nội dung trả lời đúng", "11/70 (16%)", "≥ 85%", "Chưa đạt"), ("Tìm đủ căn cứ trong 5 nguồn", "46/70 (66%)", "≥ 85%", "Chưa đạt"),
        ("Từ chối đúng câu không có căn cứ", "20/30 (67%)", "≥ 95%", "Chưa đạt"), ("Từ chối nhầm câu có căn cứ", "23/70 (33%)", "≤ 10%", "Chưa đạt"),
        ("Thời gian của 95% số câu", "34 giây", "≤ 30 giây", "Chưa đạt")]
table(s, L, 1.7, (5.6, 2.6, 2.0, 1.93), [tuple(f"**{v}**" if i and j in (1, 3) else v for j, v in enumerate(r)) for i, r in enumerate(rows)], 18, 0.54,
      lambda i, j: INK if j != 3 else GREEN if i == 1 else RED)
text(s, L, 5.85, WIDE, 0.9, "Câu hỏi sưu tầm từ trang pháp luật, ngân hàng và báo chí. Đáp án do AI tra, nhóm đối chiếu với văn bản luật.\nHệ thống chạy đúng một lần, cả nhóm cùng chấm.", 16, GREY, "Cách đo")

s = slide(5, "Gặp câu hỏi từ bên ngoài, hệ thống tìm đủ căn cứ ít hẳn đi", """
Người nói: Thoa. 1 phút. Đây là phát hiện chính của đề tài.
Gợi ý: Với câu hỏi do AI soạn từ chính văn bản luật, hệ thống tìm đủ căn cứ 39/40 câu. Với câu hỏi lấy từ bên ngoài, chỉ 46/70. Người dùng thật không dùng sẵn câu chữ của luật. Câu cần nhiều điều khoản là yếu nhất.
Nói cho đúng: hai bộ còn khác nhau về độ khó. Nếu chỉ tính câu cần một điều khoản thì là 39/40 so với 41/54. Ba hàng cuối là các phần của 70 câu, không phải nhóm riêng.
Đừng nói 95%: số đó tính theo cách khác (5 đoạn văn bản, không phải 5 khoản).
Chuyển ý: Nhóm làm ra hệ thống này thế nào? Mời Hiếu nói về cách làm với AI.
""")
items = (("Câu hỏi do AI soạn", 39, 40), ("Câu hỏi bên ngoài, tất cả", 46, 70), ("Trong đó: một điều khoản", 41, 54), ("Trong đó: nhiều điều khoản", 5, 16), ("Trong đó: từ ngân hàng, báo", 6, 18))
data = CategoryChartData(number_format="0%")
data.categories = [a for a, _, _ in items]
data.add_series("Tìm đủ căn cứ", [a / b for _, a, b in items])
gf = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(L), Inches(1.65), Inches(7.6), Inches(4.75), data)
gf.name = "Biểu đồ tìm đủ căn cứ"
gf._element.nvGraphicFramePr.cNvPr.set("descr", "Tỉ lệ câu tìm đủ căn cứ: " + "; ".join(f"{n} {a}/{b}" for n, a, b in items))
ch = gf.chart
ch.font.size = Pt(16)
ch.font.color.theme_color = INK
ch.has_legend, ch.has_title = False, True
write(ch.chart_title.text_frame, "Tỉ lệ câu tìm đủ căn cứ trong 5 nguồn", 16, INK, bold=True)
ch.value_axis.has_major_gridlines = False
ch.value_axis.minimum_scale, ch.value_axis.maximum_scale = 0, 1.3
ch.value_axis.visible = False
ch.category_axis.reverse_order = True
ch.category_axis.format.line.fill.background()
ch.category_axis.major_tick_mark = XL_TICK_MARK.NONE
ch.plots[0].gap_width = 45
for i, (_, a, b) in enumerate(items):
    pt = ch.plots[0].series[0].points[i]
    color(pt.format, SOFT if i == 0 else GREEN)
    write(pt.data_label.text_frame, f"{a}/{b} ({round(100 * a / b)}%)", 16, INK, bold=True)
    pt.data_label.position = XL_LABEL_POSITION.OUTSIDE_END
card(s, 8.6, 1.75, 4.13, 2.2, YELLOW, "**Người dùng không hỏi bằng câu chữ của luật**\nHệ thống khớp tốt với chữ trong văn bản, chưa khớp tốt với cách hỏi đời thường.", 18, name="Phát hiện 1")
card(s, 8.6, 4.2, 4.13, 2.2, MIST, "**Tìm thấy chưa phải là trả lời đúng**\nTrong 46 câu đã tìm đủ căn cứ, AI chỉ trả lời đúng hoàn toàn 9 câu.", 18, name="Phát hiện 2")

# ------------------------------------------------------------------ phần 6
s = slide(6, "Người giữ yêu cầu và nghiệm thu, AI giữ cách làm", """
Người nói: Hiếu. 1 phút 15 giây.
Gợi ý: Nói thẳng: Claude Code viết phần lớn mã và tài liệu, lịch sử Git ghi rõ. Nhóm giữ ba quyền: yêu cầu, quyết định có hệ quả pháp lý, và nghiệm thu. Ví dụ quyết định: điểm c khoản 5 Điều 11 Thông tư 50 áp dụng từ ngày nào.
Cần chuẩn bị: việc cụ thể từng người đã làm, vì hội đồng rất dễ hỏi. Hỏi trước quy định của môn về dùng AI.
Nếu nhóm có sửa mã bằng tay thì nói là có.
""")
for x, fill, ink, head, body in (
        (L, GREEN, PAPER, "Người quyết", "Đề tài, phạm vi, văn bản nào vào kho\nNgày áp dụng khi các văn bản chồng nhau\nĐối chiếu đáp án với luật, chấm kết quả"),
        (4.71, YELLOW, INK, "AI làm", "Viết phần lớn mã và tài liệu\nSoạn câu hỏi dùng để chỉnh hệ thống\nTra đáp án lần đầu cho 100 câu kiểm tra"),
        (8.82, MIST, INK, "Mã lệnh kiểm tra", "176 kiểm thử chạy mỗi lần đẩy mã\n55 câu chạy lại để biết câu nào tốt lên, câu nào xấu đi\nSo từng câu trích với văn bản luật")):
    card(s, x, 1.75, 3.91, 3.7, fill, name="Nền " + head)
    text(s, x + .25, 1.95, 3.4, 0.5, head, 24, ink, "Vai", bold=True, font=HEAD)
    text(s, x + .25, 2.65, 3.4, 2.7, body, 18, ink, "Việc", after=10)
text(s, L, 5.85, WIDE, 0.6, "**Kết quả chỉ được nhận khi qua kiểm thử và số đo,** không nhận vì AI nói là đã xong.", 20, INK, "Điểm chốt")

s = slide(6, "Một AI làm việc trong khung có hướng dẫn và hàng rào", """
Người nói: Hiếu. 45 giây.
Gợi ý: Bộ khung quanh AI gọi là harness, gồm bốn phần trên slide. Nhờ bộ nhớ, phiên làm việc mới tiếp tục đúng chỗ. Nhờ hàng rào, AI không được tự sửa chữ của luật hay chỉnh hệ thống theo bộ kiểm tra.
Nói cho đúng: dự án chỉ dùng một AI, chưa chia việc cho nhiều agent. Đó là hướng mở rộng: tách người làm và người chấm, đổi lại tốn thời gian và chi phí hơn.
""")
for i, (a, b) in enumerate((("Hướng dẫn", "Phạm vi, quy tắc và quyết định đã chốt, AI đọc ở đầu mỗi phiên"), ("Bộ nhớ", "Đang dừng ở đâu, việc tiếp theo, ai phụ trách"),
                            ("Vòng kiểm tra", "Kiểm thử tự động và bộ 55 câu chạy lại sau khi sửa"), ("Hàng rào", "Không tự sửa chữ của luật; không chạy lại hay chỉnh theo bộ 100 câu"))):
    x, y = L + i % 2 * 6.16, 1.75 + i // 2 * 1.75
    card(s, x, y, 5.97, 1.55, MIST, name="Nền " + a)
    text(s, x + .25, y, 5.5, 1.55, f"**{a}**\n{b}", 18, INK, a, anchor=MSO_ANCHOR.MIDDLE)
card(s, L, 5.4, WIDE, 1.1, YELLOW, "**Hướng mở rộng, chưa làm:** nhiều AI chia vai, một bên viết và một bên chuyên tìm lỗi.", 20, name="Hướng mở rộng", pad=0.25)

s = slide(6, "Bám chữ của luật là chủ đích, bám bộ câu hỏi là hạn chế", """
Người nói: Hiếu. 1 phút.
Gợi ý: "Chúng em chủ động để hệ thống bám từng chữ của văn bản, vì với pháp luật sai một chữ có thể sai nghĩa. Thứ cần khái quát là cách người dùng hỏi, và đó là chỗ hệ thống còn yếu."
Nếu hội đồng nhắc "overfit": dự án không huấn luyện mô hình. Phía văn bản là chuyên biệt hóa có chủ đích. Phía câu hỏi đúng là khớp quá mức với bộ tự soạn, và đó là hạn chế.
Nói cho đúng: bám văn bản chỉ bảo đảm trích dẫn có thật. 10/30 câu không có căn cứ vẫn được trả lời.
Chuyển ý: Từ đó nhóm biết phải sửa gì trước. Mời Tự.
""")
for x, fill, head, big, body in (
        (L, MIST, "Chủ đích: bám sát văn bản", "55/55", "câu trả lời có trích dẫn khớp nguyên văn\nLuật là quy phạm bằng câu chữ, diễn đạt lại có thể đổi nghĩa\nLuật sửa thì nạp lại văn bản, không phải huấn luyện lại"),
        (6.77, YELLOW, "Hạn chế: bám theo bộ câu hỏi", "39/40 → 46/70", "câu tìm đủ căn cứ, từ câu AI soạn sang câu bên ngoài\nHệ thống được chỉnh trên 55 câu do AI soạn sau khi đọc luật\nCách hỏi khác đi thì hệ thống tìm kém hơn")):
    card(s, x, 1.75, 5.96, 4.75, fill, name="Nền " + head)
    text(s, x + .3, 1.95, 5.4, 0.5, head, 20, INK, "Đầu mục", bold=True)
    text(s, x + .3, 2.5, 5.4, 0.9, big, 44, GREEN, "Số", bold=True, font=HEAD)
    text(s, x + .3, 3.5, 5.4, 2.8, body, 18, INK, "Giải thích", after=10)

# ------------------------------------------------------------------ phần 7
s = slide(7, "Số đo cho biết phải sửa tìm kiếm trước, rồi đến từ chối nhầm", """
Người nói: Tự. 1 phút, gồm lời kết tối đa 20 giây.
Gợi ý: Ba việc theo thứ tự ưu tiên. Sửa xong phải đo trên một bộ câu hỏi mới, có hai người chấm độc lập, không dùng lại 100 câu này.
Lời kết: "Hệ thống hiện là công cụ tra cứu, chưa phải công cụ tư vấn. Nhóm em cảm ơn và xin nghe câu hỏi của hội đồng."
""")
for i, (a, num, b) in enumerate((("Tìm theo cách người dùng hỏi", "46/70", "câu có căn cứ được tìm đủ; câu cần nhiều điều khoản chỉ 5/16"),
                                 ("Giảm từ chối nhầm", "23/70", "câu có căn cứ nhưng hệ thống không trả lời"),
                                 ("Tìm theo lời kể tình huống", "7/20", "tình huống được tìm đủ căn cứ"))):
    y = 1.7 + i * 1.28
    card(s, L, y, WIDE, 1.13, MIST, name="Nền việc")
    card(s, L + .25, y + .24, 0.65, 0.65, GREEN, str(i + 1), 22, PAPER, "Thứ tự", shape=MSO_SHAPE.OVAL, pad=0, align=PP_ALIGN.CENTER, bold=True, after=0)
    text(s, L + 1.2, y, 4.4, 1.13, a, 20, INK, "Việc", bold=True, anchor=MSO_ANCHOR.MIDDLE, after=0)
    text(s, 6.3, y, 1.75, 1.13, num, 32, RED, "Số đo", bold=True, font=HEAD, anchor=MSO_ANCHOR.MIDDLE, after=0)
    text(s, 8.2, y, 4.3, 1.13, b, 17, INK, "Ý nghĩa", anchor=MSO_ANCHOR.MIDDLE, after=0)
card(s, L, 5.7, WIDE, 1.0, GREEN, "Đây là công cụ tra cứu, chưa phải công cụ tư vấn", 24, PAPER, "Lời kết", align=PP_ALIGN.CENTER, bold=True, font=HEAD)

# ------------------------------------------------------------------ dự phòng
s = slide(8, "GraphRAG có ích khi câu hỏi cần hai điều khoản liên quan", """
Chỉ mở khi hội đồng hỏi "GraphRAG nằm ở đâu?". Người trả lời: Minh hoặc Thoa.
Đồ thị nối các khoản có dẫn chiếu nhau trong cùng một văn bản: 765 nút, 420 cạnh, đọc từ câu chữ của luật. Trang web dùng đồ thị để gợi ý điều khoản liên quan, chưa đưa vào nguồn cho AI.
Nói cho đúng: bộ 18 câu được soạn từ chính các dẫn chiếu nên có lợi cho GraphRAG. Với câu cần một điều khoản thì không tốt hơn.
""")
table(s, L, 1.75, (6.13, 3.0, 3.0), [("Số câu tìm đủ căn cứ, cùng 600 token nguồn", "Tìm kiếm thường", "GraphRAG"), ("18 câu cần hai điều khoản", "9/18", "**15/18**"),
                                     ("40 câu cần một điều khoản", "**39/40**", "36/40")], 18, 0.65)
card(s, L, 4.1, 5.96, 2.3, MIST, "**Đồ thị dùng ở đâu**\nTrang web gợi ý các điều khoản mà nguồn dẫn chiếu tới. Chưa đưa vào nguồn cho AI, vì câu đơn giản không lợi thêm mà tốn chỗ.", 18, name="Dùng ở đâu", pad=0.25)
card(s, 6.77, 4.1, 5.96, 2.3, YELLOW, "**Giới hạn của phép đo**\n18 câu này được soạn từ chính các dẫn chiếu trong luật, nên có lợi cho GraphRAG. Chưa thử trên câu hỏi bên ngoài.", 18, name="Giới hạn", pad=0.25)

s = slide(8, "Phân tích tình huống còn yếu vì khó tìm luật từ lời kể", """
Chỉ mở khi hội đồng hỏi về trang Phân tích tình huống. Người trả lời: Tự.
20 tình huống do Lương soạn, Thoa tra đáp án, chạy một lần ngày 17/12/2026, cả nhóm cùng chấm. Tình huống cần nhiều điều khoản: 0/6 được tìm đủ. 8/20 tình huống không tìm ra căn cứ nào nên tính là sai.
AI không được xem lời kể của người dùng, vì khi được xem nó gán nghĩa vụ cho nhầm người.
""")
table(s, L, 1.75, (7.5, 4.63), [("Trên 20 tình huống", "Kết quả"), ("Tìm đủ mọi căn cứ trong 5 khoản", "**7/20**"), ("Tìm thấy ít nhất một căn cứ", "**12/20**"),
                                ("Nghĩa vụ tóm tắt đúng", "**2/20**, thêm 7 đúng một phần"), ("Chỉ ra đúng điểm cần làm rõ", "**1/20**, thêm 7 đúng một phần"),
                                ("Thời gian của 95% số tình huống", "**27 giây**")], 18, 0.55)
card(s, L, 5.4, WIDE, 1.1, MIST, "**Hướng sửa:** tách lời kể dài thành vài câu hỏi ngắn rồi tìm riêng từng câu. Nhóm chưa thử.", 20, name="Hướng sửa", pad=0.25)

# chia phần trong PowerPoint (danh sách slide bên trái)
P14 = "http://schemas.microsoft.com/office/powerpoint/2010/main"
pres = prs.part._element
ext_lst = pres.find(qn("p:extLst"))
if ext_lst is None:
    ext_lst = etree.SubElement(pres, qn("p:extLst"))
ext = etree.SubElement(ext_lst, qn("p:ext"), uri="{521415D9-36F7-43E2-AB2F-B90AF26B5E84}")
lst = etree.SubElement(ext, f"{{{P14}}}sectionLst", nsmap={"p14": P14})
for name, ids in sections.items():
    sec = etree.SubElement(lst, f"{{{P14}}}section", name=name, id="{" + str(uuid.uuid4()).upper() + "}")
    id_lst = etree.SubElement(sec, f"{{{P14}}}sldIdLst")
    for i in ids:
        etree.SubElement(id_lst, f"{{{P14}}}sldId", id=str(i))

prs.core_properties.title = "LegalRAG: slide bảo vệ (bản nháp)"
prs.core_properties.author = ""
prs.save(sys.argv[1])
