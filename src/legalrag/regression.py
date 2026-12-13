"""Kiểm thử hồi quy hỏi đáp: so từng câu của lần chạy mới với lần chạy gốc (cùng định dạng qa_dev.csv).

Không cần LM Studio để so; experiments/regression.py chạy Qwen thật rồi gọi compare().
"""
import csv
from dataclasses import dataclass, field
from pathlib import Path

# Tên dễ đọc của từng tiêu chí; tiêu chí nào đúng thì là True
LABELS = {
    "tim_thay": "tìm thấy điều khoản",
    "dan_dung": "dẫn đúng điều khoản",
    "noi_dung_dung": "nội dung đúng",
    "khong_tu_choi": "không từ chối nhầm",
    "tu_choi_dung": "từ chối đúng câu không có căn cứ",
    "khong_loi": "không lỗi",
}


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def outcome(row):
    """Các tiêu chí của một câu. Câu có căn cứ chấm tìm/dẫn/nội dung; câu không căn cứ chấm việc từ chối."""
    if row["dap_an"]:
        r = {k: row[k] == "1" for k in ("tim_thay", "dan_dung", "noi_dung_dung") if k in row}   # bản cũ có thể thiếu cột
        r["khong_tu_choi"] = row["tu_choi"] != "1"
    else:
        r = {"tu_choi_dung": row["tu_choi"] == "1"}
    r["khong_loi"] = not row.get("loi")
    return r


@dataclass
class Change:
    question: str
    worse: list
    better: list
    old: dict
    new: dict


@dataclass
class Report:
    changes: list = field(default_factory=list)     # chỉ những câu có tiêu chí đổi
    answer_changed: int = 0                          # số câu mô hình trả lời khác chữ
    compared: int = 0
    missing: list = field(default_factory=list)      # có trong bản gốc, thiếu ở bản mới
    added: list = field(default_factory=list)        # câu mới chưa có trong bản gốc
    old_totals: dict = field(default_factory=dict)
    new_totals: dict = field(default_factory=dict)
    old_seconds: float = 0.0
    new_seconds: float = 0.0

    @property
    def worse(self):
        return [c for c in self.changes if c.worse]

    @property
    def better(self):
        return [c for c in self.changes if c.better]


def _median(xs):
    xs = sorted(xs)
    return xs[len(xs) // 2] if xs else 0.0


def compare(old_rows, new_rows, partial=False):
    """So hai lần chạy theo câu hỏi. partial=True: bản mới chỉ chạy một phần, câu thiếu không tính."""
    old = {r["cau_hoi"]: r for r in old_rows}
    new = {r["cau_hoi"]: r for r in new_rows}
    rep = Report(added=[q for q in new if q not in old])
    if not partial:
        rep.missing = [q for q in old if q not in new]
    both = [q for q in new if q in old]
    rep.compared = len(both)
    for q in both:
        a, b = outcome(old[q]), outcome(new[q])
        a = {k: v for k, v in a.items() if k in b}
        for k in a:
            rep.old_totals[k] = rep.old_totals.get(k, 0) + a[k]
            rep.new_totals[k] = rep.new_totals.get(k, 0) + b[k]
        worse = [k for k in a if a[k] and not b[k]]
        better = [k for k in a if b[k] and not a[k]]
        if worse or better:
            rep.changes.append(Change(q, worse, better, old[q], new[q]))
        rep.answer_changed += old[q].get("tra_loi", "") != new[q].get("tra_loi", "")
    rep.old_seconds = _median(float(old[q]["giay"]) for q in both)
    rep.new_seconds = _median(float(new[q]["giay"]) for q in both)
    return rep


def format_report(rep):
    out = [f"So {rep.compared} câu: {len(rep.worse)} câu xấu đi, {len(rep.better)} câu tốt lên, "
           f"{rep.answer_changed} câu mô hình trả lời khác chữ."]
    for k, label in LABELS.items():
        if k in rep.old_totals:
            d = rep.new_totals[k] - rep.old_totals[k]
            out.append(f"  {label}: {rep.old_totals[k]} -> {rep.new_totals[k]}" + (f" ({d:+d})" if d else ""))
    out.append(f"  thời gian trung vị: {rep.old_seconds}s -> {rep.new_seconds}s")
    for title, items, attr in (("XẤU ĐI", rep.worse, "worse"), ("TỐT LÊN", rep.better, "better")):
        if items:
            out.append(f"\n{title}:")
            for c in items:
                out.append(f"- {c.question}\n    {', '.join(LABELS[k] for k in getattr(c, attr))}")
                out.append(f"    gốc: {_brief(c.old)}\n    mới: {_brief(c.new)}")
    if rep.missing:
        out.append(f"\nThiếu {len(rep.missing)} câu so với bản gốc (bộ câu hỏi đã đổi?).")
    if rep.added:
        out.append(f"Có {len(rep.added)} câu chưa có trong bản gốc, không so được.")
    return "\n".join(out)


def _brief(row):
    if row.get("loi"):
        return "LỖI " + row["loi"][:120]
    if row["tu_choi"] == "1":
        return "từ chối (" + row.get("ly_do", "") + ")"
    return (row.get("tra_loi", "").split("TRẢ LỜI:")[-1].strip().replace("\n", " ")[:160]
            + " <- " + row.get("nguon_dan", ""))


def save(rows, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, rows[0])
        w.writeheader()
        w.writerows(rows)
