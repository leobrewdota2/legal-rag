"""Tách văn bản luật (.docx) thành cây Chương > Mục > Điều > Khoản > Điểm > Tiết.

Mỗi dòng của phần nội dung thuộc về đúng một nút, để kiểm tra được là không mất chữ.
"""
import re
import unicodedata
from dataclasses import asdict, dataclass, field
from pathlib import Path

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

LEVEL = {"phu_luc": 1, "chuong": 1, "mau": 2, "muc": 2, "dieu": 3, "khoan": 4, "diem": 5, "tiet": 6}
LABEL = {"phu_luc": "Phụ lục", "chuong": "Chương", "mau": "Mẫu số", "muc": "Mục",
         "dieu": "Điều", "khoan": "khoản", "diem": "điểm", "tiet": "tiết"}
ALPHABET = list("abcdđeghiklmnopqrstuvxy")
TYPO = {"c": "e", "d": "đ"}   # lỗi gõ/quét chữ hay gặp ở ký hiệu điểm
ROMAN = ["i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii"]

RE_CHUONG = re.compile(r"^Chương ([IVXLC]+|\d+)\.?\s*(.*)$", re.I)
RE_MUC = re.compile(r"^Mục (\d+)\.?\s*(.*)$")
RE_DIEU = re.compile(r"^Điều (\d+[a-zđ]?)\s*\.\s*(.*)$")
RE_KHOAN = re.compile(r"^(\d+[a-zđ]?)\.(?!\d)\s*(.*)$")
RE_DIEM = re.compile(r"^([a-zđ])\)\s*(.*)$")
RE_TIET = re.compile(r"^\(([ivx]+)\)\s*(.*)$")
RE_PHU_LUC = re.compile(r"^PHỤ LỤC(?:\s+(?:SỐ\s+)?([\dIVX]+))?$")
RE_MAU = re.compile(r"^Mẫu số (\d+)$")
RE_KY = re.compile(r"Nơi nhận|CHỦ TỊCH QUỐC HỘI")
RE_THONG_QUA = re.compile(r"^Luật này được Quốc hội .* thông qua ngày")


@dataclass
class Line:
    n: int
    text: str
    is_table: bool = False


@dataclass
class Node:
    id: str
    doc: str
    type: str
    number: str
    parent: str | None
    title: str = ""
    lines: list[str] = field(default_factory=list)
    line_nos: list[int] = field(default_factory=list)
    normative: bool = True            # False: biểu mẫu, không dùng làm căn cứ trích dẫn
    valid_from: str | None = None     # ngày đầu tiên có hiệu lực
    valid_to: str | None = None       # ngày đầu tiên HẾT hiệu lực (không tính ngày này)
    amended_by: str | None = None     # id điều khoản đã sửa/thay nút này
    amended_from: str | None = None   # id điều khoản tạo ra phiên bản này
    note: str = ""

    @property
    def level(self):
        return LEVEL[self.type]

    def to_dict(self):
        d = asdict(self)
        d["text"] = "\n".join(d.pop("lines"))
        d.pop("line_nos")
        return d


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", s)).strip()


def table_rows(table: Table) -> list[str]:
    """Mỗi hàng thành một dòng '| a | b |'; ô gộp theo chiều ngang chỉ ghi một lần."""
    rows = []
    for row in table.rows:
        cells, last = [], None
        for c in row.cells:
            if c._tc is last:
                continue
            last = c._tc
            cells.append(" / ".join(x for x in (clean(t) for t in c.text.split("\n")) if x))
        rows.append("| " + " | ".join(cells) + " |")
    return rows


def read_docx(path: str | Path) -> list[Line]:
    doc = Document(str(path))
    out: list[Line] = []
    for el in doc.element.body.iterchildren():
        if el.tag.endswith("}p"):
            texts, is_table = Paragraph(el, doc).text.split("\n"), False
            texts = [t for t in map(clean, texts) if t]
        elif el.tag.endswith("}tbl"):
            texts, is_table = ["\n".join(table_rows(Table(el, doc)))], True
        else:
            continue
        for t in texts:
            out.append(Line(len(out), t, is_table))
    return out


@dataclass
class Parsed:
    doc: str
    nodes: list[Node]
    skipped: list[Line]      # tiêu đề, căn cứ, chữ ký: không thuộc điều khoản nào
    warnings: list[str]


class Parser:
    def __init__(self, doc: str, appendix_is_form=False, quoted=False):
        self.doc = doc
        self.appendix_is_form = appendix_is_form
        self.quoted = quoted              # văn bản sửa đổi: giữ nguyên khối “...” trong một nút
        self.nodes: list[Node] = []
        self.stack: list[Node] = []
        self.skipped: list[Line] = []
        self.warnings: list[str] = []

    # --- cây -----------------------------------------------------------------
    def _find(self, *types):
        return next((n for n in reversed(self.stack) if n.type in types), None)

    def open(self, type_: str, number: str, text: str, line: Line | None, title=""):
        while self.stack and self.stack[-1].level >= LEVEL[type_]:
            self.stack.pop()
        parent = self.stack[-1] if self.stack else None
        seg = {"phu_luc": f"pl{number.zfill(2) if number.isdigit() else number}", "chuong": f"c{number}",
               "mau": f"m{number}", "muc": f"m{number}", "dieu": f"d{number}", "khoan": f"k{number}",
               "diem": number, "tiet": number}[type_]
        # Số Điều duy nhất trong cả văn bản nên id không cần Chương/Mục
        prefix = self.doc if type_ in ("dieu", "chuong", "phu_luc") or parent is None else parent.id
        node = Node(f"{prefix}/{seg}", self.doc, type_, number, parent.id if parent else None, title=title)
        node.normative = not (self.appendix_is_form and any(n.type == "phu_luc" for n in self.stack + [node]))
        if line:
            node.lines.append(text)
            node.line_nos.append(line.n)
        if any(n.id == node.id for n in self.nodes):
            self.warnings.append(f"Trùng số: {node.id}: {text[:80]}")
        self.nodes.append(node)
        self.stack.append(node)
        return node

    def append(self, line: Line):
        cur = self.stack[-1]
        # Đoạn không đánh số nói rõ "khoản này"/"Điều này" thì thuộc cấp đó, không thuộc điểm ngay trước
        m = re.search(r"quy định tại (khoản|Điều) này", line.text)
        if m and not line.is_table and cur.type in ("diem", "tiet"):
            cur = self._find({"khoản": "khoan", "Điều": "dieu"}[m[1]]) or cur
            while self.stack[-1] is not cur:
                self.stack.pop()
        cur.lines.append(line.text)
        cur.line_nos.append(line.n)
        if cur.type in ("diem", "tiet") and not line.is_table and not line.text.startswith(("-", "+", "“")):
            self.warnings.append(f"Đoạn không đánh số, đã gộp vào {cur.id}: {line.text[:90]}")

    def _next_ok(self, type_, number) -> bool:
        """Số thứ tự phải nối tiếp anh em liền trước; nếu không thì là chữ thường, không phải mục mới."""
        lvl = LEVEL[type_]
        depth = [n for n in self.stack if n.level < lvl]
        parent = depth[-1].id if depth else None
        prev = next((n.number for n in reversed(self.nodes) if n.parent == parent and n.type == type_), None)
        if type_ == "khoan":
            base = int(re.match(r"\d+", number)[0])
            pb = int(re.match(r"\d+", prev)[0]) if prev else 0
            return base == pb + 1 or (base == pb and not number.isdigit())
        seq = ALPHABET if type_ == "diem" else ROMAN
        if number not in seq:
            return False
        return seq.index(number) == (seq.index(prev) + 1 if prev else 0)

    # --- chạy ------------------------------------------------------------------
    def run(self, lines: list[Line]) -> Parsed:
        mode, quote = "head", 0
        for ln in lines:
            t = ln.text
            if mode == "head" and not ln.is_table and (RE_CHUONG.match(t) or RE_DIEU.match(t)):
                mode = "body"
            if mode == "head":
                self.skipped.append(ln)
                continue
            if mode == "body" and ((ln.is_table and RE_KY.search(t)) or RE_THONG_QUA.match(t)):
                mode, quote = "tail", 0
                self.stack.clear()
                self.skipped.append(ln)
                continue
            if mode in ("tail", "appendix") and not ln.is_table and (m := RE_PHU_LUC.match(t)):
                mode = "appendix"
                self.open("phu_luc", m[1] or "", t, ln)
                continue
            if mode == "tail":
                self.skipped.append(ln)
                continue
            if mode == "appendix":
                if not ln.is_table and (m := RE_MAU.match(t)):
                    self.open("mau", m[1], t, ln)
                    continue
                node = self.stack[-1]
                if not node.title and not ln.is_table and t.isupper():
                    node.title = t
                node.lines.append(t)
                node.line_nos.append(ln.n)
                continue
            # mode == body
            if self.quoted and (quote > 0 or t.startswith("“")):
                quote += t.count("“") - t.count("”")
                self.append(ln)
                continue
            self._body_line(ln)
        if quote:
            self.warnings.append("Khối trích dẫn “...” không đóng")
        return Parsed(self.doc, self.nodes, self.skipped, self.warnings)

    def _body_line(self, ln: Line):
        t = ln.text
        if not ln.is_table:
            for type_, rx in (("chuong", RE_CHUONG), ("muc", RE_MUC), ("dieu", RE_DIEU)):
                if m := rx.match(t):
                    self.open(type_, m[1], t, ln, title=m[2])
                    return
            dieu = self._find("dieu")
            if dieu is None:                      # tên Chương/Mục nằm ở dòng riêng
                head = self.stack[-1]
                head.title = f"{head.title} {t}".strip()
                head.lines.append(t)
                head.line_nos.append(ln.n)
                return
            for type_, rx in (("khoan", RE_KHOAN), ("diem", RE_DIEM), ("tiet", RE_TIET)):
                if m := rx.match(t):
                    if type_ == "tiet" and not self._find("khoan", "diem"):
                        break
                    if self._next_ok(type_, m[1]):
                        self.open(type_, m[1], t, ln)
                        return
                    fixed = TYPO.get(m[1]) if type_ == "diem" else None
                    if fixed and self._next_ok(type_, fixed):
                        node = self.open(type_, fixed, t, ln)
                        node.note = f"File nguồn ghi '{m[1]})', đúng thứ tự phải là '{fixed})'"
                        self.warnings.append(f"File nguồn ghi '{m[1]})' nhưng theo thứ tự phải là '{fixed})': {node.id}: {t[:70]}")
                        return
                    self.warnings.append(f"Số thứ tự không nối tiếp, coi là chữ thường: sau {self.nodes[-1].id}: {t[:80]}")
                    break
        self.append(ln)


def parse_file(doc: str, cfg: dict, root: Path) -> Parsed:
    return Parser(doc, cfg.get("appendix_is_form", False), quoted="amends" in cfg).run(read_docx(root / cfg["file"]))
