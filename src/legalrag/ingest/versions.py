"""Ngày hiệu lực của từng điều khoản và áp dụng văn bản sửa đổi."""
import re

from .parser import LABEL, Line, Node, Parsed, Parser

RE_TARGET = re.compile(
    r"^(?:\d+\.\s*)?(?P<op>Sửa đổi, bổ sung|Bổ sung|Sửa đổi)\s+"
    r"(?:điểm (?P<diem>[a-zđ])\s+)?"
    r"(?:khoản (?P<khoan>\d+[a-zđ]?)\s+(?:vào sau khoản \d+[a-zđ]?\s+)?)?"
    r"Điều (?P<dieu>\d+[a-zđ]?)(?:\s+như sau:?)?$")


def children_of(nodes, node_id):
    return [n for n in nodes if n.parent == node_id]


def subtree(nodes, node_id):
    by_parent = {}
    for n in nodes:
        by_parent.setdefault(n.parent, []).append(n)
    out, todo = [], [next(n for n in nodes if n.id == node_id)]
    while todo:
        n = todo.pop(0)
        out.append(n)
        todo = by_parent.get(n.id, []) + todo
    return out


def set_dates(parsed: Parsed, cfg: dict):
    by_id = {n.id: n for n in parsed.nodes}
    overrides = {f"{parsed.doc}/{k}": v for k, v in cfg.get("overrides", {}).items()}
    missing = set(overrides) - set(by_id)
    if missing:
        raise ValueError(f"Cấu hình ngày hiệu lực trỏ tới điều khoản không tồn tại: {missing}")
    for n in parsed.nodes:              # cha luôn đứng trước con
        up = by_id.get(n.parent)
        n.valid_from = up.valid_from if up else cfg["valid_from"]
        n.valid_to = up.valid_to if up else cfg["valid_to"]
        o = overrides.get(n.id, {})
        n.valid_from = o.get("valid_from", n.valid_from)
        n.valid_to = o.get("valid_to", n.valid_to)
        n.note = "; ".join(x for x in (n.note, o.get("note", "") or (up.note if up else "")) if x)


def _close(nodes, node_id, date, by, note=""):
    for n in subtree(nodes, node_id):
        if n.valid_to is None or n.valid_to > date:
            n.valid_to, n.amended_by = date, by
            if note:
                n.note = note


def _instruction(node: Node):
    """(nhóm khớp, các dòng trong ngoặc kép) hoặc None nếu nút này không phải lệnh sửa đổi."""
    quoted = [l for l in node.lines[1:]]
    if not quoted or not quoted[0].startswith("“"):
        return None
    head = node.title if node.type == "dieu" else node.lines[0]
    m = RE_TARGET.match(head.strip())
    if not m:
        raise ValueError(f"Không hiểu lệnh sửa đổi {node.id}: {head}")
    body = list(quoted)
    body[0] = body[0][1:]
    body[-1] = re.sub(r"”[.;,]?$", "", body[-1])
    return m, body


def amend(base: Parsed, amending: Parsed, cfg: dict):
    """Chèn phiên bản mới vào base.nodes, đóng ngày hiệu lực của phiên bản cũ. Trả về số lệnh đã áp dụng."""
    nodes, count = base.nodes, 0
    for src in amending.nodes:
        if src.type not in ("dieu", "khoan"):
            continue
        ins = _instruction(src)
        if ins is None:
            continue
        m, body = ins
        path = [f"d{m['dieu']}"] + ([f"k{m['khoan']}"] if m["khoan"] else []) + ([m["diem"]] if m["diem"] else [])
        target = "/".join([base.doc, *path])
        existing = any(n.id == target for n in nodes)
        if existing == (m["op"] == "Bổ sung"):
            raise ValueError(f"{src.id}: '{m['op']}' nhưng {target} {'đã' if existing else 'chưa'} tồn tại")

        # Tách nội dung mới bằng cùng bộ tách, với ngữ cảnh là Điều/khoản đang sửa
        p = Parser(base.doc)
        ctx = []
        for type_, num in (("dieu", m["dieu"]), ("khoan", m["khoan"])):
            if num and type_ != ("diem" if m["diem"] else "khoan" if m["khoan"] else "dieu"):
                ctx.append(p.open(type_, num, "", None))
        last = {"diem": m["diem"], "khoan": m["khoan"], "dieu": m["dieu"]}
        kind = next(k for k in ("diem", "khoan", "dieu") if last[k])
        first = Line(0, body[0])
        rx = {"diem": rf"^{last['diem']}\)", "khoan": rf"^{last['khoan']}\.", "dieu": rf"^Điều {last['dieu']}\."}[kind]
        if not re.match(rx, body[0]):
            raise ValueError(f"{src.id}: nội dung mới không bắt đầu bằng {kind} {last[kind]}: {body[0][:60]}")
        p.open(kind, last[kind], body[0], first, title=re.sub(rx, "", body[0]).strip() if kind == "dieu" else "")
        for i, t in enumerate(body[1:], 1):
            p._body_line(Line(i, t))
        new = [n for n in p.nodes if n not in ctx]
        base.warnings += [f"[bản sửa {src.id}] {w}" for w in p.warnings]

        rename = {n.id: f"{n.id}@{src.valid_from}" for n in new}
        for n in new:
            n.id = rename[n.id]
            n.parent = rename.get(n.parent, n.parent)
            n.valid_from, n.amended_from, n.note = src.valid_from, src.id, src.note
        parent_id = "/".join([base.doc, *path[:-1]]) if len(path) > 1 else None
        if existing:
            old = next(n for n in nodes if n.id == target)
            new[0].parent = old.parent
            anchor = subtree(nodes, target)[-1]
            _close(nodes, target, src.valid_from, src.id, src.note)
        else:
            new[0].parent = parent_id
            kin = children_of(nodes, parent_id)
            before = [k for k in kin if k.type == kind and _order(k) < _order(new[0])]
            anchor = subtree(nodes, (before[-1].id if before else parent_id))[-1]
        pos = nodes.index(anchor) + 1
        nodes[pos:pos] = new
        count += 1

    rep = cfg.get("replaces_appendices")
    if rep:
        src = next(n for n in amending.nodes if n.id == f"{amending.doc}/{rep['article']}")
        for pl in rep["ids"]:
            old_id, new_src = f"{base.doc}/{pl}", next(n for n in amending.nodes if n.id == f"{amending.doc}/{pl}")
            _close(nodes, old_id, src.valid_from, src.id, src.note)
            anchor = next(n for n in nodes if n.id == old_id)
            nodes.insert(nodes.index(anchor) + 1, Node(
                f"{old_id}@{src.valid_from}", base.doc, "phu_luc", new_src.number, None, new_src.title,
                list(new_src.lines), valid_from=src.valid_from, amended_from=src.id, note=src.note))
            new_src.valid_from, new_src.note = src.valid_from, src.note
            count += 1
    return count


def _order(n: Node):
    m = re.match(r"(\d+)(.*)", n.number)
    if m:
        return (int(m[1]), m[2])
    return (ord(n.number[0]) if n.number != "đ" else ord("d") + 0.5, "")


def in_force(n: Node, date: str) -> bool:
    return n.valid_from <= date and (n.valid_to is None or date < n.valid_to)


def render(nodes, node_id: str, date: str | None = None) -> str:
    """Toàn văn một nút và các nút con, chỉ lấy phần có hiệu lực tại ngày date."""
    return "\n".join(l for n in subtree(nodes, node_id) if date is None or in_force(n, date) for l in n.lines)


def citation(nodes, node: Node, doc_name: str) -> str:
    """Ví dụ: 'điểm a khoản 2 Điều 5 Luật An ninh mạng 2025'."""
    by_id, parts, n = {x.id: x for x in nodes}, [], node
    while n:
        if n.type in ("chuong", "muc") and parts:
            break
        parts.append(f"{LABEL[n.type]} {n.number}".strip())
        n = by_id.get(n.parent)
    s = " ".join(parts)
    return s[0].upper() + s[1:] + f" {doc_name}"
