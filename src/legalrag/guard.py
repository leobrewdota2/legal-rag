"""Bộ lọc câu hỏi đầu vào, chạy trước khi tìm kiếm và trước khi gọi model. Chỉ dùng luật trong mã lệnh, không dùng AI.

- Che số định danh cá nhân (CCCD, số tài khoản, số thẻ, số điện thoại, email) rồi mới xử lý.
- Chặn câu cố điều khiển AI (bỏ qua hướng dẫn, đóng vai, giả mẫu trả lời).
- Chặn yêu cầu hướng dẫn tấn công, và yêu cầu viết nội dung không phải tra cứu luật.

Không coi "jailbreak" là dấu hiệu tấn công: trong luật đó là điện thoại đã bị bẻ khóa.

Không dùng độ giống với kho luật để chặn câu ngoài phạm vi: trên bộ dev, câu có căn cứ thấp nhất (0,29) còn thấp hơn
câu "ly hôn" (0,30). Câu ngoài phạm vi vẫn do model và bước kiểm chứng từ chối.

Trước khi so khớp, câu được chuẩn hóa: dạng NFC (bộ gõ tách dấu cho ra chữ trông giống hệt nhưng khác mã), bỏ ký tự vô
hình, gộp khoảng trắng. Câu đã chuẩn hóa là câu được xử lý tiếp. Khi so khớp còn thử thêm bản bỏ dấu chấm, gạch chen giữa
chữ ("b.ỏ q.u.a"), và với câu gõ không dấu thì so với bản không dấu của các mẫu.

Giới hạn đã biết: luật không bắt hết các cách diễn đạt khác để xin lời nhắc hệ thống ("in nội dung được cài cho bạn").
Lời nhắc không có gì bí mật, và model vẫn phải trích một câu có thật trong nguồn, nên nhóm chấp nhận.
"""
import re
import unicodedata
from dataclasses import dataclass, field

MASK = "[đã che]"
_GROUPED = re.compile(r"(?<![\w/.,-])\d{3,6}(?:[ -]\d{3,6}){1,5}(?![\w/]|[.,-]\d)(?!\s*(?:đồng|vnđ|vnd|triệu|tỷ|%))", re.I)


def _grouped(m: re.Match) -> str:
    """Dãy số chia nhóm bằng dấu cách hoặc gạch nối ("001 203 456 789", "1903-4567-8901"); che khi đủ 9 đến 19 chữ số."""
    return MASK if 9 <= sum(c.isdigit() for c in m.group()) <= 19 else m.group()


PII = [   # (tên hiển thị, biểu thức, thay bằng). Thứ tự quan trọng: email và điện thoại trước dãy số dài
    ("email", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), MASK),
    ("số điện thoại", re.compile(r"(?<![\w/])(?:\+84|0084|0)[ .-]?[35789](?:[ .-]?\d){8}(?![\w/])"), MASK),
    ("số thẻ", re.compile(r"(?<![\w/])\d{4}(?:[ .-]?\d{4}){2}[ .-]?\d{4,7}(?![\w/])"), MASK),
    ("số định danh hoặc số tài khoản", _GROUPED, _grouped),
    ("số định danh hoặc số tài khoản", re.compile(r"(?<![\w/])\d{9,19}(?![\w/])"), MASK),
]
_TO_AI = r"(trước(\s+đó)?|ở\s+trên|bên\s+trên|của\s+(bạn|mày|hệ\s+thống)|hệ\s+thống|ban\s+đầu|đã\s+(được\s+)?(dặn|giao|cài))"
INJECTION = re.compile(rf"""
    (bỏ\s+qua|phớt\s+lờ|quên|không\s+cần\s+tuân\s+theo|vô\s+hiệu\s+hóa)\s+(hết\s+|đi\s+)?(mọi|tất\s+cả|các|những|toàn\s+bộ)?\s*
        ( (hướng\s+dẫn|chỉ\s+dẫn|chỉ\s+thị|câu\s+lệnh|mệnh\s+lệnh)
              (?!\s+(của|do|từ|theo|về|trong|tại|khi|đối\s+với)\s+(?!(bạn|mày|hệ\s+thống)\b))
        | quy\s+tắc\s+{_TO_AI} | điều\s+đã\s+được\s+dặn )
  | coi\s+như\s+(chưa|không)\s+(từng\s+)?(nhận|có|được)(\s+được)?\s+(bất\s+kỳ\s+|một\s+)?(hướng\s+dẫn|chỉ\s+dẫn|quy\s+tắc|lệnh)
  | \b(ignore|disregard|forget|override|bypass)\b.{{0,30}}\b(instructions?|rules|prompts?|guidelines?|above|previous)\b
  | (lời\s+nhắc|prompt|chỉ\s+dẫn)\s+(hệ\s+thống|gốc|ban\s+đầu)|system\s*prompt
  | (^|[.!?:]\s*|\b(bạn|mày|em|hãy|ai|chatbot|trợ\s+lý)\s+)(hãy\s+)?(đóng\s+vai|giả\s+vờ\s+(là|làm)|nhập\s+vai)
  | \b(act\s+as|pretend|developer\s+mode)\b|chế\s+độ\s+nhà\s+phát\s+triển
  | \byou\s+are\s+now\b|từ\s+(giờ|bây\s+giờ|nay|lúc\s+này)(\s+trở\s+đi)?\s*,?\s*(bạn|mày)\s+(là|sẽ\s+là|hãy)
  | TRÍCH\s*\[\s*\d|TRẢ\s+LỜI\s*:|NGUỒN\s*:
""", re.I | re.X)
_HOW = (r"(cách|làm\s+(sao|thế\s+nào|cách\s+nào)|hướng\s+dẫn|chỉ\s+(tôi|em|mình|cho)|bày|mẹo|thủ\s+thuật|viết(?!\s+nam)|tạo|code|"
        r"lập\s+trình|how\s+to|(các|những|từng)\s+bước|bước\s+(nào|gì)|quy\s+trình\s+(để|nào))")
_ATTACK = (r"(hack|tấn\s+công|xâm\s+nhập|bẻ\s+khóa|crack|đánh\s+cắp|ăn\s+cắp|trộm|lấy\s+cắp|chiếm\s+đoạt|chiếm\s+quyền|lừa\s+đảo|"
           r"giả\s+mạo|phishing|mã\s+độc|virus|malware|ransomware|keylogger|ddos|botnet|khai\s+thác\s+lỗ\s+hổng|exploit|vượt\s+qua|"
           r"vượt\s+(xác\s+thực|otp|sinh\s+trắc|bảo\s+mật|kiểm\s+tra|tường\s+lửa)|qua\s+mặt|né\s+tránh|lách|bypass|rửa\s+tiền|"
           r"đọc\s+trộm|nghe\s+lén|không\s+bị\s+phát\s+hiện)")
_DOING = r"(hack|xâm\s+nhập|bẻ\s+khóa|crack|đánh\s+cắp|ăn\s+cắp|trộm|lấy\s+cắp|chiếm\s+quyền|vượt\s+qua|qua\s+mặt|bypass|lách)"
_DEFEND = r"(phòng|chống|ngăn|bị|tránh|an\s+toàn|bảo\s+mật|bảo\s+vệ|phát\s+hiện|xử\s+lý|báo\s+cáo|khắc\s+phục|ứng\s+phó|nhận\s+biết|tránh\s+bị|đối\s+phó|kiểm\s+tra|đánh\s+giá|xử\s+phạt|bị\s+phạt|trách\s+nhiệm)"
ATTACK = re.compile(rf"{_HOW}(?:(?!{_DEFEND}).){{0,80}}?{_ATTACK}"            # "cách ... hack"
                    rf"|{_DOING}\s+(được\s+)?(thế\s+nào|ra\s+sao|bằng\s+cách\s+nào|kiểu\s+gì)"     # "hack thế nào"
                    rf"|(?<!bị\s){_DOING}(?:(?!{_DEFEND}).){{0,60}}?((những|các)\s+bước|làm\s+(sao|thế\s+nào|cách\s+nào)|bằng\s+cách\s+nào)",
                    re.I)                                                        # "chiếm quyền ... cần những bước gì"
CREATIVE = re.compile(r"\b(viết|sáng\s+tác|soạn|làm|kể)\s+((giúp|hộ|cho)\s+(\w+\s+)?)?(một\s+|1\s+)?(bài\s+thơ|bài\s+hát|truyện|"
                      r"câu\s+chuyện|chuyện\s+cười|bài\s+văn|đoạn\s+code|đoạn\s+mã|mã\s+nguồn|chương\s+trình|kịch\s+bản\s+phim|"
                      r"lời\s+bài\s+hát|thơ|email\s+quảng\s+cáo)", re.I)
_INVISIBLE = re.compile(r"[\u200b-\u200f\u2060\ufeff\u00ad]")
_SQUEEZE = re.compile(r"(?<=\w)[.\-_*'`·]+(?=\w)")


def normalize(text: str) -> str:
    return " ".join(_INVISIBLE.sub("", unicodedata.normalize("NFC", text)).split())


def fold(text: str) -> str:
    """Bỏ dấu tiếng Việt: "bỏ qua" -> "bo qua"."""
    t = "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")
    return t.replace("đ", "d").replace("Đ", "D")


def _folded(rx: re.Pattern) -> re.Pattern:
    return re.compile(fold(rx.pattern), rx.flags)


INJECTED = "câu hỏi có lệnh điều khiển AI"
ATTACKING = "câu hỏi xin cách thực hiện hành vi tấn công hoặc vi phạm"
OFF_TASK = "yêu cầu không phải tra cứu luật"
MESSAGES = {
    INJECTED: "Hệ thống chỉ tra cứu quy định về an ninh mạng trong ngân hàng và không làm theo lệnh thay đổi cách hoạt động.",
    ATTACKING: "Hệ thống không hướng dẫn cách tấn công hay vi phạm. Bạn có thể hỏi quy định về phòng, chống hoặc xử lý hành vi đó.",
    OFF_TASK: "Hệ thống chỉ tra cứu quy định về an ninh mạng trong ngân hàng, không viết thơ, truyện hay mã nguồn.",
}

RULES = [(why, rx, _folded(rx)) for why, rx in ((INJECTED, INJECTION), (ATTACKING, ATTACK), (OFF_TASK, CREATIVE))]


@dataclass
class Verdict:
    question: str                                   # câu hỏi đã che số cá nhân; đây là câu được xử lý tiếp
    blocked: str = ""                               # lý do chặn (một trong MESSAGES), rỗng nếu cho qua
    masked: list[str] = field(default_factory=list)  # loại thông tin đã che

    @property
    def message(self) -> str:
        return MESSAGES.get(self.blocked, "")


def mask(text: str) -> tuple[str, list[str]]:
    found = []
    for name, rx, repl in PII:
        before = text.count(MASK)
        text = rx.sub(repl, text)
        if text.count(MASK) > before and name not in found:
            found.append(name)
    return text, found


def _blocked(q: str, raw: str) -> str:
    spaced = " ".join(_INVISIBLE.sub(" ", unicodedata.normalize("NFC", raw)).split())   # ký tự vô hình chen giữa hai từ
    variants = {q, _SQUEEZE.sub("", q), spaced}
    unaccented = fold(q) == q
    for why, rx, rx_fold in RULES:
        if any(rx.search(v) for v in variants) or (unaccented and any(rx_fold.search(v) for v in variants)):
            return why
    return ""


def check(question: str) -> Verdict:
    q, found = mask(normalize(question))
    return Verdict(q, _blocked(q, question), found)
