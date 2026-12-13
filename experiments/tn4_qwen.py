"""TN4: ba cách dùng Qwen3.5-2B trên cùng nguồn tìm được. Chạy: python experiments/tn4_qwen.py   (cần LM Studio, khoảng 25 phút)

A. Chỉ ghi số nguồn: model trả lời rồi ghi [n]; code kiểm tra số nguồn, con số, tên cơ quan.
B. Bắt buộc trích nguyên văn, nguồn chỉ có nội dung khoản (bỏ dòng tên văn bản và tên Điều).
C. Bắt buộc trích nguyên văn, nguồn kèm tên văn bản và tên Điều: đúng như hệ thống hiện tại (qa.ask).

Cả ba dùng đúng 5 nguồn của cùng một lần tìm kiếm, nhiệt độ 0, cho viết lại một lần khi không đạt kiểm tra.
Ghi experiments/results/tn4_qwen.csv (tổng hợp) và tn4_qwen_tung_cau.csv (từng câu, kèm câu trả lời thô).
"""
import csv
import re
import sys
import time
from dataclasses import replace
from pathlib import Path

from legalrag import llm, qa, tracking
from legalrag.retrieval.evaluate import compare

sys.path.insert(0, str(Path(__file__).parent))
from qa_dev import DATE, hit, read  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]

SYSTEM_A = f"""Bạn là trợ lý tra cứu pháp luật về an ninh mạng trong ngân hàng Việt Nam. Chỉ dùng thông tin trong NGUỒN.

Trả lời ngắn gọn, không ghi số điều khoản, cuối câu ghi số nguồn làm căn cứ trong ngoặc vuông, ví dụ: Phải báo cáo trong 24 giờ. [2]

Nếu không nguồn nào nói đến điều được hỏi (kể cả khi nguồn chỉ cùng chủ đề), chỉ viết: {qa.REFUSAL}"""
RETRY_A = "Hãy viết lại câu trả lời ngắn, cuối câu ghi số nguồn trong ngoặc vuông, chỉ dùng NGUỒN"
RETRY_QUOTE = "Hãy viết lại đúng mẫu TRÍCH và TRẢ LỜI, chỉ dùng NGUỒN"


def parse_numbers_only(reply: str, sources, question=""):
    """Kiểm tra của cách A: như qa.parse nhưng không có câu trích để đối chiếu."""
    if "không tìm thấy căn cứ" in reply.lower():
        return qa.REFUSAL, [], qa.NO_BASIS
    text = re.split(r"\**TRẢ LỜI\**\s*:\**", reply)[-1].strip()
    refs = [int(n) for g in re.findall(r"\[(\d+(?:\s*,\s*\d+)*)\]", text) for n in re.split(r"\s*,\s*", g)]
    if not refs:
        return qa.REFUSAL, [], "câu trả lời không ghi số nguồn"
    if any(not 1 <= n <= len(sources) for n in refs):
        return qa.REFUSAL, [], "câu trả lời dẫn nguồn không tồn tại"
    used = [sources[n - 1] for n in dict.fromkeys(refs)]
    clean = re.sub(r"\s*\[\d+(?:\s*,\s*\d+)*\]", "", text).strip()
    if not clean:
        return qa.REFUSAL, [], "câu trả lời trống"
    why = qa.unsupported(clean, used, question)
    if why:
        return qa.REFUSAL, [], why
    return clean, used, ""


VARIANTS = {   # tên: (lời nhắc hệ thống, cách kiểm tra, lời yêu cầu viết lại, có bỏ tiêu đề nguồn không)
    "A_chi_so_nguon": (SYSTEM_A, parse_numbers_only, RETRY_A, False),
    "B_trich_khong_tieu_de": (qa.SYSTEM, qa.parse, RETRY_QUOTE, True),
    "C_trich_co_tieu_de": (qa.SYSTEM, qa.parse, RETRY_QUOTE, False),
}


def ask(found, question, variant, chat):
    """Như qa.ask, nhưng nguồn đã tìm sẵn và lời nhắc, cách kiểm tra đổi theo cách dùng."""
    system, check, retry, bare = VARIANTS[variant]
    if bare:
        found = [replace(s, context=s.context.split("\n", 1)[-1]) for s in found]
    prompt = "NGUỒN:\n\n" + "\n\n".join(f"[{i}] {s.context}" for i, s in enumerate(found, 1))
    messages = [{"role": "system", "content": system}, {"role": "user", "content": f"{prompt}\n\nCÂU HỎI: {question}"}]
    reply = chat(messages)
    text, used, reason = check(reply, found, question)
    if reason and reason != qa.NO_BASIS:
        reply = chat(messages + [{"role": "assistant", "content": reply},
                                 {"role": "user", "content": f"Chưa đạt: {reason}. {retry}; nếu nguồn không trả lời được thì viết: {qa.REFUSAL}"}])
        text, used, reason = check(reply, found, question)
    return text, used, reason


def main():
    index = qa.Index(DATE)
    questions = read("dev.jsonl") + read("dev_khong_can_cu.jsonl")
    rows = {v: [] for v in VARIANTS}
    for k, q in enumerate(questions, 1):
        found = index.search(q["q"])                 # cùng một lần tìm cho cả ba cách
        for v in VARIANTS:
            raw = []

            def chat(m):
                raw.append(llm.chat(m))
                return raw[-1]
            t = time.time()
            for attempt in (1, 2):                   # LM Studio đôi khi báo "terminated": thử lại một lần
                raw.clear()
                try:
                    (text, used, reason), err = ask(found, q["q"], v, chat), ""
                    break
                except llm.LLMError as e:
                    (text, used, reason), err = (qa.REFUSAL, [], "lỗi mô hình"), str(e)
            refused = bool(reason)
            good = bool(q.get("dung") and not refused and re.search(q["dung"].lower(), text.lower())
                        and not (q.get("sai") and re.search(q["sai"].lower(), text.lower())))
            rows[v].append({"cau_hoi": q["q"], "co_can_cu": int(bool(q.get("gold"))), "giay": round(time.time() - t, 1),
                            "tu_choi": int(refused), "loi": err, "dan_dung": int(not refused and hit(used, q.get("gold", []))),
                            "noi_dung_dung": int(good), "viet_lai": int(len(raw) > 1), "ly_do": reason,
                            "nguon_dan": "; ".join(s.citation for s in used), "tra_loi": "\n--- viết lại ---\n".join(raw)})
            r = rows[v][-1]
            print(f"{k:2} {v[:1]} {r['giay']:5}s {'TỪ CHỐI ' + reason if refused else ('đúng' if good else 'sai?') if q.get('gold') else 'TRẢ LỜI NHẦM'}"
                  f" | {q['q'][:70]}", flush=True)
    summary = []
    for v, rs in rows.items():
        yes, no = [r for r in rs if r["co_can_cu"]], [r for r in rs if not r["co_can_cu"]]
        s = sorted(r["giay"] for r in rs)
        summary.append({"cach": v, "noi_dung_dung": sum(r["noi_dung_dung"] for r in yes), "dan_dung": sum(r["dan_dung"] for r in yes),
                        "tu_choi_nham": sum(r["tu_choi"] for r in yes), "co_can_cu": len(yes),
                        "tu_choi_dung": sum(r["tu_choi"] for r in no), "khong_can_cu": len(no),
                        "viet_lai": sum(r["viet_lai"] for r in rs), "loi": sum(bool(r["loi"]) for r in rs),
                        "giay_p95": s[int(.95 * (len(s) - 1))], "giay_max": s[-1]})
    out = ROOT / "experiments/results"
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "tn4_qwen.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, summary[0])
        w.writeheader()
        w.writerows(summary)
    with open(out / "tn4_qwen_tung_cau.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, ["cach", *rows["A_chi_so_nguon"][0]])
        w.writeheader()
        w.writerows({"cach": v, **r} for v, rs in rows.items() for r in rs)
    tracking.record("tn4_qwen")
    print()
    for s in summary:
        print(f"{s['cach']}: nội dung đúng {s['noi_dung_dung']}/{s['co_can_cu']}, dẫn đúng {s['dan_dung']}, từ chối nhầm {s['tu_choi_nham']}, "
              f"từ chối đúng {s['tu_choi_dung']}/{s['khong_can_cu']}, viết lại {s['viet_lai']}, lỗi {s['loi']}, "
              f"95% câu trong {s['giay_p95']}s (lâu nhất {s['giay_max']}s)")
    yes = {v: [r for r in rs if r["co_can_cu"]] for v, rs in rows.items()}
    no = {v: [r for r in rs if not r["co_can_cu"]] for v, rs in rows.items()}
    for other in ("A_chi_so_nguon", "B_trich_khong_tieu_de"):
        for metric, group in (("noi_dung_dung", yes), ("dan_dung", yes), ("tu_choi", yes), ("tu_choi", no)):
            x, lo, hi = compare(group["C_trich_co_tieu_de"], group[other], metric)
            label = metric + (" (câu có căn cứ)" if group is yes else " (câu không căn cứ)")
            print(f"C - {other[:1]} {label}: {x:+.3f} (khoảng tin cậy 95%: {lo:+.3f} đến {hi:+.3f})")


if __name__ == "__main__":
    main()
