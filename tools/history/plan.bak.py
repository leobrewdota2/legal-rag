import sys, docx
from docx.shared import Pt, RGBColor, Twips
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.enum.text import WD_COLOR_INDEX
src,out=sys.argv[1:3]
d=docx.Document(src); t1,t2,t3=d.tables
BL=RGBColor(0x19,0x3D,0xB0)
def run(p,text,size=12,bold=False,color=None,hl=False):
    r=p.add_run(text); f='SamsungOne 700' if bold else 'SamsungOne 400'
    rf=r._r.get_or_add_rPr().get_or_add_rFonts()
    for a in ('ascii','hAnsi'): rf.set(qn('w:'+a),f)
    rf.set(qn('w:cs'),'Times New Roman')
    r.font.size=Pt(size)
    if color is not None: r.font.color.rgb=color
    if hl: r.font.highlight_color=WD_COLOR_INDEX.YELLOW
def rich(p,text,size=12):
    for i,s in enumerate(text.split('**')):
        if s: run(p,s,size,bold=i%2==1)
def fmt(p,ind=200,after=5):
    f=p.paragraph_format; f.left_indent=f.right_indent=Twips(ind); f.first_line_indent=Twips(0)
    f.space_before=Pt(0); f.space_after=Pt(after); f.line_spacing=1.1; p.alignment=0
    p._p.get_or_add_pPr().get_or_add_jc() if False else None
def clear(c):
    for x in list(c._tc):
        if x.tag in (qn('w:p'),qn('w:tbl')): c._tc.remove(x)
def newp(c,text,**k):
    p=c.add_paragraph(); rich(p,text); fmt(p,**k); return p
def table(c,widths,rows):
    t=c.add_table(len(rows),len(widths)); t.style='Table Grid'; t.autofit=False;
    pr=t._tbl.tblPr;
    ti=OxmlElement('w:tblInd'); ti.set(qn('w:w'),'200'); ti.set(qn('w:type'),'dxa'); pr.append(ti)
    for e in pr.findall(qn('w:tblW')): e.set(qn('w:w'),str(sum(widths))); e.set(qn('w:type'),'dxa')
    for g,w in zip(t._tbl.tblGrid.findall(qn('w:gridCol')),widths): g.set(qn('w:w'),str(w))
    # schema order: tblInd before tblLayout/tblLook
    pr.remove(ti); idx=[i for i,e in enumerate(pr) if e.tag in (qn('w:tblLayout'),qn('w:tblLook'),qn('w:tblCellMar'))]
    pr.insert(min(idx) if idx else len(pr),ti)
    for i,row in enumerate(rows):
        tr=t.rows[i]._tr.get_or_add_trPr(); e=OxmlElement('w:cantSplit'); tr.append(e)
        if i==0: h=OxmlElement('w:tblHeader'); tr.append(h)
        for j,v in enumerate(row):
            cell=t.cell(i,j); cell.width=Twips(widths[j]); p=cell.paragraphs[0]
            if i==0:
                run(p,v,11,True,RGBColor(255,255,255)); s=OxmlElement('w:shd'); s.set(qn('w:val'),'clear'); s.set(qn('w:fill'),'193DB0'); cell._tc.get_or_add_tcPr().append(s)
            else: rich(p,v,11)
            fmt(p,70,2); p.paragraph_format.space_before=Pt(2)
    p=c.paragraphs[-1]; fmt(p,200,0); p.paragraph_format.line_spacing=Pt(7)
    return t
def fill(tbl,row,items,top=True):
    c=tbl.rows[row].cells[0]; clear(c); tbl.rows[row].height=None
    for p in tbl.rows[row-1].cells[0].paragraphs: p.paragraph_format.keep_with_next=True
    for i,x in enumerate(items):
        if isinstance(x,str):
            p=newp(c,x)
            if i==0: p.paragraph_format.space_before=Pt(6)
        else:
            table(c,*x)
    if not isinstance(items[-1],str): pass
def head(row,lines,hl):
    c=t1.rows[row].cells[1]; clear(c)
    for l in lines:
        p=c.add_paragraph(); run(p,l,13,hl=hl); fmt(p,128,0)
head(1,['(Điền tên nhóm)'],True)
head(2,['Trưởng nhóm: (điền họ tên TV1)','Thành viên: (điền họ tên TV2, TV3, TV4)'],True)
head(3,['Hệ thống Trợ lý Pháp lý Tự động Tra cứu và Tóm tắt Văn bản Luật','(Legal QA & Case Analysis RAG Agent)'],False)

fill(t1,5,[
'Xây dựng Web Portal tiếng Việt để tra cứu, hỏi đáp và tóm tắt văn bản luật, phân tích bản án trong hai lĩnh vực doanh nghiệp và lao động. Mỗi câu trả lời dẫn tới điều, khoản cụ thể và xem được nguyên văn.',
'**CLO1:** chọn cấu hình bằng thực nghiệm, qua bốn phép so sánh về chunking, embedding, cách truy hồi và mô hình ngôn ngữ.',
'**CLO2:** xây dựng GraphRAG trên Neo4j, guardrails chống ảo giác, đóng gói Docker và CI/CD có kiểm thử hồi quy prompt.',
'**Trích dẫn chính xác 100%** được nghiệm thu như sau: mọi trích dẫn hiển thị phải trỏ tới một điều, khoản có thật trong kho dữ liệu, còn hiệu lực tại ngày được hỏi và khớp nguyên văn. Câu trả lời không đạt bị chặn và thay bằng lời từ chối.'])
fill(t1,7,[
'Mô hình ngôn ngữ thường bịa số điều luật hoặc dẫn văn bản đã hết hiệu lực. RAG thông thường giảm được lỗi này nhưng còn hai hạn chế: cắt văn bản làm mất cấu trúc điều, khoản, và bỏ sót quan hệ dẫn chiếu, sửa đổi giữa các văn bản.',
'Dự án lưu văn bản luật thành đồ thị tri thức kết hợp tìm kiếm vector, rồi kiểm chứng từng trích dẫn trước khi hiển thị. Nếu không đủ căn cứ, hệ thống từ chối trả lời.',
'Yếu tố thời gian là trọng tâm: Luật 52/2026/QH16 sửa Bộ luật Lao động có hiệu lực từ 01/03/2027, nên cùng một câu hỏi có thể có đáp án khác nhau trước và sau ngày này.'])
fill(t1,9,[
'**1. Luồng xử lý.** Câu hỏi được lọc đầu vào, phân loại (hỏi đáp, tóm tắt, phân tích bản án), truy hồi theo ngày hiệu lực, sinh câu trả lời kèm mã khoản, kiểm chứng trích dẫn rồi mới hiển thị.',
'**2. GraphRAG.** Neo4j lưu cả đồ thị và chỉ mục vector. Nút gồm Văn bản, Chương, Điều, Khoản, Điểm, Bản án. Quan hệ gồm chứa, dẫn chiếu, sửa đổi, thay thế và áp dụng. Hệ thống tìm khoản gần nghĩa nhất, rồi mở rộng sang điều cha và các điều liên quan.',
'**3. Thực nghiệm.** Mỗi thí nghiệm chỉ thay đổi một yếu tố, lấy cấu hình tốt nhất của bước trước. Cấu hình được chọn trên 50 câu dev; 100 câu test chỉ dùng để báo cáo.',
([700,2650,3150,2100],[
 ['TN','So sánh','Phương án','Chỉ số'],
 ['1','Chunking','Cố định; đệ quy; theo cấu trúc luật','Recall@5, MRR@10'],
 ['2','Embedding tiếng Việt','vietnamese-bi-encoder; PhoBERT','Recall@5, MRR@10'],
 ['3','Cách truy hồi','RAG thường; Parent-Document; GraphRAG','Recall@5, độ trung thực'],
 ['4','Mô hình ngôn ngữ','Vistral-7B tinh chỉnh; Llama 70B qua API; Gemini Pro','Độ đúng, độ trung thực, độ trễ, chi phí']]),
'Lưu ý cho TN1 đến TN3: vietnamese-bi-encoder chỉ nhận tối đa 256 token và cần tách từ. Vì vậy nhóm nhúng vector theo khoản và dùng điều làm đoạn cha; đây cũng là lý do thử Parent-Document.',
'**4. Guardrails.** NeMo Guardrails lọc câu ngoài phạm vi và tấn công prompt. Bước truy hồi từ chối khi điểm liên quan dưới ngưỡng. Bước cuối dùng mã lệnh, không dùng LLM, để đối chiếu từng trích dẫn với nguồn.',
'**5. LLMOps.** Mã, prompt và dữ liệu đánh giá được quản lý phiên bản; thí nghiệm ghi bằng MLflow. GitHub Actions chạy kiểm thử, build Docker và chặn thay đổi prompt làm giảm chất lượng trên bộ dev.',
'**6. Công nghệ.** Python, FastAPI, React, Neo4j, NeMo Guardrails, MLflow, Docker Compose, GitHub Actions. Tinh chỉnh Vistral bằng QLoRA trên GPU đám mây.'])
fill(t2,1,[
'**Phạm vi.** Bản đầu tập trung vào hai lĩnh vực để kiểm tra được thủ công:',
([2100,6500],[
 ['Nhóm','Văn bản'],
 ['Doanh nghiệp','Luật Doanh nghiệp 59/2020/QH14; luật sửa đổi 03/2022/QH15 và 76/2025/QH15; Nghị định 168/2025/NĐ-CP'],
 ['Lao động','Bộ luật Lao động 45/2019/QH14; luật sửa đổi 52/2026/QH16; Nghị định 145/2020/NĐ-CP'],
 ['Bản cũ để đối chiếu','Luật Doanh nghiệp 68/2014/QH13; Bộ luật Lao động 10/2012/QH13'],
 ['Án lệ, bản án','20 đến 30 án lệ, bản án về lao động và doanh nghiệp']]),
'**Thu thập.** Tải từ cổng văn bản của Chính phủ, cơ sở dữ liệu quốc gia về pháp luật, trang án lệ và trang công bố bản án của Tòa án. Danh mục và hiệu lực được kiểm tra lại với bản gốc trong hai ngày đầu. Chỉ dùng bản án đã ẩn danh.',
'**Sử dụng.** Tách thành Chương, Điều, Khoản, Điểm; gắn mã định danh, ngày hiệu lực và liên kết nguồn; đối chiếu ngẫu nhiên 50 điều với bản gốc trước khi nạp vào Neo4j.',
'**Bộ đánh giá.** 150 câu do nhóm soạn và kiểm tra chéo: 100 câu có đáp án, 30 câu thiếu căn cứ, 20 câu tấn công. Dữ liệu tinh chỉnh Vistral tách riêng khỏi bộ này.'])
fill(t2,3,[
'**Sản phẩm bàn giao:** Web Portal (hỏi đáp, tìm theo điều luật, so sánh đối chiếu, tóm tắt và phân tích bản án); hệ thống guardrails; báo cáo kiến trúc GraphRAG; báo cáo so sánh mô hình; mã nguồn và Docker.',
'**Tiêu chí nghiệm thu** (mục tiêu đề xuất, đo trên 100 câu test):',
([6000,2600],[
 ['Chỉ số','Mục tiêu'],
 ['Trích dẫn có thật, còn hiệu lực, khớp nguyên văn','100%'],
 ['Nội dung trả lời được căn cứ hỗ trợ (độ trung thực)','≥ 90%'],
 ['Truy hồi đúng điều luật trong 5 kết quả đầu (Recall@5)','≥ 85%'],
 ['Từ chối đúng câu thiếu căn cứ','≥ 95%'],
 ['Từ chối nhầm câu có căn cứ','≤ 10%'],
 ['Thời gian trả lời (95% số câu)','≤ 10 giây']]),
'**Lợi ích.** Doanh nghiệp, người lao động và sinh viên luật tra cứu nhanh hơn và tự kiểm chứng được căn cứ. Kiến trúc có thể mở rộng sang lĩnh vực luật khác.',
'**Giới hạn.** Hệ thống hỗ trợ tra cứu, không thay thế tư vấn của luật sư; thông báo này hiển thị trên giao diện.'])
fill(t2,5,[
'Phân công theo nhóm 4 người; mỗi đầu việc có một người chịu trách nhiệm chính.',
([2500,6100],[
 ['Thành viên','Vai trò và trách nhiệm chính'],
 ['TV1 (Trưởng nhóm)','Kiến trúc, agent và guardrails; chủ trì bộ câu hỏi đánh giá; báo cáo GraphRAG'],
 ['TV2','Thu thập, chuẩn hóa dữ liệu; đồ thị Neo4j; tinh chỉnh Vistral; CI/CD và triển khai'],
 ['TV3','Truy hồi và bốn thí nghiệm; đánh giá hệ thống; báo cáo so sánh mô hình'],
 ['TV4','API và Web Portal; kiểm thử tích hợp; bản phát hành']]),
'Cả nhóm cùng soạn câu hỏi đánh giá, kiểm tra chéo và tổng duyệt.'])
fill(t3,1,[
'20 ngày làm việc, từ 14/12/2026 đến 11/01/2027, nghỉ 01/01/2027. Chi tiết nằm trong file WBS.',
([2450,3650,2500],[
 ['Tuần','Công việc chính','Mốc kiểm tra'],
 ['Tuần 1: 14/12\u00a0\u2013\u00a018/12','Chốt phạm vi, thiết kế, tải văn bản, dựng khung đo, bắt đầu RAG cơ sở và API','Thiết kế và nguồn dữ liệu được duyệt'],
 ['Tuần 2: 21/12\u00a0\u2013\u00a025/12','Chuẩn hóa dữ liệu, nạp Neo4j, khóa bộ câu hỏi, TN1 và TN2, màn hỏi đáp, luồng agent','RAG cơ sở trả lời kèm trích dẫn; đồ thị sẵn sàng'],
 ['Tuần 3: 28/12\u00a0\u2013\u00a004/01','TN3 và TN4, tinh chỉnh Vistral, guardrails, các màn còn lại, kiểm thử hồi quy prompt','Đủ tính năng; chốt cấu hình mô hình'],
 ['Tuần 4: 05/01\u00a0\u2013\u00a011/01','Đánh giá, triển khai, sửa lỗi, viết báo cáo, tổng duyệt','Đạt tiêu chí nghiệm thu; bàn giao']]),
'**Nếu chậm tiến độ:** giữ guardrails, kiểm chứng trích dẫn và hỏi đáp; rút gọn trước tiên là số bản án và thời gian tinh chỉnh Vistral.',
'**Rủi ro mô hình:** nhà cung cấp API thường ngừng phiên bản cũ, nên mã model được kiểm tra ngay tuần 1 và có một nhà cung cấp dự phòng. Riêng BK-LM, nhóm xin giảng viên xác nhận phiên bản; nếu không có, dùng Vistral-7B.'])
c=t3.rows[3].cells[0]
d.core_properties.title='Kế hoạch dự án Legal QA RAG Agent'
d.save(out)
