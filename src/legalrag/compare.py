"""So sánh hai văn bản bất kỳ trong kho (between): văn bản gốc trước và sau văn bản sửa đổi nó, hoặc ghép điều tương ứng
giữa hai văn bản khác nhau.

Không dùng AI: phiên bản cũ và mới của từng khoản đã có sẵn trong cây điều khoản (versions.amend), nên chỉ cần đối chiếu.
"""
import datetime
import difflib
import re

from .ingest import versions

ADDED, REMOVED, CHANGED = "thêm", "bỏ", "sửa"
UNITS = ("dieu", "khoan", "phu_luc")
MIN_TITLE_MATCH = 0.75     # tên điều giống nhau từ mức này mới ghép là tương ứng
SCHEDULED = "Bắt đầu áp dụng theo lộ trình ghi trong chính văn bản"


def _base(node_id: str) -> str:
    return node_id.split("@")[0]


def milestones(docs, key: str) -> list[str]:
    """Các ngày văn bản có thay đổi: bắt đầu hoặc hết hiệu lực của ít nhất một nút."""
    return sorted({d for n in docs[key].nodes for d in (n.valid_from, n.valid_to) if d})


def _text(nodes, node, date: str) -> list[str]:
    """Nội dung của một đơn vị so sánh tại một ngày. Điều có khoản chỉ tính dòng của chính nó: khoản được so riêng."""
    if node.type == "dieu" and any(n.parent == node.id and n.type == "khoan" for n in nodes):
        return list(node.lines)
    return versions.render(nodes, node.id, date).split("\n")


def word_diff(old: str, new: str) -> list[tuple[str, str]]:
    """[(dấu, đoạn chữ)]: '=' giữ nguyên, '-' bị bỏ, '+' được thêm. So theo từ."""
    a, b = re.findall(r"\S+|\s+", old), re.findall(r"\S+|\s+", new)
    out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            out.append(("=", "".join(a[i1:i2])))
        else:
            if i2 > i1:
                out.append(("-", "".join(a[i1:i2])))
            if j2 > j1:
                out.append(("+", "".join(b[j1:j2])))
    return out


def _by(docs, cfg, node_id: str | None) -> str:
    """Tên điều khoản đã sửa, bãi bỏ hoặc thêm một phiên bản (thường thuộc văn bản sửa đổi)."""
    if not node_id or node_id.split("/")[0] not in docs:
        return ""
    key = node_id.split("/")[0]
    n = next((x for x in docs[key].nodes if x.id == node_id), None)
    return versions.citation(docs[key].nodes, n, cfg[key]["name"]) if n else ""


def diff(cfg, docs, key: str, old: str, new: str) -> list[dict]:
    """Các điều, khoản, phụ lục khác nhau giữa hai ngày, theo thứ tự trong văn bản."""
    if cfg[key].get("amends"):
        raise ValueError(f"{cfg[key]['name']} là văn bản sửa đổi; hãy so sánh {cfg[cfg[key]['amends']]['name']}")
    nodes, name = docs[key].nodes, cfg[key]["name"]
    order = list(dict.fromkeys(_base(n.id) for n in nodes if n.type in UNITS))
    at = {}
    for n in nodes:
        if n.type in UNITS:
            for side, day in (("old", old), ("new", new)):
                if versions.in_force(n, day):
                    at[(_base(n.id), side)] = n
    out = []
    for unit in order:
        a, b = at.get((unit, "old")), at.get((unit, "new"))
        if not a and not b:
            continue
        ta, tb = (_text(nodes, a, old) if a else []), (_text(nodes, b, new) if b else [])
        if a and b and ta == tb:
            continue
        kind = CHANGED if a and b else ADDED if b else REMOVED
        shown = b or a
        if kind == CHANGED:
            by = _by(docs, cfg, b.amended_from) if b.id != a.id else ""
            if not by:   # khoản giữ nguyên, chỉ điểm bên trong được sửa
                kids = [n for n in versions.subtree(nodes, b.id) if versions.in_force(n, new) and n.amended_from]
                by = "; ".join(dict.fromkeys(_by(docs, cfg, n.amended_from) for n in kids if _by(docs, cfg, n.amended_from)))
        elif kind == ADDED:
            by = _by(docs, cfg, b.amended_from)
        else:
            by = _by(docs, cfg, a.amended_by)
        if not by and kind != REMOVED:
            by = SCHEDULED
        if kind == REMOVED:
            since = a.valid_to
        else:   # ngày phần mới bắt đầu áp dụng: có thể là của một điểm bên trong, muộn hơn ngày của khoản
            since = max((n.valid_from for n in versions.subtree(nodes, b.id)
                         if versions.in_force(n, new) and n.valid_from and n.valid_from > old), default=b.valid_from)
        out.append({"node": unit, "kind": kind, "citation": versions.citation(nodes, shown, name),
                    "type": shown.type, "by": by, "note": (b.note if b else "") or (a.note if a else ""),
                    "from": since, "old": ta, "new": tb,
                    "diff": word_diff("\n".join(ta), "\n".join(tb)) if kind == CHANGED else []})
    # Điều được thêm/bỏ cả điều: không liệt kê lại từng khoản bên trong
    whole = {c["node"] for c in out if c["type"] == "dieu" and c["kind"] != CHANGED}
    return [c for c in out if not any(c["node"].startswith(w + "/") and c["kind"] != CHANGED for w in whole)]


def _day(cfg_doc, today: str) -> str:
    """Ngày đại diện cho một văn bản: hôm nay nếu đang có hiệu lực, ngày cuối nếu đã hết, ngày đầu nếu chưa tới."""
    if cfg_doc["valid_from"] > today:
        return cfg_doc["valid_from"]
    if cfg_doc.get("valid_to") and cfg_doc["valid_to"] <= today:
        return (datetime.date.fromisoformat(cfg_doc["valid_to"]) - datetime.timedelta(days=1)).isoformat()
    return today


def _body(nodes, node, day: str) -> list[str]:
    """Nguyên văn một điều tại một ngày, bỏ dòng tên điều (số điều của hai văn bản thường khác nhau)."""
    return versions.render(nodes, node.id, day).split("\n")[1:]


def pairs(cfg, docs, old_key: str, new_key: str, today: str | None = None) -> list[dict]:
    """Ghép mỗi điều của văn bản mới với điều cùng chủ đề của văn bản cũ, theo tên điều. Chỉ là gợi ý: hai văn bản khác nhau
    có thể tách, gộp hoặc đổi nội dung điều dù tên giống nhau."""
    today = today or datetime.date.today().isoformat()
    old_day, new_day = _day(cfg[old_key], today), _day(cfg[new_key], today)

    def articles(key, day):
        return [n for n in docs[key].nodes if n.type == "dieu" and versions.in_force(n, day)]
    old = articles(old_key, old_day)
    out = []
    for n in articles(new_key, new_day):
        # Hai chữ đầu phải trùng: "Trách nhiệm ... đối với hệ thống" và "Thẩm định ... đối với hệ thống" giống nhau 90% chữ
        head = n.title.lower().split()[:2]
        def score(o):
            a, b = n.title.lower(), o.title.lower()
            return 1.0 if a.startswith(b) or b.startswith(a) else difflib.SequenceMatcher(None, a, b).ratio()
        scored = [(score(o), o) for o in old if o.title.lower().split()[:2] == head]
        score, match = max(scored, key=lambda x: x[0], default=(0, None))
        if not match or score < MIN_TITLE_MATCH:
            match = None
        ta = _body(docs[old_key].nodes, match, old_day) if match else []
        tb = _body(docs[new_key].nodes, n, new_day)
        out.append({"new": {"node": n.id, "number": n.number, "title": n.title, "date": new_day},
                    "old": {"node": match.id, "number": match.number, "title": match.title, "date": old_day} if match else None,
                    "score": round(score, 2), "same": bool(match) and ta == tb,
                    "diff": word_diff("\n".join(ta), "\n".join(tb)) if match else []})
    return out


def unmatched(cfg, docs, old_key: str, pairs_: list[dict], today: str | None = None) -> list[dict]:
    """Các điều của văn bản cũ không được ghép với điều nào của văn bản mới."""
    day = _day(cfg[old_key], today or datetime.date.today().isoformat())
    used = {p["old"]["node"] for p in pairs_ if p["old"]}
    return [{"node": n.id, "number": n.number, "title": n.title, "date": day} for n in docs[old_key].nodes
            if n.type == "dieu" and versions.in_force(n, day) and n.id not in used]


def amendment(cfg, docs, amender: str) -> dict:
    """Văn bản gốc trước và sau văn bản sửa đổi: chỉ các thay đổi do văn bản sửa đổi gây ra, từ ngày trước khi nó có hiệu lực
    đến ngày phần cuối cùng của nó bắt đầu áp dụng."""
    base, name = cfg[amender]["amends"], cfg[amender]["name"]
    start = cfg[amender]["valid_from"]
    old = (datetime.date.fromisoformat(start) - datetime.timedelta(days=1)).isoformat()
    new = max(n.valid_from for n in docs[amender].nodes if n.valid_from)
    changes = diff(cfg, docs, base, old, new)
    own = [c for c in changes if name in c["by"]]
    return {"base": base, "amender": amender, "old": old, "new": new, "changes": own, "other": len(changes) - len(own)}


def between(cfg, docs, a: str, b: str, today: str | None = None) -> dict:
    """So sánh hai văn bản bất kỳ trong kho. Nếu một văn bản sửa đổi văn bản kia thì so văn bản gốc trước và sau khi sửa;
    nếu không thì ghép điều tương ứng theo tên, văn bản có hiệu lực trước là văn bản cũ."""
    if a == b:
        raise ValueError("Hãy chọn hai văn bản khác nhau.")
    for x, y in ((a, b), (b, a)):
        if cfg[x].get("amends") == y:
            return {"mode": "sua_doi", **amendment(cfg, docs, x)}
    for x, y in ((a, b), (b, a)):
        if cfg[x].get("amends"):
            raise ValueError(f"{cfg[x]['name']} là văn bản sửa đổi {cfg[cfg[x]['amends']]['name']}: "
                             f"chỉ so sánh được với văn bản đó.")
    old, new = sorted((a, b), key=lambda k: cfg[k]["valid_from"])
    p = pairs(cfg, docs, old, new, today)
    return {"mode": "ghep", "old_key": old, "new_key": new, "pairs": p, "unmatched": unmatched(cfg, docs, old, p, today)}
