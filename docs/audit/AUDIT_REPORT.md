# TrustGate AI · Báo cáo audit repository

Kiểm tra ngày 12/12/2026 trên `feat/web-extension`, từ working tree có sẵn thay đổi của nhóm. Baseline là working tree lúc bắt đầu, không phải commit HEAD. Dữ liệu chạy là tổng hợp. Backend dùng fallback cục bộ, ngoại trừ các provider giả lập trong test. Các kiểm tra bảo mật gồm xem mã và kiểm tra hợp đồng phòng thủ trên loopback.

## Kết luận điều hành

TrustGate có pipeline học phí chạy qua Chrome MV3, FastAPI, parser VietQR và Web App. Ba biến thể số tiền âm từng cho GREEN do mất dấu khi trích xuất. Sau sửa, số tiền âm hoặc bằng 0 làm phát sinh `PAGE_AMOUNT=UNKNOWN`. Đích, tên miền và các mâu thuẫn độc lập vẫn được xét. Handoff chi tiết trước đây chuyển payload thô trong URL và gửi lại yêu cầu. Handoff mới hiển thị chính response đã có trong popup, kèm bằng chứng, không gửi lại ảnh hay nội dung trang.

Điểm giới hạn lớn nhất là nguồn đối chứng. Registry chính thức hiện có hai trường và không có tài khoản nhận học phí đã xác minh. Cổng đối tác được ghi nhận trong phạm vi đường dẫn cụ thể. Chưa có sổ khoản thu hoặc nguồn trạng thái hóa đơn. **GO cho demo cục bộ bằng dữ liệu tổng hợp, NO-GO cho kết luận đủ điều kiện thanh toán thực.**

## Kiến trúc và đường đi dữ liệu

```mermaid
flowchart LR
  P[Portal demo React / trang học phí] --> E[Popup MV3 do người dùng mở]
  E --> T[Đọc URL và văn bản hiển thị]
  E --> Q[DOM jsQR / worker ảnh viewport]
  E --> M[Ảnh được chọn thủ công]
  T --> A[POST /api/scan]
  Q -->|Một chuỗi hoặc trạng thái QR| A
  M -->|PNG hoặc JPEG| A
  A --> S[Pydantic và kiểm tra ảnh]
  S --> D[OpenCV khi có ảnh / bộ phân loại và VietQR CRC]
  S --> X[Trích xuất quy tắc và giữ quote]
  X -.->|Cụm cố định và alias đã chọn| G[Gemini tùy chọn]
  X --> V[Ghép khoản và luật quyết định]
  D --> V
  R[Registry và danh mục BIN] --> V
  O[HTML/PDF từ registry official] -.-> V
  V --> H[ScanResponse đã áp dụng lọc riêng tư]
  H --> E
  H --> W[Web App khi tự quét]
  E -->|Response trong bộ nhớ| W
  C[API CSV cũ] --> L[SQLite / AI cache / audit log]
```

| Bề mặt | Entry point và data flow | Tình trạng |
| --- | --- | --- |
| Extension DEV3 | `manifest.json` → `popup.js` → `extractor.js`, `dom-qr.js`, `qr-acquisition.js`, `qr-worker.js`, `qr-decoder.js`, `vendor/jsQR.js` | MV3 chạy trong Chromium. Bản test cấp quyền bổ sung trên bản sao tạm. |
| Web DEV3 | `frontend/index.html`, `style.css`, `app.js`, FastAPI phục vụ `/` và `/static/` | Form URL/văn bản/ảnh, kết quả, nguồn và JSON đã lọc. Không có lịch sử scan. |
| HTTP DEV1 | `backend/main.py`, `schemas.py`, `scan_privacy.py` | Scan, health, trường, mock opt-in. Các route CSV và SQLite cũ dùng nhóm endpoint riêng. |
| Trích xuất và AI DEV1 | `ai_extractor.py`, `llm_provider.py`; đường CSV dùng `pipeline.py`, `ai_service.py` | Luật cục bộ hoạt động khi không có Gemini. Provider live chưa xác minh. Đường CSV có ngân sách dữ liệu khác scan. |
| Core DEV2 | `verification.py`, `verifier.py`, `evidence_manager.py`, `knowledge_base.py`, `official_guidance.py`, `qr_decoder.py`, `vietqr_parser.py` | Đối chiếu hostname, kênh, quote, tài khoản/BIN, tiền, định danh động theo phạm vi. Không kết nối sổ giao dịch. |
| Dữ liệu | `data/{demo_universities,universities,banks}.json`, `demo/assets/`, `demo/dynamic/`, `backend/fixtures/`, `eval/` | Registry demo tổng hợp tách official. Bộ đánh giá DEV2 dùng ground truth tổng hợp. |
| Mô phỏng | `demo/pages/` và `university-payment-simulation/src/` với React Router/Vite và ảnh theo MSSV | Trang tĩnh kiểm chứng GREEN/RED/YELLOW. Portal React có luồng lookup → VNPAY mô phỏng → QR tổng hợp. |
| Setup | `run.bat`, `run_demo.bat`, `backend/requirements.txt`, `backend/.env.example`, `university-payment-simulation/package*.json` | Python FastAPI/Pydantic/OpenCV, Node/Vite. Có cấu hình `TRUSTGATE_DATA_MODE`, `TRUSTGATE_ENABLE_DYNAMIC_QR`, `TRUSTGATE_ENABLE_MOCKS`, `TRUSTGATE_ALLOWED_ORIGINS`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `DATABASE_URL`. |

## Nghiệp vụ và điểm mất ngữ cảnh

- `RED` khi có `MISMATCH`, kể cả khi các kiểm tra khác khớp. `GREEN` yêu cầu toàn bộ check bắt buộc của phương thức khớp và không còn check khác chưa biết. `YELLOW` dùng khi bằng chứng thiếu, ngoài phạm vi hoặc không đủ liên kết. Scan không tính điểm trọng số. Score CSV cũ là cơ chế riêng.
- Host trường tự nó không cho GREEN. Host lạ và kiểm tra HTTPS đơn lẻ không cho kết luận lừa đảo. Đường đối tác phải khớp đúng đường đăng ký, không có query hoặc fragment. Trang gửi và QR URL được phân tích cục bộ, không tự mở. Tài liệu official chỉ tải từ nguồn trong registry, giới hạn kích thước và không theo redirect.
- Ghép khoản hiện xét câu chỉ dẫn, định danh trùng hoặc MSSV theo regex của trường cộng số tiền khớp. Phủ định và nhiều ứng viên có guard bằng từ khóa. `extractor.js` và worker trả văn bản/QR riêng, không giữ liên kết DOM và khung nguồn vào API. QR cùng trang hoặc cùng viewport có thể là của biểu mẫu khác. Trường hợp liên kết không chứng minh được cần quyết định phạm vi GREEN khi thu thập tự động.
- `verified_accounts` xác minh cặp BIN/tài khoản theo phạm vi của registry. Không có kết nối xác nhận người thụ hưởng thực tế, khoản đã nộp/một phần, số dư hiện tại, quyền thanh toán hộ hay thời hạn QR. VND nguyên, format regex và số lượng claim duy nhất giới hạn đầu vào ngoài demo.
- API phân biệt nhiều QR, không đọc được và không hỗ trợ qua `qr_scan_status`/`qr.reason`. Lỗi chụp hoặc chưa hoàn tất có thể chỉ tồn tại ở popup và thành `NOT_PROVIDED` ở API. Sau handoff Web App giữ chính kết quả API, nhưng chẩn đoán chỉ có trong popup chưa thành trường chung.

## AI, bảo mật và riêng tư

- Luồng scan gửi Gemini các alias và cụm học phí đã lọc. Core giữ luật tất định và đối chiếu quote. Timeout, quota và JSON lỗi có test mô phỏng. Giá trị do AI tạo thiếu quote không trở thành bằng chứng. Chưa đo provider thật hoặc độ bền ngôn ngữ trên mẫu thực địa.
- Screenshot viewport được giải mã trong bộ nhớ extension. Request tự động gửi URL, văn bản hiển thị tối đa 10.000 ký tự và dữ liệu QR. Chọn ảnh thủ công gửi chính ảnh đã chọn. Quyền bản phân phối là `activeTab`, `scripting` và host loopback. Các kiểm tra headless không chứng minh thao tác cấp quyền toolbar thật. [Chrome activeTab](https://developer.chrome.com/docs/extensions/develop/concepts/activeTab) · [Chrome tabs API](https://developer.chrome.com/docs/extensions/reference/api/tabs).
- Scan không dùng SQLite. Response ẩn MSSV, tham chiếu, tài khoản official theo trường dữ liệu và bỏ query/fragment của URL công khai. Dữ liệu nằm trong phần đường dẫn hoặc văn bản tự do vẫn cần đánh giá riêng tư. Extension chưa lọc khỏi request toàn bộ nội dung email không liên quan. Với starter CSV, dữ liệu và một số thông tin audit có thể lưu lâu hơn, route chưa có danh tính người gọi.
- `textContent` và text node là đường render chính. SQLAlchemy dùng các truy vấn ORM cho danh sách/bản ghi. CORS mặc định có allowlist, không thay cho xác thực. Scan giới hạn schema và kích thước ảnh sau khi đọc request; chưa thấy trần trước khi parse và giới hạn tốc độ. Đối chiếu định dạng khóa GitHub/Google/PEM trong phạm vi mã ứng dụng không thấy khớp. Chưa chạy SCA hoặc pentest triển khai. [OWASP Input Validation](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html).

## Tương thích, UX và hiệu năng

- Chromium xác nhận các fixture ảnh không có nhãn, ảnh cross-origin, banner zoom, canvas, SVG, iframe cùng origin, DOM tải sau, QR hư, nhiều mã, upload, quét lại và thông báo offline. Trường hợp Gmail trước đây có nguyên nhân phù hợp pipeline cũ, nhưng chưa xác định tình trạng trên Gmail thật. Outlook/Facebook/Messenger/PDF thật chưa chạy.
- Popup và Web App hiển thị chữ cùng màu trạng thái. Popup rút gọn ba check để đọc nhanh và hiện nhãn demo. Web App hiển thị chứng cứ đầy đủ hơn. UI còn gom phần lớn nội dung ngoài phạm vi vào YELLOW và chưa có xác minh với người dùng phổ thông, thiết bị hẹp hoặc trình đọc màn hình.
- Core p95 **38,5 ms** trong DEV2 eval 32 fixture, bao gồm đường decode. Chromium baseline khoảng **9,3 giây** cho cả suite cha gồm 14 ca con. Fixture ảnh DOM thường khoảng **100–320 ms mỗi ca kiểm thử**. Ca cross-origin và banner gồm hai lượt quét, mất khoảng **1,6 giây**. Đó là wall time Playwright trên máy thử, bao gồm điều hướng và assertion. Chưa đo p95 E2E từng lượt, bộ nhớ, tốc độ cold-start production hoặc tải đồng thời.
- 20 request tuần tự qua FastAPI thật trên loopback, chia đều năm fixture contract, cho median **28,1 ms**, p95 **37,2 ms** trên máy thử. Có ca URL-only và ca gửi ảnh. Không dùng Gemini, không có fan-out mạng.

## Chất lượng bằng chứng kiểm thử

- Bộ DEV2 chạy decoder/parser/verifier thật và assert verdict, check quyết định và trạng thái QR. Contract HTTP chạy FastAPI và kiểm tra ảnh/raw parity, field riêng tư, 422 và dữ liệu registry. Bộ fixture cố định ngày, tên miền và tài khoản nên có giá trị hồi quy cao hơn giá trị dự báo ngoài thực tế.
- Một phần test mock để cố định provider chính thức và tài liệu bên ngoài. Chromium đi qua extension và API thật, nhưng có fixture trang và quyền host bổ sung. Handoff trước audit chỉ assert phần preview đã nhận mã, nên việc gọi lại API không gây lỗi test. Test mới assert response giống nhau và không lặp POST.
- Các ca nhiều lựa chọn/phủ định, giao dịch mâu thuẫn và không đọc được đã có. Chưa có property-based suite cho Unicode/số tiền hoặc định danh, không có corpus gắn nhãn từ người dùng thực tế, và chưa đo tỷ lệ sai trên dữ liệu độc lập với nhóm dựng fixture.

## Điểm kiểm chứng nội bộ

Điểm theo bằng chứng trong repo và môi trường demo. Không quy đổi subtotal sang thang 100 khi còn tiêu chí thiếu bằng chứng.

| Tiêu chí | Trọng số | Trước | Sau | Căn cứ |
| --- | ---: | ---: | ---: | --- |
| Business Logic Correctness | 20 | 10 | 13 | Hóa đơn/MSSV/đích có kiểm tra tất định. Ba false GREEN từ số tiền âm đã sửa. Ghép DOM và trạng thái hóa đơn còn thiếu. |
| Real-world Applicability | 15 | Chưa xác minh | Chưa xác minh | Fixture không đại diện đủ cho portal thật, email thật và tình huống tài chính thực. |
| Security and Privacy | 15 | 7 | 9 | Quyền extension hẹp, QR cục bộ, lọc response. Handoff giảm dữ liệu, còn route starter và giới hạn request. |
| AI Reliability | 10 | 6 | 6 | Quote, fallback và giới hạn dữ liệu có test. Chưa xác nhận provider live, phủ định ngữ nghĩa và từ ngữ ngoài mẫu. |
| QR Detection and Verification | 10 | 7 | 7 | QR tĩnh/động, screenshot và nhiều định dạng chạy trong fixture. Giới hạn viewport và kiểu ảnh còn tồn tại. |
| Integration Correctness | 10 | 7 | 9 | Contract ảnh/raw đã có test. Chi tiết dùng cùng một response và chống phản hồi cũ khi xóa biểu mẫu. |
| User Experience | 10 | 5 | 6 | Có loading/empty/error và hướng dẫn. Nhãn demo và chi tiết nhất quán hơn. Chưa có user study. |
| Testing and Reliability | 5 | 4 | 4 | Có bộ HTTP, core và Chrome. Thiếu nghiệm thu nền tảng thật, concurrency và đo tải. |
| Demo Readiness | 5 | 3 | 4 | Vite build và ba kết luận từ fixture, flow portal tới chi tiết hoạt động. Toolbar thật còn cần nghiệm thu. |
| Phần có điểm | 85 | **49** | **58** | Còn 15 điểm chưa xác minh. |

[Issue tracker](ISSUE_TRACKER.md) · [Ma trận test](TEST_MATRIX.md) · [Nhật ký sửa](FIX_LOG.md) · [Nghiệm thu demo](DEMO_READINESS.md) · [Đánh giá sản phẩm](PRODUCT_REVIEW.md)
