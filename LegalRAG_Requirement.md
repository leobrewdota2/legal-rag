# Đề tài: Trợ lý Pháp lý Tra cứu và Phân tích Tình huống về An ninh mạng trong Ngân hàng

*(Legal QA & Case Analysis RAG Agent)*

## 1. Dữ liệu

| Nhóm | Văn bản |
|---|---|
| An ninh mạng | Luật An ninh mạng 116/2025/QH15; Nghị định 331/2026/NĐ-CP |
| Ngân hàng | Thông tư 09/2020/TT-NHNN; Thông tư 50/2024/TT-NHNN, sửa đổi bởi Thông tư 77/2025/TT-NHNN |
| Bản cũ để so sánh | Luật An ninh mạng 24/2018/QH14; Thông tư 50/2024/TT-NHNN trước sửa đổi |
| Tình huống | 15 đến 20 tình huống tuân thủ giả định do nhóm soạn, kèm điều khoản áp dụng |

Văn bản được tách theo Chương, Điều, Khoản, Điểm, Phụ lục và gắn ngày hiệu lực.

## 2. Chức năng

1. **Hỏi đáp** có trích dẫn điều khoản, theo ngày do người dùng chọn.
2. **Tìm theo điều luật** và xem nguyên văn.
3. **So sánh đối chiếu** hai phiên bản của một văn bản.
4. **Tóm tắt** một văn bản hoặc một điều.
5. **Phân tích tình huống:** người dùng mô tả sự việc; hệ thống nêu điều khoản áp dụng, nghĩa vụ và điểm còn thiếu thông tin.

## 3. Mô hình xử lý thông minh (CLO1)

| Thí nghiệm | Phương án so sánh |
|---|---|
| TN1: Chunking | Cố định; đệ quy; theo cấu trúc luật (Hierarchy-aware) |
| TN2: Embedding | vietnamese-bi-encoder; PhoBERT |
| TN3: Truy hồi | RAG thường; Parent-Document Retriever; GraphRAG |
| TN4: cách dùng Qwen3.5-2B | Chỉ ghi số nguồn; bắt buộc trích nguyên văn; thêm ngữ cảnh điều, khoản |

## 4. Kiến trúc và quy trình (CLO2)

- **LLM:** chạy cục bộ bằng LM Studio, gọi qua API chuẩn OpenAI. Mô hình mặc định là [Qwen3.5-2B Q4_K_M](https://huggingface.co/unsloth/Qwen3.5-2B-GGUF) (GGUF, 1,28 GB), tắt chế độ suy nghĩ; đổi mô hình trong `config/llm.json`.
- **GraphRAG:** đồ thị tri thức (điều khoản và dẫn chiếu) dựng trong bộ nhớ Python, không dùng Neo4j vì kho nhỏ và máy ít RAM.
- **Guardrails:** Bộ lọc đầu vào viết bằng mã lệnh, chạy trước khi tìm kiếm: che số CCCD, số tài khoản, số thẻ, số điện thoại, email; chặn câu có lệnh điều khiển AI, câu xin cách tấn công và yêu cầu viết nội dung không phải tra cứu luật. Không dùng NeMo Guardrails vì phải thêm một lần gọi mô hình cho mỗi câu, nhận diện câu hỏi bằng mô hình tiếng Anh và xung đột thư viện. Từ chối khi thiếu căn cứ; dùng mã lệnh kiểm chứng từng trích dẫn.
- **LLMOps:** MLflow, Docker, GitHub Actions; kiểm thử hồi quy prompt trên máy nhóm có LM Studio.
- **Giao diện:** Web Portal dùng FastAPI và trang HTML thuần (không dùng React vì máy hạn chế).

## 5. Tiêu chí nghiệm thu

Đo trên 100 câu hỏi test:

| Chỉ số | Mục tiêu |
|---|---|
| Trích dẫn có thật, còn hiệu lực, khớp nguyên văn | 100% |
| Nội dung trả lời được căn cứ hỗ trợ | ≥ 85% |
| Recall@5 | ≥ 85% |
| Từ chối đúng câu thiếu căn cứ | ≥ 95% |
| Từ chối nhầm câu có căn cứ | ≤ 10% |
| Thời gian trả lời (95% số câu) | ≤ 30 giây |

## 6. Sản phẩm bàn giao

Web Portal, hệ thống guardrails, báo cáo kiến trúc GraphRAG, báo cáo so sánh mô hình, mã nguồn và Docker.
