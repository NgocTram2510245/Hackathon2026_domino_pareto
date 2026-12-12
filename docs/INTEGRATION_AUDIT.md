# Audit tích hợp TrustGate

## Phạm vi và baseline

Tích hợp trên `dev1/backend` từ `45694f3`, đối chiếu `origin/codex/qr-verification` tại `7bd8d0e9df1f549f0b89b03daad7b42989a9b588`. GitHub có `main`, `dev1/backend` và `codex/qr-verification` trong lần kiểm tra. `dev1/backend` có API quét thật và tra tài liệu học phí. DEV 2 có VietQR động, ảnh mẫu và quy tắc đối chiếu tham chiếu. Báo cáo test ghi số liệu baseline và nghiệm thu.

| Thành phần | DEV 1 trước tích hợp | DEV 2 | Kết quả tích hợp |
| --- | --- | --- | --- |
| Parser và API · P0 | API chỉ chấp nhận phương thức khởi tạo `11` | Parser hỗ trợ `11` và `12`, cùng TLV bổ sung | Một parser dùng chung. Demo bật QR động, official bật theo cấu hình. |
| Contract và trường động · P0 | Thiếu mã sinh viên, hóa đơn, tham chiếu và mô tả | Core so chuỗi có trích dẫn | Schema thêm trường nullable. Core so nguyên giá trị, API ẩn định danh khi trả JSON. |
| Điều phối · P0 | Tải tài liệu học phí sau khi nhận diện trường | Tách MSSV từ mẫu tham chiếu của registry | Giữ hai bước khi giải quyết conflict `backend/verification.py`. API chuyển kết quả decode cho core một lần. |
| Ghép QR · P0 | Một chỉ dẫn có nhắc QR vẫn có thể ghép ảnh minh họa | Nhận quyết định ghép từ server | Ưu tiên dấu hiệu phủ định, chỉ dẫn gắn QR rõ hoặc tham chiếu cục bộ khớp. Thiếu căn cứ giữ `UNKNOWN`. |
| Quyền riêng tư · P0 | Gửi page text nguyên bản và luồng CSV có dữ liệu bản ghi thô | So định danh cục bộ | Gemini chỉ nhận cụm nghiệp vụ chọn sẵn hoặc số liệu rủi ro tổng hợp của luồng CSV. Khi lỗi chuẩn bị đầu vào, dùng fallback. |
| Danh mục · P1 | Tài khoản chính thức của HCMUT/HCMUTE chưa có dữ liệu | Có danh mục và ảnh tổng hợp dành cho demo | Giữ hai kho riêng. `QR_DESTINATION=UNKNOWN` khi thiếu nguồn tài khoản phù hợp. |
| Giao diện · P1 | `frontend/app.js` dùng các route CSV | Cùng trang starter | Giữ trang CSV, escape nội dung động trước khi render. Chuẩn bị contract và smoke test HTTP cho DEV 3. |

## Giới hạn triển khai

- VietQR động được mở trong demo để nghiệm thu. Bật official sau khi nhóm xác minh quy ước tham chiếu, tài khoản, thời hạn và phạm vi áp dụng của từng trường.
- Giữ bản ghi và chính sách đã xác minh của HCMUT/HCMUTE. Không suy ra danh mục tài khoản từ fixture tổng hợp.
- Giảm thiểu theo trường và cụm được duyệt. Đây là chính sách dành cho biên Gemini và các trường định danh đã hỗ trợ. DEV 3 cần crop/trích xuất tối thiểu trước khi gửi lên backend. Backend local mặc định lắng nghe loopback. Khi triển khai dùng chung cần chính sách xác thực, hạn mức request, lưu trữ và log riêng.
- Frontend TrustGate và Chrome Extension chưa có trong các nhánh đã kiểm tra. Chưa nghiệm thu thao tác người dùng từ giao diện. Node chỉ dùng để kiểm tra cú pháp của frontend CSV.
