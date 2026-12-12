# Cổng học phí mô phỏng (bộ demo 2)

Website mô phỏng cổng thanh toán học phí của **Trường Demo UTE** (thương hiệu hư cấu, dữ liệu tổng hợp). Dùng để trình diễn TrustGate trên một trang React giống cổng thật: tra MSSV, xem học phí, chọn VNPAY, hiện mã VietQR.

Chỉ chạy trên máy cục bộ. Không đưa lên Internet. Mã QR không thực hiện giao dịch thật.

Menu **Kịch bản mô phỏng** có các ca đổi đích nhận, đổi thông tin giữa các bước, QR minh họa và đọc ảnh trong khung cô lập. Xem cách dùng tiện ích TrustGate AI trong [hướng dẫn demo Harness](../docs/harness/DEMO_GUIDE.md).

## Chạy

```powershell
npm.cmd ci
npm.cmd run dev
```

Máy chủ TrustGate chạy song song bằng `run_demo.bat` ở thư mục gốc (`127.0.0.1:8000`).

## Hai tên miền, một giao diện

Chrome tự trỏ mọi tên `*.localhost` về máy mình, không cần sửa file hosts.

| Mở địa chỉ | Vai trò | Mã QR hiển thị | TrustGate (Extension → Quét trang này) |
|---|---|---|---|
| `http://demo-ute.localhost:5173` | Cổng thật của trường | Tài khoản trường `000DEMOFEE` | **GREEN** |
| `http://demo-ute-hocphi.localhost:5173` | Bản sao giả mạo | Cùng số tiền, cùng MSSV, nhưng tài khoản `000DEMOSWAP` | **RED**: tên miền mạo danh, tài khoản lạ |
| `http://127.0.0.1:5173` | Không rõ tên miền | Tài khoản trường | **YELLOW**: chưa xác minh được tên miền |

Luồng: nhập `SV001`, `SV002` hoặc `SV003` → **Tìm kiếm** → chọn **VNPAY** → **Thanh toán** → bấm Extension trên màn hình mã QR.

## Dữ liệu

- `src/students.js`: 3 sinh viên tổng hợp, cách chọn ảnh QR theo tên miền.
- `public/fixtures/SVxxx.png` và `public/fixtures/lookalike/SVxxx.png`: sinh bằng `python -m demo.dynamic.generate` ở thư mục gốc.
- Tên miền nhái được ghi trong `data/demo_universities.json` (`DEMO-UTE.impersonating_domains`).
- Kiểm thử: `tests/test_simulation_portal.py` (API) và `tests/qr-browser.cjs` (Chromium).
