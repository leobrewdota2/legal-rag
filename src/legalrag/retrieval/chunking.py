"""Các cách cắt đoạn cho thí nghiệm 1: cố định, đệ quy, theo cấu trúc luật.

Tất cả cùng đọc một kho văn bản: phần còn hiệu lực tại một ngày. Mỗi đoạn nhớ nó chứa
bao nhiêu ký tự của từng điều khoản, để chấm điểm truy hồi công bằng giữa các cách cắt.
"""
import re
from collections import Counter
from dataclasses import dataclass, field

from ..ingest import versions

MAX_WORDS = 160        # số tiếng tối đa; đủ nhỏ để cả tiêu đề vẫn lọt 256 token của bi-encoder
OVERLAP = 30


@dataclass
class Piece:
    """Một dòng văn bản thuộc một điều khoản."""
    node: str
    text: str


@dataclass
class Chunk:
    id: str
    doc: str
    text: str                                        # phần đem đi tìm kiếm (có thể gồm tiêu đề)
    chars: Counter = field(default_factory=Counter)  # id điều khoản -> số ký tự nằm trong đoạn
    node: str = ""                                   # điều/khoản mà đoạn thuộc về (chỉ cách cắt theo cấu trúc)


def base_id(node_id: str) -> str:
    return node_id.split("@")[0]


def corpus(cfg, docs, date: str) -> dict[str, list]:
    """Nút còn hiệu lực, làm căn cứ được; bỏ phần lệnh sửa đổi vì đã ghép vào văn bản gốc."""
    out = {}
    for key, p in docs.items():
        nodes = [n for n in p.nodes if n.normative and versions.in_force(n, date)]
        if cfg[key].get("amends"):
            drop = {n.id for n in p.nodes if n.type == "phu_luc" or any(l.startswith("“") for l in n.lines)}
            drop |= {n.id for n in p.nodes if n.type == "dieu" and re.match(r"(Sửa đổi|Bổ sung)", n.title)}
            nodes = [n for n in nodes if n.id not in drop and n.parent not in drop]
        if nodes:
            out[key] = nodes
    return out


def _pieces(nodes) -> list[Piece]:
    return [Piece(n.id, l) for n in nodes for line in n.lines for l in line.split("\n")]


def _sized(chunk: Chunk, node: str, text: str):
    chunk.chars[base_id(node)] += len(text)


def fixed(key, nodes, cfg):
    words = [(p.node, w) for p in _pieces(nodes) for w in p.text.split()]
    out, step = [], MAX_WORDS - OVERLAP
    for i in range(0, max(1, len(words) - OVERLAP), step):
        win = words[i:i + MAX_WORDS]
        c = Chunk(f"{key}#f{len(out)}", key, " ".join(w for _, w in win))
        for node, w in win:
            _sized(c, node, w + " ")
        out.append(c)
    return out


def _split_long(text: str, limit: int, seps=("; ", ". ", ", ", " ")) -> list[str]:
    if len(text.split()) <= limit:
        return [text]
    for k, sep in enumerate(seps):
        parts = [p + (sep if j < text.count(sep) else "") for j, p in enumerate(text.split(sep))]
        if len(parts) == 1:
            continue
        out, cur = [], ""
        for p in parts:
            if cur and len((cur + p).split()) > limit:
                out.append(cur)
                cur = ""
            cur += p
        out.append(cur)
        return [x.strip() for o in out for x in _split_long(o, limit, seps[k + 1:] or (" ",)) if x.strip()]
    return [text]


def recursive(key, nodes, cfg):
    """Cắt theo dòng, rồi câu, rồi tiếng; gộp các mảnh liền nhau tới giới hạn, có gối đầu."""
    parts = [Piece(p.node, t) for p in _pieces(nodes) for t in _split_long(p.text, MAX_WORDS)]
    out, cur = [], []
    size = lambda ps: sum(len(p.text.split()) for p in ps)

    def flush():
        c = Chunk(f"{key}#r{len(out)}", key, "\n".join(p.text for p in cur))
        for p in cur:
            _sized(c, p.node, p.text)
        out.append(c)

    for p in parts:
        if cur and size(cur) + len(p.text.split()) > MAX_WORDS:
            flush()
            while cur and (size(cur) > OVERLAP or size(cur) + len(p.text.split()) > MAX_WORDS):
                cur.pop(0)
        cur.append(p)
    if cur:
        flush()
    return out


def structure(key, nodes, cfg):
    """Mỗi khoản một đoạn, kèm tên văn bản và tên Điều. Khoản dài tách theo điểm, lặp lại câu dẫn."""
    by_id = {n.id: n for n in nodes}
    name = cfg[key]["name"]
    groups: dict[str, list] = {}
    for n in nodes:
        if n.type in ("chuong", "muc"):
            continue
        top = n
        while top.type in ("diem", "tiet") and top.parent in by_id:
            top = by_id[top.parent]
        groups.setdefault(top.id, []).append(n)
    out = []
    for gid, members in groups.items():
        top = by_id[gid]
        dieu = top
        while dieu.type != "dieu" and dieu.parent in by_id:
            dieu = by_id[dieu.parent]
        if dieu.type == "dieu":
            head = f"{name}. Điều {dieu.number}. {dieu.title}"
        else:
            head = f"{name}. {dieu.title or dieu.lines[0]}"
        pieces = _pieces(members)
        if top.type == "dieu":
            pieces = pieces[1:]                    # dòng tên Điều đã nằm trong tiêu đề
            if not pieces:
                continue
        lead = [pieces[0]] if len(pieces) > 1 and len(pieces[0].text.split()) <= 60 else []
        parts = [Piece(p.node, t) for p in pieces for t in _split_long(p.text, MAX_WORDS)]
        lead_words = sum(len(p.text.split()) for p in lead)
        cur = []

        def flush():
            body = cur if (not lead or cur[0] is lead_part) else [lead_part, *cur]
            c = Chunk(f"{key}#s{len(out)}", key, "\n".join([head, *(p.text for p in body)]), node=gid)
            for p in body:
                _sized(c, p.node, p.text)
            out.append(c)

        lead_part = parts[0] if lead else None
        for p in parts:
            if cur and sum(len(x.text.split()) for x in cur) + len(p.text.split()) + lead_words > MAX_WORDS \
                    and cur != [lead_part]:
                flush()
                cur = []
            cur.append(p)
        if cur:
            flush()
    return out


def structure_merged(key, nodes, cfg):
    """Như structure, nhưng gộp các khoản ngắn liền nhau trong cùng một Điều tới giới hạn."""
    out = []
    for c in structure(key, nodes, cfg):
        head, _, body = c.text.partition("\n")
        prev = out[-1] if out else None
        if prev and prev.text.partition("\n")[0] == head and \
                len(prev.text.partition("\n")[2].split()) + len(body.split()) <= MAX_WORDS:
            prev.text += "\n" + body
            prev.chars += c.chars
        else:
            out.append(Chunk(f"{key}#g{len(out)}", key, c.text, Counter(c.chars)))
    return out


STRATEGIES = {"co_dinh": fixed, "de_quy": recursive, "cau_truc": structure, "cau_truc_gop": structure_merged}


def build(strategy: str, cfg, docs, date: str) -> list[Chunk]:
    return [c for key, nodes in corpus(cfg, docs, date).items() for c in STRATEGIES[strategy](key, nodes, cfg)]


def gold_sizes(cfg, docs, date) -> dict[str, int]:
    """Số ký tự của từng điều khoản (gồm cả phần con) trong kho."""
    sizes = Counter()
    for nodes in corpus(cfg, docs, date).values():
        by_id = {n.id: n for n in nodes}
        for n in nodes:
            m, x = sum(map(len, n.lines)), n
            while x is not None:
                sizes[base_id(x.id)] += m
                x = by_id.get(x.parent)
    return sizes


def covers(chunk: Chunk, gold: str, sizes) -> bool:
    """Đoạn được coi là đúng nếu chứa ít nhất nửa điều khoản, hoặc ít nhất nửa đoạn nằm trong điều khoản đó."""
    inside = sum(v for k, v in chunk.chars.items() if k == gold or k.startswith(gold + "/"))
    return inside >= 0.5 * min(sizes[gold], sum(chunk.chars.values()))
