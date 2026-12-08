# GD2 — Handover và kết quả xác minh

**Báo cáo lịch sử GD2 ban đầu.** Kết quả Docker/ODBC18 và SQL tests thực thi sau đó nằm tại [08_docker_integration_report.md](08_docker_integration_report.md); giữ các số Not Run bên dưới để bảo toàn chứng cứ tại thời điểm bàn giao cũ.

Thời điểm tổng hợp: 2026-11-16T22:00:54+07:00 (UTC+07, Asia/Saigon). Chứng cứ thực tế: [pytest XML](pytest_results.xml), [kết quả JSON](validation_results.json), [environment probe](environment_probe.json), [ảnh Login](login_smoke.png).

## Đã triển khai
- Settings từ .env/environment có validation, TLS production, ODBC escaping, secret không xuất repr/log.
- SQLAlchemy + pyodbc connection manager, session per command, UnitOfWork commit/rollback/close, error code an toàn và structured rotating log.
- 11 ORM entities khớp bộ cột/default/constraint/index/PK/FK ghép GD1; RowVersion version check, read-only relationships, không runtime create_all.
- Bootstrap SQL theo thứ tự 01→04 rồi 06; tùy chọn hai lần; metadata/schema/seed verifier, không DROP/reset data.
- Argon2id login theo Email; invalid/locked account rejection; local throttle 5/15 phút; session RAM TTL 30 phút; logout thu hồi trước DB audit.
- AccessControl đọc active/role lại từ DB; Admin permissions, event owner/EventOrganizers scope. UserService không phụ thuộc Qt.
- Admin create/search/list/edit/enable/disable/change role/password; RowVersion, bảo vệ Admin cuối, chặn đổi role khi còn ownership/assignment; audit và revoke local sessions.
- Dashboard đếm facts riêng, scopes Admin toàn hệ thống/Organizer E/Participant O, recent events; không có số liệu mẫu fallback.
- PySide6 Login, show/hide password, worker errors, shell/sidebar/header/logout, Dashboard, Users form và pagination. Các trang còn lại có nhãn giai đoạn sau.
- Foundation event mutex, admin applock, history/audit helpers, payment/registration transition guards. Không triển khai full reserve/issue/payment/QR.
- Windows setup.ps1, requirements.lock.txt và hướng dẫn vận hành.

## Kết quả đã chạy
| Nhóm | Passed | Failed | Not Run |
|---|---:|---:|---:|
| GD1 static | 15 | 0 | 0 |
| Unit | 49 | 0 | 0 |
| GUI offscreen | 7 | 0 | 0 |
| SQL integration/concurrency | 0 | 0 | 6 |
| Tổng pytest | 71 | 0 | 6 |

GUI tests dùng Qt offscreen, mock service chỉ cho các test widget cô lập. Worker callback thread, Login signal, validation, role-sensitive navigation và Dashboard update đã chạy. Native Windows Login đã được mở/đóng tự động bằng `python -m src.main --smoke`, exit 0, có ảnh; không đăng nhập thật vào SQL Server trong lần smoke.
`compileall src` và import/configure 11 mappers thành công. `pip check`: no broken requirements. Một DeprecationWarning inherited từ chuỗi escape trong tools/build_gd1.py; không sửa generator GD1 chỉ để làm sạch warning.

## Database: phần chưa xác minh
Configured ODBC18 available: **False**. Driver tên `SQL Server` legacy có sẵn nhưng không thay thế mặc định bảo mật ODBC18. `--diagnose` trả DRIVER_MISSING, exit 2 đúng thiết kế. TCP localhost:1433 probe có mã 10035; kết quả không xác nhận được instance, không được suy ra chắc chắn SQL Server không cài. Named instance/certificate/permissions chưa xác minh.
**Not Run:** SQL bootstrap thực, schema reflection thực, seed repeatability, real auth/user/dashboard queries, rollback DB thật và 2-connection locking. Có 6 tests SQL integration/concurrency được chuẩn bị và skip rõ lý do khi chưa opt in. Bật ETM_SQL_TESTS=1 phải có DB test riêng; lỗi thực sẽ Failed, không bị skip.
CHECK compare có normal form hỗ trợ grammar GD1; vẫn cần kiểm trên SQL Server để xác nhận catalog driver/version thực tế. Không tự thay constraint để vượt qua verifier.

## 30 business tests GD1
Xem [trạng thái từng TC](03_gd1_business_test_status.md): 0 full Passed / 0 full Failed / 30 Not Run. Một số acceptance đã có unit evidence, chưa đủ công bố full workflow passed.

## Thay đổi và bảo toàn GD1
[Audit ban đầu](01_initial_audit.md), [file mới/sửa](05_changed_files.md). README/main/requirements/.env.example được cập nhật có lý do để chạy GD2. Tài liệu yêu cầu, SQL schema/seed/manifest và tests GD1 giữ nguyên; không tạo lại từ đầu, không migrate ngầm database.

## Giới hạn và rủi ro
Direct DB desktop vẫn yêu cầu trusted LAN và SQL credential được quản lý. Chưa triển khai SQL principal mapping/EXECUTE-only production procedures; service RBAC không chống client sửa mã. Throttle/session local không phân tán; đổi role/active được kiểm lại ở DB khi gọi service nhưng phiên ở process khác chưa bị thu hồi vật lý. CLI bootstrap Admin là công cụ vận hành tin cậy, yêu cầu quyền SQL thích hợp. User editing tự thay thông tin làm phiên hiện tại hết hiệu lực.
Dashboard có số liệu lifetime hiện tại (tickets gồm record đã hủy), không phải báo cáo doanh thu/attendance hoàn chỉnh. Chưa có event CRUD, assignment UI, registration, payment, QR, camera hoặc full report. Các trang placeholder không gọi là tính năng nghiệp vụ hoàn tất.
SQL bootstrap từng batch không là migration atomic toàn DB; nếu lỗi giữa chừng, sửa nguyên nhân rồi rerun. Không tích hợp đóng gói PyInstaller ở GD2. Background DB timeout giới hạn kết nối; truy vấn đang chạy không có nút cancel cưỡng bức an toàn.

## Cách vận hành và bước tiếp theo
Theo [02_operations.md](02_operations.md): setup dependencies → cấu hình ODBC18/SQL Server/TLS → diagnose → init --twice → verify → setup-admin qua getpass → mở GUI → bật SQL test environment để chạy integration. Bổ sung SQL execution evidence trước khi nghiệm thu deployment.
GD3 tiếp theo: event/type CRUD và phân công, transaction reserve/expiry/confirm/refund/check-in với idempotency, QR/PDF/camera, test race vé cuối/duplicate scan/rollback và báo cáo. Không tự động triển khai GD3 trong lượt này.

## Definition of Done
- [x] Audit GD1 và giữ nguyên schema.
- [x] Database integration code + ORM/repository/UoW và lỗi an toàn.
- [x] Login/logout/session, service RBAC, Admin user management đã triển khai và unit-tested.
- [x] Main window/Dashboard/Users đã triển khai và Qt-tested; native Login smoke chạy được.
- [x] Setup/launch commands, locked dependencies, tests và limitations được ghi trung thực.
- [ ] SQL Server runtime validation bị chặn bởi ODBC18/môi trường SQL chưa xác nhận; có hướng dẫn chính xác và tests sẵn.
- [ ] Full GD1 business workflows thuộc giai đoạn sau, không đánh dấu Passed.

GD2 hoàn tất phần triển khai có thể thực hiện trong môi trường hiện tại; nghiệm thu vận hành với SQL Server còn cần chạy phần Not Run.
