import shutil

import pytest

from legalrag import tracking

mlflow = pytest.importorskip("mlflow")


@pytest.fixture
def store(tmp_path):
    """Kho MLflow riêng trong thư mục tạm, chép kết quả thật của dự án vào."""
    folder = tmp_path / "results"
    shutil.copytree(tracking.RESULTS, folder)
    return folder, f"sqlite:///{(tmp_path / 'mlflow.db').as_posix()}", tmp_path / "mlruns"


def metrics(uri, title):
    mlflow.set_tracking_uri(uri)
    exp = mlflow.get_experiment_by_name(title)
    return {r.info.run_name: r.data.metrics for r in mlflow.search_runs([exp.experiment_id], output_format="list")}


def test_ghi_dung_so_trong_csv_va_khong_ghi_trung(store):
    folder, uri, art = store
    assert tracking.record("tn1_chunking", folder, uri, art) == 4
    assert tracking.record("tn1_chunking", folder, uri, art) == 0          # cùng nội dung: bỏ qua
    m = metrics(uri, "TN1 cách cắt đoạn")
    assert set(m) == {"co_dinh", "de_quy", "cau_truc", "cau_truc_gop"}
    assert m["cau_truc"]["recall_5"] == 0.7 and "recall_600token" in m["cau_truc"]     # '@' đã đổi thành '_'


def test_csv_doi_thi_ghi_lan_chay_moi(store):
    folder, uri, art = store
    tracking.record("tn1_chunking", folder, uri, art)
    path = folder / "tn1_chunking.csv"
    path.write_text(path.read_text(encoding="utf-8-sig").replace("0.825", "0.85"), encoding="utf-8-sig")
    assert tracking.record("tn1_chunking", folder, uri, art) == 4


def test_tn3_tinh_ti_le_tung_bo_cau(store):
    folder, uri, art = store
    tracking.record("tn3_retrieval", folder, uri, art)
    m = metrics(uri, "TN3 cách truy hồi")
    assert m["rag"]["mot_buoc_600"] == 39 / 40 and m["rag"]["hai_buoc_600"] == 9 / 18      # như experiments/README.md
    assert m["graph_ke"]["hai_buoc_600"] == 15 / 18


def test_hoi_dap_tong_hop_nhu_qa_dev(store):
    folder, uri, art = store
    tracking.record("qa_dev", folder, uri, art)
    tracking.record("qa_dev_v1", folder, uri, art)
    m = metrics(uri, "Hỏi đáp đầu cuối")
    assert m["qa_dev"]["noi_dung_dung"] == 28 and m["qa_dev"]["tu_choi_nham"] == 6 and m["qa_dev"]["tu_choi_dung"] == 14
    assert "noi_dung_dung" not in m["qa_dev_v1"]           # bản cũ không có cột này: không ghi số 0 giả


def test_thieu_mlflow_van_chay(monkeypatch, store):
    import builtins
    real = builtins.__import__
    monkeypatch.setattr(builtins, "__import__", lambda n, *a, **k: (_ for _ in ()).throw(ImportError()) if n == "mlflow" else real(n, *a, **k))
    folder, uri, art = store
    assert tracking.record("tn1_chunking", folder, uri, art) == 0
