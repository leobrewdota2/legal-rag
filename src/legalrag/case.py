"""Phân tích tình huống: người dùng kể sự việc; hệ thống nêu quy định có thể áp dụng, nghĩa vụ và điểm còn thiếu thông tin.

- Quy định: tìm như hỏi đáp (BM25 + bi-encoder), xếp theo mức gần với tình huống.
- Nghĩa vụ: Qwen tóm tắt mỗi khoản một câu, kiểm tra như summary.check(). Model không được xem tình huống: thử cho model
  áp quy định vào tình huống thì Qwen 2B gán nghĩa vụ cho nhầm người ("khách hàng phải báo cáo", "công ty báo tin phải
  thiết lập cơ chế") và mất 30 đến 75 giây cho 5 lần gọi. Việc quy định có áp dụng hay không do người đọc quyết.
- Thông tin còn thiếu: code lấy nguyên văn các điều kiện trong khoản ("Trường hợp...", "Đối với...", "khi..."), bỏ điều
  kiện mà tình huống đã nêu. Không dùng model cho phần này: câu hỏi model gợi ý chung chung hoặc hỏi điều luật không đặt ra.
"""
import re
from dataclasses import dataclass, field

from . import guard, llm, qa, summary

MAX_CONDITIONS = 3          # mỗi khoản
STATED = 0.75               # tỉ lệ từ của điều kiện đã có trong tình huống thì coi là tình huống đã nêu
MIN_CONDITION_WORDS = 5    # không tính từ mở đầu: "Khi đang chạy", "Khi cung cấp dịch vụ" quá vụn để hỏi lại
RE_CONDITION = re.compile(r"(?:^|[,;:.]\s*|\s)((?:trong |trừ )?(?:trường hợp|đối với|khi|nếu)\s)([^,;:.()]{6,300})", re.I)


@dataclass
class Finding:
    source: qa.Source
    duty: str                                        # câu Qwen tóm tắt khoản, đã qua kiểm tra; "" nếu không đạt
    lead: str = ""                                   # phần đầu nguyên văn, dùng khi không có duty
    conditions: list = field(default_factory=list)   # nguyên văn điều kiện mà tình huống chưa nêu


@dataclass
class Case:
    description: str
    date: str
    findings: list = field(default_factory=list)
    blocked: str = ""
    masked: list = field(default_factory=list)


def conditions(text: str, description: str) -> list[str]:
    """Điều kiện áp dụng ghi trong khoản, nguyên văn, trừ điều kiện tình huống đã nêu."""
    told, out = set(qa._words(description)), []
    for line in text.split("\n")[1:] if re.match(r"(Điều|Phụ lục)\b", text) else text.split("\n"):
        for m in RE_CONDITION.finditer(line):
            c, w = (m.group(1) + m.group(2)).strip(), qa._words(m.group(2))
            # câu dẫn liệt kê ("một trong các dấu hiệu sau") và câu bị cắt ngang ở dấu phẩy không hỏi lại được
            if not MIN_CONDITION_WORDS <= len(w) <= 30 or w[-1] in ("sau", "này", "đó") or m.end() < len(line) and line[m.end()] == ",":
                continue
            c = c[0].upper() + c[1:]
            if sum(x in told for x in w) / len(w) >= STATED or c.lower() in (x.lower() for x in out):
                continue
            out.append(c)
    return out[:MAX_CONDITIONS]


def analyze(index: qa.Index, description: str, chat=llm.chat) -> Case:
    checked = guard.check(description)
    case = Case(checked.question, index.date, blocked=checked.blocked, masked=checked.masked)
    if checked.blocked:
        return case
    found = index.search(case.description)
    items = [summary.Item(s.node, s.citation, s.context, lead=summary._lead(s.text),
                          intro=summary.lead_in(index.docs[s.node.split("/")[0]].nodes, s.node, index.date)) for s in found]
    summary._fill(items, "Các quy định cần tóm tắt", chat)
    case.findings = [Finding(s, it.ai, it.lead, conditions(s.text, case.description)) for s, it in zip(found, items)]
    return case


def format_case(c: Case) -> str:
    out = []
    if c.masked:
        out += [f"Đã che {', '.join(c.masked)} trong tình huống trước khi xử lý.", ""]
    if c.blocked:
        return "\n".join(out + [guard.MESSAGES[c.blocked], "", qa.DISCLAIMER])
    out.append(f"QUY ĐỊNH CÓ THỂ ÁP DỤNG (ngày {c.date}), xếp theo mức gần với tình huống; hãy tự xác định quy định nào áp dụng")
    for i, f in enumerate(c.findings, 1):
        out += ["", f"[{i}] {f.source.citation}"]
        out.append(f"  Nghĩa vụ (AI tóm tắt): {f.duty}" if f.duty else f"  Nguyên văn: {f.lead}")
        out += [f"  Cần làm rõ tình huống có thuộc điều kiện này không: {x}" for x in f.conditions]
    return "\n".join(out + ["", qa.DISCLAIMER])
