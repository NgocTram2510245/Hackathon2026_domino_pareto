# TrustGate AI — Tài liệu bàn giao sản phẩm

> **Đội Domino Pareto · Hackathon HCMUTE mở rộng lần IX (2026) · chủ đề AI Defense & Anti-scam**
> Bản chụp trạng thái: `12/12/2026 21:20`, nhánh `main` @ `f868ef1`.
> *Verify the website. Verify the QR. Verify the payment.*

---

## 0. Tóm tắt 1 phút

**TrustGate AI** kiểm tra một yêu cầu đóng học phí **trước khi người dùng chuyển tiền**. Hệ thống đối chiếu 4 thứ với nhau:

| Thành phần | Câu hỏi | Lấy từ đâu |
|---|---|---|
| **CLAIM** | Trang này nói mình là trường nào? | Văn bản trên trang (AI + luật trích xuất) |
| **ACTION** | Trang yêu cầu làm gì, bao nhiêu tiền? | Văn bản trên trang |
| **DESTINATION** | Tiền thật sự sẽ đi đâu? | **Giải mã mã VietQR** (tài khoản, BIN ngân hàng, số tiền, MSSV, mã hóa đơn) |
| **EVIDENCE** | Nguồn chính thức nói gì? | Danh mục trường có nguồn (tên miền, kênh thu, tài khoản, chính sách) |

Kết quả là 1 trong 3 màu, **luôn kèm bằng chứng**:

- 🔴 **RED**: có mâu thuẫn có căn cứ. Khuyên không thanh toán.
- 🟡 **YELLOW**: chưa đủ căn cứ để kết luận. Khuyên xác minh thêm.
- 🟢 **GREEN**: không phát hiện mâu thuẫn trong phạm vi đã kiểm tra. *Không* phải bảo đảm an toàn tuyệt đối.

**Điểm khác biệt cốt lõi:** không chỉ kiểm tra tên miền hay danh sách đen. TrustGate **đọc xuyên qua mã QR** để so đích chuyển tiền thật với nội dung trang và nguồn chính thức. Vì vậy hệ thống bắt được ca "trang đúng, giao diện đúng, số tiền đúng, nhưng **QR bị tráo** sang tài khoản khác".

**Trạng thái hiện tại:**
- Chạy được end-to-end trên máy local.
- `pytest` **231/231**.
- Bộ đánh giá `eval.dev2` **32/32 ca đúng**: phát hiện 11/11 ca gian lận, báo đỏ nhầm 0/6 ca hợp lệ.
- Bộ 2 đã kiểm chứng GREEN/RED trên trình duyệt thật. Bộ 1 được test tự động: đọc trang như Extension rồi gọi API thật.
- Mọi số liệu đều trên **dữ liệu tổng hợp**, chưa phải hiệu quả thực tế.

---

## 1. Bài toán và mục đích

### 1.1 Vấn đề
- Sinh viên và phụ huynh tìm "đóng học phí + tên trường" trên mạng có thể gặp **trang giả mạo cổng thanh toán của trường**. Bằng mắt thường, trang giả gần như không phân biệt được với trang thật.
- Mã QR chuyển khoản là **chuỗi dữ liệu người dùng không đọc được**. Trang có thể ghi đúng tên trường, đúng số tiền, nhưng QR lại chuyển tiền về **tài khoản của kẻ gian**.
- Công cụ phổ biến (chặn theo danh sách đen, kiểm tra tên miền) **không nhìn vào đích chuyển tiền trong QR**.

### 1.2 Người dùng
- **Chính:** sinh viên, phụ huynh, người thân đóng học phí hộ.
- **Mở rộng (định hướng):** phòng Kế hoạch – Tài chính các trường (công bố danh mục tài khoản/kênh thu chính thức để hệ thống đối chiếu).

### 1.3 Giá trị mang lại
- Cảnh báo **ngay trước thời điểm mất tiền**, ngay trên trang đang mở (Chrome Extension) hoặc qua Web App.
- Mỗi kết luận có **bằng chứng truy vết được**: trích dẫn trên trang (`WEB_xx`), dữ liệu giải mã QR (`QR_xx`), nguồn chính thức (`KB_xx`, `DOC_xx`). Không phải "AI phán".
- AI chỉ dùng để **hiểu nội dung** trang. **Không** để AI quyết định có lừa đảo hay không.

---

## 2. Sản phẩm nhìn từ bên ngoài

Có 3 thứ người dùng và BGK nhìn thấy:

### 2.1 Web App — `http://127.0.0.1:8000`
Trang 1 màn hình, chạy offline (CSS local, không CDN).

- **Nhập liệu:** đường dẫn trang thanh toán; nội dung trang/tin nhắn (tối đa 10.000 ký tự); ảnh mã QR theo 3 cách: chọn file, kéo-thả, dán bằng Ctrl+V. Ảnh lớn được tự thu nhỏ, chặn ảnh trên 3 MB.
- **4 nút "Chạy thử kịch bản demo":** Hợp lệ · Tên miền giả · QR bị tráo · Đối tác lạ. Mỗi nút nạp đúng nội dung của 4 trang demo rồi gọi **API thật** (không dùng mock).
- **Kết quả:**
  - Banner RED/YELLOW/GREEN, kèm tóm tắt và khuyến nghị.
  - 4 thẻ lớp kiểm tra: Xác minh tên miền · Trích xuất ngữ cảnh AI · Phân tích mã QR · Đối chứng bằng chứng.
  - **Bảng đối chiếu Website | Mã QR | Nguồn chính thức** cho tài khoản, BIN, số tiền.
  - Danh sách từng phép kiểm tra, có chip bằng chứng: bấm vào để xem trích dẫn và nguồn.
  - Nhãn nguồn trích xuất ("AI Gemini" hay "quy tắc dự phòng"), chế độ dữ liệu (demo/chính thức) và thời gian xử lý.
- **Xử lý lỗi:** báo riêng 4 trường hợp: không kết nối được máy chủ, máy chủ phản hồi quá lâu, dữ liệu gửi đi chưa hợp lệ (422), không xử lý được ảnh QR.
- **An toàn:** chỉ dùng `textContent`, không chèn HTML lấy từ dữ liệu trang. Thông tin định danh hiển thị nhãn "Đã ẩn".

### 2.2 Chrome Extension — thư mục `extension/` (Manifest V3, v0.1.1)
- Người dùng mở trang thanh toán, bấm biểu tượng TrustGate, rồi bấm **Quét trang này**.
- Extension đọc **URL + chữ trong vùng nội dung chính** (bỏ menu/header/footer/form/ô mật khẩu, tối đa 10.000 ký tự), rồi **tìm và đọc QR ngay trong trình duyệt**:
  1. quét ảnh, canvas, SVG, ảnh nền CSS, iframe trong trang (`dom-qr.js`);
  2. nếu chưa được, chụp vùng đang xem (`captureVisibleTab`) và giải mã trong Web Worker bằng **jsQR** (`qr-worker.js`, `qr-decoder.js`);
  3. nếu vẫn không đọc được, cho **chọn ảnh QR thủ công**.
- Gửi `POST /api/scan` với `source="extension"` và hiện kết quả rút gọn.
- Có trạng thái riêng cho: nhiều QR khác nhau (yêu cầu chọn 1), QR không đọc được, không có QR, máy chủ tắt.
- **Xem chi tiết trên Web App:** mở tab Web App (`#extension-result`) và chuyển **đúng response đã có** sang. Không gọi API lần 2.
- **Quyền tối thiểu:** `activeTab`, `scripting`. Chỉ gọi `http://127.0.0.1:8000/*`. Chỉ quét khi người dùng bấm, không chạy nền. ID cố định nhờ `key` trong manifest (`cldiglkommcdeedljhpenjfkhhmfonpi`) để máy chủ cho phép gọi API (CORS).

### 2.3 Hai bộ trang demo (mục 6)
- **Bộ 1** gồm 4 trang HTML do chính máy chủ phục vụ.
- **Bộ 2** là cổng học phí mô phỏng bằng React, giao diện giống cổng thật.

### 2.4 API & tài liệu tự sinh
- `http://127.0.0.1:8000/docs` (Swagger). Hiện 3 API của TrustGate và `/health` cũ; các API khác của khung starter đã được ẩn.

---

## 3. Core bên trong

### 3.1 Bốn lớp phát hiện + lớp tổng hợp

```mermaid
flowchart LR
    IN["URL + nội dung trang + QR<br/>(ảnh hoặc chuỗi đã giải mã)"] --> V[Pydantic<br/>kiểm tra đầu vào]
    V --> L1[Lớp 1<br/>Tên miền]
    V --> L2[Lớp 2<br/>AI trích xuất ngữ cảnh]
    V --> L3[Lớp 3<br/>Giải mã & phân tích QR]
    L1 --> L4
    L2 --> L4
    L3 --> L4
    KB[(Danh mục trường<br/>có nguồn)] --> L4[Lớp 4<br/>Đối chiếu Action Consistency]
    L4 --> OUT["RED / YELLOW / GREEN<br/>+ checks + evidence"]
    OUT --> P[Che dữ liệu định danh] --> R[Response JSON]
```

| Lớp | Làm gì | File chính |
|---|---|---|
| **1. Tên miền** | Tách hostname thật (`urlsplit`, IDNA, bỏ dấu chấm cuối), so **chính xác hoặc subdomain có ranh giới dấu chấm** với tên miền chính thức/kênh thu/tên miền mạo danh trong danh mục. Không dùng kiểu `tên_trường in url`. Trang `http` chỉ chấp nhận với host `.localhost`/`.test` của danh mục tổng hợp. Có thêm tín hiệu "tên miền na ná" (`PAGE_URL_LOOKALIKE`), chỉ ra YELLOW, không tự kết luận RED. | `backend/verifier.py` (`check_location`, `_page_lookalike`) |
| **2. AI trích xuất** | **Hybrid:** regex trích số tiền, tài khoản, BIN, MSSV, mã hóa đơn, có nhãn rõ ràng. **Gemini** hiểu phần ngữ nghĩa: tên trường, hành động "đóng học phí", phương thức, ngân hàng, luồng "chuyển thẳng ngoài cổng". Trước khi gửi Gemini, dữ liệu cá nhân được **che ngay trên máy** (mục 3.5). Mọi giá trị AI trả về phải kèm **trích dẫn nguyên văn có thật trong trang** (Evidence Guard), không có thì bỏ. Không có key hoặc Gemini lỗi thì dùng regex (`extraction_source="fallback"`). | `backend/ai_extractor.py`, `backend/llm_provider.py` |
| **3. QR** | Giải mã ảnh bằng **OpenCV**, hoặc nhận chuỗi Extension đã đọc bằng jsQR. Phân loại: VietQR / URL / văn bản / EMVCo ngoài VietQR. **Tự viết bộ parse VietQR (TLV EMVCo)**: kiểm CRC, định danh NAPAS `A000000727`, dịch vụ `QRIBFTTA`, BIN, tài khoản, số tiền, nội dung. QR **động** (`12`) có thêm mã hóa đơn (62.01), mã tham chiếu (62.05), nội dung (62.08). QR dạng URL chỉ được phân tích, **không tự mở**. | `backend/qr_decoder.py`, `backend/vietqr_parser.py` |
| **4. Đối chiếu** | So từng trường **website ↔ QR ↔ nguồn chính thức**, chỉ khi xác định được **trang và QR nói về cùng 1 khoản**. Gom bằng chứng, áp quy tắc ra màu. | `backend/verification.py`, `backend/verifier.py`, `backend/evidence_manager.py`, `backend/knowledge_base.py` |

### 3.2 Luồng một lần quét (`POST /api/scan`)
1. **Kiểm tra đầu vào** (`schemas.ScanRequest`):
   - URL tối đa 2.048 ký tự, văn bản tối đa 10.000 ký tự.
   - Ảnh tối đa 3 MB và 8 triệu điểm ảnh.
   - Chỉ được gửi 1 trong 3: ảnh QR, chuỗi QR, trạng thái quét.
2. **QR:** nếu có `qr_raw_payload` thì phân loại chuỗi; nếu không thì giải mã ảnh bằng OpenCV. Ảnh hỏng trả lỗi 422.
3. **Trích xuất ngữ cảnh** từ văn bản (regex, rồi Gemini nếu có key, rồi Evidence Guard). Kết quả gồm cờ "cùng 1 khoản thanh toán" và "số tiền ≤ 0".
4. **Tìm trường** theo tên trong trang; nếu trang không nêu tên thì tìm theo tên miền.
5. **QR động:** nếu không có câu ghép khoản rõ ràng, hệ thống ghép theo mã hóa đơn/mã tham chiếu, hoặc theo MSSV + số tiền. MSSV được lấy ra từ mã tham chiếu theo mẫu trường công bố, ví dụ `FEE-SV001-001`.
6. **Đối chiếu** (`verify_consistency`): sinh danh sách `checks[]` và `evidence[]`, rồi chọn màu.
7. **Che dữ liệu định danh** trong response (`scan_privacy.py`), rồi trả JSON kèm `processing_time_ms`.

### 3.3 Danh sách phép kiểm tra (`checks[].code`)
Mỗi phép kiểm tra có `status` là `PASS` / `MISMATCH` / `UNKNOWN`, kèm `expected`, `actual`, `message` và `evidence_ids`.

| Mã | Ý nghĩa |
|---|---|
| `UNIVERSITY` | Xác định được trường trong danh mục |
| `PAGE_DOMAIN` | Tên miền trang: chính thức / kênh thu đã xác minh (PASS); **mạo danh đã ghi nhận (MISMATCH)**; chưa biết (UNKNOWN) |
| `PAGE_URL_LOOKALIKE` | Tên miền na ná tên miền chính thức (chỉ cảnh báo) |
| `PAGE_AMOUNT` | Trang có số tiền ≤ 0 nên không dùng số tiền đó |
| `PAYMENT_CONTEXT` | Trang thật sự yêu cầu đóng học phí và QR thuộc **cùng 1 khoản** |
| `PAYMENT_METHOD` | Phương thức được hỗ trợ (VietQR / chuyển khoản / URL thanh toán) |
| `QR_READ` | QR đọc được, đúng định dạng, đúng CRC |
| `QR_ACCOUNT_*`, `QR_BANK_*`, `QR_AMOUNT_*` | Tài khoản / BIN / số tiền **trên trang ↔ trong QR**. Hậu tố `PASS`/`MISMATCH`/`UNKNOWN` |
| `QR_STUDENT_ID`, `QR_INVOICE_REFERENCE`, `QR_PAYMENT_REFERENCE`, `QR_DESCRIPTION` | Với QR động: MSSV, mã hóa đơn, mã tham chiếu, nội dung **trên trang ↔ trong QR** |
| `QR_DESTINATION` | Cặp BIN + tài khoản trong QR có trong **danh sách tài khoản học phí đã xác minh** của trường |
| `ACCOUNT_POLICY` | Đích trong QR có đúng **chính sách thu** đang hiệu lực (ví dụ "chỉ nhận vào tài khoản X", "không chuyển khoản trực tiếp") |
| `QR_URL`, `URL_PAYMENT_DETAILS` | QR là đường link: tên miền đích có hợp lệ không, có dữ liệu để đối chiếu không |
| `BANK_NAME` | Tên ngân hàng ghi trên trang chưa có trong danh mục BIN |
| `OFFICIAL_TUITION_GUIDANCE`, `OFFICIAL_TUITION_POLICY` | (Chế độ `official`) đọc trực tiếp trang/PDF hướng dẫn học phí của trường để xác nhận chính sách |

### 3.4 Quy tắc ra màu (tất định, không dùng "điểm rủi ro")
```text
Có bất kỳ MISMATCH nào                                   → RED
Thiếu phép kiểm tra bắt buộc, hoặc còn phép nào UNKNOWN  → YELLOW
Mọi phép bắt buộc đều PASS                               → GREEN
```
- Phép bắt buộc phụ thuộc phương thức. Ví dụ với VietQR chuyển khoản, `QR_DESTINATION` là bắt buộc.
- Không có giá trị để so thì **không** tính là MISMATCH.
- Kết luận nằm trong code (`verifier.determine_status`), **không phải do LLM**.

### 3.5 Bảo vệ dữ liệu cá nhân — 2 tầng
1. **Trước khi gửi Gemini** (`ai_extractor._provider_context`), che ngay trên máy:
   - tham số URL, đoạn `/student/<id>`, email;
   - mật khẩu/OTP/token, tên người;
   - MSSV, mã hóa đơn, tài khoản có nhãn, người nhận;
   - số điện thoại, chuỗi số dài.

   Gemini chỉ nhận đoạn văn đã che, và trích dẫn có chứa `[REDACTED]` sẽ bị loại.
2. **Trong response trả về** (`scan_privacy.py`):
   - Che `student_id`, `invoice_reference`, `payment_reference`, `description`, `recipient` thành `[đã ẩn]`, **sau khi** core đã so bằng giá trị gốc. Ở chế độ `official`, che thêm số tài khoản.
   - URL bị bỏ phần query/fragment.
   - Lỗi 422 không lặp lại nội dung trang, URL hay ảnh.

### 3.6 Hai chế độ dữ liệu (`TRUSTGATE_DATA_MODE`)
| | `demo` (dùng khi trình diễn) | `official` (mặc định khi không đặt biến) |
|---|---|---|
| Danh mục | `data/demo_universities.json`: trường **tổng hợp**, gắn `synthetic: true` | `data/universities.json`: HCMUT, HCMUTE, có `source_url` thật |
| Tên miền demo | `school.localhost`, `impostor.localhost`, `partner.localhost`, `demo-ute.localhost`, `demo-ute-hocphi.localhost`… | `mybk.hcmut.edu.vn`, `fpo.hcmute.edu.vn`, kênh `e-bills.vn/pay/hcmute` |
| QR động | Bật | Tắt, trừ khi đặt `TRUSTGATE_ENABLE_DYNAMIC_QR=1` |
| Đọc hướng dẫn chính thức online | Không | Có (HTML/PDF, `official_guidance.py`, cache) |

> Danh mục `official` **chưa có tài khoản nhận học phí đã xác minh** cho HCMUT/HCMUTE, vì nhóm không tự bịa số tài khoản. Do đó ở chế độ này, phần lớn ca chuyển khoản sẽ ra YELLOW (chưa đủ căn cứ), không ra GREEN.

---

## 4. Hệ thống tương tác

### 4.1 Kiến trúc tổng thể
```mermaid
flowchart TB
    subgraph Browser["Trình duyệt người dùng"]
      PAGE["Trang thanh toán<br/>(thật / giả / mô phỏng)"]
      EXT["Chrome Extension MV3<br/>extractor.js · dom-qr.js · jsQR worker · popup"]
      WEB["Web App<br/>frontend/ (HTML/CSS/JS thuần)"]
    end
    subgraph Server["FastAPI · 127.0.0.1:8000 (chỉ máy local)"]
      API["/api/scan · /api/health · /api/universities"]
      CORE["Core: ai_extractor · qr_decoder · vietqr_parser<br/>verification · verifier · evidence_manager · scan_privacy"]
      DATA[("data/*.json<br/>danh mục trường, BIN ngân hàng")]
      STATIC["/demo (Bộ 1) · / (Web App) · /docs"]
    end
    GEM["Google Gemini API<br/>(tùy chọn, chỉ nhận văn bản đã che)"]
    OFF["Trang/PDF hướng dẫn học phí chính thức<br/>(chỉ chế độ official)"]

    PAGE -- "người dùng bấm Quét" --> EXT
    EXT -- "POST /api/scan (url, page_text, qr_raw_payload)" --> API
    WEB -- "POST /api/scan (url, page_text, qr_image_base64)" --> API
    API --> CORE --> DATA
    CORE -. "nếu có GEMINI_API_KEY" .-> GEM
    CORE -. "official mode" .-> OFF
    EXT -- "Xem chi tiết: mở tab Web App, chuyển response" --> WEB
    STATIC --> WEB
```

### 4.2 Trình tự một lần quét bằng Extension
```mermaid
sequenceDiagram
    actor U as Người dùng
    participant P as Popup Extension
    participant T as Tab trang thanh toán
    participant A as FastAPI /api/scan
    participant W as Web App
    U->>P: Bấm "Quét trang này"
    P->>T: executeScript(extractor.js) → URL + văn bản vùng chính
    P->>T: Quét QR trong DOM (ảnh/canvas/SVG/iframe)
    alt chưa đọc được QR
      P->>T: captureVisibleTab → jsQR trong Web Worker
    end
    P->>A: POST source=extension, url, page_text, qr_raw_payload hoặc qr_scan_status
    A-->>P: {status, summary, checks[], evidence[], ...}
    P-->>U: Banner RED/YELLOW/GREEN + lý do chính
    U->>P: "Xem chi tiết trên Web App"
    P->>W: Mở tab Web App, gửi đúng response (không gọi API lần 2)
```

### 4.3 API contract (tóm tắt — chi tiết ở `docs/api_contract.md`)
| Endpoint | Mô tả |
|---|---|
| `GET /api/health` | `{"status":"ok","service":"trustgate-ai"}` |
| `GET /api/universities` | Danh sách trường của chế độ dữ liệu hiện tại |
| `POST /api/scan` | Request: `source` (`web`/`extension`), `url`, `page_text`, và **1 trong 3**: `qr_image_base64` / `qr_raw_payload` / `qr_scan_status` (`MULTIPLE`, `UNREADABLE`, `UNSUPPORTED`). Response: `status`, `summary`, `recommendation`, `university`, `data_mode`, `domain`, `extracted`, `qr`, `checks[]`, `evidence[]`, `extraction_source`, `processing_time_ms` |

- **Lỗi:** request sai → `422`. Ảnh không xử lý được → `422`. Gọi `?mock=` khi mock tắt → `404`.
- **Biến môi trường:**
  - `TRUSTGATE_DATA_MODE` (`demo`/`official`);
  - `TRUSTGATE_ENABLE_MOCKS` (`1` bật `?mock=GREEN|RED|YELLOW|…` cho phát triển UI);
  - `TRUSTGATE_ALLOWED_ORIGINS` (CORS);
  - `TRUSTGATE_ENABLE_DYNAMIC_QR`;
  - `GEMINI_API_KEY`, `GEMINI_MODEL` (trong `backend/.env`).

---

## 5. Dữ liệu
| File | Nội dung |
|---|---|
| `data/universities.json` | **HCMUT** (`mybk.hcmut.edu.vn`, chính sách `no_direct_transfer`), **HCMUTE** (`fpo.hcmute.edu.vn`, kênh thu `e-bills.vn/pay/hcmute`). Mỗi bằng chứng có `source_url`, `verified_at`, `valid_until`, `scope` |
| `data/demo_universities.json` | **DEMO** (`school.localhost`; mạo danh `impostor.localhost`; đối tác `partner.localhost/tuition`; chỉ nhận tài khoản `000000/000DEMOA`). **DEMO-UTE** (`demo-ute.localhost`; mạo danh `demo-ute-hocphi.localhost`; tài khoản `000000/000DEMOFEE`; mẫu tham chiếu `FEE-SVxxx-nnn`). Toàn bộ `synthetic: true` |
| `data/banks.json` | Bảng tên ngân hàng → BIN (Vietcombank, BIDV, OCB, VietinBank), nguồn vietqr.io |
| `demo/assets/*.png`, `demo/assets/dynamic/*.png` | Ảnh QR **giải mã được thật** (tĩnh và động) cho từng ca, sinh bằng `python -m demo.dynamic.generate` |
| `eval/dev2_cases.json`, `eval/dev2_ground_truth.json` | 32 ca đánh giá có đáp án |
| `backend/fixtures/scan_contract/` | 5 fixture HTTP nghiệm thu contract |

Mọi tài khoản/MSSV trong demo là **tổng hợp** (`000DEMOA`, `000DEMOFEE`, `000DEMOSWAP`, `SV001`…). Không dùng dữ liệu thật.

---

## 6. Kịch bản demo đã chuẩn bị

### 6.1 Bộ 1 — 4 trang chuẩn (nghiệm thu nhanh & dự phòng 1-click)
Chạy `run_demo.bat`, mở `http://127.0.0.1:8000/demo/`. Không cần Node hay sửa file hosts.

| # | Trang | Kỳ vọng | Câu chuyện |
|---|---|---|---|
| 1 | `http://school.localhost:8000/demo/valid.html` | 🟢 GREEN | Trang chính thức, QR đúng tài khoản trường `000DEMOA` |
| 2 | `http://impostor.localhost:8000/demo/fake-domain.html` | 🔴 RED · `PAGE_DOMAIN` | Tên miền mạo danh đã được ghi nhận, nội dung thúc giục chuyển tiền |
| 3 | `http://school.localhost:8000/demo/qr-mismatch.html` | 🔴 RED · `QR_ACCOUNT_MISMATCH` | **WOW:** đúng tên miền, đúng giao diện, đúng 12.500.000đ, nhưng **QR bị tráo** sang `000DEMOB` |
| 4 | `http://unknown.localhost:8000/demo/unknown.html` | 🟡 YELLOW | Đơn vị thu hộ không có trong danh mục, cần xác minh |

4 nút trên Web App tái hiện đúng 4 ca này. Đây là phương án dự phòng nếu Extension trục trặc.

### 6.2 Bộ 2 — Cổng học phí mô phỏng giống cổng thật (sân khấu chính)
- **Vị trí:** `university-payment-simulation/` (React 19 + Vite 6), chạy `npm.cmd ci` rồi `npm.cmd run dev`, cổng `5173`. Hướng dẫn: `university-payment-simulation/README.md`.
- **Giao diện:** mô phỏng đúng luồng cổng thanh toán học phí:
  - trang chủ tra cứu MSSV, banner đối tác;
  - thông tin sinh viên, chọn phương thức (logo ngân hàng/VNPAY), danh sách hóa đơn;
  - màn hình QR kiểu VNPAY với lưới ứng dụng ngân hàng hỗ trợ.
- **Thương hiệu hư cấu:** "Trường Demo UTE", có nhãn **DEMO · Không thanh toán thật**.
- **Ý tưởng trình diễn:** cùng **một giao diện y hệt** chạy trên 2 tên miền. Chrome tự trỏ `*.localhost` về máy, không cần sửa hosts.

| Mở | Vai trò | QR hiển thị | Kết quả (đã kiểm trên trình duyệt thật) |
|---|---|---|---|
| `http://demo-ute.localhost:5173` | Cổng thật của trường | tài khoản trường `000DEMOFEE` | 🟢 **GREEN** |
| `http://demo-ute-hocphi.localhost:5173` | **Bản sao giả mạo** | cùng số tiền, cùng MSSV/hóa đơn, nhưng tài khoản `000DEMOSWAP` | 🔴 **RED**: "Nguồn đối chứng ghi nhận tên miền mạo danh"; QR chuyển về tài khoản chưa xác minh |
| `http://127.0.0.1:5173` | Tên miền chưa biết | tài khoản trường | 🟡 YELLOW |

**Luồng thao tác:** nhập `SV001`/`SV002`/`SV003` → **Tìm kiếm** → chọn **VNPAY** → **Thanh toán** → bấm Extension trên màn hình QR.

### 6.3 Bộ 3 — QR động theo MSSV (qua Web App)
Dùng cho ca nâng cao, QR có MSSV và mã hóa đơn:
- Trên Web App, dán `url` và `page_text` lấy từ `demo/dynamic/SVxxx.json`. Các ca `other-*`, `unlisted`, `bad-crc`, `unsupported` dùng nội dung của `SV001.json`.
- Tải ảnh tương ứng trong `demo/assets/dynamic/`.
- Đã chạy cả 10 ca qua `POST /api/scan` lúc 21:30, đúng kết quả trong bảng.

| Ảnh | Kết quả |
|---|---|
| `SV001/2/3.png` | 🟢 GREEN |
| `other-account` | 🔴 RED · `QR_ACCOUNT_MISMATCH` |
| `other-bank` | 🔴 RED · `QR_BANK_MISMATCH` |
| `other-amount` | 🔴 RED · `QR_AMOUNT_MISMATCH` |
| `other-student` | 🔴 RED · `QR_STUDENT_ID` (QR đóng tiền cho MSSV khác) |
| `unlisted` | 🟡 YELLOW |
| `bad-crc` | 🟡 YELLOW |
| `unsupported` | 🟡 YELLOW |

### 6.4 Gợi ý trình tự demo 3 phút
1. **Vấn đề (30s):** đặt ảnh chụp cổng thật (trong slide) cạnh Bộ 2 ở `demo-ute-hocphi.localhost` → "mắt thường không phân biệt được".
2. **Bộ 2 (60s):** quét trang thật → GREEN. Quét trang nhái → RED, mở chi tiết và chỉ bằng chứng.
3. **Bộ 1 ca 3 — WOW (45s):** đúng tên miền, đúng số tiền nhưng QR bị tráo → RED `QR_ACCOUNT_MISMATCH`. Đây là chỗ công cụ chỉ kiểm tra tên miền sẽ bỏ sót.
4. **Bộ 1 ca 4 (15s):** YELLOW, minh họa "không đủ căn cứ thì không đoán bừa".
5. **Kỹ thuật (30s):** sơ đồ 4 lớp, AI chỉ hiểu ngữ cảnh, kết luận bằng luật có bằng chứng, dữ liệu cá nhân được che 2 tầng.

> **Dự phòng:** Extension lỗi → dùng 4 nút trên Web App. Node/Vite lỗi → chỉ dùng Bộ 1 (1 server Python). Mất Internet → vẫn chạy (regex dự phòng, CSS local).

---

## 7. Kiểm thử và số đo

| Loại | Kết quả | Ghi chú |
|---|---|---|
| `pytest tests/ tests/contract/scan_http.py` | **231 passed** | xem bảng dưới |
| `python -m eval.dev2` (32 ca, decoder thật) | **32/32** đúng verdict + check + trạng thái QR | Phát hiện **11/11**, báo đỏ nhầm **0/6**, YELLOW 15/32, đọc QR 29/29, cảnh báo có đúng bằng chứng 26/26, core p95 **≈54–83 ms** (đo nhiều lần trên máy Tú) |
| `tests/qr-browser.cjs` (Playwright + Chromium) | 17 pass (suite cha + 16 ca con) | **Theo báo cáo của Trâm** (`docs/QR_ACQUISITION.md`). Cần `playwright-core`; chưa chạy lại trên máy Tú |
| Trình duyệt thật, Bộ 2 | GREEN / RED đúng kỳ vọng | Chạy đúng `extension/extractor.js` trên trang Vite + API demo (12/12 20:5x) |
| Build | `vite build` OK; `node --check` OK | |

Số test theo file:

| File | Số test | Nội dung chính |
|---|---:|---|
| `test_integration_regressions.py` | 59 | hồi quy tích hợp giữa các phần của DEV 1/2/3 |
| `test_qr.py` | 35 | decoder, VietQR TLV/CRC |
| `test_verifier.py` | 35 | luật đối chiếu |
| `test_scan_api.py` | 32 | API |
| `test_dev2_handoff.py` | 15 | bàn giao DEV 2 |
| `test_ai_extraction.py` | 14 | trích xuất, PII redaction, semantic guard |
| `test_dynamic_verification.py` | 9 | QR động |
| `test_official_guidance.py` | 8 | đọc hướng dẫn chính thức |
| `test_simulation_portal.py` | 8 | Bộ 2 |
| `test_demo_pages.py` | 7 | Bộ 1, đọc trang như Extension rồi gọi API thật |
| `test_scan_fixtures.py` | 6 | fixture HTTP nghiệm thu |
| `test_pipeline.py` | 3 | khung starter (`/health`, dashboard, ingest) |

> Tất cả là **dữ liệu tổng hợp**, quy mô nhỏ. Không diễn giải thành hiệu quả ngoài thực tế.

---

## 8. Công nghệ sử dụng
| Thành phần | Công nghệ | Vì sao chọn |
|---|---|---|
| Backend/API | **Python 3.13**, **FastAPI**, Uvicorn, **Pydantic v2** | 1 server dùng chung cho Web App và Extension; validate chặt; Swagger tự sinh |
| AI | **Google Gemini** qua REST `generativelanguage.googleapis.com/v1beta` (`httpx`, timeout 10s, JSON schema đầu ra). Model mặc định `gemini-3.5-flash-lite`, đổi được bằng `GEMINI_MODEL` | Chỉ 1 provider, 1 lần gọi; có regex dự phòng khi không có key/mất mạng |
| QR (server) | **OpenCV** (`opencv-python-headless`), NumPy, Pillow | Giải mã ảnh không cần dịch vụ ngoài |
| QR (trình duyệt) | **jsQR 1.4.0** (Apache-2.0, đóng gói trong `extension/vendor/`) + Web Worker | Đọc QR ngay trong Extension, kể cả khi không lấy được ảnh từ DOM |
| VietQR | **Parser TLV EMVCo tự viết** + CRC-16/CCITT | Không có thư viện phù hợp; cần đọc tag 38/54/62 |
| Đọc tài liệu chính thức | `httpx`, `HTMLParser`, **pypdf** | Chế độ `official` |
| Web App | HTML + CSS + **JavaScript thuần** | Nhẹ, chạy offline, dễ giải thích |
| Extension | **Chrome Manifest V3** (`activeTab`, `scripting`, `captureVisibleTab`) | Quét ngay trên trang người dùng đang xem |
| Cổng mô phỏng (Bộ 2) | **React 19.3**, **React Router 7.18**, **Vite 6.4** | Mô phỏng SPA giống cổng thật |
| Kiểm thử | **pytest**, FastAPI TestClient, Node test runner + **playwright-core** (Chromium) | Test đơn vị, API, end-to-end trình duyệt |
| Dữ liệu | JSON có nguồn (`source_url`, `verified_at`, `valid_until`, `synthetic`) | Thay database cho phạm vi hackathon |
| Khác | Git/GitHub, `run_demo.bat` | Chạy 1 click trên Windows |

Khung starter (SQLAlchemy + SQLite, `/api/ingest`, `/api/items`…) vẫn còn trong code nhưng đã ẩn khỏi `/docs` và không dùng cho TrustGate. Nguồn bên thứ ba ghi ở `THIRD_PARTY_NOTICES.md`.

---

## 9. Cách chạy (Windows)
1. **API + Web App + Bộ 1:** bấm đúp `run_demo.bat`.
   - Script tự tạo `.venv`, cài `backend/requirements.txt`.
   - Server chạy `127.0.0.1:8000` với `TRUSTGATE_DATA_MODE=demo`, mock tắt.
   - Tự mở `http://127.0.0.1:8000/demo/`.
2. **Bộ 2:** chạy 2 lệnh sau trong thư mục `university-payment-simulation`:
   ```powershell
   npm.cmd ci
   npm.cmd run dev
   ```
   Cần cài Node.js (bản LTS).
3. **Extension:** `chrome://extensions` → bật Developer mode → **Load unpacked** → chọn thư mục `extension/` → ghim biểu tượng.
4. **Gemini (tùy chọn):** thêm `GEMINI_API_KEY=...` (và `GEMINI_MODEL=...` nếu cần) vào `backend/.env`. Kiểm tra badge `llm` trên Web App.
5. **Test:**
   ```powershell
   .venv\Scripts\python.exe -m pytest tests/ tests/contract/scan_http.py -q
   .venv\Scripts\python.exe -m eval.dev2
   ```

> ⚠️ `run.bat` vẫn là script của khung starter (chế độ `official`). **Dùng `run_demo.bat` khi trình diễn.**

---

## 10. Cấu trúc repo
```text
backend/            FastAPI + core TrustGate
  main.py             các endpoint, CORS, phục vụ Web App và /demo
  schemas.py          contract request/response (Pydantic)
  ai_extractor.py     regex + Gemini + Evidence Guard + che PII trước khi gửi AI
  llm_provider.py     gọi Gemini (REST, JSON schema)
  qr_decoder.py       OpenCV decode + phân loại QR
  vietqr_parser.py    parse TLV VietQR, CRC
  knowledge_base.py   nạp danh mục trường/ngân hàng, hiệu lực bằng chứng
  verification.py     điều phối đối chiếu (ghép khoản QR động, chế độ dữ liệu)
  verifier.py         luật kiểm tra, quy tắc ra màu
  evidence_manager.py sổ bằng chứng WEB_/QR_/KB_/DOC_
  official_guidance.py đọc hướng dẫn học phí chính thức (HTML/PDF)
  scan_privacy.py     che dữ liệu định danh trong response
  (ai_service, database, models, pipeline: khung starter, không dùng cho TrustGate)
data/               danh mục trường (official/demo), BIN ngân hàng
frontend/           Web App (index.html, app.js, style.css)
extension/          Chrome Extension MV3 (popup, extractor, dom-qr, qr-*, vendor/jsQR)
demo/pages/         Bộ 1: 4 trang + mục lục
demo/assets/        ảnh QR thật cho các ca; demo/dynamic/ sinh QR động
university-payment-simulation/  Bộ 2: cổng học phí mô phỏng (React/Vite)
eval/               bộ đánh giá 32 ca (dev2.py)
tests/              pytest (231) + qr-browser.cjs (E2E Chromium) + contract/
docs/               api_contract, dev2, dev3, QR_ACQUISITION, audit/, tài liệu này
run_demo.bat        chạy demo 1 click
```

---

## 11. Lịch sử nhánh & code nằm ngoài `main`
Kiểm tra lúc `21:15`: **mọi commit của mọi nhánh đều đã nằm trong lịch sử `main`**. Không nhánh nào có commit mới hơn `main`.

| Nhánh | Commit cuối | Người | Nội dung |
|---|---|---|---|
| `main` | `f868ef1` | cả đội | Bản tích hợp hiện hành |
| `codex/qr-verification` | `7bd8d0e` | Uyên | DEV 2: decoder, VietQR TLV/CRC, KB, luật R01–R14, eval |
| `dev1/backend` | `0589258` | Trâm | DEV 1: API, trích xuất, QR động qua API, che dữ liệu + bản cổng mô phỏng **TypeScript** đầu tiên |
| `feat/web-extension` | `661d6ef` | Tú, Trâm, Uyên | Web App, Extension, Bộ 1; jsQR; cổng JSX; giao diện cổng của Uyên |
| `feat/sim-integration` | `4b7ebb1` | Tú | Tích hợp bản TS với backend + PII redaction/semantic guard cho Gemini |
| tag `v0-core` | `7c17527` | | Mốc nền tảng 16:34 |

**Phần code chỉ còn ở nhánh, đã bỏ khỏi `main`:**
- **Bản cổng mô phỏng TypeScript** (`dev1/backend`, `feat/sim-integration`).
  - Gồm React + TypeScript + Vite, `qrcode`, `lucide-react` và bộ test Playwright `tests/demo.spec.ts`.
  - Có trang **Bảng điều khiển** `/demo-control` với 4 kịch bản: tên miền đã/chưa xác minh × thụ hưởng khớp/lệch.
  - Dùng hostname `official/unverified/search.university.test` (phải sửa file hosts) và trường "Trường Đại học Kỹ thuật Mẫu" (`DEMO-KTM`).
  - Bản này được thay bằng bản JSX giống cổng thật hơn (Trâm merge `e942fb0`).
  - Xem lại: `git show origin/feat/sim-integration:university-payment-simulation/DEMO_GUIDE.md`.
- **`tests/test_simulation_integration.py`:** test cho bản TS, đã thay bằng `tests/test_simulation_portal.py`.
- **Ảnh chụp cổng thật** trong `university-payment-simulation/images/`: đã gỡ khỏi `main` (`5fef43e`) vì có dữ liệu sinh viên thật. **Vẫn còn trong lịch sử Git.**

---

## 12. Giới hạn & việc còn mở
| # | Việc | Ai | Ảnh hưởng |
|---|---|---|---|
| 1 | **Chưa chạy Gemini bằng key thật**; tên model mặc định `gemini-3.5-flash-lite` chưa được kiểm chứng | Trâm | Nếu không chạy được, phải trình bày đúng là "regex dự phòng" |
| 2 | Chưa thử Extension bằng nút trên thanh công cụ Chrome thật (đã thử bằng tự động hóa) | Tú | Cần làm trước khi quay video |
| 3 | `README.md`, `docs/BRIEF_1_TRANG.md`, `run.bat` còn nội dung khung starter | Linh + Trâm | Gây khó hiểu cho BGK |
| 4 | Chưa có bảng Ablation (chỉ tên miền / tên miền + văn bản / đầy đủ) | Trâm/Uyên | Thiếu số liệu so sánh cho slide |
| 5 | `tests/qr-browser.cjs` chưa kiểm verdict GREEN/RED của Bộ 2 | Trâm | — |
| 6 | Ảnh có dữ liệu sinh viên thật còn trong lịch sử Git (repo public) | cả đội quyết | Xóa hẳn cần viết lại lịch sử + force-push |
| 7 | Chế độ `official`: chưa có tài khoản học phí đã xác minh, QR động tắt; trang trường đổi cấu trúc có thể làm đọc hướng dẫn thất bại | sau hackathon | Hầu hết ca thật ra YELLOW |
| 8 | Tên miền nhái **chưa có** trong danh mục → chỉ YELLOW (không RED) | thiết kế | Có chủ đích: không đủ căn cứ thì không kết luận gian lận |
| 9 | `public_url()` chưa che đường dẫn dạng `/student/<id>/…` | P2 | Bộ 2 dùng query nên demo không bị ảnh hưởng |
| 10 | `docs/dev3.md` còn mô tả cách chuyển kết quả cũ `#scan=`; cách hiện hành là `#extension-result` | Tú | Tài liệu |

**Không thuộc phạm vi:** ứng dụng di động, can thiệp giao dịch ngân hàng thật, tự động quét nền, đăng nhập người dùng, crawl web, so sánh giao diện bằng thị giác máy tính, huấn luyện mô hình.

---

## 13. Câu hỏi BGK có thể hỏi
- **"AI có vai trò gì, hay chỉ là regex?"** — AI hiểu ngữ cảnh ngôn ngữ tự nhiên (có phải yêu cầu đóng học phí, trường nào, phương thức gì). Mọi giá trị AI đưa ra phải có trích dẫn nguyên văn trong trang. Kết luận RED/YELLOW/GREEN do luật tất định quyết định, nên AI không thể "bịa" ra kết luận.
- **"Nếu kẻ gian dùng tên miền mới chưa ai báo cáo?"** — Ra YELLOW, vì tên miền chưa xác minh và tài khoản trong QR không thuộc danh sách tài khoản chính thức. Nếu trường công bố chính sách "chỉ nhận vào tài khoản X" (như trường DEMO), QR trỏ tài khoản khác sẽ ra **RED** dù tên miền mới.
- **"Có gửi dữ liệu cá nhân lên AI không?"** — Không. MSSV, mã hóa đơn, tài khoản, tên, số điện thoại, email bị che ngay trên máy trước khi gửi. Response trả về cũng che các trường định danh.
- **"Khác gì Google Safe Browsing/danh sách đen?"** — Các công cụ đó xét **trang**. TrustGate xét **hành động chuyển tiền**: đối chiếu đích trong QR với nội dung trang và nguồn chính thức (Action Consistency Verification).
- **"GREEN có nghĩa là an toàn tuyệt đối?"** — Không. GREEN chỉ có nghĩa là không thấy mâu thuẫn trong phạm vi đã kiểm tra, với nguồn đang có.

---

## 14. Phân công
| Vai trò | Thành viên | Phần chính |
|---|---|---|
| Leader · DEV 3 Web App & Extension | **Tú** | Web App, Extension MV3, Bộ 1, tích hợp nhánh, PII redaction & semantic guard cho Gemini |
| DEV 1 Backend & AI | **Trâm** | FastAPI, trích xuất, QR động qua API, che dữ liệu, jsQR trong Extension, cổng mô phỏng, audit |
| DEV 2 QR & Verification | **Uyên** | Decoder, VietQR TLV/CRC, danh mục có nguồn, luật kiểm tra, eval 32 ca, giao diện cổng mô phỏng |
| Research · QA · Pitch | **Linh** | Số liệu bối cảnh, kiểm thử người dùng, slide, BRIEF, kịch bản thuyết trình |

*Tài liệu liên quan:* `docs/api_contract.md` · `docs/dev2.md` · `docs/dev3.md` · `docs/QR_ACQUISITION.md` · `docs/audit/` · `university-payment-simulation/README.md` · `TrustGate_AI_Master_Implementation_Source.md`.
