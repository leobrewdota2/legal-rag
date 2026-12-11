"""Hỏi đáp trên dòng lệnh: python -m legalrag.ask "câu hỏi" [--date 2026-12-11] [--no-embedding]"""
import argparse
import datetime
import sys
import time


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("question")
    p.add_argument("--date", default=datetime.date.today().isoformat(), type=lambda s: datetime.date.fromisoformat(s).isoformat(),
                   help="ngày áp dụng luật, dạng YYYY-MM-DD")
    p.add_argument("--no-embedding", action="store_true", help="chỉ tìm theo từ khóa, khi máy thiếu bộ nhớ")
    a = p.parse_args()
    from . import llm, qa
    index = qa.Index(a.date, use_embedding=not a.no_embedding)
    t = time.time()
    try:
        print(qa.format_answer(qa.ask(index, a.question)))
    except llm.LLMError as e:
        sys.exit(f"LỖI: {e}")
    print(f"\n({time.time() - t:.1f} giây)")


if __name__ == "__main__":
    main()
