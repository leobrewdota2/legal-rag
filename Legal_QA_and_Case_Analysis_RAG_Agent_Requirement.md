### Đề tài: Hệ thống Trợ lý Pháp lý Tự động Tra cứu và Tóm tắt Văn bản Luật (Legal QA & Case Analysis RAG Agent)

- **Nhóm dữ liệu chính:** Văn bản quy phạm pháp luật, Luật doanh nghiệp, Bộ luật lao động, Bản án tiền lệ (PDF, TXT cấu trúc điều/khoản/điểm).

- **Mô hình xử lý thông minh (CLO1):** So sánh các kỹ thuật Chunking chuyên biệt cho văn bản pháp lý (Hierarchy-aware Chunking), các mô hình Embedding tiếng Việt (Vietnamese-bi-encoder, PhoBERT) và LLMs (Fine-tuned Vistral/BK-LM, Llama-3-70B via API, Gemini Pro). So sánh RAG thông thường vs Parent-Document Retriever.

- **Kiến trúc & Quy trình phát triển (CLO2):**

  - Quy trình: **LLMOps / DevOps**.

  - Cấu trúc hóa dữ liệu văn bản luật phức tạp bằng Knowledge Graph (Neo4j) kết hợp Vector Search (GraphRAG).

  - Xây dựng bộ lọc chống ảo giác (Hallucination Guardrails) sử dụng NeMo Guardrails / Llama Guard để từ chối trả lời nếu thiếu căn cứ pháp lý.

  - Đóng gói hệ thống dưới dạng Docker Container, triển khai CI/CD pipeline tự động hóa kiểm thử hồi quy (Regression Test for Prompts).

  - Xây dựng giao diện Web cho phép tìm kiếm theo điều luật và xem bản so sánh đối chiếu.

- **Sản phẩm bàn giao:** Web Portal tra cứu & hỏi đáp pháp lý có trích dẫn điều khoản chính xác 100%, Hệ thống Guardrails lọc thông tin sai lệch, Báo cáo kiến trúc GraphRAG.
