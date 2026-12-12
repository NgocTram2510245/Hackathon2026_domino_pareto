# API Harness

`POST /api/scan` dùng cùng `ScanRequest` và `ScanResponse`. Xem OpenAPI ở `/docs` và contract cũ ở [docs/api_contract.md](../api_contract.md).

| Dữ liệu bổ sung | Quy tắc |
| --- | --- |
| `qr_candidates` | Nếu gửi chi tiết, cung cấp từ 2 payload khác nhau và tối đa 5 đối tượng `{payload, nearby_text?}`. Dùng với `qr_scan_status: MULTIPLE`. Không dùng cùng ảnh hoặc mã đơn. Nhãn chỉ hỗ trợ loại trừ. |
| `browser_qr_status` | Trạng thái đọc mã do trình duyệt quan sát, chẳng hạn `QR_NOT_FOUND`, `QR_RECOVERY_SUCCESS`, `QR_CAPTURE_UNAVAILABLE`, `QR_UNSUPPORTED_FORMAT`. |
| `journey` | `{token, step}` với capability bí mật 64 ký tự hex. Client chỉ gửi khi người dùng chọn theo dõi. |
| `scan_id`, `verification_status` | ID lượt quét, cùng `COMPLETED` hoặc `LIMITED`. Giữ `status` là verdict GREEN/YELLOW/RED. |
| `reason_codes`, `missing_evidence`, `conflicting_evidence` | Mã và danh sách trường kiểm tra cho biết bằng chứng còn thiếu hoặc mâu thuẫn. Xem thông tin và provenance trong `checks` và `evidence`. |
| `harness` | Danh sách công cụ đã chạy, trace, recovery, số lần gọi model, tổng thời gian và trạng thái ghép QR. Tắt Harness trả `null`. |
| `harness.ai_analysis` | `status` là `NOT_CONFIGURED`, `SKIPPED`, `USED` hoặc `FALLBACK`. Kèm tên model đã kiểm tra định dạng, `calls`, lý do và mã lỗi đã lọc. Có dữ liệu này cả khi tắt trace. |
| `journey` trong response | Bước đã quan sát, trạng thái và tên trường khác nhau. Capability và giá trị định danh được giữ riêng. |

Dữ liệu ảnh PNG/JPEG tối đa 3 MiB sau giải base64. Middleware giới hạn phần thân request ở chiều dài base64 tối đa cộng 256 KiB, kể cả khi truyền theo chunk. Trả `413` nếu vượt giới hạn và `422` nếu input không hợp lệ. Lỗi công cụ có thể trả `200` với verdict giới hạn và mã lỗi đã lọc. Mock API vẫn yêu cầu cờ opt-in riêng.

`POST /api/journey/clear` nhận `{"token":"<64 ký tự hex>"}`, xóa bản ghi trong bộ nhớ nếu có và trả `{"cleared":true}`. Có thể gọi lại an toàn.

Client cũ vẫn đọc `status`, `summary`, `qr`, `extracted`, `checks` và `recommendation`. Handoff Extension chuyển nguyên kết quả đã lọc sang Web App, giữ cùng `scan_id`.

Tool event bổ sung `retryable`. Harness chỉ retry khi transport xác định lỗi có khả năng phục hồi. HTTP 400/401/403/404/429 kết thúc lần gọi đó. Lỗi máy chủ 5xx, mạng, timeout và sai JSON/schema chịu giới hạn retry. `reason_codes` bổ sung mã lỗi thực tế hoặc ngân sách kết thúc, giúp phân biệt lỗi công cụ với hết bước/thời gian.
