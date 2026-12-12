"""Gọi LM Studio qua API chuẩn OpenAI. Cấu hình ở config/llm.json.

Biến môi trường LEGALRAG_LLM_URL thay base_url, dùng khi chạy trong Docker (LM Studio nằm ở máy chủ).
"""
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

CFG = json.loads((Path(__file__).resolve().parents[2] / "config/llm.json").read_text(encoding="utf-8"))
CFG["base_url"] = os.environ.get("LEGALRAG_LLM_URL", CFG["base_url"]).rstrip("/")


class LLMError(RuntimeError):
    pass


def chat(messages) -> str:
    body = {"model": CFG["model"], "messages": messages, "temperature": CFG["temperature"],
            "max_tokens": CFG["max_tokens"], **CFG.get("extra_body", {})}
    req = urllib.request.Request(CFG["base_url"] + "/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=CFG["timeout_seconds"]) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        raise LLMError(f"LM Studio báo lỗi {e.code}: {e.read().decode('utf-8', 'replace')[:300]}") from e
    except OSError as e:
        raise LLMError(f"Không gọi được LM Studio tại {CFG['base_url']}: {e}") from e
    choice = data["choices"][0]
    text = (choice["message"].get("content") or "").strip()
    if not text:
        raise LLMError(f"Model trả lời trống (lý do dừng: {choice.get('finish_reason')})")
    if choice.get("finish_reason") == "length":
        raise LLMError("Câu trả lời bị cắt vì vượt max_tokens")
    return text
