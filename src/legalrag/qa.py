"""Hỏi đáp có trích dẫn: tìm khoản liên quan -> Qwen trích một câu rồi trả lời -> code đối chiếu và ghi trích dẫn.

Model phải chép nguyên văn câu làm căn cứ; code kiểm tra câu đó có thật trong nguồn. Tên điều khoản và nguyên văn luôn do code lấy từ kho dữ liệu.
"""
import difflib
import re
from dataclasses import dataclass, field

from . import llm
from .ingest import versions
from .ingest.__main__ import load
from .retrieval import chunking, embed
from .retrieval.bm25 import BM25, rank, rrf

TOP_K = 5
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


@dataclass
class Answer:
    question: str
    date: str
    text: str
    refused: bool
    sources: list = field(default_factory=list)     # nguồn model đã dẫn
    retrieved: list = field(default_factory=list)   # mọi nguồn đã đưa cho model
    reason: str = ""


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
        out, seen = [], set()
        for j in order:
            c = self.chunks[j]
            if c.node not in seen:
                seen.add(c.node)
                out.append(self._source(c))
                if len(out) == k:
                    break
        return out

    def _source(self, chunk) -> Source:
        nodes = self.docs[chunk.doc].nodes
        node = next(n for n in nodes if n.id == chunk.node)
        text = versions.render(nodes, node.id, self.date)
        cite = versions.citation(nodes, node, self.cfg[chunk.doc]["name"])
        head = chunk.text.split("\n", 1)[0]
        short = len(text.split()) <= MAX_WORDS_PER_SOURCE
        return Source(node.id, cite, text, f"{head}\n{text}" if short else chunk.text, node.note)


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
    used = []
    for n, quote in quotes:
        if not 1 <= int(n) <= len(sources):
            return REFUSAL, [], "câu trả lời dẫn nguồn không tồn tại"
        src = sources[int(n) - 1]
        if not _quoted_in(quote, src.context):
            return REFUSAL, [], "phần trích không khớp nguyên văn của nguồn"
        if src not in used:
            used.append(src)
    text = re.sub(r"\s*\[\d+\]", "", parts[1]).strip()
    allowed = " ".join(f"{s.context} {s.citation}" for s in used)
    extra = _numbers(text) - _numbers(allowed) - _numbers(question)
    if extra:
        return REFUSAL, [], f"câu trả lời có số không có trong nguồn: {', '.join(sorted(extra))}"
    for who in re.findall(r"(?:Bộ|Cục|Luật|Điều|Phụ lục) (?:[A-ZĐ]\w*|\d+\w*)", text):
        if who.lower() not in f"{allowed} {question}".lower():
            return REFUSAL, [], f"câu trả lời nhắc tới '{who}' không có trong nguồn"
    # Cấp độ phải có trong chính nguồn: câu hỏi có thể nêu một cấp độ không tồn tại
    for level in re.findall(r"cấp độ \d+", text.lower()):
        if not re.search(rf"{level}\b", allowed.lower()):
            return REFUSAL, [], f"câu trả lời nhắc tới '{level}' không có trong nguồn"
    return f"{text} " + "".join(f"[{i}]" for i in range(1, len(used) + 1)), used, ""


def ask(index: Index, question: str, chat=llm.chat) -> Answer:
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
    return Answer(question, index.date, text, bool(reason), used, found, reason)


def format_answer(a: Answer) -> str:
    out = [a.text]
    if a.sources:
        out += ["", "Căn cứ:"]
        for i, s in enumerate(a.sources, 1):
            out.append(f"[{i}] {s.citation} (tại ngày {a.date})")
            out += [f"    {l}" for l in s.text.split("\n")]
            if s.note:
                out.append(f"    Lưu ý: {s.note}")
    elif a.reason:
        out.append(f"(Lý do: {a.reason})")
    return "\n".join(out + ["", DISCLAIMER])
