"""Kiểm tra LM Studio: gọi model bằng điều luật thật, đo thời gian. Chạy: python tools/check_llm.py"""
import json
import sys
import time
import urllib.request
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from legalrag.ingest.__main__ import load            # noqa: E402
from legalrag.ingest.versions import render         # noqa: E402

CFG = json.loads((ROOT / "config/llm.json").read_text(encoding="utf-8"))
SYSTEM = ("Bạn là trợ lý pháp lý. Chỉ trả lời dựa trên CĂN CỨ được cung cấp, ngắn gọn, bằng tiếng Việt, "
          "ghi rõ điểm, khoản, Điều và tên văn bản. Nếu CĂN CỨ không có thông tin thì trả lời đúng một câu: "
          "\"Không tìm thấy căn cứ.\"")
# (văn bản, điều, câu hỏi, chuỗi phải có trong câu trả lời)
CASES = [
    ("nd-331-2026", "d31", "Phải báo cáo nguyên nhân và biện pháp khắc phục sự cố trong bao lâu?", "72"),
    ("tt-50-2024", "d2", "Khách hàng tổ chức mới được hiểu là tổ chức thành lập trong vòng bao nhiêu tháng?", "12"),
    ("tt-50-2024", "d11", "Mã OTP gửi qua SMS có hiệu lực tối đa bao lâu?", "05 phút"),
    ("tt-50-2024", "d2", "Mức phạt tiền khi làm lộ dữ liệu khách hàng là bao nhiêu?", "Không tìm thấy căn cứ"),
]


def chat(messages):
    body = {"model": CFG["model"], "messages": messages, "temperature": CFG["temperature"],
            "max_tokens": CFG["max_tokens"], "stream": True, "stream_options": {"include_usage": True},
            **CFG.get("extra_body", {})}
    req = urllib.request.Request(CFG["base_url"] + "/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    t0, first, text, think, usage, finish = time.time(), None, "", "", {}, None
    with urllib.request.urlopen(req, timeout=CFG["timeout_seconds"]) as r:
        for raw in r:
            line = raw.decode("utf-8").strip()
            if not line.startswith("data: ") or line == "data: [DONE]":
                continue
            d = json.loads(line[6:])
            if "error" in d:
                raise RuntimeError(d["error"])
            usage = d.get("usage") or usage
            for c in d.get("choices", []):
                finish = c.get("finish_reason") or finish
                delta = c.get("delta", {})
                if delta.get("content") or delta.get("reasoning_content"):
                    first = first or time.time()
                text += delta.get("content") or ""
                think += delta.get("reasoning_content") or ""
    return text.strip(), think, usage, (first or time.time()) - t0, time.time() - t0, finish


def main():
    docs = load()[1]
    ok = 0
    for doc, dieu, q, want in CASES:
        law = render(docs[doc].nodes, f"{doc}/{dieu}", "2026-12-11")
        text, think, usage, first, total, finish = chat([
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"CĂN CỨ:\n{law}\n\nCÂU HỎI: {q}"}])
        good = want.lower() in text.lower()
        ok += good
        print(f"[{'ĐẠT' if good else 'SAI'}] {doc}/{dieu} | vào {usage.get('prompt_tokens')} token, ra {usage.get('completion_tokens')} | "
              f"chữ đầu {first:.1f}s, tổng {total:.1f}s | suy nghĩ {len(think)} ký tự | dừng: {finish}\n  H: {q}\n  Đ: {text[:500]}\n")
    print(f"Đạt {ok}/{len(CASES)}")
    sys.exit(ok != len(CASES))


if __name__ == "__main__":
    main()
