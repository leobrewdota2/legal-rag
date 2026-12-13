# Tiến độ dự án LegalRAG

Cập nhật: 13/12/2026, sau khi chạy bộ 100 câu. Ai làm xong một việc trong mục 3 thì sửa file này trong cùng commit.

**Đang dừng ở đâu (13/12/2026):** bộ 100 câu **đã chạy xong một lần** (13/12, 22:07). Kết quả ở `experiments/results/qa_test.xlsx` (file chấm) và `qa_test.jsonl`. **Không chạy lại.** Việc tiếp theo là chấm; bộ tình huống mới có mô tả, chưa có đáp án.

### Số liệu tự động của bộ 100 câu (chưa chấm nội dung)

| Chỉ số | Kết quả | Mục tiêu |
|---|---|---|
| Tìm thấy đủ căn cứ trong 5 nguồn (70 câu có căn cứ) | 46/70 (66%) | Recall@5 ≥ 85% |
| Từ chối nhầm câu có căn cứ | 23/70 | |
| Câu trả lời dẫn đúng căn cứ nhóm ghi | 23/45 câu có trả lời | |
| Trích dẫn hợp lệ (trích đúng nguyên văn nguồn) | 45/45 | 100% |
| Từ chối đúng câu không có căn cứ | 20/30 | |
| Lỗi (câu trả lời bị cắt vì quá dài) | 2 (câu 8 và 23, tính là sai) | |
| Thời gian: 95% số câu trong | 34 giây (94/100 câu ≤ 30 giây, lâu nhất 62 giây) | ≤ 30 giây |

Số thấp hơn nhiều so với bộ dev (Recall@5 95%): bộ dev do Claude viết và hệ thống đã được chỉnh trên đó, còn bộ này do nhóm viết độc lập. Đây là số liệu trung thực để đưa vào báo cáo; **không chỉnh hệ thống theo bộ này**.

### Chấm bộ 100 câu (làm tiếp từ đây)

1. Gửi `experiments/results/qa_test.xlsx` cho **hai người chấm độc lập** (đọc trang "Cách chấm" trong file). Có 45 câu cần chấm nội dung (ô nền vàng); các câu còn lại máy đã tính. Người chấm không chấm câu do chính mình đặt, và không xem cột của người kia.
2. Gom hai bản chấm vào một file, điền cột "Thống nhất" ở các câu hai người chấm khác nhau, chép đè vào `experiments/results/qa_test.xlsx`.
3. Chạy `.\.venv\Scripts\python.exe experiments\qa_test.py tong-hop`. Ghi số vào `experiments/README.md`, mục 2 của file này, báo cáo (`tools/report.py`) và hướng dẫn bảo vệ (`tools/guide.py`).

**Bộ tình huống:** `data/eval/tinh_huong.xlsx` có 20 mô tả nhưng chưa điền Loại, Điều khoản áp dụng, Nghĩa vụ chính, người soạn. Điền xong thì chạy `experiments\case_test.py kiem-tra`, rồi `chay` một lần (cần LM Studio và ít nhất 2 GB RAM trống: tắt Zalo, Chrome trước).

Với Claude Code: nói "tổng hợp bộ 100 câu theo TIEN_DO.md" sau khi đã chấm xong.

**Dự án:** trợ lý hỏi đáp luật an ninh mạng ngành ngân hàng. Câu trả lời luôn kèm điều khoản trích nguyên văn. Mô hình Qwen3.5-2B chạy trên máy qua LM Studio.

**Đọc theo thứ tự:** file này → `LegalRAG_Requirement.md` (phạm vi và mục tiêu) → `experiments/README.md` (số liệu đầy đủ) → `CLAUDE.md` (kiến trúc chi tiết, viết cho Claude Code nhưng người cũng đọc được).

## 1. Đã làm được gì

| Phần | Trạng thái | File chính |
|---|---|---|
| Đọc 6 văn bản luật thành cây Chương > Điều > Khoản > Điểm, có ngày hiệu lực và bản sửa đổi | Xong | `src/legalrag/ingest/`, `config/documents.json` |
| Tìm kiếm kết hợp BM25 và embedding tiếng Việt | Xong | `src/legalrag/retrieval/` |
| Đồ thị dẫn chiếu giữa các khoản (GraphRAG) | Xong | `src/legalrag/retrieval/graph.py` |
| Hỏi đáp có trích dẫn, kiểm tra trích dẫn bằng code | Xong, chất lượng chưa đạt mục tiêu | `src/legalrag/qa.py` |
| Bộ lọc đầu vào (che số cá nhân, chặn câu điều khiển AI) | Xong | `src/legalrag/guard.py` |
| Web 4 tab: hỏi đáp, phân tích tình huống, tóm tắt, so sánh hai văn bản bất kỳ trong kho | Xong | `src/legalrag/web.py`, `src/legalrag/static/index.html` |
| Thí nghiệm TN1 đến TN4 | Xong | `experiments/` |
| Docker, CI trên GitHub Actions | Xong, CI xanh | `Dockerfile`, `.github/workflows/ci.yml` |
| MLflow ghi kết quả thí nghiệm | Xong | `src/legalrag/tracking.py` |
| Kiểm thử hồi quy với Qwen thật | Xong, chạy tay | `experiments/regression.py` |
| 176 kiểm thử tự động | Đạt | `tests/` |
| Kế hoạch, WBS, báo cáo, hướng dẫn bảo vệ | Có bản nháp, còn ô trống | 4 file `LegalRAG_*` ở thư mục gốc |

## 2. Số liệu hiện tại (bộ dev, chưa phải số chính thức)

| Chỉ số | Hiện tại | Mục tiêu |
|---|---|---|
| Trích dẫn có thật, khớp nguyên văn | 100% (code kiểm tra) | 100% |
| Recall@5 (tìm đúng điều khoản) | 95% | ≥ 85% |
| Nội dung trả lời đúng | 70% (28/40) | ≥ 85% |
| Từ chối đúng câu không có căn cứ | 93% (14/15) | ≥ 95% |
| Từ chối nhầm câu có căn cứ | 15% (6/40) | ≤ 10% |
| 95% câu trả lời trong | 18 giây | ≤ 30 giây |

Bộ dev 55 câu do Claude viết, chưa ai duyệt, và đã được dùng để chỉnh prompt, nên số trên lạc quan. Số chính thức phải lấy từ bộ 100 câu của nhóm.

## 3. Việc cần làm tiếp

| # | Việc | Ai | Cách làm |
|---|---|---|---|
| 1 | **Chấm bộ 100 câu kiểm tra** (quan trọng nhất) | Hai người chấm | Nhóm đã soạn xong `data/eval/test.xlsx` (13/12): 100 câu hợp lệ (54 một điều khoản, 16 nhiều điều khoản, 30 không có căn cứ), 9 người đặt, 29 câu do người chưa đọc luật đặt. Đã chạy một lần ngày 13/12 (xem đầu file). Còn: hai người chấm độc lập 45 câu, rồi `tong-hop` |
| 2 | Soạn 15 đến 20 tình huống có đáp án | Tự | Điền `data/eval/tinh_huong.xlsx` (đọc trang Hướng dẫn trong file). Không dùng AI. Xong thì chạy `experiments\case_test.py kiem-tra`, rồi `chay` **đúng một lần**, hai người chấm, rồi `tong-hop` |
| 4 | Chạy thử Docker trên máy có Docker và LM Studio | Minh | `docker compose up --build`, mở http://127.0.0.1:8000 |
| 5 | Thử phá bộ lọc đầu vào | Tự | Ghi các câu lách được, thêm luật vào `guard.py` |
| 6 | Điền ô trống trong báo cáo | Hiếu | Tên nhóm, ngày nộp, ảnh, nhận xét từng người. Xem mục 6 trước khi sửa |
| 7 | Hỏi quy định của môn về dùng AI | Hiếu | Ghi vào báo cáo phần nào AI hỗ trợ |
| 8 | Cải thiện tìm kiếm khi người dùng kể tình huống dài | Thoa | Ví dụ "bị tấn công gián đoạn dịch vụ" chưa ra quy định báo cáo sự cố. Sau khi sửa chạy `regression.py chay` |
| 9 | Nâng nội dung đúng và giảm từ chối nhầm | Hiếu, Thoa | Không đổi sang mô hình lớn hơn (xem mục 4). Mỗi lần sửa chạy `regression.py chay` |

Phân vai: Hiếu (trưởng nhóm, kiến trúc, kiểm chứng trích dẫn), Minh (dữ liệu, đồ thị, LM Studio, Docker/CI), Thoa (tìm kiếm, thí nghiệm), Lương (API, web, kiểm thử tích hợp), Tự (câu hỏi đánh giá, tình huống, thử tấn công, slide và demo).

## 4. Đã quyết, đừng làm lại

- **Giữ Qwen3.5-2B** vì máy yếu (8 GB RAM, GTX 1050 3 GB). Chỉ cải thiện bằng tìm kiếm, prompt và kiểm tra trong code.
- **Trích dẫn hiển thị do code dựng từ dữ liệu**, không lấy từ chữ mô hình viết. Mô hình 2B hay viết sai số khoản.
- **Giữ prompt "trích nguyên văn rồi trả lời"**. TN4 không tìm được cách nào tốt hơn rõ ràng.
- **Bộ lọc đầu vào viết bằng luật**, không dùng NeMo Guardrails (chậm thêm một lượt gọi, xung đột thư viện).
- **Web là HTML thuần**, không dùng React (máy không có Node, ít RAM).
- **Phân tích tình huống:** mô hình không được xem lời kể của người dùng, vì khi được xem nó gán nghĩa vụ sai người.
- **Điểm c khoản 5 Điều 11 TT 50/2024** (bản sửa của TT 77) áp dụng từ 01/07/2026, nhóm chốt ngày 13/12/2026.
- **TT 77:** đã sửa 4 lỗi chính tả (chù, đom, dich, tể); nhóm đã so toàn văn với bản chính thức ngày 13/12/2026, không còn lỗi.

## 5. Cài đặt trên máy mới

Windows, PowerShell. Cần Python 3.12 và Git; LM Studio chỉ cần khi hỏi mô hình. Kho GitHub là riêng tư: chủ kho phải mời thành viên vào (Settings > Collaborators) thì mới clone được.

```powershell
git clone https://github.com/leobrewdota2/legal-rag.git; cd legal-rag
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r tools\requirements.txt -e ".[dev,mlflow]"
$env:HF_HOME = "$PWD\models"
.\.venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download; snapshot_download('bkai-foundation-models/vietnamese-bi-encoder')"
.\.venv\Scripts\python.exe -m pytest -q          # phải ra "176 passed"
```

**LM Studio:**
1. Tải mô hình `unsloth/Qwen3.5-2B-GGUF`, bản Q4_K_M.
2. Nạp với context 3011 và 10/24 lớp lên GPU (thiết lập ghi trong `config/llm.json`; `runlegalrag.ps1` tự làm), rồi bật server ở cổng 1234. Bằng dòng lệnh (`lms` nằm ở `%USERPROFILE%\.lmstudio\bin`): `lms server start --port 1234`, rồi `lms load qwen3.5-2b --context-length 3011 --gpu 0.42`.
3. Kiểm tra bằng `.\.venv\Scripts\python.exe tools\check_llm.py`.

**Chạy:**
- Cách nhanh nhất: `powershell -ExecutionPolicy Bypass -File .\runlegalrag.ps1`. Script bật server LM Studio, nạp Qwen nếu chưa nạp (kiểm tra RAM trống trước), bật web và tự mở trình duyệt. Thêm `-NoEmbedding` để chỉ tìm theo từ khóa; script tự chuyển sang chế độ này khi RAM trống dưới 1,5 GB. Tắt bằng Ctrl+C.
- Bật web bằng tay: `.\.venv\Scripts\python.exe -m legalrag.web`, mở http://127.0.0.1:8000.
- Hỏi trên dòng lệnh: `.\.venv\Scripts\python.exe -m legalrag.ask "câu hỏi"`.
- Nạp kết quả cũ vào MLflow: `experiments\mlflow_import.py`.

Máy hết bộ nhớ thì lúc nạp embedding báo lỗi OS 1455. Khi đó đóng bớt ứng dụng, hoặc chạy web với `--no-embedding`.

## 6. Quy tắc làm việc

- **4 file `LegalRAG_*` ở thư mục gốc được sinh bằng script** (`tools/plan.py`, `wbs.py`, `report.py`, `guide.py`). Chạy lại script sẽ xoá phần người gõ tay. Muốn sửa lâu dài thì sửa trong script, hoặc báo cả nhóm trước khi gõ tay vào file.
- **Không tự sửa chữ trong văn bản luật.** Thấy nghi sai thì ghi lại, nhóm quyết rồi mới sửa trong `data/raw`. Danh sách nghi lỗi tự động nằm ở `data/processed/can_duyet.md`.
- **Sửa prompt, phần kiểm tra hay tìm kiếm:**
  1. Chạy `experiments\regression.py chay` (10 phút, cần LM Studio).
  2. Nếu không có câu xấu đi thì chạy `chap-nhan`.
  3. Ghi số mới vào `experiments/README.md`.
- **Mỗi lần đẩy lên GitHub, CI tự chạy kiểm thử và dựng Docker.** Xem kết quả ở tab Actions.
- **Bộ 100 câu kiểm tra** chỉ chạy một lần ở cuối, không chỉnh prompt theo nó.

## 7. Lịch sử

| Ngày | Đã làm |
|---|---|
| 11/12/2026 | Kế hoạch, dữ liệu 6 văn bản, bộ đọc luật; cấu hình Qwen qua LM Studio |
| 12/12/2026 | Tìm kiếm kết hợp, hỏi đáp có trích dẫn, TN1 đến TN4, web, đồ thị dẫn chiếu, so sánh phiên bản, bộ lọc đầu vào, tóm tắt, phân tích tình huống, Docker và CI, báo cáo và hướng dẫn bảo vệ, phân vai 5 thành viên |
| 13/12/2026 | MLflow, kiểm thử hồi quy với Qwen, chốt ngày áp dụng điểm c khoản 5 Điều 11 TT 50, sửa 4 lỗi chính tả TT 77, nhóm so xong toàn văn TT 77, mẫu và công cụ chấm bộ tình huống, so sánh hai văn bản bất kỳ trong kho, nhóm soạn xong bộ 100 câu kiểm tra và chạy một lần (chờ chấm), giao việc soạn bộ tình huống |
