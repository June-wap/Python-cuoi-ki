# GD3 — Kiến trúc triển khai

Layered Architecture GD2 được giữ: PySide6 page/dialog → Dispatcher worker → service + RBAC → repository/UnitOfWork → SQLAlchemy/pyodbc → SQL Server Docker. Không có MainWindow thứ hai hoặc giao diện web.

| Thành phần | Trách nhiệm |
|---|---|
| models/catalogs.py | CatalogBase riêng, Category/Venue/EventCatalogLink; FK đến Event core, ROWVERSION |
| repositories/events.py | Scoped event list, literal search, allowlisted sorting, pagination 50, catalog queries, commitments/live tickets |
| services/events.py | CatalogService, EventService, TicketTypeService; validation/policy/transaction/audit/DTO |
| ui/event_pages.py | EditDialog, CatalogPage, EventsPage, EventDetailDialog, TicketTypesPage; không SQL trong UI |
| db/gd3_migration.py | CLI opt-in migration/verify extension; dùng verifier GD2 với manifest riêng |
| MainWindow hiện hữu | Giữ Dashboard/Users và mở rộng navigation/service wiring tương thích constructor GD2 |

## Transaction và thứ tự khóa
Catalog writes dùng transaction-owned sp_getapplock ETM_GD3_CATALOG. Event create/edit lấy admin_mutex trước để tương thích bảo vệ role/owner trong UserService, rồi catalog_mutex và event UPDLOCK/HOLDLOCK (khi event đã tồn tại). Status transition dùng catalog_mutex→event. TicketType writes chỉ lấy event mutex, kiểm tổng quota và commitments rồi flush/commit một lần; không lấy khóa catalog sau event. Tránh vòng khóa ngược.
Mỗi command có session riêng; repository không tự commit. Sửa row yêu cầu RowVersion; SQLAlchemy version_id_col tiếp tục bảo vệ concurrent stale writes. Ticket edits cập nhật Event.UpdatedAt để invalidation phiên bản aggregate; event form cũ cần tải lại.

## Dữ liệu và compatibility
11 core tables/models/SQL giữ nguyên. 3 extension tables và metadata riêng không thay core Base.metadata. Events.Venue tiếp tục lưu snapshot tên Venue khi save, còn địa chỉ/capacity/category chuẩn hóa qua link. Legacy event không có link vẫn đọc được, không tự gán dữ liệu giả.
Migration không chạy trong constructor UI hoặc startup thông thường. DBA chạy --migrate-gd3. --init-db và --setup-admin cũ không đổi hành vi. Verifier có tham số manifest tùy chọn để kiểm cả core và extension; không ALTER vì mismatch.

## GUI và thời gian
DB/query/hash chạy ở worker, Qt signal về GUI thread; navigation mới dùng cùng Dispatcher. Form prefetch options/detail trước, chỉ mở modal sau callback finished để không mất chuỗi save-refresh do nested event loop. Thuộc tính DTO tên event_context tránh che QObject.event(). QDateTimeEdit dùng timezone Asia/Ho_Chi_Minh rõ ràng và giữ giây/millisecond; service nhận aware datetime, DB ghi UTC naive DATETIME2(3).
Session expired ở trang mới phát signal đến logout hiện hữu. Button permissions chỉ là hỗ trợ UX; service đọc lại role/active và scope DB. Mọi lỗi hiển thị AppError an toàn, không raw SQL/secret. Plain-text labels tránh diễn giải nội dung tên sự kiện thành rich text.

PySide6 tối thiểu 6.7 để dùng QDateTimeEdit.timeZone; môi trường lock vẫn là 6.12 đã kiểm thử. Nguồn chính thức: [Qt QDateTimeEdit timeZone](https://doc.qt.io/qt-6/qdatetimeedit.html#timeZone-prop). Không dùng API timezone deprecated của Qt mới.
