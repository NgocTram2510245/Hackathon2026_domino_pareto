# TrustGate AI — Đội Domino Pareto (Hackathon HCMUTE 2026)

> **Verify the website. Verify the QR. Verify the payment.**
> Hệ thống phát hiện website giả mạo trường đại học và xác minh yêu cầu thanh toán học phí (đặc biệt là đích chuyển tiền mã hóa trong mã VietQR) **trước khi người dùng chuyển tiền**.

---

## Kiến trúc 4 lớp (**Action Consistency Verification**)

Thay vì chỉ dựa vào blacklist hay để AI phán đoán cảm tính, TrustGate AI đối chiếu nhất quán **CLAIM – ACTION – DESTINATION – EVIDENCE** qua một Backend FastAPI dùng chung cho **Web App** và **Chrome Extension (MV3)**:

1. **Lớp 1 — Xác minh tên miền (`backend/verifier.py`):** Chuẩn hóa hostname (`urlsplit`, IDNA), so khớp ranh giới tên miền chính thức/đối tác/mạo danh và phát hiện tên miền na ná (*look-alike*).
2. **Lớp 2 — AI trích xuất ngữ cảnh (`backend/ai_extractor.py`, `backend/llm_provider.py`):** Hybrid giữa regex cục bộ (STK, BIN, số tiền, MSSV, mã hóa đơn) và **Gemini API** hiểu ngữ nghĩa tiếng Việt tự nhiên. Dữ liệu cá nhân được **che cục bộ (Local PII Redaction)** trước khi gửi LLM, mọi claim phải kèm trích dẫn nguyên văn qua **Semantic Evidence Guard**, và tự động fallback cục bộ khi không có key hoặc mất mạng.
3. **Lớp 3 — Giải mã & phân tích VietQR (`extension/`, `backend/qr_decoder.py`, `backend/vietqr_parser.py`):** Extension quét DOM và viewport bằng `jsQR` (Web Worker); Backend giải mã ảnh upload bằng chuỗi `OpenCV` đa pass (thêm *quiet zone*, phóng `2×`, *Otsu*, *Adaptive Gaussian*, đảo cực) và phân tích chuẩn TLV + kiểm tra `CRC-16` cho cả VietQR tĩnh (`11`) và động (`12`, đối chiếu MSSV trong tag `62.05`).
4. **Lớp 4 — Đối chiếu bằng chứng (`backend/verification.py`, `backend/official_guidance.py`):** Luật xác định (`R01–R14`) trả về **`RED` / `YELLOW` / `GREEN`** kèm mã bằng chứng truy vết (`WEB_xx`, `QR_xx`, `KB_xx`, `DOC_xx`) và che định danh cá nhân trong phản hồi công khai (`backend/scan_privacy.py`).

---

## Chạy nhanh 1-Click & Demo

### 1. Khởi động Backend + Web App + Bộ demo 1
Bấm đúp **`run_demo.bat`** (bật `TRUSTGATE_DATA_MODE=demo`, lắng nghe cục bộ tại `127.0.0.1:8000`):
* **Web App:** <http://127.0.0.1:8000> (gồm 5 nút demo 1-click gọi API thật: *Hợp lệ · Tên miền giả · QR bị tráo · Đối tác lạ · AI ngữ cảnh*)
* **Bộ demo 1 (4 trang HTML chuẩn):** <http://127.0.0.1:8000/demo/>
* **Swagger API docs:** <http://127.0.0.1:8000/docs>
* **Người thân nhờ chuyển tiền gấp — Sổ tin cậy (trang cho điện thoại):** <http://127.0.0.1:8000/static/nguoi-than.html> (xem mục 4)

*(Ghi chú: `run.bat` dùng để khởi động server theo cấu hình `TRUSTGATE_DATA_MODE=official` trong `backend/.env`.)*

### 2. Khởi động Bộ demo 2 — Cổng học phí mô phỏng (`university-payment-simulation/`)
Trang React/Vite tái hiện giao diện giống cổng thanh toán học phí thật của trường (dữ liệu tổng hợp):
```powershell
cd university-payment-simulation
npm.cmd ci
npm.cmd run dev
```
Mở trên Chrome/Edge (`*.localhost` tự trỏ về máy cục bộ, không cần sửa file `hosts`):
* `http://demo-ute.localhost:5173` → **GREEN** (tài khoản trường `000DEMOFEE`)
* `http://demo-ute-hocphi.localhost:5173` → **RED** (trang nhái tên miền & tráo QR sang `000DEMOSWAP`)
* `http://127.0.0.1:5173` → **YELLOW** (tên miền chưa có trong danh mục)

### 3. Cài Chrome Extension (MV3)
1. Mở `chrome://extensions` và bật **Developer mode**.
2. Chọn **Load unpacked** → trỏ vào thư mục `extension/`.
3. Mở bất kỳ trang demo nào, bấm biểu tượng **TrustGate AI** → **Quét trang này** → **Xem chi tiết trên Web App**.

### 4. Người thân nhờ chuyển tiền gấp — Sổ tin cậy (trang cho điện thoại)
Mở <http://127.0.0.1:8000/static/nguoi-than.html> (thu cửa sổ về cỡ điện thoại hoặc bật chế độ thiết bị di động trong DevTools). Kẻ gian có thể chiếm nick Zalo/Facebook, giả giọng và khuôn mặt, nhưng tiền vẫn phải vào một tài khoản. Trang đọc mã QR **ngay trên máy** (jsQR, cùng bộ đọc với Extension), kiểm VietQR + CRC theo cùng luật với `backend/vietqr_parser.py`, rồi so tài khoản nhận với **Sổ tin cậy**: các tài khoản người thân mà người dùng đã gọi điện xác minh, lưu trong trình duyệt (`localStorage`). Ảnh, tin nhắn và sổ không gửi lên máy chủ.
* **Mẹ · đúng tài khoản** → **GREEN** (hiện gọn, không làm phiền)
* **Nick Mẹ bị chiếm · tài khoản lạ** → **RED** (hộp cảnh báo chặn màn hình + nút gọi lại bằng số đã lưu)
* **Chị Lan · chưa có trong sổ** → **YELLOW** (một dòng hướng dẫn + một nút, xác minh xong mới lưu vào sổ)

Luật: khớp tài khoản đã lưu → GREEN; khác tài khoản đã lưu → RED; chưa lưu → YELLOW. Phần tìm dấu hiệu trong tin nhắn (gấp, mượn, đang họp, tài khoản của bạn…) là **dò từ khóa, không phải AI**, chỉ để tham khảo và không quyết định kết quả. Có chế độ hiển thị **Đơn giản / Chi tiết** (bằng chứng `QR_01`, `SO_xx`, `MSG_xx`). Dữ liệu mẫu tổng hợp: ngân hàng `000000`, tài khoản `000DEMOME`/`000DEMOLA`, số điện thoại `000…`; ảnh QR mẫu tạo bằng `.venv\Scripts\python.exe -m demo.relative.generate`. Thêm `?demo=ok`, `?demo=hacked` hoặc `?demo=unknown` vào địa chỉ để chạy thẳng một kịch bản khi quay video.

---

## Cấu hình và kiểm tra Gemini API (tùy chọn)
1. Tạo API key miễn phí tại [Google AI Studio](https://aistudio.google.com/apikey).
2. Sao chép `backend/.env.example` thành `backend/.env` (file `.env` đã được `.gitignore` loại trừ khỏi Git) và điền `GEMINI_API_KEY=...` (hoặc đặt biến môi trường).
3. Chạy kiểm tra live:
```powershell
.\.venv\Scripts\python.exe -m eval.check_gemini_live
```
Nếu bỏ trống key hoặc mất Internet, `POST /api/scan` tự động chuyển sang trích xuất cục bộ (`extraction_source="fallback"`).

---

## Kiểm thử & Benchmark Ablation (dữ liệu tổng hợp)
```powershell
# Toàn bộ unit test & integration test
.\.venv\Scripts\python.exe -m pytest -q

# Bộ benchmark đối chiếu QR (32 ca, decoder thật)
.\.venv\Scripts\python.exe -m eval.dev2

# Benchmark Ablation 3 mức (chứng minh vai trò lớp đọc QR)
.\.venv\Scripts\python.exe -m eval.ablation
```

| Cấu hình | Phát hiện gian lận (RED) | Bắt mâu thuẫn QR / chính sách | Báo đỏ nhầm (FP) | Khớp verdict (32 ca) | Độ trễ p95 |
|---|---:|---:|---:|---:|---:|
| 1. Domain Only | 1/11 (9%) | 0/10 (0%) | 0/6 | 16/32 | 0.5 ms |
| 2. Domain + Context (không đọc QR) | 1/11 (9%) | 0/10 (0%) | 0/6 | 16/32 | 0.5 ms |
| 3. TrustGate AI Full (4 lớp) | **11/11 (100%)** | **10/10 (100%)** | **0/6** | **32/32** | 83.6 ms |

### Đo riêng giá trị của Gemini (14 câu tiếng Việt, nhãn gán tay)
Mỗi câu chạy qua đúng `POST /api/scan` hai lần: chỉ regex, rồi regex + Gemini thật. Câu hỏi được trả lời: lớp AI giúp được gì mà luật cố định không làm được.
```powershell
# Cần GEMINI_API_KEY trong backend/.env
.\.venv\Scripts\python.exe -m eval.ai_value
# Chỉ regex, không gọi mạng
.\.venv\Scripts\python.exe -m eval.ai_value --offline
```

| Chỉ số (1 lượt chạy, 12/12/2026) | Chỉ regex | Regex + Gemini |
|---|---:|---:|
| Hiểu đúng yêu cầu đóng học phí | 3/11 | **9/11** |
| Nhận đúng phương thức thanh toán | 6/11 | **10/11** |
| Kết luận đúng nhãn | 5/14 | **8/14** |
| Bắt được ca lừa đảo (ĐỎ) | 2/6 | 3/6 |
| Báo XANH nhầm / ĐỎ nhầm | 0 / 0 | 0 / 0 |

Dữ liệu tổng hợp, quy mô nhỏ; Gemini có thể trả lời khác nhau giữa các lần chạy. Giới hạn đã biết: ở ca A1, regex đọc nhầm tên ngân hàng thành "để thanh toán" nên kết luận VÀNG thay vì XANH.

---

## Tài liệu liên quan
* [Brief 1 trang (chuẩn bị nộp BGK)](docs/BRIEF_1_TRANG.md)
* [Tài liệu bàn giao sản phẩm](docs/BAN_GIAO_SAN_PHAM.md)
* [API Contract](docs/api_contract.md) · [Hướng dẫn DEV 3 & Checklist Extension](docs/dev3.md) · [Báo cáo QR Acquisition](docs/QR_ACQUISITION.md)
* [Ghi nhận nguồn tham khảo bên thứ ba](THIRD_PARTY_NOTICES.md)
