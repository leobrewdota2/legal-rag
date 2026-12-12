"""Hỏi đáp có trích dẫn: tìm khoản liên quan -> Qwen trích một câu rồi trả lời -> code đối chiếu và ghi trích dẫn.

Model phải chép nguyên văn câu làm căn cứ; code kiểm tra câu đó có thật trong nguồn. Tên điều khoản và nguyên văn luôn do code lấy từ kho dữ liệu.
"""
import difflib
import re
from dataclasses import dataclass, field, replace

from . import guard, llm
from .ingest import versions
from .ingest.__main__ import load
from .retrieval import chunking, embed
from .retrieval.bm25 import BM25, rank, rrf

TOP_K = 5
MAX_PASSAGES = 2               # số đoạn tối đa lấy từ một khoản/phụ lục dài
MAX_CONTEXT_WORDS = 1400       # tổng các nguồn; context của LM Studio là 3072 token, chừa 600 cho câu trả lời
RELATED = 3                    # số điều khoản gợi ý khi từ chối
MAX_WORDS_PER_SOURCE = 200     # khoản dài hơn thì chỉ đưa đoạn tìm được: model nhỏ dễ lạc trong văn bản dài
MIN_QUOTE_MATCH = 0.9          # tỉ lệ từ của câu trích phải khớp liền mạch với nguồn
NO_BASIS = "model không tìm thấy căn cứ"
REFUSAL = "Không tìm thấy căn cứ trong các văn bản hiện có."
DISCLAIMER = "Thông tin chỉ để tra cứu, không thay thế tư vấn của luật sư."
SYSTEM = f"""Bạn là trợ lý tra cứu pháp luật về an ninh mạng trong ngân hàng Việt Nam. Chỉ dùng thông tin trong NGUỒN.

Trả lời đúng theo mẫu hai dòng:
TRÍCH [số nguồn]: "chép nguyên văn từ nguồn đúng phần trả lời câu hỏi, tối đa 40 từ"
TRẢ LỜI: câu trả lời ngắn gọn, khớp với phần trích, không ghi số điều khoản

Nếu không nguồn nào nói đến điều được hỏi (kể cả khi nguồn chỉ cùng chủ đề), chỉ viết: {REFUSAL}"""


@dataclass
class Source:
    node: str
    citation: str
    text: str            # nguyên văn đầy đủ của khoản tại ngày được hỏi
    context: str = ""    # phần đưa cho model
    note: str = ""
    lines: tuple = ()    # từng dòng của text: (dòng, vị trí các dòng thuộc nút cha)
    quotes: tuple = ()   # câu model đã trích, chỉ dùng để định vị dòng luật; không hiển thị


@dataclass
class Answer:
    question: str
    date: str
    text: str
    refused: bool
    sources: list = field(default_factory=list)     # nguồn model đã dẫn
    retrieved: list = field(default_factory=list)   # mọi nguồn đã đưa cho model
    reason: str = ""
    blocked: str = ""                               # bộ lọc đầu vào đã chặn câu hỏi (guard), không tìm kiếm, không gọi model
    masked: list = field(default_factory=list)      # loại thông tin cá nhân đã che trong câu hỏi


class Index:
    """Kho tìm kiếm của các quy định còn hiệu lực tại một ngày."""

    def __init__(self, date: str, use_embedding=True):
        self.date = date
        self.cfg, self.docs = load()
        self.chunks = chunking.build("cau_truc", self.cfg, self.docs, date)
        if not self.chunks:
            raise ValueError(f"Không có văn bản nào còn hiệu lực ngày {date}")
        texts = [c.text for c in self.chunks]
        self.bm25 = BM25(texts)
        self.vectors = embed.encode_cached(texts) if use_embedding else None

    def search(self, question: str, k=TOP_K) -> list[Source]:
        order = rank(self.bm25.scores(question))
        if self.vectors is not None:
            order = rrf([order, rank(self.vectors @ embed.encode([question])[0])])
        picked = {}                              # khoản -> các đoạn của nó, theo thứ hạng
        for j in order:
            c = self.chunks[j]
            if c.node in picked:
                if len(picked[c.node]) < MAX_PASSAGES:
                    picked[c.node].append(j)
            elif len(picked) < k:
                picked[c.node] = [j]
            elif all(len(v) >= MAX_PASSAGES for v in picked.values()):
                break
        # đoạn cùng một khoản đưa cho model theo đúng thứ tự trong văn bản
        out = [self._source([self.chunks[j] for j in sorted(v)]) for v in picked.values()]
        if sum(len(s.context.split()) for s in out) > MAX_CONTEXT_WORDS:
            out = [self._source([self.chunks[v[0]]]) for v in picked.values()]
        while len(out) > 1 and sum(len(s.context.split()) for s in out) > MAX_CONTEXT_WORDS:
            out.pop()
        return out

    def _source(self, parts) -> Source:
        """parts: các đoạn tìm được của cùng một khoản/phụ lục."""
        chunk = parts[0]
        nodes = self.docs[chunk.doc].nodes
        node = next(n for n in nodes if n.id == chunk.node)
        tree = [n for n in versions.subtree(nodes, node.id) if versions.in_force(n, self.date)]
        lines, own, up = [], {}, {}
        for n in tree:
            up[n.id] = up.get(n.parent, ()) + own.get(n.parent, ())
            own[n.id] = tuple(range(len(lines), len(lines) + len(n.lines)))
            lines += [(l, up[n.id]) for l in n.lines]
        text = "\n".join(l for l, _ in lines)
        cite = versions.citation(nodes, node, self.cfg[chunk.doc]["name"])
        head = chunk.text.split("\n", 1)[0]
        if len(text.split()) <= MAX_WORDS_PER_SOURCE:
            body = text
        else:
            # Chỉ đưa đoạn tìm được, kèm dòng cha: thiếu dòng "d) Thẻ ma trận OTP" thì "(ii) tối đa 02 phút" bị hiểu sai
            hit, cut = set(), {}
            for c in parts:
                found = [x for x in c.text.split("\n")[1:] if x.strip()]
                for n in tree:
                    for i in own[n.id] if chunking.base_id(n.id) in c.chars else ():
                        if lines[i][0] in found:
                            hit.add(i)
                        else:                # dòng quá dài đã bị cắt: chỉ đưa phần tìm được
                            piece = [x for x in found if len(x) > 20 and x in lines[i][0]]
                            if piece:
                                cut.setdefault(i, []).extend(piece)
            short = [(l if i in hit or i not in cut else " [...] ".join(cut[i]), up) for i, (l, up) in enumerate(lines)]
            hit |= set(cut)
            body = "\n".join(l for l, _ in _excerpt(short, hit)) if hit else "\n".join(c.text.split("\n", 1)[-1] for c in parts)
        return Source(node.id, cite, text, f"{head}\n{body}", node.note, tuple(lines))


def _excerpt(lines, hot) -> list[tuple[str, bool]]:
    """Các dòng trong hot cùng dòng cha của chúng: [(dòng, có trong hot)]; "[...]" là chỗ lược."""
    out, last = [], -1
    for i in sorted(set(hot) | {u for h in hot for u in lines[h][1]}):
        out += [("[...]", False)] * (i > last + 1) + [(lines[i][0], i in hot)]
        last = i
    return out + [("[...]", False)] * (last < len(lines) - 1)


def _words(s: str) -> list[str]:
    return re.findall(r"\w+", s.lower())


def _quoted_in(quote: str, text: str) -> bool:
    """Câu trích có nằm nguyên văn trong nguồn không; cho phép model lược vài từ ở giữa."""
    q, t = _words(quote), _words(text)
    if len(q) < 3:
        return False
    blocks = difflib.SequenceMatcher(None, q, t, autojunk=False).get_matching_blocks()
    return sum(b.size for b in blocks if b.size >= 3 or b.size == len(q)) >= MIN_QUOTE_MATCH * len(q)


def _numbers(s: str) -> set[str]:
    return {n.lstrip("0") or "0" for n in re.findall(r"\d+", s)}


def parse(reply: str, sources: list[Source], question: str = ""):
    """(câu trả lời, nguồn được dẫn, lý do từ chối). Đây là chốt kiểm chứng, không dùng LLM."""
    if "không tìm thấy căn cứ" in reply.lower():
        return REFUSAL, [], NO_BASIS
    parts = re.split(r"\**TRẢ LỜI\**\s*:\**", reply)
    quotes = re.findall(r"TRÍCH\W*(\d+)\W*?\s*:?\s*[\"“](.+?)[\"”][\s.,;*]*(?=$|\**TRÍCH)", parts[0].rstrip(" *\n"), re.S)
    # Đủ hai phần, và mọi TRÍCH đều đọc được: câu trích hỏng không được lặng lẽ bỏ qua
    if len(parts) != 2 or not parts[1].strip() or not quotes or len(quotes) != len(re.findall("TRÍCH", parts[0])):
        return REFUSAL, [], "câu trả lời không dẫn nguồn đúng mẫu"
    used = {}
    for n, quote in quotes:
        if not 1 <= int(n) <= len(sources):
            return REFUSAL, [], "câu trả lời dẫn nguồn không tồn tại"
        src = sources[int(n) - 1]
        if not _quoted_in(quote, src.context):
            return REFUSAL, [], "phần trích không khớp nguyên văn của nguồn"
        used[int(n)] = replace(src, quotes=used[int(n)].quotes + (quote,) if int(n) in used else (quote,))
    used = list(used.values())
    text = re.sub(r"\s*\[\d+\]", "", parts[1]).strip()
    why = unsupported(text, used, question)
    if why:
        return REFUSAL, [], why
    return f"{text} " + "".join(f"[{i}]" for i in range(1, len(used) + 1)), used, ""


def unsupported(text: str, used: list[Source], question: str = "") -> str:
    """Lý do câu trả lời không được nguồn đã dẫn hỗ trợ, hoặc "" nếu đạt: số, tên Bộ/Cục/Luật/Điều, cấp độ."""
    allowed = " ".join(f"{s.context} {s.citation}" for s in used)
    extra = _numbers(text) - _numbers(allowed) - _numbers(question)
    if extra:
        return f"câu trả lời có số không có trong nguồn: {', '.join(sorted(extra))}"
    for who in re.findall(r"(?:Bộ|Cục|Luật|Điều|Phụ lục) (?:[A-ZĐ]\w*|\d+\w*)", text):
        if who.lower() not in f"{allowed} {question}".lower():
            return f"câu trả lời nhắc tới '{who}' không có trong nguồn"
    # Cấp độ phải có trong chính nguồn: câu hỏi có thể nêu một cấp độ không tồn tại
    for level in re.findall(r"cấp độ \d+", text.lower()):
        if not re.search(rf"{level}\b", allowed.lower()):
            return f"câu trả lời nhắc tới '{level}' không có trong nguồn"
    return ""


def ask(index: Index, question: str, chat=llm.chat) -> Answer:
    checked = guard.check(question)
    if checked.blocked:
        return Answer(checked.question, index.date, REFUSAL, True, reason=checked.blocked, blocked=checked.blocked,
                      masked=checked.masked)
    question = checked.question                  # số cá nhân đã được che, không đi vào tìm kiếm hay model
    found = index.search(question)
    prompt = "NGUỒN:\n\n" + "\n\n".join(f"[{i}] {s.context}" for i, s in enumerate(found, 1))
    messages = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": f"{prompt}\n\nCÂU HỎI: {question}"}]
    reply = chat(messages)
    text, used, reason = parse(reply, found, question)
    if reason and reason != NO_BASIS:            # cho model sửa một lần
        reply = chat(messages + [{"role": "assistant", "content": reply},
                                 {"role": "user", "content": f"Chưa đạt: {reason}. Hãy viết lại đúng mẫu TRÍCH và TRẢ LỜI, "
                                                             f"chỉ dùng NGUỒN; nếu nguồn không trả lời được thì viết: {REFUSAL}"}])
        text, used, reason = parse(reply, found, question)
    return Answer(question, index.date, text, bool(reason), used, found, reason, masked=checked.masked)


def passages(s: Source) -> list[tuple[str, bool]]:
    """Nguyên văn luật để hiển thị: [(dòng, có phải dòng căn cứ)]. Khoản dài chỉ lấy dòng căn cứ; "[...]" là chỗ lược."""
    lines = s.lines or tuple((l, ()) for l in s.text.split("\n"))
    owner = [i for i, (l, _) in enumerate(lines) for _ in _words(l)]
    words, hot = _words("\n".join(l for l, _ in lines)), set()
    for q in (_words(q) for q in s.quotes):
        for b in difflib.SequenceMatcher(None, q, words, autojunk=False).get_matching_blocks():
            if b.size >= 5:          # câu lặp ở nhiều điểm thì đánh dấu hết, không chọn bừa một chỗ
                for k in range(len(words) - b.size + 1):
                    if words[k:k + b.size] == q[b.a:b.a + b.size]:
                        hot |= set(owner[k:k + b.size])
            elif b.size >= 3:
                hot |= set(owner[b.b:b.b + b.size])
    if len(words) <= MAX_WORDS_PER_SOURCE:
        return [(l, i in hot) for i, (l, _) in enumerate(lines)]
    if not hot:
        return [(l, False) for l in s.context.split("\n")[1:]]
    return _excerpt(lines, hot)


def _short(s: Source, n=40) -> str:
    """Tên điều và vài chục từ đầu của đoạn tìm được."""
    words = " ".join(s.context.split("\n")).split()
    return " ".join(words[:n]) + (" [...]" if len(words) > n else "")


def format_answer(a: Answer) -> str:
    """Luật đứng trước, câu của model đứng sau: model nhỏ có thể hiểu sai, nguyên văn thì không."""
    out = []
    if a.masked:
        out += [f"Đã che {', '.join(a.masked)} trong câu hỏi trước khi xử lý.", ""]
    if a.blocked:
        return "\n".join(out + [guard.MESSAGES[a.blocked], "", DISCLAIMER])
    if a.refused:
        out.append(REFUSAL)
        if a.reason and a.reason != NO_BASIS:
            out.append(f"(Lý do: {a.reason})")
        if a.retrieved:
            out += ["", "Quy định gần với câu hỏi nhất, chưa chắc trả lời được câu hỏi:"]
            out += [f"- {s.citation}: {_short(s)}" for s in a.retrieved[:RELATED]]
    else:
        out.append(f"QUY ĐỊNH (áp dụng ngày {a.date}, dấu > là phần làm căn cứ)")
        for i, s in enumerate(a.sources, 1):
            out += ["", f"[{i}] {s.citation}"] + [f"  {'>' if hot else ' '} {l}" for l, hot in passages(s)]
            if s.note:
                out.append(f"    Lưu ý: {s.note}")
        out += ["", "TÓM TẮT DO AI VIẾT, hãy đối chiếu với quy định ở trên:", a.text]
    return "\n".join(out + ["", DISCLAIMER])
