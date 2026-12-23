"""Điền kế hoạch dự án vào mẫu của giảng viên: python tools/plan.py "Kế hoạch dự án.docx" <kết quả.docx>"""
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
head(2,['Trưởng nhóm: Nguyễn Văn Hiếu – K25DTCN287','Thành viên: Trần Ngô Vũ Minh – K25DTCN298; Nguyễn Thị Thoa – K25DTCN315; Nguyễn Hiền Lương – K25DTCN295; Đỗ Hữu Tự – K25DTCN311'],False)
head(3,['Trợ lý Pháp lý Tra cứu và Phân tích Tình huống về An ninh mạng trong Ngân hàng'],False)

fill(t1,5,[
'Xây dựng trang web tiếng Việt để tra cứu, hỏi đáp, so sánh, tóm tắt quy định và phân tích tình huống tuân thủ về an ninh mạng trong ngân hàng. Mỗi câu trả lời dẫn tới điều, khoản cụ thể và xem được nguyên văn.',
'**CLO1:** chọn cấu hình bằng thực nghiệm, qua bốn phép so sánh về cách cắt đoạn, embedding, cách truy hồi và cách dùng mô hình ngôn ngữ.',
'**CLO2:** xây dựng GraphRAG, cơ chế chống bịa trích dẫn và bộ lọc đầu vào, đóng gói Docker, CI/CD và kiểm thử hồi quy khi sửa lời nhắc.',
'**Trích dẫn chính xác 100%** được nghiệm thu như sau: mọi trích dẫn hiển thị phải trỏ tới một điều, khoản có thật trong kho dữ liệu, còn hiệu lực tại ngày được hỏi và khớp nguyên văn. Câu trả lời không đạt bị chặn và thay bằng lời từ chối.'])
fill(t1,7,[
'Mô hình ngôn ngữ thường bịa số điều luật hoặc dẫn văn bản đã hết hiệu lực. RAG thông thường giảm được lỗi này nhưng còn hai hạn chế: cắt văn bản làm mất cấu trúc điều, khoản, và bỏ sót quan hệ dẫn chiếu, sửa đổi giữa các văn bản.',
'Dự án tách văn bản luật thành cây điều, khoản có ngày hiệu lực, tìm kiếm kết hợp từ khóa và ngữ nghĩa, dùng đồ thị dẫn chiếu để hiện các quy định liên quan, rồi kiểm chứng từng trích dẫn bằng mã lệnh trước khi hiển thị. Mô hình ngôn ngữ chạy cục bộ bằng LM Studio, nên câu hỏi không phải gửi ra dịch vụ bên ngoài. Nếu không đủ căn cứ, hệ thống từ chối trả lời.',
'Yếu tố thời gian là trọng tâm: Luật An ninh mạng 2025 thay thế luật năm 2018 từ 01/07/2026, Thông tư 50/2024 bãi bỏ một phần Thông tư 09/2020, rồi Thông tư 77/2025 sửa Thông tư 50/2024. Cùng một câu hỏi có thể có đáp án khác nhau tùy thời điểm.',
'**Bản cập nhật ngày 23/12/2026** của kế hoạch lập ngày 12/12/2026: lịch được kéo đến hạn nộp 17/01/2027, các thay đổi và lý do ghi ở phần Tóm tắt lịch trình.'])
fill(t1,9,[
'**1. Luồng xử lý.** Người dùng chọn chức năng trên trang (hỏi đáp, tra điều luật, so sánh, tóm tắt, phân tích tình huống). Câu hỏi qua bộ lọc đầu vào, được truy hồi theo ngày hiệu lực, mô hình trả lời kèm câu trích nguyên văn, mã lệnh kiểm chứng trích dẫn rồi mới hiển thị.',
'**2. GraphRAG.** Đồ thị được dựng ngay trong Python vì kho nhỏ, máy ít bộ nhớ. Nút là điều, khoản, điểm, phụ lục; cạnh là dẫn chiếu đọc từ câu chữ của luật. Sửa đổi và thay thế được lưu thành nhiều phiên bản của cùng một khoản, mỗi phiên bản có thời gian hiệu lực riêng.',
'**3. Thực nghiệm.** Mỗi thí nghiệm chỉ thay đổi một yếu tố, lấy cấu hình tốt nhất của bước trước. Cấu hình được chọn trên bộ phát triển; bộ kiểm tra 100 câu chỉ chạy một lần để báo cáo.',
([700,2650,3150,2100],[
 ['TN','So sánh','Phương án','Chỉ số'],
 ['1','Cách cắt đoạn','Cố định; đệ quy; theo cấu trúc luật','Recall@5, MRR@10'],
 ['2','Cách tìm kiếm','BM25; vietnamese-bi-encoder; kết hợp hai cách','Recall@5, MRR@10'],
 ['3','Cách truy hồi','RAG thường; Parent-Document; GraphRAG','Số câu tìm đủ căn cứ'],
 ['4','Cách dùng Qwen3.5-2B','Dẫn số nguồn; trích nguyên văn; thêm tên điều','Độ đúng, từ chối đúng, độ trễ']]),
'**4. Chống bịa và bộ lọc đầu vào.** Bộ lọc viết bằng mã lệnh che số định danh cá nhân và chặn câu có lệnh điều khiển AI, câu xin cách tấn công, yêu cầu ngoài tra cứu luật; không dùng NeMo Guardrails vì phải gọi thêm mô hình cho mỗi câu. Bước cuối dùng mã lệnh, không dùng LLM, để đối chiếu từng trích dẫn với nguồn.',
'**5. LLMOps.** Mã, lời nhắc và dữ liệu đánh giá được quản lý phiên bản bằng Git; thí nghiệm ghi bằng MLflow. GitHub Actions chạy kiểm thử và dựng Docker mỗi lần đẩy mã. Kiểm thử hồi quy với Qwen thật chạy trên máy nhóm mỗi lần sửa lời nhắc, vì máy của GitHub không có mô hình.',
'**6. Công nghệ.** Python, FastAPI, giao diện HTML/JavaScript, LM Studio, MLflow, Docker Compose, GitHub Actions. Nhóm dùng Qwen3.5-2B (GGUF, Q4_K_M) cho phù hợp với cấu hình máy. Mã gọi LM Studio qua API chuẩn OpenAI nên đổi mô hình chỉ cần sửa cấu hình.',
'**7. Công cụ hỗ trợ phát triển.** Nhóm dùng Claude Code (AI lập trình của Anthropic) để viết phần lớn mã, soạn bộ câu hỏi phát triển và tra đáp án cho bộ kiểm tra. Nhóm giữ quyền quyết định phạm vi, các quyết định có hệ quả pháp lý và nghiệm thu; chi tiết khai báo trong báo cáo cuối khóa.'])
fill(t2,1,[
'**Phạm vi.** Tập trung vào an ninh mạng và an toàn thông tin ngân hàng để kiểm tra được thủ công. Kho gồm 6 văn bản, 221 điều:',
([2100,6500],[
 ['Nhóm','Văn bản'],
 ['An ninh mạng','Luật An ninh mạng 116/2025/QH15; Nghị định 331/2026/NĐ-CP về bảo vệ an ninh mạng đối với hệ thống thông tin'],
 ['Ngân hàng','Thông tư 09/2020/TT-NHNN về an toàn hệ thống thông tin; Thông tư 50/2024/TT-NHNN về dịch vụ trực tuyến, sửa đổi bởi Thông tư 77/2025/TT-NHNN'],
 ['Bản cũ để đối chiếu','Luật An ninh mạng 24/2018/QH14; Thông tư 50/2024/TT-NHNN trước khi sửa đổi']]),
'**Thu thập.** Tải từ cổng văn bản của Chính phủ, cơ sở dữ liệu quốc gia về pháp luật và trang của Ngân hàng Nhà nước. Danh mục, hiệu lực được đối chiếu với bản gốc.',
'**Sử dụng.** Tách thành Chương, Điều, Khoản, Điểm và Phụ lục; gắn mã định danh và ngày hiệu lực. Kiểm thử tự động bảo đảm không mất dòng nào của file gốc; chỗ nghi sai được liệt kê để nhóm duyệt, không tự sửa. Thông tư 77/2025 là bản quét nên nhóm đối chiếu toàn văn với bản chính thức.',
'**Bộ đánh giá** (ba bộ tách biệt):',
([2300,6300],[
 ['Bộ','Nội dung'],
 ['Phát triển','40 câu cần một điều khoản, 18 câu cần hai điều khoản, 15 câu không có căn cứ. Do công cụ AI soạn, dùng để chọn cấu hình và chỉnh hệ thống'],
 ['Kiểm tra','100 câu sưu tầm từ trang pháp luật, hỏi đáp của ngân hàng, ví điện tử và báo chí: 70 câu có căn cứ, 30 câu không có căn cứ. Căn cứ và đáp án do công cụ AI tra, cả nhóm đối chiếu với văn bản luật. Chỉ chạy một lần'],
 ['Tình huống','20 lời kể sự việc do nhóm soạn kèm điều khoản áp dụng và nghĩa vụ. Chỉ chạy một lần']])])
fill(t2,3,[
'**Sản phẩm bàn giao:** trang web (hỏi đáp, tra điều luật, so sánh văn bản, tóm tắt và phân tích tình huống); bộ lọc đầu vào và chốt kiểm chứng trích dẫn; báo cáo cuối khóa gồm kiến trúc GraphRAG và so sánh các cấu hình; mã nguồn và Docker.',
'**Tiêu chí nghiệm thu** (đo trên bộ kiểm tra 100 câu) và kết quả lần chạy duy nhất ngày 13/12/2026:',
([4600,1700,2300],[
 ['Chỉ số','Mục tiêu','Kết quả'],
 ['Trích dẫn có thật, còn hiệu lực, khớp nguyên văn','100%','55/55 (100%)'],
 ['Nội dung trả lời đúng','≥ 85%','11/70 (16%)'],
 ['Tìm thấy đủ căn cứ trong 5 nguồn','≥ 85%','46/70 (66%)'],
 ['Từ chối đúng câu không có căn cứ','≥ 95%','20/30 (67%)'],
 ['Từ chối nhầm câu có căn cứ','≤ 10%','23/70 (33%)'],
 ['Thời gian trả lời (95% số câu)','≤ 30 giây','34 giây']]),
'Mới đạt tiêu chí trích dẫn. Phần còn lại của kế hoạch tập trung vào việc giải thích nguyên nhân (tìm kiếm với câu cần nhiều điều khoản, mô hình nhỏ đọc hiểu kém) và hoàn thiện sản phẩm, không chỉnh hệ thống theo bộ kiểm tra.',
'**Lợi ích.** Bộ phận CNTT, an toàn thông tin và tuân thủ của ngân hàng tra cứu nhanh hơn và tự kiểm chứng được căn cứ. Kiến trúc có thể mở rộng sang lĩnh vực luật khác.',
'**Giới hạn.** Hệ thống hỗ trợ tra cứu, không thay thế tư vấn của luật sư; thông báo này hiển thị trên giao diện.'])
fill(t2,5,[
'Phân công theo nhóm 5 người; mỗi đầu việc có một người chịu trách nhiệm chính.',
([2500,6100],[
 ['Thành viên','Vai trò và trách nhiệm chính'],
 ['Nguyễn Văn Hiếu (trưởng nhóm)','Kiến trúc, luồng xử lý, bộ lọc đầu vào và kiểm chứng trích dẫn; báo cáo kiến trúc GraphRAG'],
 ['Trần Ngô Vũ Minh','Thu thập, chuẩn hóa dữ liệu; đồ thị tri thức; mô hình LM Studio; Docker và CI/CD'],
 ['Nguyễn Thị Thoa','Truy hồi và bốn thí nghiệm; báo cáo so sánh mô hình'],
 ['Nguyễn Hiền Lương','API và giao diện web (hỏi đáp, so sánh, tóm tắt, phân tích tình huống); kiểm thử tích hợp'],
 ['Đỗ Hữu Tự','Bộ câu hỏi và tình huống đánh giá; chấm điểm trên 100 câu test; thử phá bộ lọc đầu vào; slide và kịch bản demo']]),
'Cả nhóm cùng đối chiếu đáp án, chấm điểm và tổng duyệt.'])
fill(t3,1,[
'Từ 14/12/2026 đến 17/01/2027, nghỉ 01/01/2027. Nộp kế hoạch ngày 31/12/2026; nộp báo cáo cuối khóa và demo ngày 17/01/2027.',
([2300,3800,2500],[
 ['Tuần','Công việc chính','Tình trạng 23/12/2026'],
 ['Tuần 1: 14/12\u00a0\u2013\u00a018/12','Chốt phạm vi, thiết kế, tải văn bản, khung đo, RAG cơ sở và API','Xong, kể cả Docker và CI'],
 ['Tuần 2: 21/12\u00a0\u2013\u00a025/12','Chuẩn hóa dữ liệu, đồ thị, bộ câu hỏi, TN1 và TN2, màn hỏi đáp','Xong; bộ kiểm tra đã chạy và chấm'],
 ['Tuần 3: 28/12\u00a0\u2013\u00a004/01','TN3 và TN4, bộ lọc đầu vào, các màn còn lại, kiểm thử hồi quy; nộp kế hoạch 31/12','Đã xong TN3, TN4, bộ lọc và đủ năm màn'],
 ['Tuần 4: 05/01\u00a0\u2013\u00a011/01','Thử phá bộ lọc đầu vào, chạy trên máy dự phòng, quay video demo, hoàn thiện báo cáo','Đang làm'],
 ['Tuần 5: 12/01\u00a0\u2013\u00a017/01','Tổng duyệt hai lần, hỏi đáp chéo; nộp báo cáo và demo 17/01','Chưa đến']]),
'**Thay đổi so với kế hoạch ngày 12/12/2026:**',
([2600,6000],[
 ['Hạng mục','Thay đổi và lý do'],
 ['Bộ đánh giá','Dự kiến 150 câu do nhóm soạn. Thực tế: bộ phát triển do AI soạn, bộ kiểm tra 100 câu sưu tầm từ nguồn bên ngoài, AI tra đáp án và nhóm đối chiếu, cộng 20 tình huống. 20 câu tấn công thay bằng việc thử phá bộ lọc trực tiếp'],
 ['Luồng agent','Không làm bộ phân loại câu hỏi: mỗi chức năng là một màn riêng, người dùng tự chọn'],
 ['PhoBERT (TN2)','Không so sánh được vì mô hình yêu cầu đăng ký truy cập; TN2 so BM25, bi-encoder và cách kết hợp'],
 ['Kiểm thử hồi quy trong CI','Chạy tay trên máy nhóm, vì máy của GitHub không có LM Studio'],
 ['Lịch','Kéo từ 11/01 đến hạn nộp 17/01/2027']]),
'**Nếu chậm tiến độ:** giữ chốt kiểm chứng trích dẫn, hỏi đáp và demo; rút gọn trước tiên là phần thử phá bộ lọc.',
'**Rủi ro dữ liệu:** Thông tư 09/2020 đang được soạn thảo thay thế, nên nhóm theo dõi và cập nhật trước khi bàn giao.',
'**Rủi ro mô hình:** máy hạn chế nên nhóm chỉ dùng mô hình nhỏ, có thể trả lời sai dù dẫn đúng điều luật. Vì vậy giao diện luôn hiện nguyên văn luật trước, phần AI tóm tắt ở dưới.'])
d.core_properties.title='Kế hoạch dự án LegalRAG'
d.save(out)
