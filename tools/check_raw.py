"""Kiểm tra file luật: python tools/check_raw.py <file.docx> ..."""
import re, sys, unicodedata
from pathlib import Path
from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

sys.stdout.reconfigure(encoding="utf-8")


def walk(doc):
    for el in doc.element.body.iterchildren():
        if el.tag.endswith("}p"):
            yield Paragraph(el, doc)
        elif el.tag.endswith("}tbl"):
            yield Table(el, doc)


for name in sys.argv[1:]:
    doc = Document(name)
    xml = doc.element.xml
    lines = []
    for b in walk(doc):
        if isinstance(b, Table):
            for row in b.rows:
                lines.append("| " + " | ".join(c.text.replace("\n", " / ").strip() for c in row.cells))
        else:
            lines += [s.strip() for s in b.text.split("\n") if s.strip()]
    text = unicodedata.normalize("NFC", "\n".join(lines))
    lines = text.split("\n")
    arts = [int(m[1]) for l in lines if (m := re.match(r"[“\"]?Điều\s+(\d+)[a-zđ]?\s*\.", l))]
    gaps = [(a, b) for a, b in zip(arts, arts[1:]) if b != a + 1]
    print("=" * 90)
    print(Path(name).name, f"| {len(text)} ký tự, {len(text.split())} từ, {len(doc.tables)} bảng,",
          f"{len(doc.inline_shapes)} ảnh, sửa vết: {xml.count('<w:ins ') + xml.count('<w:del ')},",
          f"đánh số tự động: {xml.count('<w:numPr>')}, ký tự lỗi: {text.count(chr(0xFFFD))}")
    print("Điều:", len(arts), "| đầu/cuối:", arts[:1], arts[-1:], "| chỗ đứt dãy:", gaps)
    print("Chương:", [l[:60] for l in lines if re.match(r"(Chương|CHƯƠNG)\s+[IVX\d]+", l)])
    print("Phụ lục:", [l[:80] for l in lines if re.match(r"(PHỤ LỤC|Phụ lục)", l)])
    print("--- đầu:"); print("\n".join(l[:200] for l in lines[:12]))
    print("--- hiệu lực/thay thế:")
    for l in lines:
        if re.search(r"có hiệu lực (thi hành )?(từ|kể từ)|hết hiệu lực|[Bb]ãi bỏ", l):
            print("  *", l[:330])
    print("--- cuối:"); print("\n".join(l[:160] for l in lines[-6:]))
