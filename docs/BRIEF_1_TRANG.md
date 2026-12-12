# BRIEF 1 TRANG — TrustGate AI (Đội Domino Pareto · Hackathon HCMUTE 2026)

> **Chủ đề:** AI Defense & Anti-Scam (`Nhánh 2: Phishing Detection` + lớp `AI Defense` bảo vệ PII & Grounding)
> **Slogan:** *Verify the website. Verify the QR. Verify the payment.*
> **Tuyên bố khác biệt 1 câu:** Không chỉ kiểm tra tên miền hay blacklist, TrustGate AI **đọc xuyên qua mã VietQR** và đối chiếu nhất quán **CLAIM – ACTION – DESTINATION – EVIDENCE** trước khi tiền rời tài khoản.

---

## Trả lời thẳng 5 câu hỏi định hướng của BGK

1. **Sản phẩm phục vụ ai và giải quyết việc gì?**
   - **Đối tượng:** Tân sinh viên, sinh viên và phụ huynh thanh toán học phí trực tuyến tại Việt Nam.
   - **Nỗi đau có thật:** Theo số liệu Bộ Công an (tài liệu đề thi BTC), thiệt hại do lừa đảo trực tuyến tại Việt Nam năm 2025 ước tính **hơn 8.000 tỷ đồng**; Báo Chính phủ liên tục cảnh báo các chiêu giả mạo website/thông báo thu học phí mùa tựu trường (`03/09/2024` & `05/08/2026`). Website giả giống trang trường tới ~90% và **mã QR là điểm mù** khiến người dùng không biết tiền thực sự đi vào tài khoản nào.
2. **Có gì mới?**
   - **Action Consistency Verification:** Bắt lừa đảo *zero-day* (website chưa từng vào blacklist) thông qua mâu thuẫn giữa trường tự nhận (`CLAIM`), yêu cầu đóng học phí (`ACTION`), đích nhận tiền thật trong VietQR tĩnh/động (`DESTINATION`) và nguồn trường công bố (`EVIDENCE`).
   - **AI Defense ngay trong Anti-Scam:** Che toàn bộ dữ liệu cá nhân (PII) cục bộ trước khi gửi Gemini + **Semantic Evidence Guard** ép trích dẫn nguyên văn, chống Prompt Injection và cảnh báo giả.
   - **Trung thực với sự bất định (`YELLOW`):** Thiếu căn cứ thì trả màu vàng hướng dẫn xác minh thay vì vu khống.
3. **Khác sản phẩm trên thị trường ở đâu?**

| Tiêu chí | Công cụ URL / Blacklist | Chatbot AI hỏi đáp | **TrustGate AI** |
|---|---|---|---|
| Bắt trang giả mới chưa vào blacklist | Không | Hạn chế | **Có** (qua mâu thuẫn đối chứng) |
| Đọc xuyên mã VietQR (STK, BIN, số tiền, MSSV `62.05`) | Không | Không | **Có** (jsQR + OpenCV + TLV/CRC-16) |
| Bắt ca trang đúng hết nhưng **tráo QR** | Không | Không | **Có** (WOW Moment) |
| Chống ảo giác & lộ PII khi gọi LLM | Không | Tùy | **Có** (Local Redaction + Evidence Guard) |

4. **Luồng thực thi chạy ra sao?**
   - `Chrome Extension (MV3) / Web App` → `Lớp 1: Kiểm tra tên miền (IDNA/Look-alike)` + `Lớp 2: AI Context Extraction (Gemini che PII + Fallback cục bộ)` + `Lớp 3: Giải mã & phân tích VietQR (jsQR/OpenCV + TLV/CRC-16)` → `Lớp 4: Đối chiếu Knowledge Base & Evidence Rules (R01–R14)` → `RED / YELLOW / GREEN + Trích dẫn bằng chứng`.
5. **Số đo kiểm chứng thực tế (dữ liệu tổng hợp, đo sau cập nhật cuối):**
   - Bộ kiểm thử tự động `pytest`: **235/235 passed** (bao gồm 38 ca QR decoder & phục hồi ảnh cắt sát mép, ảnh nhỏ `96×96`, tương phản thấp, sáng tối loang lổ, đảo màu; cùng kiểm tra che PII cả ở query lẫn path `/student/<id>/`).
   - Bộ đánh giá lõi `eval.dev2`: **32/32 ca đạt** · Tỷ lệ phát hiện gian lận: **11/11 (100%)** · Báo đỏ nhầm ca hợp lệ: **0/6 (0%)** · Giải mã QR đơn: **29/29 (100%)** · Cảnh báo kèm bằng chứng: **26/26 (100%)** · Gemini live: **[PASS]** (`extraction_source="llm"`).
   - **Bảng Ablation Benchmark (`python -m eval.ablation` — chứng minh giá trị lớp đọc QR):**

| Cấu hình | Phát hiện gian lận (RED) | Bắt mâu thuẫn QR / chính sách | Báo đỏ nhầm (FP) | Khớp verdict (32 ca) |
|---|---:|---:|---:|---:|
| 1. Domain Only | 1/11 (9%) | 0/10 (0%) | 0/6 | 16/32 |
| 2. Domain + Context (không đọc QR) | 1/11 (9%) | 0/10 (0%) | 0/6 | 16/32 |
| **3. TrustGate AI Full (4 lớp)** | **11/11 (100%)** | **10/10 (100%)** | **0/6** | **32/32** |

---

## Safety-by-Design & Giải đáp nhanh 3 câu hỏi khó của BGK

1. **AI nằm ở đâu và bảo vệ quyền riêng tư thế nào?**
   - Gemini chỉ làm nhiệm vụ hiểu ngữ cảnh tiếng Việt tự nhiên trên tối đa 2.500 ký tự văn bản đã được `_provider_context()` che sạch MSSV, STK, SĐT, email, mật khẩu/token ngay tại local. Nếu mất mạng hoặc chưa cấu hình key, hệ thống tự fallback về bộ trích xuất cục bộ để không bao giờ chết demo.
2. **Vì sao không dùng AI Vision đọc QR, và xử lý ảnh QR lỗi/nhỏ/mờ ra sao?**
   - **Cố ý không dùng AI Vision đọc QR** vì AI suy đoán sai 1 chữ số tài khoản là mất tiền. TrustGate dùng chuỗi xử lý ảnh xác định (`jsQR` + Web Worker đa vùng ở Extension; `OpenCV` đa pass ở Backend: thêm viền trắng *quiet zone*, phóng `2×`, chuẩn hóa *Otsu* & *Adaptive Gaussian*, đảo cực) kèm kiểm tra checksum `CRC-16`. Nếu ảnh vẫn mất góc định vị hoặc không đọc được, hệ thống **không đoán mò** mà trả `YELLOW` + mở nút **Chọn ảnh QR** gốc.
3. **Sinh viên ít đóng học phí thì có chịu tải Extension không?**
   - Kiến trúc **1 Core Engine – Đa kênh tiếp xúc**: **Web App** (không cần cài, dùng trên điện thoại/ảnh Zalo) + **Extension** phân phối B2B2C qua trường học/sổ tay tân sinh viên + lộ trình mở rộng sang Bot Zalo/Telegram và tự động phát hiện VietQR cho viện phí, dịch vụ công, mua sắm.

---

## Cách chạy Demo 1-Click
```powershell
# 1. Khởi động Backend + Web App + Bộ demo 1 (http://127.0.0.1:8000)
.\run_demo.bat

# 2. (Tùy chọn) Khởi động Bộ demo 2 — Cổng học phí giả lập giống ~90% cổng thật
cd university-payment-simulation
npm.cmd run dev

# 3. Kiểm chứng kết nối Gemini API thật (khi đã điền GEMINI_API_KEY vào backend/.env)
.\.venv\Scripts\python.exe -m eval.check_gemini_live
```
