# Hướng dẫn bật hệ thống

Dự án không tự bật khi mở máy hay mở VS Code. Mỗi lần dùng cần bật hai thứ: LM Studio (chạy Qwen) và trang web. Máy mới chưa cài gì thì làm mục 5 "Cài đặt trên máy mới" trong `TIEN_DO.md` trước.

## Cách nhanh: một lệnh

Mở PowerShell ở thư mục `RAG Project` rồi chạy:

```powershell
powershell -ExecutionPolicy Bypass -File .\runlegalrag.ps1
```

Script tự làm lần lượt:

1. Kiểm tra `.venv`. Nếu trang web đã chạy sẵn thì chỉ mở trình duyệt.
2. Bật máy chủ LM Studio ở cổng 1234 nếu chưa bật.
3. Nạp `qwen3.5-2b` nếu chưa nạp, với context 3011 và 10/24 lớp lên GPU (đổi trong `config/llm.json`). Nếu model đang nạp với context khác thì gỡ ra nạp lại. Trước khi nạp, script kiểm tra RAM trống; dưới 2 GB thì dừng và nhắc đóng bớt ứng dụng.
4. Bật trang web, tự mở http://127.0.0.1:8000 khi sẵn sàng (thường 30 đến 90 giây). RAM trống dưới 1,5 GB thì tự chuyển sang chế độ chỉ tìm theo từ khóa và báo trên màn hình.

Giữ cửa sổ PowerShell mở trong lúc dùng. Bấm **Ctrl+C** để tắt trang.

Tùy chọn thêm sau tên file:

| Tùy chọn | Tác dụng |
|---|---|
| `-NoEmbedding` | Chỉ tìm theo từ khóa, nhẹ hơn khoảng 1 GB nhưng tìm kém hơn một chút |
| `-NoBrowser` | Không tự mở trình duyệt |
| `-Port 8001` | Chạy ở cổng khác khi cổng 8000 đang bận |

Ví dụ: `powershell -ExecutionPolicy Bypass -File .\runlegalrag.ps1 -NoEmbedding`

## Tắt hẳn để giải phóng RAM

Sau Ctrl+C, Qwen vẫn nằm trong LM Studio. Muốn trả lại RAM:

```powershell
& "$env:USERPROFILE\.lmstudio\bin\lms.exe" unload --all
& "$env:USERPROFILE\.lmstudio\bin\lms.exe" server stop
```

## Bật thủ công (khi script báo lỗi)

**Bước 1: LM Studio**

```powershell
& "$env:USERPROFILE\.lmstudio\bin\lms.exe" server start --port 1234
& "$env:USERPROFILE\.lmstudio\bin\lms.exe" ps
```

Nếu `ps` không có `qwen3.5-2b`:

```powershell
& "$env:USERPROFILE\.lmstudio\bin\lms.exe" load qwen3.5-2b --context-length 3011 --gpu 0.42
```

Hoặc trong cửa sổ LM Studio: tab Developer, bật Start Server, chọn model qwen3.5-2b, tab Load: Context Length 3011, GPU Offload 10.

**Bước 2: Trang web**

```powershell
$env:HF_HOME = "$PWD\models"
.\.venv\Scripts\python.exe -m legalrag.web
```

Thêm `--no-embedding` nếu máy thiếu RAM. Đợi cửa sổ báo đang chạy rồi mở http://127.0.0.1:8000.

## Khi có trục trặc

| Dấu hiệu | Cách xử lý |
|---|---|
| Script báo "Chưa có .venv" | Đang đứng sai thư mục, hoặc máy chưa cài: xem mục 5 trong `TIEN_DO.md` |
| Script báo không đủ bộ nhớ, hoặc lỗi OS error 1455 | Đóng bớt Chrome, Zalo... rồi chạy lại, hoặc thêm `-NoEmbedding` |
| Script báo không thấy `lms.exe` | Cài LM Studio và mở nó ít nhất một lần |
| Góc phải trang báo AI chưa sẵn sàng, hỏi không có câu trả lời | LM Studio chưa bật hoặc chưa nạp model: chạy lại script hoặc làm bước 1 |
| Vừa `git pull` hoặc sửa dữ liệu mà trang không đổi | Ctrl+C rồi chạy lại script |
| Báo cổng 8000 đang bận | Thêm `-Port 8001` |
