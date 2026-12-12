# So sánh baseline và Harness

Đo lại sau khi đồng bộ main `8fcef82`, phiên bản 0.3.0 đạt cùng kết quả phân loại bên dưới. Mỗi chế độ chạy 55 request trên 10 fixture, Gemini tắt. Median HTTP baseline/Harness lần lượt là **5,93 / 5,11 ms**, P95 là **45,30 / 35,90 ms**. Đây là một lượt đo có nhiễu môi trường trong lúc kiểm thử Chromium, chỉ số không được suy rộng thành tốc độ thực tế trên Internet.

`python -m eval.harness_comparison` chạy cả hai chế độ `/api/scan` qua FastAPI TestClient. Mỗi chế độ có 10 kịch bản và 55 request vì mỗi case lặp năm lần, chuỗi hành trình có thêm một lượt ghi bước. Các lượt dùng registry demo và tắt Gemini. Thời gian dưới đây là thời gian request TestClient, gồm cả xác thực request và serialize response.

| Chỉ số | Baseline | Harness | Thay đổi | Cỡ mẫu |
| --- | ---: | ---: | ---: | --- |
| Kết luận đúng kỳ vọng fixture | 8 | 10 | +2 | 10 kịch bản |
| False GREEN | 1 | 0 | −1 | 10 kịch bản |
| False RED | 0 | 0 | 0 | 10 kịch bản |
| YELLOW | 6 | 5 | −1 | 10 kịch bản |
| Trung vị HTTP | 3,53 ms | 3,98 ms | +0,45 ms | 55 request mỗi chế độ |
| P95 HTTP | 32,16 ms | 31,35 ms | −0,81 ms | 55 request mỗi chế độ |
| Lượt gọi Gemini thật | 0 | 0 | 0 | Gemini tắt |
| Trace events đo được | — | 250 | — | 55 request |

Hai case thay đổi là chọn QR đúng khi ứng viên khác có nhãn minh họa (YELLOW → GREEN) và thay MSSV/hóa đơn giữa bước học phí với bước QR (GREEN → RED). Cả hai đường cho cùng kết quả với VietQR động thiếu tên người nhận, CRC sai, QR đơn minh họa và năm case contract cũ.

So sánh trên cờ API dùng cùng phiên bản Extension, nên không đo chênh lệch tỷ lệ recovery phía Chrome. Ca recovery dùng Chromium riêng. Một lần Gemini thật dùng câu học phí tổng hợp hoàn thành với một lần gọi và được ghi riêng trong báo cáo kiểm thử. Kích thước fixture chưa đủ để suy rộng về độ chính xác, latency hoặc tỷ lệ phục hồi thực tế.
