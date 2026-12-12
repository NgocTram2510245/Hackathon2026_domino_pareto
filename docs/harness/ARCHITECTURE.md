# Kiến trúc TrustGate AI Harness

Baseline xử lý QR → trích xuất ngữ cảnh → chạy core. Bản Harness dùng cùng đầu vào nhưng chọn công cụ theo dữ liệu sẵn có, chất lượng liên kết với khoản thu, nguồn đối chứng và giới hạn của lượt quét.

```mermaid
flowchart TD
  A["Extension · DOM và QR worker cục bộ"] --> C["POST /api/scan · Pydantic"]
  B["Web App · URL, văn bản, ảnh đã chọn"] --> C
  C --> D["ScanState · ID, thời hạn và nhật ký"]
  D --> E["QR tùy đầu vào · raw, nhiều mã, ảnh"]
  D --> F["Registry và trích xuất cục bộ"]
  F -->|"Còn thiếu ngữ nghĩa"| G["Gemini với dữ liệu đã tối thiểu hóa"]
  G -->|"Lỗi hoặc thiếu bằng chứng"| F
  F --> H["Ghép khoản và tra tài liệu nếu phù hợp"]
  E --> H
  H --> I["Core kiểm tra nhất quán và nguồn đối chứng"]
  I --> J["Đối chiếu các bước có capability khi được bật"]
  J --> K["Kết luận và bằng chứng đã lọc"]
```

- **State và routing.** `ScanState` tách riêng từng lượt. Thiếu text bỏ qua extractor, thiếu ảnh bỏ qua OpenCV, đủ claim theo quy tắc bỏ qua Gemini. Thời gian ứng dụng tối đa mặc định 20 giây, số bước 12, model tối đa hai lượt và tối đa một retry. Semaphore giới hạn tám bước chạy đồng thời và từ chối thực thi khi đã hết công suất. Cuộc gọi đã bắt đầu có thể hoàn tất trong worker sau khi lượt scan trả về. Kết quả trễ không nhập lại state.
- **Evidence.** Trích dẫn trang ghi nhận quan sát. Nguồn danh mục đã được thẩm định theo scope và hiệu lực. CRC kiểm tra toàn vẹn cấu trúc. Tách tên người nhận quan sát được khỏi đích BIN/tài khoản đã khớp danh mục. Evidence ID liên kết checks và các bước có bằng chứng.
- **Recovery.** DOM giải mã với nhiều đầu vào và thử đọc ảnh CORS khi được phép. Capture qua `activeTab` chuyển bitmap vào worker của Extension. Gemini retry lỗi tạm thời và response sai định dạng, sau đó dùng trích xuất cục bộ. Lỗi quota hoặc quyền dừng gọi nhà cung cấp.
- **Journey.** Người dùng tạo capability trong tab và quét các bước. Backend đối chiếu ở phạm vi trường xác định được và origin có nguồn phù hợp. Các định danh được HMAC trước khi giữ trong bộ nhớ. Baseline theo hành trình được giữ đến TTL hoặc đến khi người dùng xóa.
- **Decision.** Core kiểm tra điều kiện bắt buộc và mâu thuẫn. Harness đưa trường hợp chưa kết thúc hoặc thiếu công cụ về YELLOW. Một mâu thuẫn hành trình có thể tạo RED. Cấu hình official và demo dùng cùng core và registry riêng.
