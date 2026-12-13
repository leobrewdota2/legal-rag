"""Ghi kết quả thí nghiệm vào MLflow, đọc từ file CSV trong experiments/results.

Mỗi thí nghiệm vẫn ghi CSV như cũ (CSV được đưa lên Git); MLflow chỉ là nơi xem và so sánh các lần chạy trên máy này.
Cùng một hàm dùng cho cả lần chạy mới và nạp lại kết quả cũ, nên hai nguồn không lệch nhau.
Một file CSV đã ghi rồi (cùng nội dung) thì không ghi lại: chạy nạp lại bao nhiêu lần cũng không sinh lần chạy trùng.

Xem: mlflow ui --backend-store-uri sqlite:///mlflow.db   rồi mở http://127.0.0.1:5000
MLflow là thư viện tùy chọn (pip install -e ".[mlflow]"); thiếu thì thí nghiệm vẫn chạy, chỉ không ghi vào MLflow.
"""
import csv
import hashlib
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "experiments/results"
URI = f"sqlite:///{(ROOT / 'mlflow.db').as_posix()}"
ARTIFACTS = ROOT / "mlruns"

# tên file CSV -> (tên thí nghiệm trong MLflow, mô tả)
EXPERIMENTS = {
    "tn1_chunking": ("TN1 cách cắt đoạn", "Recall@5, recall trong 600 token, MRR@10 trên 40 câu dev"),
    "tn2_embedding": ("TN2 embedding và tìm kiếm kết hợp", "BM25, bi-encoder và RRF trên 40 câu dev"),
    "tn3_retrieval": ("TN3 cách truy hồi", "Tỉ lệ câu tìm đủ điều khoản trong 600 và 1800 token"),
    "tn4_qwen": ("TN4 cách dùng Qwen3.5-2B", "40 câu có căn cứ, 15 câu không có căn cứ"),
    "qa_dev": ("Hỏi đáp đầu cuối", "qa_dev.py trên bộ dev"),
    "qa_dev_v1": ("Hỏi đáp đầu cuối", "Bản 2: bắt buộc trích nguyên văn"),
}


def _read(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _key(name: str) -> str:
    """Tên chỉ số MLflow chấp nhận: không có '@'."""
    return re.sub(r"[^\w\-. /]", "_", name)


def _number(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _table(rows, key) -> list[tuple[str, dict]]:
    """CSV mỗi dòng một cấu hình: (tên cấu hình, {chỉ số: giá trị})."""
    out = []
    for r in rows:
        metrics = {_key(k): _number(v) for k, v in r.items() if k != key and _number(v) is not None}
        out.append((r[key], metrics))
    return out


def _tn3(rows) -> list[tuple[str, dict]]:
    """CSV từng câu -> mỗi cách truy hồi một lần chạy, chỉ số = tỉ lệ câu tìm đủ, theo bộ câu và ngân sách token."""
    methods = {}
    for col in rows[0]:
        if "@" in col:
            m, budget = col.split("@")
            methods.setdefault(m, []).append((col, budget))
    out = []
    for m, cols in methods.items():
        metrics = {}
        for bo in sorted({r["bo"] for r in rows}):
            rs = [r for r in rows if r["bo"] == bo]
            for col, budget in cols:
                metrics[f"{bo}_{budget}"] = sum(float(r[col]) for r in rs) / len(rs)
        out.append((m, metrics))
    return out


def _qa(rows) -> dict:
    """Tổng hợp qa_dev.csv giống phần in cuối của experiments/qa_dev.py."""
    yes = [r for r in rows if r["dap_an"]]
    no = [r for r in rows if not r["dap_an"]]
    flag = lambda r, k: r[k] not in ("", "0", "False")
    count = lambda rs, k: sum(flag(r, k) for r in rs)
    s = sorted(float(r["giay"]) for r in rows if r["giay"])
    out = {"co_can_cu": len(yes), "khong_can_cu": len(no), "loi": sum(bool(r["loi"]) for r in rows)}
    # bản cũ (qa_dev_v1.csv) chưa có cột noi_dung_dung: cột nào thiếu thì không ghi, không ghi 0
    for name, col, rs in (("tim_thay", "tim_thay", yes), ("dan_dung", "dan_dung", yes), ("noi_dung_dung", "noi_dung_dung", yes),
                          ("tu_choi_nham", "tu_choi", yes), ("tu_choi_dung", "tu_choi", no)):
        if col in rows[0]:
            out[name] = count(rs, col)
    if s:
        out |= {"giay_trung_vi": s[len(s) // 2], "giay_p95": s[int(.95 * (len(s) - 1))], "giay_max": s[-1]}
    return out


def runs(name: str, folder: Path = RESULTS) -> list[tuple[str, dict]]:
    """Các lần chạy cần ghi cho một file kết quả: [(tên cấu hình, chỉ số)]."""
    rows = _read(folder / f"{name}.csv")
    if not rows:
        return []
    if name == "tn3_retrieval":
        return _tn3(rows)
    if name.startswith("qa_dev"):
        return [(name, _qa(rows))]
    return _table(rows, next(iter(rows[0])))


def _commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                              timeout=10).stdout.strip()
    except OSError:
        return ""


def record(name: str, folder: Path = RESULTS, uri: str = URI, artifacts: Path = ARTIFACTS) -> int:
    """Ghi file experiments/results/<name>.csv vào MLflow. Trả về số lần chạy mới đã ghi (0 nếu đã ghi rồi)."""
    os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")      # MLflow in thông báo quảng cáo mỗi lần nạp
    try:
        import mlflow
    except ImportError:
        print("(Chưa cài MLflow nên không ghi; kết quả vẫn nằm trong file CSV. Cài: pip install -e \".[mlflow]\")")
        return 0
    path = folder / f"{name}.csv"
    sha = hashlib.sha256(path.read_bytes()).hexdigest()[:16]
    title, note = EXPERIMENTS.get(name, (name, ""))
    mlflow.set_tracking_uri(uri)
    exp = mlflow.get_experiment_by_name(title)
    exp_id = exp.experiment_id if exp else mlflow.create_experiment(title, artifact_location=artifacts.resolve().as_uri(),
                                                                     tags={"mlflow.note.content": note})
    if mlflow.search_runs([exp_id], filter_string=f"tags.csv_sha = '{sha}'", output_format="list"):
        return 0
    extra = [p for p in (path, folder / f"{name}_tung_cau.csv") if p.exists()]
    commit, n = _commit(), 0
    for config, metrics in runs(name, folder):
        with mlflow.start_run(experiment_id=exp_id, run_name=config):
            mlflow.set_tags({"csv": path.name, "csv_sha": sha, "git_commit": commit})
            mlflow.log_params({"file": name, "cau_hinh": config})
            mlflow.log_metrics(metrics)
            for p in extra:
                mlflow.log_artifact(str(p))
        n += 1
    return n
