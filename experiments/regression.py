"""Kiểm thử hồi quy hỏi đáp với Qwen thật trong LM Studio, chạy trên máy (GitHub CI không có mô hình).

Sau mỗi lần sửa prompt, phần kiểm tra trích dẫn hay cách tìm kiếm:
  python experiments/regression.py chay              # hỏi lại bộ dev (~10 phút), so với experiments/results/qa_dev.csv
  python experiments/regression.py chay --so-cau 12  # chạy nhanh 12 câu rải đều trong bộ dev
  python experiments/regression.py so-sanh A.csv B.csv   # chỉ so hai file, không cần LM Studio
  python experiments/regression.py chap-nhan         # lấy lần chạy đầy đủ vừa rồi làm bản gốc mới (ghi MLflow)

Mã thoát 1 nếu có câu xấu đi, để dùng được trong script khác.
Nhiệt độ 0 nên chạy lại cùng mã thường cho cùng câu trả lời; một vài câu vẫn có thể đổi do phần cứng.
"""
import argparse
import shutil
import sys

import qa_dev
from legalrag import llm, qa, regression, tracking

BASE = qa_dev.RESULTS / "qa_dev.csv"
NEW = qa_dev.RESULTS / "hoi_quy.csv"


def spread(qs, n):
    """n câu rải đều, để chạy nhanh vẫn có cả câu có và không có căn cứ."""
    if not n or n >= len(qs):
        return qs
    return [qs[i * len(qs) // n] for i in range(n)]


def chay(a):
    qs = spread(qa_dev.questions(), a.so_cau)
    try:
        llm.chat([{"role": "user", "content": "Chào"}])
    except llm.LLMError as e:
        sys.exit(f"Không gọi được LM Studio: {e}")
    rows = qa_dev.run(qa.Index(qa_dev.DATE), qs)
    regression.save(rows, NEW)
    qa_dev.summary(rows)
    return report(regression.read(a.goc), regression.read(NEW), partial=bool(a.so_cau))


def so_sanh(a):
    return report(regression.read(a.goc), regression.read(a.moi))


def report(old, new, partial=False):
    rep = regression.compare(old, new, partial)
    print("\n" + regression.format_report(rep))
    return 1 if rep.worse else 0


def chap_nhan(a):
    new, old = regression.read(NEW), regression.read(BASE)
    if {r["cau_hoi"] for r in new} != {r["cau_hoi"] for r in old}:
        sys.exit("Lần chạy vừa rồi không đủ bộ câu hỏi (dùng --so-cau?): chạy lại đầy đủ trước khi chấp nhận.")
    shutil.copyfile(NEW, BASE)
    tracking.record("qa_dev")
    print(f"Đã thay {BASE.name}. Ghi số mới vào experiments/README.md rồi commit.")
    return 0


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="lenh", required=True)
    c = sub.add_parser("chay", help="hỏi lại bộ dev bằng Qwen rồi so với bản gốc")
    c.add_argument("--so-cau", type=int, default=0, help="chỉ chạy n câu rải đều")
    c.add_argument("--goc", default=BASE, help="file gốc để so")
    c.set_defaults(fn=chay)
    s = sub.add_parser("so-sanh", help="so hai file kết quả")
    s.add_argument("goc")
    s.add_argument("moi")
    s.set_defaults(fn=so_sanh)
    sub.add_parser("chap-nhan", help="lấy lần chạy vừa rồi làm bản gốc").set_defaults(fn=chap_nhan)
    a = p.parse_args()
    sys.exit(a.fn(a))


if __name__ == "__main__":
    main()
