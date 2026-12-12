# Hướng dẫn chạy demo Hackathon

## 1. Chuẩn bị và khởi động

1. Cài Node.js LTS từ 22.12 trở lên, chọn Windows Installer trên Windows hoặc trình cài đặt phù hợp trên macOS. Đóng và mở lại terminal sau khi cài. [Trang tải Node.js](https://nodejs.org/en/download)
2. Mở PowerShell trên Windows, Terminal trên macOS, hoặc Ubuntu Terminal khi dùng Node được cài bên trong WSL. Dùng `cd` để vào thư mục `university-payment-simulation`, nơi có `package.json`.
3. Chạy các lệnh sau rồi giữ cửa sổ terminal mở.

```sh
node -v
npm -v
npm install
npm run dev
```

Nếu dùng PowerShell và `npm.ps1` bị chặn, dùng `npm.cmd` thay cho `npm`. Nếu thư mục nằm trên đường dẫn WSL UNC và dùng Node Windows, sao chép riêng project vào một thư mục ổ đĩa Windows, rồi chạy npm tại đó. Ví dụ cho checkout hiện tại, chạy một lần khi thư mục đích chưa tồn tại.

```powershell
Copy-Item -LiteralPath '\\wsl.localhost\Ubuntu\home\ngoctram\Hackathon2026_domino_pareto\university-payment-simulation' -Destination "$env:TEMP\university-payment-simulation" -Recurse
Set-Location -LiteralPath "$env:TEMP\university-payment-simulation"
node -v
npm.cmd -v
npm.cmd install
npm.cmd run dev
```

Với terminal Ubuntu và Node Linux, dùng `cd ~/Hackathon2026_domino_pareto/university-payment-simulation` từ checkout hiện tại.

## 2. Thêm hostname trên máy chạy Chrome

Ba mục cần thêm vào file hosts của hệ điều hành đang chạy trình duyệt.

```text
127.0.0.1 official.university.test
127.0.0.1 unverified.university.test
127.0.0.1 search.university.test
```

- **Windows.** Mở Notepad bằng **Run as administrator**. Chọn File → Open, đổi bộ lọc sang **All Files**, mở `C:\Windows\System32\drivers\etc\hosts`. Thêm ba dòng, lưu file và chạy `ipconfig /flushdns` nếu trình duyệt vẫn dùng kết quả cũ.
- **macOS.** Trong Terminal, chạy `sudo nano /etc/hosts`. Thêm ba dòng, nhấn Control+O rồi Enter để lưu và Control+X để thoát. Mở lại Chrome nếu hostname chưa phân giải.
- Khi khởi chạy Chrome từ Windows, cấu hình file hosts của Windows. Nếu Node chạy trong WSL và Chrome không thấy server, thử mở `http://127.0.0.1:5173`, rồi dùng bản sao chạy trực tiếp bằng Node Windows nếu cần.

## 3. Thực hiện luồng demo

1. Mở Chrome và nhập đầy đủ [http://search.university.test:5173/demo-control](http://search.university.test:5173/demo-control).
2. Chọn **Kịch bản 4** và sinh viên **DEMO001**. Bảng bên cạnh nêu kỳ vọng cho từng lớp kiểm tra.
3. Bấm **Quay lại trang tìm kiếm** rồi chọn **Cổng Học Phí · Kênh chưa xác minh**. Quan sát thanh địa chỉ có `unverified.university.test`.
4. Trong cổng, bấm **Chọn trường đại học**, rồi chọn **Trường Đại học Kỹ thuật Mẫu**.
5. Nhập `DEMO001` hoặc bấm nút mẫu cùng tên. Bấm **Tra cứu**. Kiểm tra tên Nguyễn Văn A và tổng học phí 12.500.000 ₫. Với `DEMO002`, số tiền là 10.800.000 ₫.
6. Bấm **Tiếp tục thanh toán** → **Mã QR**. Giao diện hiển thị ảnh QR, thông tin sinh viên, tài khoản công bố `TEST-001` và mã giao dịch `FEE-DEMO001-001`.
7. Bấm **Tạo lại QR thử nghiệm** để tăng đuôi mã giao dịch lên `002`. Tài khoản trong ảnh vẫn theo kịch bản.
8. Để đổi kịch bản, bấm **Bảng điều khiển**, chọn kịch bản mới, quay lại trang tìm kiếm và mở hostname tương ứng. Để bắt đầu lại, bấm **Đặt lại demo**. Bảng điều khiển trở về kịch bản 4, DEMO001 và xóa phiên tra cứu.

## 4. Đọc lại QR và chuẩn bị trình chiếu

- Kiểm tra ảnh QR bằng bộ test `npm test`. Các test T04–T08 đọc trực tiếp ảnh trang bằng jsQR và kiểm tra tài khoản, số tiền hoặc tham chiếu. Có thể dùng trình đọc QR offline để đọc chuỗi thô. [Hợp đồng QR](docs/QR_FIXTURE.md)
- Mở sẵn tab điều khiển, chạy trước một lần với kịch bản 4, rồi đặt lại. Kiểm tra độ phân giải chia sẻ màn hình và giữ terminal mở. Sau khi hoàn tất, dừng server bằng Ctrl+C.
- Nếu hostname báo lỗi DNS, kiểm tra ba dòng hosts và thử lại bằng `http://`. Khi cần trình diễn riêng phần QR, vào [bảng điều khiển loopback](http://127.0.0.1:5173/demo-control) rồi chọn **Mở cổng tại hostname hiện tại**.
- Nếu cổng 5173 đang dùng, dừng tiến trình đang sử dụng cổng hoặc chạy `npm run dev -- --port 5175`. Dùng cổng mới trong URL mở đầu.
- Nếu tải lại trang QR và gặp trang tra cứu, nhập lại MSSV mẫu. Phiên tra cứu nằm trong bộ nhớ trình duyệt.
- Nếu bộ test thiếu trình duyệt, chạy `npx playwright install chromium` hoặc chọn Chrome đã cài bằng biến `DEMO_BROWSER=chrome`.

## Kịch bản trình diễn trong 80 giây

| Thời gian | Thao tác | Quan sát trên website | Kỳ vọng khi tích hợp TrustGate |
|---|---|---|---|
| 0–12 giây | Chọn kịch bản 4 và DEMO001 | Bảng điều khiển hiện hostname cần mở | Chuẩn bị hai đầu vào kiểm tra |
| 12–27 giây | Quay lại tìm kiếm, mở kênh chưa xác minh | Thanh địa chỉ chuyển sang unverified.university.test | Lớp 1 báo hostname chưa được xác minh |
| 27–44 giây | Chọn Trường Đại học Kỹ thuật Mẫu và tra DEMO001 | Thông tin học phí hiện 12.500.000 ₫ | Nhận diện ngữ cảnh học phí |
| 44–62 giây | Bấm Tiếp tục thanh toán → Mã QR | Hiện QR và hướng dẫn với TEST-001 | Lớp 2 đọc TEST-002 và giải thích chênh lệch số tài khoản. So tên thụ hưởng cần thêm hỗ trợ parser |
| 62–80 giây | Tạo lại QR, mở Bảng điều khiển và đặt lại | Đuôi mã giao dịch tăng; phiên demo được xóa | Có thể kiểm tra lại ảnh QR mới |
