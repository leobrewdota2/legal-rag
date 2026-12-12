# Trang web tra cứu luật. LM Studio chạy ở máy chủ, không nằm trong ảnh này.
#   docker compose up --build      rồi mở http://127.0.0.1:8000
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app

# torch bản CPU trước, để sentence-transformers không kéo bản CUDA vài GB
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu

COPY pyproject.toml ./
COPY src ./src
# Cài kiểu editable: mã tìm config/ và data/ theo đường dẫn tính từ src/
RUN pip install -e .

COPY config ./config
COPY data/raw ./data/raw

RUN useradd --create-home legalrag && mkdir -p models && chown legalrag models
USER legalrag

EXPOSE 8000
# Mặc định chỉ tìm theo từ khóa: mô hình embedding (models/) không nằm trong ảnh. Xem docker-compose.yml để bật.
CMD ["python", "-m", "legalrag.web", "--host", "0.0.0.0", "--no-embedding"]
