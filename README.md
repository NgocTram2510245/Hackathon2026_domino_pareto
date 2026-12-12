# Hackathon Starter Kit

Bộ khung dùng trong ca **Điểm danh, Khai mạc · 07:00–08:30**. Bản ghi và điểm trong bản demo là dữ liệu mẫu. Đội sẽ bổ sung ERD, schema nghiệp vụ và API sau khi chốt đề bài.

## TR-02 · Chạy thử trên Windows

1. Cần Python 3.10 trở lên. Mở PowerShell tại thư mục `starter_kit` rồi chạy `.un.bat`, hoặc nhấp đúp `run.bat` trong File Explorer.
2. Lần đầu script tạo `.venv` và cài thư viện, nên cần Internet. Các lần sau dùng lại môi trường đã cài nếu `requirements.txt` giữ nguyên.
3. Giữ cửa sổ chạy mở. Giao diện mở tại [127.0.0.1:8000](http://127.0.0.1:8000/). Kiểm tra [health](http://127.0.0.1:8000/health) trả `status: ok`, `database: sqlite`, rồi mở [Swagger UI](http://127.0.0.1:8000/docs).
4. SQLite tự khởi tạo ở `backend/starter.sqlite3`. Dùng `Ctrl+C` để dừng. Nếu cổng 8000 đang bận, chạy `.un.bat --port 8001` và thay cổng trong URL.

Giao diện và demo fallback hoạt động offline sau lần cài đầu tiên. Biểu đồ Chart.js, Tailwind CDN và giao diện Swagger tải tài nguyên từ CDN. Khi mất Internet, vẫn đọc được dữ liệu mẫu, chạy demo và kiểm tra đặc tả API thô tại `/openapi.json`.

## TR-03 · Chọn Gemini hoặc xác nhận fallback

- **Fallback:** Trên giao diện, mở **Thử AI → Thử fallback offline**. Kết quả phải có `"source": "fallback"`. Có thể thử **chế độ tự động** khi chưa có key để kiểm tra chuyển sang fallback tự động.
- **Gemini:** Tạo key trong [Google AI Studio](https://aistudio.google.com/apikey). Sao chép `backend/.env.example` thành `backend/.env`, điền `GEMINI_API_KEY` và khởi động lại. Bấm **Thử chế độ tự động** và xác nhận `"source": "gemini"`. `ai_mode: gemini_configured` tại `/health` chỉ xác nhận có cấu hình key.
- Backend dùng fallback khi ép chế độ offline, thiếu key, hết quota, lỗi mạng, quá 10 giây hoặc JSON từ Gemini không hợp lệ. `confidence: 0` ở fallback biểu thị chưa có độ tin cậy do mô hình đánh giá. Key ở backend và `.env` đã được Git bỏ qua.

## TR-01 · Đưa bộ khung lên repo chung

1. Tạo một repo GitHub trống cho đội. Nếu dùng repo riêng tư, ưu tiên mời đúng tài khoản của đồng đội.
2. Để giữ đường dẫn `starter_kit/` trong repo, chạy các lệnh sau tại thư mục cha chứa bộ khung. Thay `TEN_TAI_KHOAN/TEN_REPO` bằng repo của đội.

   ```powershell
   git init -b main
   git add -- starter_kit
   git status --short
   git commit -m "Add Hackathon starter kit"
   git remote add origin https://github.com/TEN_TAI_KHOAN/TEN_REPO.git
   git push -u origin main
   ```

3. Mời Tú, Uyên và Linh vào repo. Kiểm tra cả bốn máy clone hoặc pull được, rồi nhờ mỗi người tạo và push nhánh cá nhân để xác nhận quyền ghi. Nhờ Uyên mở giao diện và thử đủ ba tab.

## Bàn giao

- `backend/main.py` chứa FastAPI, endpoint kiểm tra và endpoint chạy thử AI.
- `backend/database.py` và `backend/models.py` là điểm nối SQLite/SQLAlchemy để Tú bổ sung bảng sau khi chốt ERD.
- `backend/schemas.py` và `backend/ai_service.py` chứa schema demo và luồng Gemini/fallback để Trâm nối tiếp vào dữ liệu thật.
- `frontend/` chứa ba tab Tổng quan, Dữ liệu và Thử AI để Uyên phát triển tiếp.
