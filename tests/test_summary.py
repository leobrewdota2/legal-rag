import re

import pytest

from legalrag import summary
from legalrag.ingest import versions
from legalrag.ingest.__main__ import load

D = "2026-12-12"


@pytest.fixture(scope="module")
def data():
    return load()


def blocks(messages):
    """[(số mục, nguyên văn đưa cho model)] trong lời gọi tóm tắt."""
    body = messages[1]["content"].split("NGUỒN:\n\n", 1)[1].rsplit("\n\nTóm tắt mỗi mục", 1)[0]
    return [(int(n), t) for n, t in re.findall(r"^\[(\d+)\] (.+?)(?=\n\n\[\d+\] |\Z)", body, re.S | re.M)]


def echo(messages):
    """Model giả: mỗi mục một dòng, chép 12 từ đầu của chính mục đó."""
    out = []
    for n, t in blocks(messages):
        t = "\n".join(l for l in t.split("\n") if not l.startswith("("))
        t = re.sub(r"^(Điều [^\n]*\n)?\d+[a-zđ]?\.\s*", "", t)      # bỏ số thứ tự để câu chỉ khớp nội dung
        out.append(f"[{n}] " + " ".join(t.split()[:12]))
    return "\n".join(out)


def test_tom_tat_dieu_moi_khoan_mot_cau(data):
    cfg, docs = data
    s = summary.article(cfg, docs, "luat-116-2025/d19", D, chat=echo)
    khoan = [n for n in docs["luat-116-2025"].nodes if n.parent == "luat-116-2025/d19" and versions.in_force(n, D)]
    assert [i.node for i in s.items] == [n.id for n in khoan] and len(khoan) == 6
    assert all(i.ai and not i.reason for i in s.items)
    assert s.items[2].citation == "Khoản 3 Điều 19 Luật An ninh mạng 2025"


def test_bo_cau_co_so_khong_co_trong_khoan(data):
    cfg, docs = data
    s = summary.article(cfg, docs, "luat-116-2025/d19", D,
                        chat=lambda m: "\n".join(f"[{n}] Phải báo cho cơ quan chức năng trong 99 giờ" for n, _ in blocks(m)))
    assert all(not i.ai and "99" in i.reason and i.lead for i in s.items)


def test_bo_cau_bi_danh_lech_so_muc(data):
    cfg, docs = data

    def swap(messages):
        lines = echo(messages).split("\n")
        lines[0], lines[1] = "[1]" + lines[1][3:], "[2]" + lines[0][3:]
        return "\n".join(lines)
    s = summary.article(cfg, docs, "luat-116-2025/d19", D, chat=swap)
    assert "hơn mục của nó" in s.items[0].reason and "hơn mục của nó" in s.items[1].reason
    assert s.items[2].ai


def test_model_bo_sot_muc(data):
    cfg, docs = data
    s = summary.article(cfg, docs, "luat-116-2025/d19", D, chat=lambda m: echo(m).split("\n", 1)[1])
    assert s.items[0].reason == "model không viết câu cho mục này" and s.items[0].lead and s.items[1].ai


def test_dieu_dai_chia_nhieu_lan_goi_vua_context(data):
    cfg, docs = data
    calls = []
    s = summary.article(cfg, docs, "tt-50-2024/d11", D, chat=lambda m: calls.append(m) or echo(m))    # 2525 từ
    assert len(calls) >= 2 and all(len(m[1]["content"].split()) < 1300 for m in calls)
    assert len(s.items) == sum(len(blocks(m)) for m in calls)


@pytest.mark.parametrize("node, date", [
    ("tt-77-2025/d1", D),            # văn bản sửa đổi: tóm tắt văn bản gốc
    ("luat-24-2018/d1", D),          # hết hiệu lực
    ("tt-50-2024/d99", D),
])
def test_tu_choi_dieu_khong_hop_le(data, node, date):
    cfg, docs = data
    with pytest.raises(ValueError):
        summary.article(cfg, docs, node, date, chat=echo)


def test_tu_choi_bieu_mau(data):
    cfg, docs = data
    form = next(n for n in docs["nd-331-2026"].nodes if n.type == "phu_luc" and not n.normative)
    with pytest.raises(ValueError, match="biểu mẫu"):
        summary.article(cfg, docs, form.id, D, chat=echo)


def test_muc_luc_du_dieu(data):
    cfg, docs = data
    parts = summary.outline(cfg, docs, "luat-116-2025", D)
    assert sum(a["label"].startswith("Điều") for p in parts for a in p["articles"]) == cfg["luat-116-2025"]["articles"]
    assert parts[0]["title"].startswith("Chương I.")


def test_tong_quan_van_ban(data):
    cfg, docs = data
    s = summary.document(cfg, docs, "tt-50-2024", D, chat=lambda m: "Thông tư quy định an toàn, bảo mật cho dịch vụ Online Banking.")
    assert s.overview and not s.reason
    s = summary.document(cfg, docs, "tt-50-2024", D, chat=lambda m: "Thông tư có 99 điều về Online Banking.")
    assert not s.overview and "99" in s.reason
    with pytest.raises(ValueError):
        summary.document(cfg, docs, "tt-77-2025", D, chat=echo)
    with pytest.raises(ValueError):
        summary.document(cfg, docs, "luat-24-2018", D, chat=echo)
