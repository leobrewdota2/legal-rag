"""Nạp mọi kết quả đã có trong experiments/results vào MLflow (mlflow.db ở thư mục dự án).

Dùng khi mới cài MLflow hoặc trên máy khác: không cần chạy lại thí nghiệm. Chạy lại nhiều lần không sinh bản trùng.
Xem: .venv\\Scripts\\mlflow.exe ui --backend-store-uri sqlite:///mlflow.db   rồi mở http://127.0.0.1:5000
"""
import sys

from legalrag import tracking


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    for name in tracking.EXPERIMENTS:
        if (tracking.RESULTS / f"{name}.csv").exists():
            n = tracking.record(name)
            print(f"{name}: {'ghi ' + str(n) + ' lần chạy' if n else 'đã có, bỏ qua'}")
        else:
            print(f"{name}: chưa có file kết quả")


if __name__ == "__main__":
    main()
