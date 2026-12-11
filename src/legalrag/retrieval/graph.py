"""Đồ thị tri thức của kho luật tại một ngày: nút là khoản (hoặc điều, phụ lục), cạnh là dẫn chiếu.

Dẫn chiếu được đọc bằng biểu thức chính quy từ câu chữ của luật ("khoản 2 Điều 5 Nghị định này"), không dùng LLM.
"""
import re
from dataclasses import dataclass, field

from ..ingest import versions
from . import chunking

_SEP = r"(?:\s*,\s*|\s+và\s+|\s+hoặc\s+|\s*,\s*và\s+)"
_SO, _CHU = r"\d+[a-zđ]?(?![\w/])", r"[a-zđ](?!\w)"
_list = lambda word, item: rf"(?:các\s+)?{word}\s+{item}(?:(?:{_SEP}|\s+đến\s+)(?:{word}\s+)?{item})*"
_DIEM, _KHOAN = _list("điểm", _CHU), _list("khoản", _SO)
REF = re.compile(
    rf"(?:(?P<diem>{_DIEM})\s+)?(?P<khoan>{_KHOAN})\s+(?:của\s+)?(?P<dieu>Điều\s+(?:{_SO}|này))"
    rf"|(?P<dieu2>(?:các\s+)?Điều\s+{_SO}(?:{_SEP}(?:Điều\s+)?{_SO})*)"
    rf"|(?P<diem3>{_DIEM})\s+(?:của\s+)?khoản này"
    rf"|(?P<phuluc>[Pp]hụ lục\s+(?:số\s+)?(?P<pl>\d+))")
# Giữa dẫn chiếu và tên văn bản chỉ được là các dẫn chiếu khác: "khoản 1 Điều 5, Điều 7 Luật này"
_CHAIN = rf"(?:{_SEP}|\s+|của|ban hành kèm theo|kèm theo|(?:các\s+)?(?:điểm|khoản|Điều)\s+(?:{_SO}|{_CHU})|{_SO}(?={_SEP}|\s)|{_CHU}(?={_SEP}|\s))*"
DOC = re.compile(rf"{_CHAIN}(?P<loai>Bộ luật|Luật|Nghị định|Thông tư|Nghị quyết|Quyết định|Pháp lệnh)\b(?P<ten>\s+này|\s+số\s+[\w/.-]+)?")


def _items(text, letters=False):
    """'khoản 1, 2 và khoản 4' -> ['1','2','4']; 'khoản 1 đến khoản 3' -> ['1','2','3']."""
    tokens = re.findall(r"đến|(?<!\w)" + (r"[a-zđ](?!\w)" if letters else r"\d+[a-zđ]?(?!\w)"), text)
    order = list("abcdđeghiklmnopqrstuvxy")
    out = []
    for i, t in enumerate(tokens):
        if t == "đến":
            continue
        if i and tokens[i - 1] == "đến" and out:
            a = out[-1]
            if letters and a in order and t in order:
                out += order[order.index(a) + 1:order.index(t)]
            elif not letters and a.isdigit() and t.isdigit():
                out += [str(x) for x in range(int(a) + 1, int(t))]
        out.append(t)
    return out


def references(line: str, node_id: str, numbers: dict[str, str]) -> list[str]:
    """Mã (không kèm phiên bản) các điều khoản mà một dòng luật dẫn chiếu tới. numbers: số hiệu văn bản -> mã văn bản."""
    doc, *path = chunking.base_id(node_id).split("/")
    dieu = next((p for p in path if re.fullmatch(r"d\d+\w*", p)), None)
    khoan = next((p for p in path if p.startswith("k")), None)
    out = []
    for m in REF.finditer(line):
        target = doc
        d = DOC.match(line, m.end())
        if d:
            ten = (d["ten"] or "").strip()
            if ten.startswith("số"):
                target = numbers.get(ten.split()[-1].rstrip(".,;"))
            elif ten != "này":
                target = None                          # văn bản ngoài kho, hoặc gọi bằng tên
        if not target:
            continue
        if m["phuluc"]:
            out.append(f"{target}/pl{int(m['pl']):02d}")
        elif m["diem3"]:
            if dieu and khoan:
                out += [f"{doc}/{dieu}/{khoan}/{x}" for x in _items(m["diem3"].replace("điểm", ""), True)]
        elif m["dieu2"]:
            out += [f"{target}/d{x}" for x in _items(m["dieu2"])]
        else:
            so = m["dieu"].split()[-1]
            if so == "này" and not dieu:
                continue
            base = f"{doc}/{dieu}" if so == "này" else f"{target}/d{so}"
            ks = _items(m["khoan"])
            if m["diem"] and len(ks) == 1:
                out += [f"{base}/k{ks[0]}/{x}" for x in _items(m["diem"].replace("điểm", ""), True)]
            else:
                out += [f"{base}/k{k}" for k in ks]
    return list(dict.fromkeys(out))


def _citing(nodes):
    """(nút, các dòng có thể chứa dẫn chiếu): bỏ điều sửa đổi luật khác (số điều là của luật khác) và dòng tiêu đề."""
    amending = tuple(n.id + "/" for n in nodes if n.type == "dieu" and re.match(r"(Sửa đổi|Bổ sung)", n.title))
    for n in nodes:
        if not (n.id + "/").startswith(amending or ("\0",)):
            yield n, [l for l in n.lines if not (n.type == "dieu" and re.match(r"Điều \d+\w*\s*\.", l))]


def cited(cfg, docs, node_id: str, date: str) -> list:
    """Các khoản, điều, phụ lục mà một điều khoản dẫn chiếu tới, còn hiệu lực tại ngày date: [(mã văn bản, nút)]."""
    doc = node_id.split("/")[0]
    live = chunking.corpus(cfg, docs, date)
    numbers = {c["number"]: k for k, c in cfg.items()}
    by_base = {chunking.base_id(n.id): (k, n) for k, ns in live.items() for n in ns}
    inside = {n.id for n in versions.subtree(docs[doc].nodes, node_id)}
    out = {}
    for n, lines in _citing(live.get(doc, [])):
        if n.id not in inside:
            continue
        for t in (t for l in lines for t in references(l, n.id, numbers)):
            t = re.sub(r"(/k\w+)/.*", r"\1", t)             # điểm: hiện cả khoản chứa nó cho đủ ngữ cảnh
            if t in by_base and t != chunking.base_id(node_id):
                out.setdefault(t, by_base[t])
    return list(out.values())


@dataclass
class Graph:
    out: dict = field(default_factory=dict)       # đơn vị -> các đơn vị nó dẫn chiếu tới (giữ thứ tự)
    inn: dict = field(default_factory=dict)       # chiều ngược lại
    broken: list = field(default_factory=list)    # (nút, đích không có trong kho)

    def add(self, a, b):
        if a != b:
            self.out.setdefault(a, {})[b] = 1
            self.inn.setdefault(b, {})[a] = 1


def build(cfg, docs, date: str, units) -> Graph:
    """units: mã các khoản/điều/phụ lục có đoạn tìm kiếm (Chunk.node)."""
    g, live = Graph(), chunking.corpus(cfg, docs, date)
    numbers = {c["number"]: k for k, c in cfg.items()}
    base = {}
    for u in units:
        base.setdefault(chunking.base_id(u), u)

    def holders(node_id):
        """Đơn vị chứa một mã; nếu là cả điều thì mọi khoản của điều đó."""
        parts = node_id.split("/")
        for n in range(len(parts), 1, -1):
            p = "/".join(parts[:n])
            if n == len(parts):
                inside = [u for b, u in base.items() if b == p or b.startswith(p + "/")]
                if inside:
                    return inside
            elif p in base and n >= 3:
                return [base[p]]
        return []

    known = {chunking.base_id(n.id) for ns in live.values() for n in ns}
    for ns in live.values():
        for n, lines in _citing(ns):
            src = holders(chunking.base_id(n.id))
            own = [u for u in src if chunking.base_id(u) == chunking.base_id(n.id)] or src[:1]
            for line in lines:
                for t in references(line, n.id, numbers):
                    if t not in known:
                        g.broken.append((n.id, t))
                        continue
                    for u in own:
                        for v in holders(t):
                            g.add(u, v)
    return g
