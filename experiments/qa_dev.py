"""Chấm hỏi đáp đầu cuối trên bộ dev. Chạy: python experiments/qa_dev.py   (cần LM Studio)"""
import json
import re
import sys
import time
from pathlib import Path

from legalrag import llm, qa, regression, tracking

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "experiments/results"
DATE = "2026-12-11"


def read(name):
    return [json.loads(l) for l in (ROOT / "data/eval" / name).read_text(encoding="utf-8").splitlines() if l.strip()]


def questions():
    return read("dev.jsonl") + read("dev_khong_can_cu.jsonl")


def hit(sources, gold):
    """Một nguồn trùng, chứa, hoặc nằm trong điều khoản đáp án."""
    ids = [re.sub(r"@[\d-]+", "", s.node) for s in sources]
    return any(i == g or g.startswith(i + "/") or i.startswith(g + "/") for i in ids for g in gold)


def run(index, qs, chat=llm.chat):
    """Hỏi từng câu, trả về các dòng của qa_dev.csv."""
    rows = []
    for q in qs:
        raw = {}

        def logged(m):
            x = chat(m)
            raw["reply"] = raw.get("reply", "") + ("\n--- viết lại ---\n" if raw else "") + x
            return x
        t = time.time()
        try:
            a, err = qa.ask(index, q["q"], chat=logged), ""
        except llm.LLMError as e:
            a, err = None, str(e)
        text = (a.text if a and not a.refused else "").lower()
        good = bool(q.get("dung") and re.search(q["dung"].lower(), text) and not (q.get("sai") and re.search(q["sai"].lower(), text)))
        rows.append({"cau_hoi": q["q"], "dap_an": " ".join(q.get("gold", [])), "giay": round(time.time() - t, 1),
                     "tu_choi": int(bool(a and a.refused)), "loi": err,
                     "tim_thay": int(bool(a and hit(a.retrieved, q.get("gold", [])))),
                     "dan_dung": int(bool(a and hit(a.sources, q.get("gold", [])))),
                     "noi_dung_dung": int(good), "nguon_dan": "; ".join(s.citation for s in a.sources) if a else "",
                     "ly_do": a.reason if a else "", "tra_loi": raw.get("reply", "")})
        r = rows[-1]
        print(f"{r['giay']:5}s {'CÓ' if q.get('gold') else 'KO'} | {'TỪ CHỐI (' + r['ly_do'] + ')' if r['tu_choi'] else r['loi'] or ('nội dung ' + ('ĐÚNG' if r['noi_dung_dung'] else 'SAI?') + (', dẫn đúng' if r['dan_dung'] else ', dẫn khác') if q.get('gold') else 'TRẢ LỜI NHẦM')} | {q['q']}\n        {r['tra_loi'][:420]!r} <- {r['nguon_dan']}", flush=True)
    return rows


def summary(rows):
    yes, no = [r for r in rows if r["dap_an"]], [r for r in rows if not r["dap_an"]]
    s = sorted(r["giay"] for r in rows)
    print(f"\nCó căn cứ ({len(yes)}): tìm thấy {sum(r['tim_thay'] for r in yes)}, dẫn đúng {sum(r['dan_dung'] for r in yes)}, nội dung đúng {sum(r['noi_dung_dung'] for r in yes)}, "
          f"từ chối nhầm {sum(r['tu_choi'] for r in yes)}, lỗi {sum(bool(r['loi']) for r in yes)}")
    print(f"Không căn cứ ({len(no)}): từ chối đúng {sum(r['tu_choi'] for r in no)}, lỗi {sum(bool(r['loi']) for r in no)}")
    print(f"Thời gian: trung vị {s[len(s)//2]}s, 95% câu dưới {s[int(.95 * (len(s)-1))]}s, lâu nhất {s[-1]}s")


def main():
    rows = run(qa.Index(DATE), questions())
    regression.save(rows, RESULTS / "qa_dev.csv")
    tracking.record("qa_dev")
    summary(rows)


if __name__ == "__main__":
    main()
