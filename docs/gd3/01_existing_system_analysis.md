# GD3 — Phân tích hệ thống hiện hữu

Đã đọc cấu trúc src/tests/database, SQL/manifest, ORM, Auth/RBAC/UoW, GUI navigation/workers, Docker và tài liệu GD1/GD2. Baseline có 11 bảng, 92 tests đã kiểm trên SQL2022 Docker qua ODBC18. Events có Venue NVARCHAR(300), không có CategoryId/VenueId; không có bảng Categories/Venues. Không giả định những cột này tồn tại.

## Tái sử dụng
Settings/.env, ConnectionManager/UnitOfWork, SessionStore/AuthService/AccessControl, admin_mutex/lock_event, AuditLogs, 11 ORM entities, MainWindow/Dispatcher/theme, bộ 92 tests và SQL bootstrap 01–06. Giữ nguyên Admin setup command. Mọi SQL nghiệp vụ ở repository/service; GUI chỉ DTO và worker.

## Thiếu và phương án
Thiếu Categories, Venues, service Event/TicketType và các trang GD3. Nghiệp vụ Category/Venue không thể đáp ứng bằng 11 bảng nguyên trạng. Migration 001 bổ sung 3 bảng: Categories, Venues, EventCatalogLinks (EventId unique, FK đến Events/Category/Venue). Không ALTER cột hoặc xóa dữ liệu 11 bảng lõi. Legacy Events không có link được hiển thị là chưa phân loại; không gán danh mục/địa điểm giả. Core Venue vẫn giữ snapshot tên địa điểm, phần chuẩn hóa đọc link.
Đây là extension tương thích thay vì đổi toàn bộ kiến trúc hoặc sửa tests GD2 để chấp nhận schema khác. Extension metadata/manifest riêng; verifier tái sử dụng được. Migration là CLI riêng --migrate-gd3, transaction, rerun an toàn, không tự chạy khi mở GUI. Cần quyền DDL khi migrate; runtime chỉ đọc/ghi nghiệp vụ.

## Các bảng liên quan
Events, TicketTypes, EventOrganizers, Users cho quyền/owner; Registrations/RegistrationDetails/Tickets cho lượng cam kết và giới hạn; Payments/CheckIns gián tiếp chặn hủy đơn đang hoạt động. AuditLogs lưu thay đổi. RegistrationStatusHistory không được sửa để giả lập workflow GD4.

## Files dự kiến
Thêm models/catalogs.py, repositories/events.py, services/events.py, ui/event_pages.py, db/gd3_migration.py, database/migrations/001_event_catalogs.sql, manifest extension, tests/gd3 và docs/gd3/01–08. Sửa main.py để thêm CLI/wiring, windows.py để gắn trang vào MainWindow hiện hữu, bootstrap verifier cho manifest tùy chọn, README hướng dẫn. Không sửa các SQL bootstrap/manifest/ORM/test baseline GD1–GD2.

## Xung đột và quyết định
- Core tests yêu cầu 11 bảng/cột ORM: giữ nguyên core metadata, extension riêng; database sau migration có 14 bảng tổng cộng.
- Core Quota CHECK >0: quota mới vẫn >=1, ngừng bán dùng IsActive=false; không đổi CHECK để chấp nhận 0.
- Role global catalog: chỉ Admin được ghi; Organizer đọc và quản lý event E; Participant chỉ đọc event Published/types active. E dựa owner + EventOrganizers.
- Giữ enum Draft/Published/Closed/Completed/Cancelled. Không delete event; Cancelled là hủy mềm. Không hủy khi còn Pending/Confirmed; GD3 không giả thực hiện refund/cancel registration.
- UTC DB, service DTO dùng UTC aware; GUI nhập/hiển thị Asia/Ho_Chi_Minh. Giá Decimal, cấm float.
- Chống race: catalog mutex → event mutex cho thay category/venue/event; event mutex cho tất cả ticket quota writers. Owner assignment còn dùng admin_mutex trước catalog để tương thích UserService role changes.

## Kiểm thử
Unit validation/state/permissions; SQL thật migration twice, CRUD/constraint/rollback/quantity/owner checks; 2 connections cập nhật hai ticket types cạnh tranh phần capacity cuối. Qt tests dialog/navigation/worker và native GUI SQL probe riêng. Test DB ETM_Test_*; fixtures rollback, records concurrency/persistence được giữ trong DB test, không DROP hoặc xóa volume. Chạy lại toàn bộ 92 tests và báo count thực tế. Sau đó kiểm persistence restart chỉ container của project. Không triển khai registration/payment/QR/check-in GD4.
