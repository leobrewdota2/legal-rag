import numpy as np

from legalrag.retrieval.bm25 import BM25, rank, rrf


def test_bm25_xep_doan_chua_tu_khoa_len_dau():
    bm = BM25(["Trẻ em dùng mạng xã hội.", "Mã OTP qua SMS có hiệu lực 05 phút.", "Báo cáo sự cố trong 72 giờ."])
    assert rank(bm.scores("OTP SMS bao lâu"))[0] == 1
    assert rank(bm.scores("sự cố 72 giờ"))[0] == 2
    assert not bm.scores("xyzkhôngcó").any()


def test_rrf_uu_tien_doan_duoc_ca_hai_xep_cao():
    assert rrf([np.array([0, 1, 2]), np.array([2, 1, 0]), np.array([1, 0, 2])])[0] == 1
