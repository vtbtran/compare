# SRT Compare & Split Tool (Windows)

Tool đơn giản để **so sánh** và **chia nhỏ** file phụ đề SRT, dành cho Windows.

## Cài đặt

1. Cài đặt Python 3.8+ từ [python.org](https://www.python.org/downloads/).
2. Mở Command Prompt tại thư mục dự án. (Khuyên dùng: tạo và kích hoạt môi trường ảo trước).
   ```bash
   python -m venv venv
   venv\Scripts\activate
   ```
3. Cài đặt các thư viện bắt buộc:
   ```bash
   pip install -r requirements.txt
   ```
4. **Bổ sung các file thực thi (Rất quan trọng)**:
   File `.gitignore` của dự án mặc định bỏ qua các file `*.exe`. Do đó, sau khi clone hoặc tải mã nguồn về máy mới, bạn phải tải thủ công 3 file sau và đặt chúng vào thư mục gốc của dự án (cùng cấp với `app.py`) để tính năng tải/ghép video có thể hoạt động:
   - `aria2c.exe`: Tải bản release dành cho Windows tại [aria2 Github](https://github.com/aria2/aria2/releases).
   - `ffmpeg.exe` và `ffprobe.exe`: Tải bản build cho Windows tại [FFmpeg.org](https://ffmpeg.org/download.html) (tìm trong thư mục `bin` của file zip tải về).

## Sử dụng

```bash
python app.py
```

## Chức năng

- **So sánh SRT**: So sánh 2 file SRT, hiển thị lệch thời gian, tự động sửa lỗi
- **Chia phụ đề**: Chia file SRT lớn thành nhiều nhóm nhỏ để dễ copy
