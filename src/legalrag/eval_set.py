"""Đọc bộ câu hỏi test do nhóm soạn trong Excel (data/eval/test.xlsx) và kiểm tra từng dòng.

Căn cứ được ghi bằng chữ như người đọc luật vẫn viết ("Khoản 3 Điều 19 Luật 116/2025"); code đổi sang mã điều khoản
và báo lỗi nếu điều khoản không tồn tại, hết hiệu lực vào ngày áp dụng, hoặc chỉ là biểu mẫu.
"""
import datetime
import re

from .ingest import versions

SHEET = "Câu hỏi"
DEFAULT_DATE = "2026-12-12"
EXAMPLE = "VD"                    # dòng ví dụ trong mẫu, không tính
ONE, MANY, NONE = "Một điều khoản", "Nhiều điều khoản", "Không có căn cứ"
KINDS = (ONE, MANY, NONE)
COLUMNS = {                       # khóa -> tiêu đề cột trong Excel
    "stt": "STT",
    "q": "Câu hỏi",
    "author": "Người đặt câu",
    "read_law": "Người đặt đã đọc luật?",
    "kind": "Loại",
    "date": "Ngày áp dụng",
    "basis": "Căn cứ",
    "answer": "Đáp án ngắn",
    "checker": "Người tra đáp án",
    "note": "Ghi chú",
}

_PART = {"phu_luc": r"phụ\s+lục\s+(?:số\s+)?(\d+)", "dieu": r"điều\s+(\d+[a-zđ]?)\b",
         "khoan": r"khoản\s+(\d+[a-zđ]?)\b", "diem": r"điểm\s+([a-zđ])\b"}


def _doc(text: str, cfg) -> str | None:
    """Văn bản được nhắc tới: theo số hiệu (116/2025, 09/2020) hoặc tên đầy đủ trong documents.json."""
    low = text.lower()
    for key, c in cfg.items():
        if c["name"].lower() in low:
            return key
    for num, year in re.findall(r"(\d+)\s*/\s*(\d{4})", text):
        for key, c in cfg.items():
            n, y = c["number"].split("/")[:2]
            if int(n) == int(num) and y == year:
                return key
    return None


def to_id(text: str, cfg, docs, date: str) -> tuple[str, str]:
    """('luat-116-2025/d19/k3', '') hoặc ('', lý do không đọc được)."""
    key = _doc(text, cfg)
    if not key:
        return "", f"không rõ văn bản trong '{text}' (ghi số hiệu, ví dụ Luật 116/2025)"
    low = text.lower()
    got = {k: re.search(p, low) for k, p in _PART.items()}
    if got["phu_luc"]:
        node = f"{key}/pl{int(got['phu_luc'][1]):02d}"
    elif got["dieu"]:
        node = f"{key}/d{got['dieu'][1]}"
        if got["khoan"]:
            node += f"/k{got['khoan'][1]}"
            if got["diem"]:
                node += f"/{got['diem'][1]}"
        elif got["diem"]:
            return "", f"có điểm mà thiếu khoản trong '{text}'"
    else:
        return "", f"thiếu số Điều hoặc Phụ lục trong '{text}'"
    versions_of = [n for n in docs[key].nodes if n.id.split("@")[0] == node]
    if not versions_of:
        return "", f"không có {node} trong kho ('{text}')"
    alive = [n for n in versions_of if versions.in_force(n, date)]
    if not alive:
        return "", f"'{text}' không có hiệu lực ngày {date}"
    if not alive[0].normative:
        return "", f"'{text}' là biểu mẫu, không dùng làm căn cứ"
    if cfg[key].get("amends"):
        return "", f"'{text}' là điều sửa đổi; hãy ghi điều khoản của văn bản được sửa ({cfg[cfg[key]['amends']]['name']})"
    return node, ""


def covered(node_ids, gold) -> set:
    """Các căn cứ của nhóm có nút trùng, chứa, hoặc nằm trong nó (bỏ hậu tố phiên bản @ngày)."""
    ids = [re.sub(r"@[\d-]+", "", n) for n in node_ids]
    return {g for g in gold for i in ids if i == g or g.startswith(i + "/") or i.startswith(g + "/")}


def _date(v) -> str:
    if v in (None, ""):
        return DEFAULT_DATE
    if isinstance(v, datetime.datetime):
        return v.date().isoformat()
    if isinstance(v, datetime.date):
        return v.isoformat()
    s = str(v).strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            pass
    raise ValueError(f"ngày '{s}' không đúng dạng ngày/tháng/năm")


def read(path) -> list[dict]:
    """Các dòng có câu hỏi, kèm số dòng Excel để báo lỗi."""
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
        if str(row["stt"] or "").strip() == EXAMPLE or not str(row["q"] or "").strip():
            continue
        rows.append({"row": i, **row})
    return rows


def check(rows, cfg, docs) -> tuple[list[dict], list[str]]:
    """(câu hỏi đã chuẩn hóa, lỗi). Câu nào có lỗi thì không đưa vào bộ test."""
    out, errors, seen = [], [], {}
    for r in rows:
        bad = []
        q = " ".join(str(r["q"]).split())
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
        if kind == NONE and parts:
            bad.append("câu không có căn cứ thì để trống cột Căn cứ")
        if kind in (ONE, MANY) and not parts:
            bad.append("thiếu căn cứ")
        if kind == MANY and len(parts) < 2:
            bad.append("loại nhiều điều khoản cần ít nhất hai căn cứ")
        if kind in (ONE, MANY) and not str(r["answer"] or "").strip():
            bad.append("thiếu đáp án ngắn")
        if q.lower() in seen:
            bad.append(f"trùng câu hỏi ở dòng {seen[q.lower()]}")
        seen.setdefault(q.lower(), r["row"])
        if bad:
            errors += [f"Dòng {r['row']}: {b}" for b in bad]
            continue
        out.append({"stt": r["stt"], "q": q, "date": date, "kind": kind, "gold": gold,
                    "basis": "; ".join(parts), "answer": str(r["answer"] or "").strip(),
                    "read_law": str(r["read_law"] or "").strip(), "author": str(r["author"] or "").strip()})
    return out, errors
