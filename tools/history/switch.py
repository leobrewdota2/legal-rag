import sys
s=sys.argv[1]
def patch(f,reps):
    t=open(f,encoding='utf-8-sig').read()
    for a,b in reps:
        assert t.count(a)==1,(t.count(a),a.encode('utf8'))
        t=t.replace(a,b)
    open(f,'w',encoding='utf-8').write(t)
patch(s+'/plan.py',[
("phân tích bản án trong hai lĩnh vực doanh nghiệp và lao động.","phân tích bản án về an ninh mạng và an toàn thông tin ngân hàng."),
("Yếu tố thời gian là trọng tâm: Luật 52/2026/QH16 sửa Bộ luật Lao động có hiệu lực từ 01/03/2027, nên cùng một câu hỏi có thể có đáp án khác nhau trước và sau ngày này.",
 "Yếu tố thời gian là trọng tâm: Luật An ninh mạng 2025 thay thế luật năm 2018 từ 01/07/2026, Thông tư 50/2024 bãi bỏ một phần Thông tư 09/2020, rồi Thông tư 77/2025 sửa Thông tư 50/2024. Cùng một câu hỏi có thể có đáp án khác nhau tùy thời điểm."),
("Bản đầu tập trung vào hai lĩnh vực để kiểm tra được thủ công:","Bản đầu tập trung vào an ninh mạng và an toàn thông tin ngân hàng để kiểm tra được thủ công:"),
("['Doanh nghiệp','Luật Doanh nghiệp 59/2020/QH14; luật sửa đổi 03/2022/QH15 và 76/2025/QH15; Nghị định 168/2025/NĐ-CP'],",
 "['An ninh mạng','Luật An ninh mạng 116/2025/QH15; Nghị định 331/2026/NĐ-CP về bảo vệ an ninh mạng đối với hệ thống thông tin'],"),
("['Lao động','Bộ luật Lao động 45/2019/QH14; luật sửa đổi 52/2026/QH16; Nghị định 145/2020/NĐ-CP'],",
 "['Ngân hàng','Thông tư 09/2020/TT-NHNN về an toàn hệ thống thông tin; Thông tư 50/2024/TT-NHNN về dịch vụ trực tuyến, sửa đổi bởi Thông tư 77/2025/TT-NHNN'],"),
("'Luật Doanh nghiệp 68/2014/QH13; Bộ luật Lao động 10/2012/QH13'","'Luật An ninh mạng 24/2018/QH14; Thông tư 50/2024/TT-NHNN trước khi sửa đổi'"),
("'20 đến 30 án lệ, bản án về lao động và doanh nghiệp'","'10 đến 15 bản án liên quan giao dịch ngân hàng trực tuyến hoặc tội phạm mạng'"),
("Tách thành Chương, Điều, Khoản, Điểm; gắn","Tách thành Chương, Điều, Khoản, Điểm và Phụ lục; gắn"),
("Doanh nghiệp, người lao động và sinh viên luật tra cứu nhanh hơn","Bộ phận CNTT, an toàn thông tin và tuân thủ của ngân hàng tra cứu nhanh hơn"),
("'**Rủi ro mô hình:**","'**Rủi ro dữ liệu:** Thông tư 09/2020 đang được soạn thảo thay thế, nên nhóm theo dõi và cập nhật trước khi bàn giao.',\n'**Rủi ro mô hình:**"),
])
patch(s+'/wbs.py',[
("RAG cơ sở trả lời được trên Luật Doanh nghiệp","RAG cơ sở chạy trên Luật An ninh mạng 2025"),
("2.1.1. Tải văn bản luật, án lệ và bản án","2.1.1. Tải luật, nghị định, thông tư và bản án"),
("2.1.2. Viết bộ tách Chương, Điều, Khoản, Điểm","2.1.2. Viết bộ tách Chương, Điều, Khoản, Điểm, Phụ lục"),
("2.2.1. Nạp Neo4j: cấu trúc, dẫn chiếu, sửa đổi, hiệu lực","2.2.1. Nạp Neo4j: cấu trúc, dẫn chiếu, bãi bỏ, hiệu lực"),
])
