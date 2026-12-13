"""Đọc bộ tình huống do nhóm soạn (data/eval/tinh_huong.xlsx) và kiểm tra từng dòng.

Dùng chung cách ghi căn cứ bằng chữ với bộ câu hỏi test (eval_set.to_id).
Chỉ có tình huống có căn cứ: trang Phân tích tình huống luôn liệt kê các khoản gần nhất và không tự kết luận
khoản nào áp dụng, nên tình huống luật không quy định không chấm được ở đây (bộ 100 câu đã có loại đó).
"""
import re

from . import guard
from .eval_set import DEFAULT_DATE, EXAMPLE, MANY, ONE, _date, to_id

SHEET = "Tình huống"
KINDS = (ONE, MANY)
MIN_CHARS, MAX_CHARS = 20, 1500          # trang web nhận 10 đến 1500 ký tự
COLUMNS = {
    "stt": "STT",
    "desc": "Mô tả tình huống",
    "author": "Người soạn",
    "date": "Ngày xảy ra",
    "kind": "Loại",
    "basis": "Điều khoản áp dụng",
    "duties": "Nghĩa vụ chính",
    "clarify": "Thông tin cần làm rõ",
    "checker": "Người tra đáp án",
    "note": "Ghi chú",
}


def read(path) -> list[dict]:
    """Các dòng có mô tả, kèm số dòng Excel để báo lỗi."""
    import openpyxl
    ws = openpyxl.load_workbook(path, data_only=True)[SHEET]
    head = [str(c.value or "").strip() for c in ws[1]]
    missing = [t for t in COLUMNS.values() if t not in head]
    if missing:
        raise ValueError(f"Thiếu cột: {', '.join(missing)}")
    col = {k: head.index(t) for k, t in COLUMNS.items()}
    rows = []
    for i, r in enumerate(ws.iter_rows(min_row=2, values_only=True), 2):
        row = {k: r[j] if j < len(r) else None for k, j in col.items()}
        if str(row["stt"] or "").strip() == EXAMPLE or not str(row["desc"] or "").strip():
            continue
        rows.append({"row": i, **row})
    return rows


def check(rows, cfg, docs) -> tuple[list[dict], list[str]]:
    """(tình huống đã chuẩn hóa, lỗi). Dòng có lỗi thì không đưa vào bộ chấm."""
    out, errors, seen = [], [], {}
    for r in rows:
        bad = []
        desc = " ".join(str(r["desc"]).split())
        if not MIN_CHARS <= len(desc) <= MAX_CHARS:
            bad.append(f"mô tả phải dài {MIN_CHARS} đến {MAX_CHARS} ký tự (đang có {len(desc)})")
        blocked = guard.check(desc).blocked
        if blocked:
            bad.append(f"bộ lọc đầu vào chặn mô tả này ({blocked}); viết lại như người dùng bình thường kể")
        kind = str(r["kind"] or "").strip()
        if kind not in KINDS:
            bad.append(f"cột Loại phải là một trong: {', '.join(KINDS)}")
        try:
            date = _date(r["date"])
        except ValueError as e:
            bad.append(str(e))
            date = DEFAULT_DATE
        parts = [p.strip() for p in re.split(r"[;\n]", str(r["basis"] or "")) if p.strip()]
        gold = []
        for p in parts:
            node, why = to_id(p, cfg, docs, date)
            if why:
                bad.append(why)
            elif node not in gold:
                gold.append(node)
        if not parts:
            bad.append("thiếu điều khoản áp dụng")
        if kind == MANY and len(parts) < 2:
            bad.append("loại nhiều điều khoản cần ít nhất hai điều khoản")
        if not str(r["duties"] or "").strip():
            bad.append("thiếu nghĩa vụ chính")
        if desc.lower() in seen:
            bad.append(f"trùng mô tả ở dòng {seen[desc.lower()]}")
        seen.setdefault(desc.lower(), r["row"])
        if bad:
            errors += [f"Dòng {r['row']}: {b}" for b in bad]
            continue
        out.append({"stt": r["stt"], "desc": desc, "date": date, "kind": kind, "gold": gold, "basis": "; ".join(parts),
                    "duties": str(r["duties"]).strip(), "clarify": str(r["clarify"] or "").strip(),
                    "author": str(r["author"] or "").strip()})
    return out, errors
