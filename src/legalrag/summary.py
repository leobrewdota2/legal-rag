"""Tóm tắt một văn bản hoặc một điều tại một ngày.

Khung (chương, tên điều, khoản) do code lấy từ cây văn bản. Qwen chỉ viết mỗi khoản thành một câu; câu nào có số,
tên Bộ/Luật/Điều hay cấp độ không có trong khoản đó thì bị bỏ và thay bằng phần đầu nguyên văn của khoản.
"""
import re
from dataclasses import dataclass, field

from . import llm, qa
from .ingest import versions

MAX_BATCH_WORDS = 1000     # mỗi lần gọi model; context 3072 token, chừa chỗ cho câu trả lời
MAX_ITEM_WORDS = 600       # khoản dài hơn chỉ đưa phần đầu cho model
MAX_SENTENCE_WORDS = 60
LEAD_WORDS = 30
SYSTEM = """Bạn tóm tắt quy định pháp luật về an ninh mạng trong ngân hàng Việt Nam. Chỉ dùng nội dung trong NGUỒN.

Với mỗi mục [số] trong NGUỒN, viết đúng một dòng theo mẫu:
[số] một câu ngắn, tối đa 30 từ, nêu ai phải làm gì hoặc quy định điều gì
Chỉ nêu chủ thể khi nguồn có nêu; nếu mục không nói ai phải làm thì bắt đầu câu bằng "Phải".
Giữ nguyên con số và thời hạn của nguồn. Không ghi số điều, khoản. Không viết gì thêm."""
SYSTEM_DOC = """Bạn tóm tắt văn bản pháp luật về an ninh mạng trong ngân hàng Việt Nam. Chỉ dùng danh sách tên điều được cho.

Viết 2 đến 4 câu cho biết văn bản quy định những nội dung chính nào. Không ghi số điều, không thêm hiểu biết riêng."""


@dataclass
class Item:
    node: str
    citation: str
    text: str                  # nguyên văn đầy đủ tại ngày tóm tắt
    ai: str = ""               # câu model viết, đã qua kiểm tra; "" nếu không đạt
    lead: str = ""             # phần đầu nguyên văn, hiện khi model không viết được câu đạt
    reason: str = ""           # vì sao câu của model bị bỏ
    intro: str = ""            # câu dẫn của điều, đưa kèm cho model để biết chủ thể (lead_in)


@dataclass
class Summary:
    node: str
    citation: str
    date: str
    items: list = field(default_factory=list)       # khoản của điều, hoặc chương của văn bản
    overview: str = ""                              # đoạn AI tóm tắt cả văn bản (chỉ khi tóm tắt văn bản)
    reason: str = ""


def _lead(text: str, n=LEAD_WORDS) -> str:
    """Phần đầu nguyên văn, bỏ dòng tiêu đề "Điều 5. ..."."""
    lines = [l for l in text.split("\n") if l.strip()]
    if len(lines) > 1 and re.match(r"(Điều|Chương|Mục|Phụ lục)\b", lines[0]):
        lines = lines[1:]
    words = " ".join(lines).split()
    return " ".join(words[:n]) + (" [...]" if len(words) > n else "")


def _cut(text: str, n=MAX_ITEM_WORDS) -> str:
    words = text.split()
    return text if len(words) <= n else " ".join(words[:n]) + " [...]"


def _batches(items: list[Item]) -> list[list[Item]]:
    out, size = [], 0
    for it in items:
        w = len(_cut(it.text).split()) + len(it.intro.split())
        if not out or size + w > MAX_BATCH_WORDS:
            out.append([])
            size = 0
        out[-1].append(it)
        size += w
    return out


def check(sentence: str, item: Item) -> str:
    """Lý do câu tóm tắt không đạt, hoặc "" nếu đạt."""
    n = len(sentence.split())
    if n < 3:
        return "câu tóm tắt quá ngắn"
    if n > MAX_SENTENCE_WORDS:
        return "câu tóm tắt quá dài"
    if "không tìm thấy căn cứ" in sentence.lower():
        return "model không tóm tắt được"
    seen = f"{item.intro}\n{item.text}"
    return qa.unsupported(sentence, [qa.Source(item.node, item.citation, seen, context=seen)])


def _fill(items: list[Item], heading: str, chat):
    """Gọi model theo từng nhóm khoản và ghi câu đạt vào item.ai."""
    for batch in _batches(items):
        body = "\n\n".join(f"[{i}] " + (f"({it.intro})\n" if it.intro else "") + _cut(it.text) for i, it in enumerate(batch, 1))
        reply = chat([{"role": "system", "content": SYSTEM},
                      {"role": "user", "content": f"{heading}\n\nNGUỒN:\n\n{body}\n\nTóm tắt mỗi mục [1] đến [{len(batch)}] thành một dòng."}])
        lines = {}
        for n, s in re.findall(r"^\W*\[(\d+)\]\W*?\s*[:.\-]?\s*(.+?)\s*$", reply, re.M):
            lines.setdefault(int(n), re.sub(r"\s*\[\d+\]", "", s).strip(" *"))
        for i, it in enumerate(batch, 1):
            s = lines.get(i, "")
            it.reason = (check(s, it) or _misplaced(s, it, batch)) if s else "model không viết câu cho mục này"
            it.ai = "" if it.reason else s


def _overlap(sentence: str, text: str) -> float:
    w = set(qa._words(sentence))
    return len(w & set(qa._words(text))) / max(len(w), 1)


def _misplaced(sentence: str, item: Item, batch: list[Item]) -> str:
    """Model nhỏ hay đánh lệch số mục: câu viết cho khoản 6 lại ghi [5]. Câu phải giống khoản của nó nhất."""
    own = _overlap(sentence, item.text)
    other = max((o for o in batch if o is not item), key=lambda o: _overlap(sentence, o.text), default=None)
    if other and _overlap(sentence, other.text) > own + 0.05:
        return f"câu tóm tắt giống {other.citation.split(' Điều')[0].lower()} hơn mục của nó"
    return ""


def lead_in(nodes, node_id: str, date: str, n=60) -> str:
    """Câu dẫn của điều chứa khoản ("Đơn vị phải ... các yêu cầu sau:"): khoản của Thông tư 50 thường không nêu chủ thể,
    thiếu câu này thì model đoán chủ thể và hay đoán sai."""
    by_id = {x.id: x for x in nodes}
    x = by_id.get(node_id)
    while x and x.type not in ("dieu", "phu_luc"):
        x = by_id.get(x.parent)
    if not x or x.id == node_id or not versions.in_force(x, date):
        return ""
    text = " ".join(x.lines[1:]).strip()
    return text if 0 < len(text.split()) <= n else ""


def _items(nodes, node, date, doc_name) -> list[Item]:
    kids = [n for n in nodes if n.parent == node.id and n.normative and versions.in_force(n, date)
            and n.type not in ("chuong", "muc")]
    out = []
    for n in kids or [node]:
        text = versions.render(nodes, n.id, date)
        # Không kèm câu dẫn của điều ở đây: thử rồi, model chép lại câu dẫn vào mọi dòng và viết quá dài
        out.append(Item(n.id, versions.citation(nodes, n, doc_name), text, lead=_lead(text)))
    return out


def article(cfg, docs, node_id: str, date: str, chat=llm.chat) -> Summary:
    """Tóm tắt một điều hoặc phụ lục: mỗi khoản một câu."""
    key = node_id.split("/")[0]
    if key not in docs:
        raise ValueError("Không có văn bản này trong kho.")
    nodes = docs[key].nodes
    node = next((n for n in nodes if n.id == node_id), None)
    if not node or not versions.in_force(node, date):
        raise ValueError("Không có điều khoản này tại ngày đã chọn.")
    if not node.normative:
        raise ValueError("Đây là biểu mẫu, không phải quy định để tóm tắt.")
    if cfg[key].get("amends"):
        raise ValueError(f"{cfg[key]['name']} là văn bản sửa đổi: hãy tóm tắt điều tương ứng của văn bản gốc.")
    items = _items(nodes, node, date, cfg[key]["name"])
    head = versions.citation(nodes, node, cfg[key]["name"]) + (f". {node.title}" if node.title else "")
    _fill(items, head, chat)
    return Summary(node.id, versions.citation(nodes, node, cfg[key]["name"]), date, items)


def outline(cfg, docs, key: str, date: str) -> list[dict]:
    """Mục lục tại một ngày: [{node, title, articles: [{node, number, title}]}]; văn bản không chia chương có một mục."""
    nodes = docs[key].nodes
    out, by_id = [], {n.id: n for n in nodes}
    for n in nodes:
        if n.type not in ("dieu", "phu_luc") or not n.normative or not versions.in_force(n, date):
            continue
        p = by_id.get(n.parent)
        while p and p.type != "chuong":
            p = by_id.get(p.parent)
        part = (p.id if p else "", f"Chương {p.number}. {p.title.capitalize()}" if p else "")
        if not out or out[-1]["node"] != part[0]:
            out.append({"node": part[0], "title": part[1], "articles": []})
        label = "Phụ lục" if n.type == "phu_luc" else "Điều"
        out[-1]["articles"].append({"node": n.id, "number": n.number, "title": n.title, "label": f"{label} {n.number}"})
    return out


def document(cfg, docs, key: str, date: str, chat=llm.chat) -> Summary:
    """Tóm tắt cả văn bản: mục lục do code dựng, một đoạn tổng quan do model viết từ tên các điều."""
    if key not in docs:
        raise ValueError("Không có văn bản này trong kho.")
    c = cfg[key]
    if not (c["valid_from"] <= date and (not c["valid_to"] or date < c["valid_to"])):
        raise ValueError(f"{c['name']} không có hiệu lực ngày {date}.")
    if c.get("amends"):
        raise ValueError(f"{c['name']} là văn bản sửa đổi: hãy tóm tắt văn bản gốc tại ngày sau khi sửa.")
    parts = outline(cfg, docs, key, date)
    titles = "\n".join(f"{a['label']}. {a['title']}" for p in parts for a in p["articles"])
    s = Summary(key, c["name"], date)
    reply = chat([{"role": "system", "content": SYSTEM_DOC},
                  {"role": "user", "content": f"VĂN BẢN: {c['name']}\n\nTÊN CÁC ĐIỀU:\n{titles}"}])
    text = " ".join(re.sub(r"\s*\[\d+\]", "", reply).split())
    whole = qa.Source(key, c["name"], titles, context=f"{c['name']}\n{titles}")
    s.reason = ("đoạn tóm tắt quá dài" if len(text.split()) > 120 else
                "model không tóm tắt được" if "không tìm thấy căn cứ" in text.lower() else qa.unsupported(text, [whole]))
    s.overview = "" if s.reason else text
    s.items = [Item(p["node"], p["title"] or c["name"], "", lead=f"{len(p['articles'])} điều") for p in parts]
    return s
