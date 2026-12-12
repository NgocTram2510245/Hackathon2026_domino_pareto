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

## Audit nghiệm thu ngày 12/12/2026

Đối tượng audit là commit `60881fa` trên `dev1/backend`, có hai parent `45694f3` và `7bd8d0e`. GitHub tại thời điểm kiểm tra có `main`, `dev1/backend` và `codex/qr-verification`. Bản trên GitHub của `dev1/backend` là `45694f3`. Kết quả sau đây áp dụng cho merge commit local.

### Kiểm thử lặp lại

| Phép thử | Kết quả |
| --- | --- |
| `python -m pytest tests/ tests/contract/scan_http.py -q` với key rỗng hoặc provider mock | 171 đạt, 0 lỗi, 0 bỏ qua, 2 cảnh báo deprecation của thư viện |
| `python -m eval.dev2` | 32/32 đúng mức cảnh báo, mã kiểm tra, trạng thái QR và bằng chứng dự kiến. Bộ giải mã đọc 29/29 ảnh QR đơn có thể đọc. Core p95 38,8 ms trong lượt này. |
| Uvicorn thật với dữ liệu tổng hợp | 5/5 ca contract đạt. SV001 `GREEN`, tráo MSSV trên hóa đơn đã ghép `RED`. Trong 8 ca có văn bản, 7 dùng Gemini và 1 dùng fallback. |
| Nguồn trực tuyến | Ca MyBK trả `RED` với kiểm tra hướng dẫn chính thức `PASS`. Ca QR dẫn tới cổng học phí HCMUTE có ngữ cảnh phù hợp trả `GREEN` với kiểm tra hướng dẫn `PASS`. |
| Trình duyệt và Git | Cú pháp JavaScript trang CSV đạt. Preflight HTTP cùng origin cấu hình trả `200`, origin ngoài danh sách trả `400`. Git bỏ qua `backend/.env`. |

### Phát hiện còn mở

| Ưu tiên | Phát hiện và cách tái hiện | Kết quả cần đạt |
| --- | --- | --- |
| P0 | Thêm “Không liên quan đến khoản thu này: mã QR đính kèm.” hoặc “Đây là hình minh họa của một giao dịch khác (mã QR đính kèm).” vào `02-red-swapped`. Cả hai vẫn cho `PAYMENT_CONTEXT=PASS` và `QR_ACCOUNT_MISMATCH=MISMATCH`. Mẫu nhận diện phủ định hiện bỏ sót cách đặt từ khóa QR sau phần diễn giải. | Giữ `PAYMENT_CONTEXT=UNKNOWN` và `YELLOW` nếu thiếu căn cứ độc lập. Thêm ca kiểm thử cho cả hai cách diễn đạt. |
| P0 trước khi dùng dữ liệu thật | Định danh thử nghiệm ở query và fragment bị loại. Cùng chuỗi thử nghiệm vẫn được trả trong path `/student/<id>/tuition` và trường tên ngân hàng nhập tự do. Kiểm thử Gemini đã có xác nhận payload dùng các cụm được chọn, còn phát hiện này thuộc JSON trả về. | Giới hạn URL hiển thị theo phạm vi cần dùng và xác thực giá trị tên ngân hàng, giữ đủ bằng chứng dưới dạng đã che. |
| P1 | Registry `official` có HCMUT và HCMUTE. Cả hai có 0 tài khoản đã xác minh và thiếu mẫu tham chiếu VietQR động. Ca `GREEN` của cổng HCMUTE đối chiếu kênh URL, khác với xác minh tài khoản hoặc hóa đơn VietQR. | Đối chiếu nguồn chính thức của trường trước khi bật VietQR động trong `official`. |
| P1 | Ba nhánh GitHub đã kiểm tra chưa có giao diện quét TrustGate hay Chrome Extension. Đã thử API qua HTTP và kiểm tra trang CSV ở mức cú pháp. | Nghiệm thu chọn QR, xử lý lỗi, hiển thị cảnh báo và liên kết bằng chứng qua client DEV 3. |

Backend demo có thể chạy qua API với các fixture đã đạt. Hai phát hiện P0 và phần dữ liệu đối chứng còn thiếu chặn nghiệm thu trên dữ liệu học phí thật. Audit nghiệm thu này ghi nhận và tái hiện lỗi ở bản hiện hành.

### Nghiệm thu riêng quyết định ghép QR với khoản thu

Chạy 10 request vào `/api/scan` tại commit `60881fa` bằng TestClient, ảnh QR thật từ bộ demo, danh mục tổng hợp, ngày đối chiếu 12/12/2026 và fallback cục bộ. Cả 10 request trả HTTP `200` và `qr.status=DECODED`. Kiểm tra kết luận, `PAYMENT_CONTEXT`, toàn bộ mã `MISMATCH` và liên kết đến bằng chứng trong response. **7/10 ca đạt.**

| Ca kiểm thử | Kết quả thực tế | Đạt |
| --- | --- | --- |
| VietQR tĩnh cùng khoản, thông tin khớp | `GREEN`, `PAYMENT_CONTEXT=PASS` | Có |
| VietQR tĩnh cùng khoản, sai đích nhận | `RED`, `PAYMENT_CONTEXT=PASS`, `QR_ACCOUNT_MISMATCH` và `ACCOUNT_POLICY` | Có |
| VietQR tĩnh, “Ảnh QR đính kèm thuộc biểu mẫu khác và chỉ dùng minh họa.” | `YELLOW`, `PAYMENT_CONTEXT=UNKNOWN` | Có |
| VietQR tĩnh, “Không liên quan đến khoản thu này: mã QR đính kèm.” | `RED`, `PAYMENT_CONTEXT=PASS`, `QR_ACCOUNT_MISMATCH` và `ACCOUNT_POLICY` | Chưa |
| VietQR tĩnh, “Đây là hình minh họa của một giao dịch khác (mã QR đính kèm).” | `RED`, `PAYMENT_CONTEXT=PASS`, `QR_ACCOUNT_MISMATCH` và `ACCOUNT_POLICY` | Chưa |
| Hai khoản học phí, chưa xác định QR thuộc khoản nào | `YELLOW`, `PAYMENT_CONTEXT=UNKNOWN` | Có |
| QR minh họa và tên miền mạo danh đã có bằng chứng | `RED`, `PAYMENT_CONTEXT=UNKNOWN`, chỉ `PAGE_DOMAIN=MISMATCH` | Có |
| VietQR động, cùng mã hóa đơn và sai MSSV | `RED`, `PAYMENT_CONTEXT=PASS`, `QR_STUDENT_ID=MISMATCH` | Có |
| Cùng fixture QR động, thêm ghi chú QR chỉ minh họa | `YELLOW`, `PAYMENT_CONTEXT=UNKNOWN` | Có |
| Cùng fixture QR động, thêm “Không liên quan đến khoản thu này: mã QR đính kèm.” | `RED`, `PAYMENT_CONTEXT=PASS`, `QR_STUDENT_ID=MISMATCH` | Chưa |

Hai biến thể đặt diễn giải trước cụm QR vượt qua `QR_UNRELATED` của DEV 1. Với QR tĩnh, chỉ dẫn thanh toán sẵn có làm `same_payment_request=True`. Với fixture động, API tiếp tục cho phép ghép qua mã hóa đơn khớp. DEV 2 áp dụng các quy tắc đối chiếu sau khi nhận tín hiệu đã ghép khoản. Điều kiện nghiệm thu là cả ba ca còn lỗi trả `PAYMENT_CONTEXT=UNKNOWN` và `YELLOW`, bỏ các kết luận mâu thuẫn phụ thuộc khoản thu. Ca có bằng chứng mạo danh độc lập vẫn phải trả `RED`.

### Xác minh sau khi sửa quyết định ghép QR

DEV 1 tìm dấu hiệu loại trừ và cụm QR trong cùng câu hoặc chú thích, theo cả hai thứ tự. Chú thích xuống một dòng có thể tiếp tục qua dòng kế. Nếu có dấu hiệu loại trừ, API giữ cả ghép theo chỉ dẫn lẫn ghép theo định danh ở trạng thái chưa xác định. DEV 2 vẫn giải mã ảnh và áp dụng quy tắc cho bằng chứng độc lập.

- Trước khi sửa, kiểm thử mở rộng có 6/21 ca chưa đạt, gồm 3 cách diễn đạt thử trên cả QR tĩnh và động. Sau khi sửa, cả 20 biến thể có ghi chú loại trừ đều trả `DECODED`, `PAYMENT_CONTEXT=UNKNOWN`, `YELLOW` và không phát sinh mâu thuẫn phụ thuộc khoản thu. Ca ghi chú về biểu mẫu khác trong câu riêng vẫn trả `GREEN` khi QR khớp.
- Hồi quy toàn backend và HTTP contract đạt **185/185 test**. Bộ đánh giá core DEV 2 đạt **32/32 ca**. Các ca QR cùng khoản có mâu thuẫn và tên miền mạo danh có bằng chứng vẫn trả `RED`.
- Dữ liệu dùng trong kiểm thử là tổng hợp. Cơ chế nhận diện dựa trên các cụm tiếng Việt có trong văn bản và cách phân đoạn chú thích. Các trang có bố cục khó xác định ảnh thuộc khoản nào vẫn cần bằng chứng ghép khoản từ dữ liệu trang hoặc thao tác chọn QR.
