# BRIEF 1 TRANG — Đội Domino Pareto (Hackathon HCMUTE 2026)

> **Mục tiêu:** Giúp BGK đọc trong **2 phút** hiểu tường tận toàn bộ ý tưởng, kiến trúc, điểm mới và kết quả thực đo (G3). Điền đầy đủ và xuất ra `BRIEF_1_TRANG.pdf` trước `07:00 13/12`.

## Tên sản phẩm: `[ĐIỀN TÊN SẢN PHẨM]`
* **Chủ đề thi:** `[ĐIỀN CHỦ ĐỀ]`
* **Tuyên bố khác biệt trong 1 câu:** `[ĐIỀN 1 CÂU NGẮN GỌN]`

---

## Trả lời thẳng 5 câu hỏi định hướng của BGK

1. **Sản phẩm phục vụ ai và giải quyết việc gì?**
   - `[Điền đối tượng cụ thể tại Việt Nam + nỗi đau kèm số liệu thực tế]`
2. **Có gì mới?**
   - `[Điền điểm mới: Data Pipeline chuẩn hóa + Hybrid Rules/SQL + AI giải thích bám dữ liệu gốc có Audit Log]`
3. **Khác sản phẩm trên thị trường ở đâu?**
   - `[Dán bảng rút gọn so sánh 3–4 đối thủ/cách làm tay hiện có từ Linh]`
4. **Luồng thực thi chạy ra sao?**
   - `Nguồn dữ liệu (CSV/JSON)` → `Pydantic Validation (lọc dòng bẩn)` → `Idempotency (chặn trùng)` → `SQLite Relational Schema` → `Hybrid SQL/Rules + AI Service (Cache DB + Offline Fallback)` → `FastAPI` → `Dashboard & Audit Trail`
5. **Tối ưu khâu nào so với công cụ hiện có? (Số đo định lượng G3)**
   - Tỷ lệ chặn dữ liệu bẩn/trùng lặp: **`[XX]%`**
   - Độ chính xác trên tập `[40]` mẫu gán nhãn tay: **`[XX]%`**
   - Độ trễ API `p95`: **`[XX] ms`** *(có cache vs không cache)*
   - Thời gian tiết kiệm so với xử lý thủ công: **`[từ X giờ xuống Y giây]`**

---

## Cách chạy Demo 1-Click
```powershell
# Bấm đúp file run.bat hoặc chạy:
.\run.bat
# Mở trình duyệt: http://localhost:8000 (Swagger API: http://localhost:8000/docs)
```
