import pytest

from legalrag import qa
from legalrag.qa import Source, parse


@pytest.fixture(scope="module")
def index():
    return qa.Index("2026-12-11", use_embedding=False)


SRC = [Source("a", "Khoản 1 Điều 5 Luật A", "x", "Điều 5. Mã OTP có hiệu lực tối đa 05 phút."),
       Source("b", "Khoản 2 Điều 7 Luật A", "y", "Điều 7. Tổ chức phải báo cáo Ngân hàng Nhà nước trong 72 giờ.")]


def mau(n, quote, answer):
    return f'TRÍCH [{n}]: "{quote}"\nTRẢ LỜI: {answer}'


def test_nhan_cau_tra_loi_co_trich_that():
    text, used, why = parse(mau(2, "phải báo cáo Ngân hàng Nhà nước trong 72 giờ", "Báo cáo trong 72 giờ."), SRC)
    assert (text, [s.node for s in used], why) == ("Báo cáo trong 72 giờ. [1]", ["b"], "")
    assert not parse(mau(1, "hiệu lực tối đa 05 phút", "Tối đa 5 phút."), SRC)[2]


def test_nhan_mau_viet_lien_dong_va_nhieu_trich():
    one = 'TRÍCH [1]: "Mã OTP có hiệu lực tối đa 05 phút."'
    two = 'TRÍCH [2]: "phải báo cáo Ngân hàng Nhà nước trong 72 giờ"'
    assert parse(f"{one} TRẢ LỜI: 5 phút.", SRC)[0] == "5 phút. [1]"
    assert not parse(f"{two}.\nTRẢ LỜI: 72 giờ.", SRC)[2]
    text, used, _ = parse(f"{one}\n{two}\n**TRẢ LỜI:** 5 phút và 72 giờ.", SRC)
    assert text == "5 phút và 72 giờ. [1][2]" and [s.node for s in used] == ["a", "b"]


@pytest.mark.parametrize("reply", [
    "Không dẫn nguồn.",
    mau(3, "phải báo cáo Ngân hàng Nhà nước", "Nguồn không có."),
    mau(1, "phải báo cáo Ngân hàng Nhà nước trong 72 giờ", "Trích nhầm nguồn."),
    mau(1, "mã OTP không bị giới hạn thời gian sử dụng", "Câu trích bịa."),
    mau(1, "Mã OTP có hiệu lực tối đa 05 phút", "Tối đa 10 phút."),
    mau(2, "Tổ chức phải báo cáo Ngân hàng Nhà nước trong 72 giờ", "Báo cáo Bộ Tài chính."),
    mau(2, "Tổ chức phải báo cáo Ngân hàng Nhà nước trong 72 giờ", "Theo Điều 99."),
    mau(1, "Mã OTP có hiệu lực tối đa 05 phút", "Cấp độ 6 là 5 phút."),
    'TRÍCH [1]: "Mã OTP có hiệu lực tối đa 05 phút" TRÍCH [2]: "câu này hoàn toàn bịa ra" TRẢ LỜI: 5 phút.',
    'TRÍCH [1]: "Mã OTP có hiệu lực tối đa 05 phút" TRÍCH [2] thiếu ngoặc TRẢ LỜI: 5 phút.',
    qa.REFUSAL,
])
def test_tu_choi_khi_khong_kiem_chung_duoc(reply):
    text, used, why = parse(reply, SRC)
    assert text == qa.REFUSAL and not used and why


def test_cho_model_sua_mot_lan(index):
    replies = iter(["sai mẫu", "Không tìm thấy căn cứ"])
    a = qa.ask(index, "OTP", chat=lambda m: next(replies))
    assert a.refused and a.reason == qa.NO_BASIS


def test_hoi_dap_tra_nguyen_van_va_ten_dieu_khoan(index):
    seen = {}

    def fake(messages):
        seen["user"] = messages[1]["content"]
        i = next(i for i, l in enumerate(seen["user"].split("\n\n"), 0) if "72 giờ" in l)
        return mau(i, "biện pháp khắc phục trong thời hạn 72 giờ", "72 giờ.")
    a = qa.ask(index, "Báo cáo nguyên nhân sự cố an ninh mạng trong thời hạn bao nhiêu giờ?", chat=fake)
    assert not a.refused and len(a.retrieved) == qa.TOP_K
    assert any("nd-331-2026/d31" in s.node for s in a.retrieved)
    assert a.sources[0].citation in qa.format_answer(a) and a.sources[0].text.split("\n")[0] in qa.format_answer(a)
    assert "[1] " in seen["user"]


def test_cung_cau_hoi_hai_thoi_diem_khac_nhau():
    q = "Định kỳ bao lâu phải đánh giá an toàn các phiên bản ứng dụng Mobile Banking?"
    new = qa.Index("2026-03-01", use_embedding=False).search(q)
    old = qa.Index("2026-02-28", use_embedding=False).search(q)
    assert any("k1a" in s.node for s in new) and not any("k1a" in s.node for s in old)


def test_nguon_deu_con_hieu_luc_va_vua_context(index):
    from legalrag.ingest.versions import in_force
    for q in ("cấp độ hệ thống thông tin", "xác nhận giao dịch loại D", "OTP", "mật khẩu"):
        src = index.search(q)
        for s in src:
            doc = s.node.split("/")[0]
            assert in_force(next(n for n in index.docs[doc].nodes if n.id == s.node), index.date)
        assert sum(len(s.context.split()) for s in src) < 1900
