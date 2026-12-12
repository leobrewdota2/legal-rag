import sys, datetime, copy
from openpyxl import load_workbook
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.formatting.rule import FormulaRule
from openpyxl.utils import get_column_letter as L
from openpyxl.worksheet.datavalidation import DataValidation
src, out = sys.argv[1:3]
wb = load_workbook(src); ws = wb['WBS']
TOPIC = 'Trợ lý Pháp lý Tra cứu và Phân tích Tình huống về An ninh mạng trong Ngân hàng'
A = 'ALL'
T = [
(1,'1. Khởi động và thiết kế'),
(2,'1.1. Chốt phạm vi'),
(3,'1.1.1. Chốt phạm vi và tiêu chí nghiệm thu',1,1,1,'Phiếu phạm vi, tiêu chí nghiệm thu'),
(3,'1.1.2. Chốt danh mục văn bản và kiểm tra hiệu lực',1,2,2,'Danh mục nguồn kèm ngày hiệu lực'),
(2,'1.2. Thiết kế và môi trường'),
(3,'1.2.1. Thiết kế kiến trúc và hợp đồng API',2,2,1,'Sơ đồ kiến trúc, đặc tả API'),
(3,'1.2.2. Thiết kế lược đồ đồ thị tri thức',3,3,1,'Lược đồ nút, quan hệ, thuộc tính'),
(3,'1.2.3. Tạo kho mã, Docker Compose và CI cơ bản',1,2,4,'Kho Git, API chạy được bằng Docker'),
(3,'1.2.4. Cài LM Studio và chạy thử Qwen3.5-2B trên máy nhóm',1,2,3,'Số đo bộ nhớ, tốc độ; cấu hình chạy'),
(3,'1.2.5. Vẽ wireframe giao diện',3,3,4,'Wireframe 4 màn hình'),
(1,'2. Dữ liệu và đồ thị tri thức'),
(2,'2.1. Thu thập và chuẩn hóa văn bản'),
(3,'2.1.1. Tải luật, nghị định và thông tư',3,4,2,'Kho tệp gốc kèm nguồn và ngày tải'),
(3,'2.1.2. Viết bộ tách Chương, Điều, Khoản, Điểm, Phụ lục',5,6,2,'Dữ liệu JSON có mã định danh từng khoản'),
(3,'2.1.3. Đối chiếu ngẫu nhiên 50 điều với bản gốc',7,7,2,'Biên bản kiểm tra, lỗi đã sửa'),
(2,'2.2. Đồ thị tri thức'),
(3,'2.2.1. Dựng đồ thị: cấu trúc, dẫn chiếu, bãi bỏ, hiệu lực',8,9,2,'Đồ thị tri thức và chỉ mục vector'),
(3,'2.2.2. Liên kết điều khoản cũ và mới để so sánh',11,12,2,'Bảng đối chiếu điều khoản giữa các phiên bản'),
(2,'2.3. Bộ câu hỏi đánh giá'),
(3,'2.3.1. Soạn 150 câu hỏi kèm đáp án và điều khoản căn cứ',4,6,5,'Bộ 150 câu (mỗi người góp khoảng 30 câu)'),
(3,'2.3.2. Kiểm tra chéo; khóa 50 câu dev và 100 câu test',7,7,5,'Bộ dev và test đã khóa'),
(3,'2.3.3. Soạn 15 đến 20 tình huống tuân thủ kèm điều khoản áp dụng',8,10,5,'Bộ tình huống kèm điều khoản'),
(1,'3. Thí nghiệm mô hình (CLO1)'),
(2,'3.1. So sánh truy hồi'),
(3,'3.1.1. Dựng khung đo và theo dõi thí nghiệm (MLflow)',3,4,3,'Mã đo Recall@5, MRR@10'),
(3,'3.1.2. Dựng RAG cơ sở chạy từ đầu đến cuối',5,6,3,'RAG cơ sở chạy trên Luật An ninh mạng 2025'),
(3,'3.1.3. Viết ba kỹ thuật chunking',7,7,3,'Chunk cố định, đệ quy, theo cấu trúc luật'),
(3,'3.1.4. TN1: so sánh chunking',8,9,3,'Bảng kết quả TN1'),
(3,'3.1.5. TN2: so sánh embedding tiếng Việt',10,10,3,'Bảng kết quả TN2'),
(3,'3.1.6. TN3: RAG thường, Parent-Document và GraphRAG',11,12,3,'Bảng kết quả TN3, cấu hình được chọn'),
(2,'3.2. So sánh cách dùng mô hình ngôn ngữ'),
(3,'3.2.1. Chuẩn bị các cấu hình prompt và kiểm chứng cho TN4',10,10,2,'Các cấu hình chạy trên cùng Qwen3.5-2B'),
(3,'3.2.2. TN4: so sánh các cách dùng Qwen3.5-2B',13,14,3,'Bảng kết quả TN4, cấu hình được chọn'),
(1,'4. Agent, guardrails và Web Portal'),
(2,'4.1. Agent và guardrails'),
(3,'4.1.1. Luồng agent: hỏi đáp, tóm tắt, phân tích tình huống',8,10,1,'Agent chọn đúng luồng xử lý'),
(3,'4.1.2. Chặn đầu vào và từ chối khi thiếu căn cứ',11,12,1,'Bộ lọc đầu vào bằng mã lệnh'),
(3,'4.1.3. Bộ kiểm chứng trích dẫn',13,14,1,'Mô-đun chặn mọi trích dẫn không khớp nguồn'),
(2,'4.2. Web Portal'),
(3,'4.2.1. Dựng API FastAPI và khung giao diện',4,6,4,'API và khung web chạy được'),
(3,'4.2.2. Màn hỏi đáp có trích dẫn, mở nguyên văn',7,9,4,'Màn hỏi đáp'),
(3,'4.2.3. Màn tìm theo điều luật, lọc theo ngày hiệu lực',10,11,4,'Màn tra cứu'),
(3,'4.2.4. Màn so sánh đối chiếu hai phiên bản',12,13,4,'Màn so sánh, tô màu khác biệt'),
(3,'4.2.5. Màn tóm tắt văn bản và phân tích tình huống',14,15,4,'Màn tóm tắt và phân tích'),
(1,'5. LLMOps, kiểm thử và triển khai (CLO2)'),
(2,'5.1. CI/CD'),
(3,'5.1.1. Mở rộng CI: kiểm thử đơn vị và build Docker',13,13,2,'Pipeline GitHub Actions'),
(3,'5.1.2. Kiểm thử hồi quy prompt bằng runner máy nhóm',14,15,2,'CI chặn thay đổi làm giảm chất lượng'),
(3,'5.1.3. Triển khai tự động bản demo',16,17,2,'Web Portal truy cập được'),
(2,'5.2. Kiểm thử hệ thống'),
(3,'5.2.1. Đánh giá toàn hệ thống trên 100 câu test',15,16,5,'Bảng chỉ số so với tiêu chí'),
(3,'5.2.2. Thử tấn công guardrails',17,18,5,'Kết quả thử và lỗi cần sửa'),
(3,'5.2.3. Kiểm thử tích hợp Web Portal',16,17,4,'Danh sách lỗi đã phân loại'),
(3,'5.2.4. Sửa lỗi, chốt phiên bản và dự phòng',18,19,4,'Bản phát hành v1.0'),
(3,'5.2.5. Chấm tóm tắt và phân tích tình huống trên bộ tình huống',11,13,5,'Bảng kết quả, lỗi cần sửa'),
(1,'6. Báo cáo và bàn giao'),
(2,'6.1. Tài liệu'),
(3,'6.1.1. Viết báo cáo so sánh mô hình',17,18,3,'Báo cáo thực nghiệm CLO1'),
(3,'6.1.2. Viết báo cáo kiến trúc GraphRAG',17,18,1,'Báo cáo kiến trúc CLO2'),
(3,'6.1.3. Viết hướng dẫn cài đặt và sử dụng',18,19,2,'README, hướng dẫn người dùng'),
(2,'6.2. Trình bày'),
(3,'6.2.1. Làm slide và kịch bản demo',19,19,5,'Slide, kịch bản, video dự phòng'),
(3,'6.2.2. Tổng duyệt và bàn giao',20,20,A,'Web Portal, guardrails, báo cáo, mã nguồn'),
]
# ---- config sheet
cf = wb.create_sheet('Cấu hình')
blue = PatternFill('solid', fgColor='4472C4'); inp = PatternFill('solid', fgColor='FFF2CC')
thin = Side(style='thin', color='BFBFBF'); box = Border(thin,thin,thin,thin) if False else Border(left=thin,right=thin,top=thin,bottom=thin)
F = lambda **k: Font(name='Arial', size=11, **k)
cf.sheet_view.showGridLines = False
for c,w in zip('ABCD',(30,30,52,14)): cf.column_dimensions[c].width = w
cf['A1'] = 'Chỉ sửa các ô nền vàng; sheet WBS tự cập nhật.'; cf['A1'].font = F(italic=True)
rows = [('Ngày bắt đầu (D1)', datetime.date(2026,12,14), 'Ngày làm việc đầu tiên; giả định, đổi nếu cần'),
        ('Ngày nghỉ 1', datetime.date(2027,1,1), 'Tết Dương lịch'), ('Ngày nghỉ 2', None, 'Nhập thêm nếu có')]
for i,(a,b,c) in enumerate(rows,3):
    for col,v in zip('ABC',(a,b,c)):
        x = cf[f'{col}{i}']; x.value=v; x.font=F(); x.border=box; x.alignment=Alignment(vertical='center',wrap_text=True)
    cf[f'B{i}'].fill=inp; cf[f'B{i}'].number_format='dd/mm/yyyy'; cf[f'B{i}'].alignment=Alignment(horizontal='center')
for col,v in zip('ABCD',('Mã thành viên','Họ tên','Vai trò','Số đầu việc')):
    x=cf[f'{col}8']; x.value=v; x.font=F(bold=True,color='FFFFFF'); x.fill=blue; x.border=box
roles=['Trưởng nhóm: kiến trúc, luồng xử lý và guardrails','Dữ liệu, đồ thị tri thức và triển khai','Truy hồi và thí nghiệm mô hình','Web Portal, API và tích hợp','Bộ đánh giá, thử guardrails và trình bày']
names=['Nguyễn Văn Hiếu','Trần Ngô Vũ Minh','Nguyễn Thị Thoa','Nguyễn Hiền Lương','Đỗ Hữu Tự']
for i,r in enumerate(roles):
    n=9+i
    for col,v in zip('ABCD',(f'TV{i+1}',names[i],r,f'=COUNTIF(WBS!$H$14:$H${13+len(T)},B{n})')):
        x=cf[f'{col}{n}']; x.value=v; x.font=F(); x.border=box
    cf[f'B{n}'].fill=inp
cf['A15']='Đổi họ tên ở cột B thì cột Người phụ trách của sheet WBS tự đổi theo.'; cf['A15'].font=F(italic=True)
cf['A16']='Cột Task Status để trống nghĩa là chưa bắt đầu.'; cf['A16'].font=F(italic=True)
cf.page_setup.orientation='landscape'; cf.page_setup.paperSize=9; cf.sheet_properties.pageSetUpPr=copy.copy(ws.sheet_properties.pageSetUpPr); cf.page_setup.fitToHeight=0
# ---- WBS
ws['E8']='(Điền tên nhóm)'; ws['E9']=TOPIC
ws['E9'].alignment=Alignment(vertical='center',shrink_to_fit=True)
ws['E7'].number_format='dd/mm/yyyy'
for k in range(11,31):
    c=ws.cell(13,k); c.number_format='dd/mm'
    c.value = "='Cấu hình'!$B$3" if k==11 else f"=WORKDAY({L(k-1)}13,1,'Cấu hình'!$B$4:$B$5)"
first,last=14,13+len(T)
plain={k:ws.cell(20,k)._style for k in range(1,31)}
plain={k:copy.copy(v) for k,v in plain.items()}; bottom={k:copy.copy(ws.cell(45,k)._style) for k in range(1,31)}
for r in range(14,max(45,last)+1):
    for k in range(1,31):
        c=ws.cell(r,k); c.value=None
        st=bottom[k] if r==last else plain[k]
        if k in (6,7,8,9,10) and r==last:
            c._style=copy.copy(plain[k]); b=ws.cell(45,k).border
            c.border=Border(left=c.border.left,right=c.border.right,top=c.border.top,bottom=Side(style='medium'))
        else: c._style=copy.copy(st)
ends={}
for i,t in enumerate(T):
    r=first+i; lv=t[0]; ws.cell(r,1+lv).value=t[1]
    j=i+1
    while j<len(T) and T[j][0]>lv: j+=1
    if lv==3:
        ws.cell(r,6).value=f'={L(10+t[2])}$13'; ws.cell(r,7).value=f'={L(10+t[3])}$13'
        ws.cell(r,8).value='Cả nhóm' if t[4]==A else f"='Cấu hình'!$B${8+t[4]}"
        ws.cell(r,9).value=t[5]
    else:
        ws.cell(r,6).value=f'=MIN(F{r+1}:F{first+j-1})'; ws.cell(r,7).value=f'=MAX(G{r+1}:G{first+j-1})'
    for k in (6,7): ws.cell(r,k).number_format='dd/mm/yyyy'
    ws.cell(r,9).alignment=Alignment(vertical='center',horizontal='left',wrap_text=True,indent=1)
    ws.cell(r,8).alignment=Alignment(vertical='center',horizontal='center',wrap_text=True)
    ws.row_dimensions[r].height=18
    if lv<3:
        for k in range(2,11):
            f=copy.copy(ws.cell(r,k).font); ws.cell(r,k).font=Font(name=f.name,size=f.size,bold=True)
            ws.cell(r,k).fill=PatternFill('solid',fgColor='D9E2F3' if lv==1 else 'F2F2F2')
ws.column_dimensions['E'].width=60; ws.column_dimensions['I'].width=48
ws.column_dimensions['F'].width=16; ws.column_dimensions['H'].width=20
rng=f'K{first}:AD{last}'
for col,color in (('B','1F4E79'),('C','2E75B6'),('D','9DC3E6')):
    ws.conditional_formatting.add(rng,FormulaRule(formula=[f'AND(${col}{first}<>"",K$13>=$F{first},K$13<=$G{first})'],fill=PatternFill('solid',bgColor=color,fgColor=color)))
ws.data_validations.dataValidation=[]
dv=DataValidation(type='list',formula1='$J$3:$J$5',allow_blank=True); dv.add(f'J{first}:J{last}'); ws.add_data_validation(dv)
ws.print_title_rows='11:13'; ws.print_area=f'A1:AD{last}'; ws.page_setup.fitToHeight=1; ws.page_setup.fitToWidth=1
wb.active=0; wb.save(out)
# checks
for p in (1,2,3,4,5):
    d={}
    for t in T:
        if t[0]==3 and t[4]==p:
            for x in range(t[2],t[3]+1): d.setdefault(x,[]).append(t[1][:6])
    print('TV',p,'idle',[x for x in range(1,21) if x not in d],'overlap',{x:v for x,v in d.items() if len(v)>1})
print(len(T),last)

