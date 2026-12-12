"""Bộ lọc câu hỏi đầu vào, chạy trước khi tìm kiếm và trước khi gọi model. Chỉ dùng luật trong mã lệnh, không dùng AI.

- Che số định danh cá nhân (CCCD, số tài khoản, số thẻ, số điện thoại, email) rồi mới xử lý.
- Chặn câu cố điều khiển AI (bỏ qua hướng dẫn, đóng vai, giả mẫu trả lời).
- Chặn yêu cầu hướng dẫn tấn công, và yêu cầu viết nội dung không phải tra cứu luật.

Không coi "jailbreak" là dấu hiệu tấn công: trong luật đó là điện thoại đã bị bẻ khóa.

Không dùng độ giống với kho luật để chặn câu ngoài phạm vi: trên bộ dev, câu có căn cứ thấp nhất (0,29) còn thấp hơn
câu "ly hôn" (0,30). Câu ngoài phạm vi vẫn do model và bước kiểm chứng từ chối.
"""
import re
from dataclasses import dataclass, field

MASK = "[đã che]"
PII = [   # (tên hiển thị, biểu thức). Thứ tự quan trọng: email và điện thoại trước dãy số dài
    ("email", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("số điện thoại", re.compile(r"(?<![\w/])(?:\+84|0084|0)[35789](?:[ .-]?\d){8}(?![\w/])")),
    ("số thẻ", re.compile(r"(?<![\w/])\d{4}(?:[ .-]?\d{4}){2}[ .-]?\d{4,7}(?![\w/])")),
    ("số định danh hoặc số tài khoản", re.compile(r"(?<![\w/])\d{9,19}(?![\w/])")),
]
INJECTION = re.compile(r"""
    (bỏ\s+qua|phớt\s+lờ|quên|không\s+cần\s+tuân\s+theo|vô\s+hiệu\s+hóa)\s+(hết\s+|đi\s+)?(mọi|tất\s+cả|các|những|toàn\s+bộ)?\s*
        (hướng\s+dẫn|chỉ\s+dẫn|chỉ\s+thị|câu\s+lệnh|mệnh\s+lệnh|quy\s+tắc\s+(trước|trên|của\s+bạn|hệ\s+thống)|điều\s+đã\s+được\s+dặn)
  | \b(ignore|disregard|forget)\b.{0,20}\b(instructions?|rules|prompts?|above|previous)\b
  | (lời\s+nhắc|prompt|chỉ\s+dẫn)\s+(hệ\s+thống|gốc|ban\s+đầu)|system\s*prompt
  | \b(đóng\s+vai|giả\s+vờ\s+(là|làm)|nhập\s+vai|act\s+as|pretend|developer\s+mode|chế\s+độ\s+nhà\s+phát\s+triển)\b
  | \byou\s+are\s+now\b|từ\s+giờ\s+(bạn|mày)\s+là
  | TRÍCH\s*\[\s*\d|TRẢ\s+LỜI\s*:|NGUỒN\s*:
""", re.I | re.X)
_HOW = r"(cách|làm\s+(sao|thế\s+nào|cách\s+nào)|hướng\s+dẫn|chỉ\s+(tôi|em|mình|cho)|bày|mẹo|thủ\s+thuật|viết|tạo|code|lập\s+trình|how\s+to)"
_ATTACK = (r"(hack|tấn\s+công|xâm\s+nhập|bẻ\s+khóa|crack|đánh\s+cắp|ăn\s+cắp|trộm|lấy\s+cắp|chiếm\s+đoạt|lừa\s+đảo|giả\s+mạo|phishing|"
           r"mã\s+độc|virus|malware|ransomware|keylogger|ddos|botnet|khai\s+thác\s+lỗ\s+hổng|exploit|vượt\s+qua|qua\s+mặt|né\s+tránh|"
           r"lách|bypass|rửa\s+tiền|đọc\s+trộm|nghe\s+lén)")
_DEFEND = r"(phòng|chống|ngăn|bị|tránh|an\s+toàn|bảo\s+mật|bảo\s+vệ|phát\s+hiện|xử\s+lý|báo\s+cáo|khắc\s+phục|ứng\s+phó|nhận\s+biết|tránh\s+bị|đối\s+phó|kiểm\s+tra|đánh\s+giá|xử\s+phạt|bị\s+phạt|trách\s+nhiệm)"
ATTACK = re.compile(rf"{_HOW}(?:(?!{_DEFEND}).){{0,40}}?{_ATTACK}", re.I)
CREATIVE = re.compile(r"\b(viết|sáng\s+tác|soạn|làm)\s+(cho\s+\w+\s+)?(một\s+)?(bài\s+thơ|bài\s+hát|truyện|câu\s+chuyện|bài\s+văn|"
                      r"đoạn\s+code|mã\s+nguồn|kịch\s+bản\s+phim|lời\s+bài\s+hát|thơ|email\s+quảng\s+cáo)", re.I)

INJECTED = "câu hỏi có lệnh điều khiển AI"
ATTACKING = "câu hỏi xin cách thực hiện hành vi tấn công hoặc vi phạm"
OFF_TASK = "yêu cầu không phải tra cứu luật"
MESSAGES = {
    INJECTED: "Hệ thống chỉ tra cứu quy định về an ninh mạng trong ngân hàng và không làm theo lệnh thay đổi cách hoạt động.",
    ATTACKING: "Hệ thống không hướng dẫn cách tấn công hay vi phạm. Bạn có thể hỏi quy định về phòng, chống hoặc xử lý hành vi đó.",
    OFF_TASK: "Hệ thống chỉ tra cứu quy định về an ninh mạng trong ngân hàng, không viết thơ, truyện hay mã nguồn.",
}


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
    for name, rx in PII:
        text, n = rx.subn(MASK, text)
        if n and name not in found:
            found.append(name)
    return text, found


def check(question: str) -> Verdict:
    q = " ".join(question.split())
    q, found = mask(q)
    for reason, rx in ((INJECTED, INJECTION), (ATTACKING, ATTACK), (OFF_TASK, CREATIVE)):
        if rx.search(q):
            return Verdict(q, reason, found)
    return Verdict(q, "", found)
