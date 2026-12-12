# Chạy demo

Từ thư mục gốc trên Linux/WSL:

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
TRUSTGATE_DATA_MODE=demo HARNESS_ENABLED=1 OFFICIAL_SOURCE_VERIFICATION_ENABLED=1 \
  .venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Web App dùng cùng cổng backend. Trong Chrome, mở `chrome://extensions`, bật **Developer mode**, rồi **Load unpacked** thư mục `extension`. Giữ backend trên cổng 8000 để khớp cấu hình Extension.

Trong cửa sổ terminal khác:

```bash
cd university-payment-simulation
npm install
npm run dev
```

Mở [hồ sơ học phí mô phỏng SV001](http://demo-ute.localhost:5173/student-payment?student_id=SV001), chọn VNPAY mô phỏng rồi nhấn **Thanh toán** để mở màn QR và quét bằng Extension. Khung hóa đơn cung cấp học kỳ I, năm học 2026–2027 và đối tượng đại học chính quy để truy xuất thông báo HCM-UTE. QR và hóa đơn thuộc cổng mô phỏng. Nguồn công văn là [Phòng Kế hoạch – Tài chính HCM-UTE](https://fpo.hcmute.edu.vn/bai-viet/thong-bao-ve-viec-hoan-thanh-nghia-vu-nop-hoc-phi-hoc-ky-i-nam-hoc-2026-2027).

Ca [QR sai đích](http://demo-ute.localhost:5173/student-payment?student_id=SV001&scenario=destination) dùng cùng kỳ thu. Cuộn để thấy toàn bộ mã trước khi quét. Kiểm tra số tiền cá nhân vẫn dựa vào hồ sơ sinh viên, còn kiểm tra QR dùng dữ liệu mô phỏng.

`TRUSTGATE_DATA_MODE=official` chuyển sang registry đích thanh toán thực tế. Giữ `OFFICIAL_SOURCE_VERIFICATION_ENABLED=1` để truy xuất văn bản trường. Các cấu hình nằm trong `backend/.env.example`.
