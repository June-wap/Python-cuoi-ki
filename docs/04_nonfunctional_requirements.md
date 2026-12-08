# 04. Non-functional Requirements

Các con số là mục tiêu nghiệm thu GD2 trên Windows 11, 4 CPU/8 GB RAM, SQL Server LAN RTT <=10 ms, 100.000 Tickets, 50.000 Registrations, 10 client đồng thời; chưa đo ở GD1.

| ID | Yêu cầu đo được | Cách xác minh |
|---|---|---|
| NFR-01 | List 50 dòng p95 <=2 giây; search dùng debounce 300 ms; query phân trang ổn định CreatedAt + ID | 100 lần query cold/warm và execution plan |
| NFR-02 | Check-in online p95 <=1 giây, đăng ký p95 <=3 giây; UI không block >100 ms | QSignalSpy + timer và đo DB dưới tải 10 client |
| NFR-03 | Argon2id tối thiểu memory 19 MiB, time 2, parallelism 1; salt thư viện; không plaintext/log hash | Review và test verify/hash; benchmark tăng cost nếu khả thi |
| NFR-04 | TLS DB có chứng chỉ tin cậy, parameterized SQL 100%, kiểm RBAC tất cả thao tác service và DB | Kiểm connection và negative permission tests |
| NFR-05 | 0 oversell, 0 duplicate success trong 100 lượt race hai connection; atomic rollback | Integration SQL Server thật; không thay SQLite |
| NFR-06 | Backup hằng ngày, mục tiêu RPO 24h/RTO 4h cho đồ án | Restore bản backup sang DB khác, đối chiếu count/checksum nghiệp vụ |
| NFR-07 | Python 3.11+, Windows 10/11 x64 có ODBC18; build PyInstaller chạy trên máy sạch | Smoke Qt platform plugins, camera, PDF, Matplotlib |
| NFR-08 | Tách UI/service/repository; type hints API; unit tests policy và transaction error paths | Review import dependencies; pytest và coverage phần logic quan trọng |
| NFR-09 | Unicode tiếng Việt, keyboard Tab/Enter, bảng có header, trạng thái có chữ/icon, font >=10 pt, DPI 100–150% | Kiểm UI bằng bàn phím và visual review |
| NFR-10 | Audit có UTC, actor, correlation, outcome; không token/password/PII dư thừa; log rotate và ACL | Test redaction và quyền đọc file |

## Lưu trữ và riêng tư
Chỉ giữ email/tên phục vụ chức năng. Giả định retention: audit 180 ngày, registration/payment theo chính sách đơn vị cần xác nhận trước vận hành; không tự tuyên bố đáp ứng luật. Xuất báo cáo cần quyền và cảnh báo dữ liệu cá nhân; directory export không commit Git. Không log ảnh camera. Camera giải phóng khi đóng màn hình; không gửi video ra mạng.

## Khả năng phục hồi
Retry deadlock 1205 tối đa 3 lần với jitter và cùng idempotency key. Timeout sau commit: tra key trước khi retry. Không retry tự động mọi lỗi SQL. Backup/restore có diễn tập; không dựa vào file .mdf copy khi SQL đang hoạt động.

Nguồn security policy: [OWASP Password Storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html); đây là baseline thiết kế, cần đối chiếu khi GD2 triển khai.
