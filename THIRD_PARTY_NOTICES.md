# Nguồn tham khảo TrustGate AI

| Bản checkout cục bộ | Commit | Giấy phép của dự án | Phần đã đối chiếu |
| --- | --- | --- | --- |
| Repo1 · `AmulyaKaushik/ScamGraph` | `1841aefa7bf468f40c3afeb7a8b52427d110478a` | Chưa xác nhận. Thư mục gốc thiếu tệp giấy phép dự án. | `run.py`, `scamgraph/api.py` cho cách khởi động FastAPI, health và schema phản hồi. `scamgraph/agent.py` cho kế hoạch provider. |
| Repo2 · `MahijithMenon/hackathon-scamgraph` | `d7cccd7a27dfa271ec6b39d316d026bc281c8340` | Chưa xác nhận. Thư mục gốc thiếu tệp giấy phép dự án. | `src/lib/extract.ts`, `src/lib/normalize.ts`, `src/lib/ai/` cho kế hoạch trích xuất, chuẩn hóa, provider và grounding. |

Baseline FastAPI và dữ liệu mock TrustGate được triển khai riêng theo contract của nhóm, dựa trên backend sẵn có trong workspace chính. Mã và dữ liệu của hai checkout chỉ được đọc để tham khảo.

## jsQR 1.4.0

Decoder Apache-2.0 của [jsQR](https://github.com/cozmo/jsQR/tree/v1.4.0) được đóng gói tại `extension/vendor/jsQR.js` cùng giấy phép `extension/vendor/jsQR.LICENSE` (bản sao giống hệt tại `frontend/vendor/` cho trang Sổ tin cậy). TrustGate thêm tín hiệu khi tìm thấy cụm định vị, cô lập tùy chọn mỗi lần gọi và từ chối trả chuỗi không đầy đủ khi gặp chế độ QR chưa hỗ trợ.
