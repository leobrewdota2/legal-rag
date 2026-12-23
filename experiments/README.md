# Kết quả thí nghiệm

Mỗi script ghi kết quả vào `experiments/results/*.csv` (nguồn chính, có trong Git) và vào MLflow trên máy (`mlflow.db`). Máy mới: chạy `experiments/mlflow_import.py` để nạp lại các CSV, rồi `mlflow ui --backend-store-uri sqlite:///mlflow.db`.

Sau mỗi lần sửa lời nhắc, phần kiểm tra hay tìm kiếm: chạy `experiments/regression.py chay` (cần LM Studio). Nó hỏi lại bộ dev và so từng câu với `results/qa_dev.csv`; có câu xấu đi thì thoát mã 1. Kết quả tốt hơn thì `chap-nhan` để thay bản gốc và ghi số mới vào đây.

## TN1: cách cắt đoạn (11/12/2026)

40 câu hỏi dev (bản nháp, chưa duyệt), embedding `vietnamese-bi-encoder`, văn bản còn hiệu lực ngày 11/12/2026.

| Cách cắt | Số đoạn | Token/đoạn | Recall@5 | Recall trong 600 token | MRR@10 |
|---|---|---|---|---|---|
| Cố định | 485 | 133 | 82,5% | 80% | 0,701 |
| Đệ quy | 503 | 112 | 75% | 72,5% | 0,610 |
| Theo cấu trúc luật | 942 | 76 | 70% | 80% | 0,660 |
| Theo cấu trúc, gộp khoản ngắn | 573 | 112 | 75% | 75% | 0,687 |

- Mọi khoảng tin cậy 95% của chênh lệch đều chứa 0: với 40 câu, **chưa kết luận được cách nào tốt hơn**.
- Recall@5 bất lợi cho cách cắt theo cấu trúc vì đoạn ngắn hơn; với cùng 600 token thì ngang cắt cố định.
- Cách "gộp khoản ngắn" được thêm sau khi xem kết quả đầu, nên chỉ mang tính thăm dò.
- Chưa cách nào đạt mục tiêu Recall@5 ≥ 85%.

## TN2: embedding và tìm kiếm kết hợp (bản sơ bộ)

Cùng 40 câu dev. "Kết hợp" là gộp thứ hạng BM25 và bi-encoder bằng RRF (k = 60, không chỉnh theo bộ dev).

| Cách cắt | Cách tìm | Recall@5 | Recall trong 600 token | MRR@10 |
|---|---|---|---|---|
| Theo cấu trúc luật | BM25 | 87,5% | 92,5% | 0,749 |
| Theo cấu trúc luật | bi-encoder | 70% | 80% | 0,660 |
| **Theo cấu trúc luật** | **Kết hợp** | **95%** | **97,5%** | 0,746 |
| Cố định | BM25 | 77,5% | 75% | 0,632 |
| Cố định | bi-encoder | 82,5% | 80% | 0,701 |
| Cố định | Kết hợp | 90% | 82,5% | 0,757 |

- Với cách cắt theo cấu trúc, kết hợp hơn bi-encoder 25 điểm % Recall@5 (khoảng tin cậy 95%: +10 đến +40).
- Điểm BM25 có thể cao hơn thực tế: người soạn câu hỏi đã đọc văn bản luật, nên dễ dùng trùng từ. Cần câu hỏi do người chưa đọc luật đặt.
- PhoBERT **chưa chạy**: `vinai/phobert-base` và bản v2 yêu cầu đăng nhập Hugging Face và chấp nhận điều khoản.
- Cấu hình tạm chọn: cắt theo cấu trúc + BM25 + bi-encoder.

## TN3: cách truy hồi (12/12/2026)

Số câu tìm đủ điều khoản đáp án trong phần nguồn vừa ngân sách token. Đồ thị có 765 nút (khoản, điều, phụ lục) và 420 cạnh dẫn chiếu, đọc từ câu chữ của luật bằng biểu thức chính quy.

| Cách truy hồi | 40 câu một bước, 600 token | 1800 token | 18 câu hai bước, 600 token | 1800 token |
|---|---|---|---|---|
| RAG thường (BM25 + bi-encoder) | **39** | **40** | 9 | 14 |
| Parent-Document (lấy cả điều) | 31 | 35 | 2 | 8 |
| **GraphRAG, thêm khoản có dẫn chiếu** | 36 | **40** | **15** | **16** |
| GraphRAG, lan truyền trên đồ thị | 24 | 39 | 2 | 13 |

- Với câu hai bước, GraphRAG thêm khoản dẫn chiếu hơn RAG thường 33 điểm % ở 600 token (khoảng tin cậy 95%: +11 đến +56). Ở 1800 token là 11 điểm (0 đến +28), chưa chắc chắn.
- Với câu một bước, GraphRAG không hơn: 600 token kém 7,5 điểm (−17,5 đến 0), 1800 token bằng nhau.
- Parent-Document kém RAG thường trong mọi trường hợp vì cả điều quá dài so với ngân sách.
- **Thiên lệch:** bộ hai bước được soạn từ chính các cạnh dẫn chiếu (18/18 cặp có cạnh trực tiếp), nên có lợi cho GraphRAG. Chưa biết người dùng thật hỏi loại câu này nhiều hay ít.
- Chỉ chạy một lần với tham số chốt trước. Đây là điểm truy hồi, chưa đo câu trả lời của Qwen.
- Đồ thị nằm trong bộ nhớ Python, không dùng Neo4j: kho nhỏ, máy ít RAM và không có Docker. Không có cạnh nào nối hai văn bản khác nhau.

## TN4: cách dùng Qwen3.5-2B (12/12/2026)

Cùng 40 câu có căn cứ và 15 câu không có căn cứ, cùng 5 nguồn cho mỗi câu, nhiệt độ 0, cho viết lại một lần. Chạy bằng `tn4_qwen.py`.

| Cách dùng | Nội dung đúng | Dẫn đúng | Từ chối nhầm | Từ chối đúng | 95% câu trong |
|---|---|---|---|---|---|
| A. Chỉ ghi số nguồn | 29/40 | 33/40 | 5/40 | 15/15 | 13,8 s |
| B. Bắt buộc trích nguyên văn, nguồn không có tên văn bản, tên Điều | 30/40 | 32/40 | 3/40 | 15/15 | 12,3 s |
| **C. Bắt buộc trích nguyên văn, nguồn có tên văn bản, tên Điều (hệ thống hiện tại)** | 28/40 | 32/40 | 6/40 | 14/15 | 18,5 s |

- **Không cách nào hơn hẳn**: mọi khoảng tin cậy 95% của chênh lệch đều chứa 0 (ví dụ nội dung đúng C − B: −5 điểm, từ −20 đến +10; từ chối nhầm C − B: +7,5 điểm, từ −5 đến +20).
- Hơn 1/3 số câu đổi kết quả giữa các cách, chủ yếu theo kiểu ngẫu nhiên: cùng nguồn, model 2B chọn câu trích khác. Chênh lệch vài câu chưa nói lên điều gì.
- Cách A không kiểm chứng được câu trả lời: không có câu trích nên chỉ kiểm tra được số và tên cơ quan. Nó trả lời “chia thành 5 cấp độ” và dẫn nhầm điều khoản mà vẫn qua kiểm tra; chấm bằng biểu thức chính quy vẫn tính là đúng. Không đáp ứng được mục tiêu trích dẫn khớp nguyên văn.
- Giữ cách C. B không kém hơn và nhanh hơn, nhưng chênh lệch nằm trong mức ngẫu nhiên; đổi theo bộ dev thì chỉ là chỉnh theo nhiễu. Tên văn bản và tên Điều cũng giúp người đọc lời nhắc và câu trích.
- C chạy lại cho kết quả giống lần đo trước (28/40, 6/40, 14/15), nên với nhiệt độ 0 kết quả lặp lại được.

## Hỏi đáp đầu cuối với Qwen3.5-2B (12/12/2026)

40 câu có căn cứ và 15 câu không có căn cứ, đều là bản nháp chưa duyệt. Chạy bằng `qa_dev.py`.

| | v1: chỉ kiểm tra số nguồn | v2: bắt buộc trích nguyên văn | v4: thêm dòng cha, đọc mẫu linh hoạt hơn | Mục tiêu |
|---|---|---|---|---|
| Từ chối đúng | 12/15 | 14/15 | 14/15 (93%) | ≥ 95% |
| Từ chối nhầm | 1/40 | 8/40 | 6/40 (15%) | ≤ 10% |
| Dẫn đúng điều khoản | 34/40 | 28/40 | 31/40 | |
| Nội dung đúng | chưa chấm cùng cách | 23/40 | 28/40 (70%) | ≥ 85% |
| 95% câu trả lời trong | 20,4 s | 17,2 s | 18,1 s | ≤ 30 s |

Cột v4 là bản hiện tại, chạy lại toàn bộ với model (`results/qa_dev.csv`). Câu lâu nhất mất 50,3 s.

- "Nội dung đúng" chấm bằng biểu thức chính quy, chỉ là ước lượng. Ít nhất 2 trong 28 câu "đúng" (Luật 2018, nhân viên thuê ngoài) trả lời hợp lý nhưng dẫn sai điều khoản.
- Tìm kiếm không phải điểm nghẽn: 39/40 câu có đúng điều khoản trong 5 nguồn. Lỗi chủ yếu do model 2B chọn sai nguồn hoặc suy luận ngược (ví dụ "8 tháng không thuộc trong vòng 12 tháng").
- Đã thử cho model trích nhiều dòng (v3) nhưng bỏ: 26/40 dẫn đúng, một câu tràn giới hạn token.
- Lời nhắc và chốt kiểm tra được chỉnh khi nhìn bộ dev, nên điểm trên bộ test có thể thấp hơn.

## Bộ 100 câu kiểm tra của nhóm (chạy 13/12/2026, chấm 17/12/2026)

100 câu hỏi sưu tầm từ trang pháp luật, mục hỏi đáp của ngân hàng, MoMo và báo chí, không dùng để chỉnh hệ thống. Căn cứ và đáp án do Claude tra, sau đó cả nhóm đối chiếu với văn bản luật. Gồm 54 câu một điều khoản, 16 câu nhiều điều khoản, 30 câu không có căn cứ. Chạy **một lần** bằng `qa_test.py chay`, kết quả ở `results/qa_test.xlsx`. Đây là số liệu chính thức.

| Chỉ số | Kết quả | Mục tiêu | Đạt? |
|---|---|---|---|
| Trích dẫn có thật, còn hiệu lực, khớp nguyên văn | 55/55 (100%) | 100% | Đạt |
| Nội dung trả lời đúng, trên mọi câu có căn cứ | 11/70 (16%) | ≥ 85% | Chưa |
| Tìm thấy đủ căn cứ trong 5 nguồn | 46/70 (66%) | ≥ 85% | Chưa |
| Từ chối đúng câu không có căn cứ | 20/30 (67%) | ≥ 95% | Chưa |
| Từ chối nhầm câu có căn cứ | 23/70 (33%) | ≤ 10% | Chưa |
| 95% câu trả lời trong | 34 giây (lâu nhất 62,3) | ≤ 30 giây | Chưa |

- 70 câu có căn cứ gồm: 11 đúng, 19 đúng một phần, 15 sai, 23 từ chối nhầm, 2 lỗi do câu trả lời bị cắt vì vượt `max_tokens`.
- Dẫn đúng căn cứ nhóm ghi: 23/45 câu đã trả lời.
- Tìm đủ căn cứ: 41/54 câu một điều khoản, 5/16 câu nhiều điều khoản. Trong 46 câu đã tìm đủ căn cứ vẫn chỉ có 9 câu trả lời đúng, nên phần đọc và trả lời của model 2B cũng yếu, không chỉ phần tìm kiếm.
- 18 câu có căn cứ lấy từ hỏi đáp của ngân hàng, MoMo và báo chí (cột "Người đặt đã đọc luật?" ghi "Không"): tìm đủ 6/18, trả lời đúng 1/18.
- **Bốn câu xếp loại còn tranh cãi** (ghi chú trong `data/eval/test.xlsx` lúc duyệt): 11, 36, 91 đang là có căn cứ nhưng có thể coi là không; 13 thì ngược lại. Nhóm giữ nguyên loại đã ghi trước khi chạy (chốt 23/12/2026), vì đổi sau khi thấy kết quả là chỉnh bộ test theo kết quả. Nếu đổi cả bốn: từ chối đúng 21/32, từ chối nhầm 22/68; các mục tiêu đạt vẫn là 1/6.
- **Cách chấm:** cả nhóm cùng ngồi chấm và thống nhất một kết quả. Không có hai lượt chấm độc lập như dự định ban đầu, nên không có tỉ lệ đồng thuận.
- Thấp hơn nhiều so với bộ dev (nội dung đúng 28/40, tìm thấy 39/40). Câu dev do AI soạn sau khi đọc luật và hệ thống đã được chỉnh trên chính bộ đó. Hai bộ còn chấm khác cách: dev chấm bằng biểu thức chính quy, bộ này do người chấm.

## Bộ 20 tình huống của nhóm (chạy và chấm 17/12/2026)

20 tình huống do nhóm soạn kèm căn cứ, nghĩa vụ và điểm cần làm rõ: 14 tình huống một điều khoản, 6 tình huống nhiều điều khoản. Chạy **một lần** bằng `case_test.py chay`, kết quả ở `results/case_test.xlsx`.

| Chỉ số | Kết quả |
|---|---|
| Tìm đủ mọi căn cứ trong 5 khoản | 7/20 (35%): một điều khoản 7/14, nhiều điều khoản 0/6 |
| Tìm thấy ít nhất một căn cứ | 12/20 (60%) |
| Nghĩa vụ đúng | 2/20 (10%), một phần 7, sai 11 |
| Làm rõ đúng | 1/20 (5%), một phần 7, sai 12 |
| 95% tình huống trong | 27,2 giây (lâu nhất 45,3) |

- 8 tình huống không tìm ra căn cứ nào nên máy tính là sai ở cả hai phần; 12 tình huống còn lại do người chấm (nghĩa vụ: 2 đúng, 7 một phần, 3 sai; làm rõ: 1 đúng, 7 một phần, 4 sai).
- Điểm nghẽn đầu tiên là tìm kiếm theo lời kể. Chưa có mục tiêu nghiệm thu riêng cho trang này.
- **Cách chấm:** cả nhóm cùng chấm và thống nhất một kết quả, không có tỉ lệ đồng thuận.

## Tóm tắt và phân tích tình huống: thử trong lúc phát triển (12/12/2026)

Thử bằng tay với Qwen3.5-2B trên vài điều và ba tình huống tự đặt; kết quả chấm phân tích tình huống ở mục trên.

**Tóm tắt điều** (mỗi khoản một câu, code kiểm tra số, tên cơ quan, cấp độ với chính khoản đó):

| Cách | Kết quả |
|---|---|
| Chỉ đưa khoản | Câu gọn, đúng nội dung; model đánh lệch số mục ở Điều 8 TT 50 (câu của khoản 6 ghi cho khoản 5), không bị bắt vì câu không có số |
| Thêm kiểm tra câu phải giống khoản của nó nhất | Bắt được lệch số; câu lệch bị thay bằng đầu nguyên văn khoản |
| Thêm câu dẫn của điều vào mỗi khoản | Model chép câu dẫn vào mọi dòng, 4/6 câu quá 60 từ bị bỏ: không dùng cho tóm tắt |

Còn lại: một số câu đoán sai chủ thể ("Khách hàng phải tải..." cho khoản quy định đơn vị phải đăng ký ứng dụng). Mất 10 đến 40 giây một điều.

**Phân tích tình huống**:

| Cách | Kết quả |
|---|---|
| Mỗi khoản hỏi model "trong tình huống này ai phải làm gì", trích một câu | Model gần như luôn nói "áp dụng"; gán nghĩa vụ cho nhầm người ("Công ty B phải thiết lập cơ chế cho Online Banking", "Khách hàng phải đăng ký số điện thoại mới"); 30 đến 75 giây |
| Thêm dòng "CẦN BIẾT" do model viết | Câu hỏi chung chung ("thời điểm nào trong ngày?") hoặc hỏi điều luật không đặt ra |
| **Đang dùng:** model chỉ tóm tắt khoản (không xem tình huống), có câu dẫn của điều; điều kiện cần làm rõ lấy nguyên văn từ luật | Chủ thể đúng ở các khoản đã xem ("Đơn vị cung cấp phải..."); 10 đến 33 giây; hệ thống không tự kết luận khoản nào áp dụng |

Truy hồi theo lời kể tình huống còn yếu: tình huống "bị tấn công mạng làm gián đoạn Online Banking 3 giờ" không tìm ra quy định về báo cáo, ứng phó sự cố.

