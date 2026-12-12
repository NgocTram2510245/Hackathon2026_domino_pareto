# TrustGate · QR và xác minh học phí

Từ thư mục gốc, dùng PowerShell để chạy phần Dev 2 độc lập.

```powershell
.\.venv\Scripts\python -m pip install -r backend/requirements.txt
.\.venv\Scripts\python -m demo.verify_qr demo/assets/account-a.png
.\.venv\Scripts\python -m demo.verify_qr demo/assets/account-b.png
.\.venv\Scripts\python -m eval.dev2
.\.venv\Scripts\python -m pytest -q
```

Hai lệnh demo dùng chung một trích xuất đã gắn nhãn. OpenCV đọc từng PNG khi chạy. A phải khớp, B phải báo tài khoản khác mặc dù cùng số tiền. Lệnh đánh giá đọc các nhãn ở `eval/dev2_ground_truth.json` và trả exit code 1 nếu sai. Định danh, BIN và hostname trong demo là dữ liệu tổng hợp. Kết quả CLI ghi rõ `extraction_source="fixture"`.

## Bàn giao cho Dev 1

[Contract đã chốt và 5 fixture HTTP dùng chung](api_contract.md) là tài liệu nghiệm thu cho Web App, Extension và Dev 1.

Trong `POST /api/scan`, gọi `verify_payment` sau bước trích xuất, kiểm tra quote và kiểm tra domain. Hàm nhận dict hoặc Pydantic model, giải mã ảnh đúng một lần và trả dict có thể đưa thẳng vào JSON response.

```python
from backend.verification import verify_payment

result = verify_payment(
    domain, guarded_extracted, request.qr_image_base64,
    same_payment_request=single_payment_confirmed,
)
result["extraction_source"] = extraction_source
result["processing_time_ms"] = total_scan_ms
```

- `single_payment_confirmed` là bool do server xác định sau khi ghép ảnh với **một yêu cầu cụ thể**. Nếu còn nhiều lựa chọn hoặc chưa xác định được, truyền `False`. Tham số này ưu tiên hơn mọi cờ xuất hiện trong kết quả AI. Tổng thời gian tính từ đầu request, gồm cả thời gian trích xuất.
- Kết quả gồm `status`, `summary`, `recommendation`, `university`, `data_mode`, `domain`, `extracted`, `qr`, `checks` và `evidence`. Các ID bằng chứng chỉ có giá trị trong một lần quét. Với `QR_ACCOUNT_MISMATCH`, hai ID dẫn đến quote tài khoản trên trang và giá trị tài khoản đã giải mã có CRC hợp lệ.
- Để tích hợp từng bước, các hàm `decode_qr(image)`, `parse_vietqr(payload)`, `find_university(id)` và `verify_consistency(domain, extracted, qr, school)` vẫn dùng được. Dev 1 có thể dùng chung `backend.verifier.check_location(url, school, destination=True)` cho QR URL. Kết quả là cặp trạng thái và đối tượng nguồn đối chứng hoặc `None`. Dùng `load_universities()` để lấy danh mục và `find_bank(name)` để tra BIN theo tên hoặc alias chính xác.
- `decode_qr` nhận bytes PNG/JPEG, base64 chuẩn, data URI hoặc `None`. Giới hạn 3 MiB, 8 triệu pixel và 8.192 pixel mỗi chiều. Ảnh có nhiều mã được phát hiện trả `UNREADABLE / SELECT_ONE_QR`. QR URL chỉ được phân tích cục bộ.
- `extracted` là dict **đã qua evidence guard**. Dev 1 chịu trách nhiệm đối chiếu từng quote và giá trị với văn bản gốc. Dùng chuỗi cho account và BIN, số nguyên VND cho amount. `evidence_quotes` dùng tên trường tương ứng, có thể dùng quote của `university_name` cho ID đã chuẩn hóa.
- `amount_required=True` khi nghiệp vụ bắt buộc so tiền. Phương thức hỗ trợ gồm `VIETQR`, `BANK_TRANSFER`, `URL` và `PAYMENT_URL`. Ví dụ đầu vào ở `demo/dev2_context.json` và `demo/dev2_portal_context.json`.
- `domain` nên chứa URL thực của trang và có thể chứa `status` do bộ kiểm tra domain trả về. Với contract cũ chỉ có `hostname`, cần `status="MATCH"` hoặc `"PASS"` để xác minh hostname chính thức. Kiểm tra URL đối tác cần đúng hostname và đường dẫn trong registry.
- Registry mặc định là `official`. Cấu hình `TRUSTGATE_DATA_MODE=demo` trên server cho buổi demo. Không ánh xạ `data_mode` từ request công khai. Hai registry có danh mục trường riêng.
- VietQR P0 hỗ trợ NAPAS QRIBFTTA, VND, khởi tạo tĩnh `11` và động `12`. Chuyển đến thẻ, lỗi TLV/CRC, sai mạng hoặc sai tiền tệ trả `UNSUPPORTED`. Chỉ nguồn chính sách còn hiệu lực với danh sách đóng hoặc lệnh cấm chuyển khoản mới cho phép kết luận vi phạm chính sách khi tài khoản lạ. CRC kiểm tra tính toàn vẹn của payload.

Tham chiếu cấu trúc và CRC trong mục 5–6 của [tài liệu định dạng VietQR](https://kiemtrabank.com/documents/QR_Format_T%26C_v1.0_VN_092021.pdf).

## Dữ liệu đối chứng

- HCMUT có hostname MyBK và quy tắc học phí cho yêu cầu chuyển khoản trực tiếp ngoài cổng. Quy tắc cần `payment_flow="DIRECT_OUTSIDE_PORTAL"` với quote đã qua guard. Khi trang chỉ hiện QR hoặc chưa rõ quy trình, check chính sách trả `UNKNOWN`. [Hướng dẫn trên MyBK](https://mybk.hcmut.edu.vn/bksi/public/en/blog/hoc-phi)
- HCMUTE có hostname Phòng Kế hoạch – Tài chính và đường dẫn chính xác `https://e-bills.vn/pay/hcmute` cho cổng học phí. Danh mục tài khoản nhận tiền chính thức của cả hai trường hiện để trống. [Hướng dẫn của trường](https://tuoitre.hcmute.edu.vn/huong-dan-thanh-toan-hoc-phi-online/)
- Danh mục BIN cục bộ gồm Vietcombank, BIDV, OCB và VietinBank. Nếu tên có quote nhưng thiếu BIN thì tra bằng alias chính xác. Nếu tên và BIN đã trích xuất mâu thuẫn, check ngân hàng trả `UNKNOWN`. [Danh mục VietQR](https://www.vietqr.io/api-bank)

## Đối chiếu với mục 10, 11 và 15 trong source nhóm

| Phần bàn giao | Ca kiểm chứng |
|---|---|
| R01–R03, R09–R10, R14 · Domain trường, kênh đối tác, QR URL | T01, T02, T07–T09, T15, D24 |
| R04–R06 · Cùng khoản thanh toán, đối chiếu tài khoản, BIN, số tiền | T03–T05, T13, D22–D23 |
| R07–R08 · Chính sách có hiệu lực, đích nhận học phí | T01, T06, T14; test riêng HCMUT và cặp BIN/tài khoản thiếu dữ kiện |
| R11 · Phân loại và giải mã ảnh thật, lỗi CRC/TLV, nhiều mã | T11, T12, T19, T20, D21 và `tests/test_qr.py` |
| R12–R13 · Trường chưa hỗ trợ, nguồn hết hạn hoặc sai phạm vi | T10, T16 và `tests/test_verifier.py` |
| Interface Dev 1 · Pydantic, base64, JSON, URL đơn lẻ và cờ ghép khoản | `tests/test_dev2_handoff.py` |

`python -m eval.dev2` chạy 32 ca (22 ca trước đây và 10 ca động) từ `eval/dev2_cases.json` và so với nhãn độc lập ở `eval/dev2_ground_truth.json`. Chỉ số gồm tỷ lệ phát hiện, báo đỏ nhầm trên ca hợp lệ, tỷ lệ đọc được QR, cảnh báo có bằng chứng, số ca YELLOW và p95 thời gian chạy core. Mẫu số đọc QR chỉ tính ảnh một mã có thể đọc, kể cả khi payload thuộc loại chưa hỗ trợ.

Các ca này dùng trích xuất mẫu và bộ giải mã thật. Sau khi nối API, Dev 1 kiểm tra tiếp T17 (timeout/fallback), T18 (evidence guard trước prompt injection) và một lượt quét qua LLM thật. Độ chính xác trích xuất AI và độ trễ toàn API đo ở bước đó.

## Demo QR động theo khoản thu

Registry demo có trường `DEMO-UTE` mô phỏng việc chọn khoản thu của từng sinh viên trên cổng học phí. BIN `000000`, tài khoản `000DEMOFEE`, quy ước tham chiếu và các MSSV đều là dữ liệu giả lập. SV001 và SV002 cùng nợ 12.500.000 VND nhưng có hóa đơn và QR riêng. SV003 nợ 14.800.000 VND. Trang của SV002 và SV003 chỉ công bố BIN. `QR_DESTINATION` đối chiếu đủ cặp BIN/tài khoản với nguồn của trường còn hiệu lực. Khi trang công bố tài khoản, core yêu cầu thêm `QR_ACCOUNT_PASS`.

```powershell
.\.venv\Scripts\python -m demo.verify_qr demo/assets/dynamic/SV002.png --context demo/dynamic/SV002.json
.\.venv\Scripts\python -m demo.verify_qr demo/assets/dynamic/other-student.png --context demo/dynamic/SV001.json
.\.venv\Scripts\python -m eval.dev2
```

Lệnh đầu trả GREEN, lệnh thứ hai trả RED ở check `QR_STUDENT_ID`. Thêm `--request` vào một lệnh demo để xuất JSON gửi được qua HTTP trên nhánh Dev 1. Assets đã có sẵn, lệnh tái tạo là `python -m demo.dynamic.generate`. Ma trận đánh giá dùng PNG thật cho ba sinh viên, tráo tài khoản, sai ngân hàng, sai tiền, sai MSSV, tài khoản định danh chưa có nguồn, sai CRC và dịch vụ ngoài phạm vi.

### Các field và check cần Dev 1 hỗ trợ trong ScanResponse

| Field nullable trong `qr` | Nguồn |
|---|---|
| `initiation_method` | Tag 01, chuỗi `11` hoặc `12` khi giải mã thành công |
| `invoice_reference`, `payment_reference`, `description` | Tag 62.01 (bill number), 62.05 (reference label), 62.08 (purpose). Giá trị yêu cầu nhập `***` trả null. |
| `student_id` | Nhóm tên `student_id` khi *toàn bộ* 62.05 khớp `University.reference_format.pattern` có nguồn đúng phạm vi. Parser thuần trả null cho MSSV. |

Với QR động, Dev 1 truyền claim nullable `student_id`, `invoice_reference`, `payment_reference`, `description` và quote riêng nếu văn bản ghi rõ. `description` ở đây là nội dung chuyển khoản cụ thể. So nguyên giá trị chuỗi sau evidence guard, giữ số 0 đầu. Dùng các check `QR_STUDENT_ID`, `QR_INVOICE_REFERENCE`, `QR_PAYMENT_REFERENCE`, `QR_DESCRIPTION` với status PASS/MISMATCH/UNKNOWN. Core chỉ so khi server đã ghép cùng khoản. Nếu trường cấu hình tham chiếu theo MSSV, phải đối chiếu được MSSV để trả GREEN. Với QR học phí động, số tiền cần khớp với khoản trên trang, kể cả trường hợp cả hai phía đều thiếu tiền thì check vẫn UNKNOWN.

Giữ chữ ký `verify_payment()` và enum trạng thái đã chốt. Dev 1 cần cho các field mới đi qua Pydantic để UI thấy dữ liệu sau serialize. Năm HTTP fixture gốc vẫn ở `backend/fixtures/scan_contract`. Việc xác minh giới hạn ở nội dung quan sát được và nguồn đối chứng; chủ tài khoản pháp lý, thời hạn hiệu lực của QR và tình trạng giao dịch cần dữ liệu từ ngân hàng. [Định nghĩa các trường VietQR](https://github.com/iamv4g/vietqr.dart/blob/main/packages/vietqr_core/vietqr_field_definitions_en.md)
