import sys
s=sys.argv[1]
def patch(f,reps):
    t=open(f,encoding='utf-8-sig').read()
    for a,b in reps:
        assert t.count(a)==1,(t.count(a),a)
        t=t.replace(a,b)
    open(f,'w',encoding='utf-8',newline='').write(t)
sys.stdout.reconfigure(encoding='utf-8')
patch(s+'/plan.py',[
("'Hệ thống Trợ lý Pháp lý Tự động Tra cứu và Tóm tắt Văn bản Luật','(Legal QA & Case Analysis RAG Agent)'","'Trợ lý Pháp lý Tra cứu và Phân tích Tình huống về An ninh mạng trong Ngân hàng','(Legal QA & Case Analysis RAG Agent)'"),
("hỏi đáp và tóm tắt văn bản luật, phân tích bản án về an ninh mạng và an toàn thông tin ngân hàng.","hỏi đáp, tóm tắt quy định và phân tích tình huống tuân thủ về an ninh mạng trong ngân hàng."),
("rồi kiểm chứng từng trích dẫn trước khi hiển thị. Nếu không","rồi kiểm chứng từng trích dẫn trước khi hiển thị. Mô hình ngôn ngữ chạy cục bộ bằng LM Studio, nên câu hỏi không phải gửi ra dịch vụ bên ngoài. Nếu không"),
("(hỏi đáp, tóm tắt, phân tích bản án), truy hồi","(hỏi đáp, tóm tắt, phân tích tình huống), truy hồi"),
("Khoản, Điểm, Bản án. Quan hệ gồm chứa, dẫn chiếu, sửa đổi, thay thế và áp dụng.","Khoản, Điểm, Phụ lục. Quan hệ gồm chứa, dẫn chiếu, sửa đổi, bãi bỏ và thay thế."),
("'Vistral-7B tinh chỉnh; Llama 70B qua API; Gemini Pro','Độ đúng, độ trung thực, độ trễ, chi phí'","'Qwen3.5-2B; Qwen3.5-4B; Vistral-7B','Độ đúng, độ trung thực, độ trễ, bộ nhớ'"),
("NeMo Guardrails lọc câu ngoài phạm vi và tấn công prompt. Bước truy hồi","NeMo Guardrails lọc câu ngoài phạm vi và tấn công prompt, ưu tiên luật và ngưỡng điểm vì mô hình cục bộ nhỏ. Bước truy hồi"),
("GitHub Actions chạy kiểm thử, build Docker và chặn","GitHub Actions chạy kiểm thử và build Docker. Runner trên máy nhóm gọi LM Studio để chặn"),
("NeMo Guardrails, MLflow, Docker Compose, GitHub Actions. Tinh chỉnh Vistral bằng QLoRA trên GPU đám mây.","NeMo Guardrails, LM Studio, MLflow, Docker Compose, GitHub Actions. Mã gọi LM Studio qua API chuẩn OpenAI nên đổi mô hình chỉ cần sửa cấu hình."),
("['Án lệ, bản án','10 đến 15 bản án liên quan giao dịch ngân hàng trực tuyến hoặc tội phạm mạng']","['Tình huống','15 đến 20 tình huống tuân thủ giả định do nhóm soạn, kèm điều khoản áp dụng']"),
("cơ sở dữ liệu quốc gia về pháp luật, trang án lệ và trang công bố bản án của Tòa án. Danh mục","cơ sở dữ liệu quốc gia về pháp luật và trang của Ngân hàng Nhà nước. Danh mục"),
(" Chỉ dùng bản án đã ẩn danh.",""),
("100 câu có đáp án, 30 câu thiếu căn cứ, 20 câu tấn công. Dữ liệu tinh chỉnh Vistral tách riêng khỏi bộ này.","100 câu có đáp án (gồm các tình huống), 30 câu thiếu căn cứ, 20 câu tấn công."),
("so sánh đối chiếu, tóm tắt và phân tích bản án); hệ thống","so sánh đối chiếu, tóm tắt và phân tích tình huống); hệ thống"),
("(độ trung thực)','≥ 90%'","(độ trung thực)','≥ 85%'"),
("'≤ 10 giây'","'≤ 30 giây'"),
("đồ thị Neo4j; tinh chỉnh Vistral; CI/CD và triển khai","đồ thị Neo4j; mô hình LM Studio; CI/CD và triển khai"),
("TN3 và TN4, tinh chỉnh Vistral, guardrails,","TN3 và TN4, liên kết điều khoản cũ và mới, guardrails,"),
("rút gọn trước tiên là số bản án và thời gian tinh chỉnh Vistral.","rút gọn trước tiên là phân tích tình huống và số mô hình trong TN4."),
("nhà cung cấp API thường ngừng phiên bản cũ, nên mã model được kiểm tra ngay tuần 1 và có một nhà cung cấp dự phòng. Riêng BK-LM, nhóm xin giảng viên xác nhận phiên bản; nếu không có, dùng Vistral-7B.","mô hình nhỏ có thể trả lời chậm hoặc thiếu chính xác, nên nhóm đo tốc độ và bộ nhớ ngay tuần 1. Nếu không đạt, chạy trên máy mạnh hơn trong nhóm."),
])
patch(s+'/wbs.py',[
("'Hệ thống Trợ lý Pháp lý Tự động Tra cứu và Tóm tắt Văn bản Luật'","'Trợ lý Pháp lý Tra cứu và Phân tích Tình huống về An ninh mạng trong Ngân hàng'"),
("1.1.1. Chốt phạm vi và tiêu chí nghiệm thu với giảng viên","1.1.1. Chốt phạm vi và tiêu chí nghiệm thu"),
("1.1.2. Chốt danh mục văn bản, bản án; kiểm tra hiệu lực","1.1.2. Chốt danh mục văn bản và kiểm tra hiệu lực"),
("1.2.4. Kiểm tra quyền dùng Vistral, Llama, Gemini và GPU đám mây","1.2.4. Cài LM Studio và chạy thử các model trên máy nhóm"),
("'Bảng mã model, hạn mức, chi phí'","'Bảng model, bộ nhớ, tốc độ; model mặc định'"),
("2.1.1. Tải luật, nghị định, thông tư và bản án","2.1.1. Tải luật, nghị định và thông tư"),
("(2,'2.3. Bộ câu hỏi đánh giá'),","(3,'2.2.2. Liên kết điều khoản cũ và mới để so sánh',11,12,2,'Bảng đối chiếu điều khoản giữa các phiên bản'),\n(2,'2.3. Bộ câu hỏi đánh giá'),"),
("(3,'3.2.1. Chuẩn bị dữ liệu tinh chỉnh, tách khỏi bộ test',10,10,2,'Tập huấn luyện đã lọc trùng với bộ test'),\n(3,'3.2.2. Tinh chỉnh Vistral-7B bằng QLoRA',11,12,2,'Bộ trọng số LoRA'),\n(3,'3.2.3. TN4: so sánh Vistral, Llama 70B và Gemini Pro'",
 "(3,'3.2.1. Chuẩn bị model GGUF và cấu hình LM Studio cho TN4',10,10,2,'Cấu hình chạy giống nhau cho ba model'),\n(3,'3.2.2. TN4: so sánh Qwen3.5-2B, Qwen3.5-4B và Vistral-7B'"),
("hỏi đáp, tóm tắt, phân tích bản án',8","hỏi đáp, tóm tắt, phân tích tình huống',8"),
("4.2.5. Màn tóm tắt văn bản và phân tích bản án","4.2.5. Màn tóm tắt văn bản và phân tích tình huống"),
("5.1.2. Kiểm thử hồi quy prompt trong CI","5.1.2. Kiểm thử hồi quy prompt bằng runner máy nhóm"),
])
