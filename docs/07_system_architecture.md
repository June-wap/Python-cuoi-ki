# 07. Kiến trúc hệ thống

Chọn Layered Architecture với MVC thích ứng Qt Model/View. Desktop PySide6 Qt Widgets là giao diện chính, không có web frontend. `QAbstractTableModel` là presentation model; SQLAlchemy ORM entity là persistence model riêng, không truyền ORM entity gắn session lên GUI.

| Layer/package | Trách nhiệm và lớp dự kiến | Dependency |
|---|---|---|
| ui/ | LoginWindow, MainWindow, EventPage, RegistrationPage, CheckInPage, Qt table models; controller nối signal/slot | services và DTO |
| services/ | AuthService, PermissionService, EventService, InventoryService, RegistrationService, TicketService, CheckInService, PaymentService, ReportingService, UserService; validate và điều phối UnitOfWork | repositories, domain DTO/policy |
| repositories/ | UserRepository, EventRepository, RegistrationRepository, PaymentRepository, TicketRepository; scoped query, parameterized statements, SQL proc calls | db, models |
| models/ | SQLAlchemy 2 DeclarativeBase, 11 entities, enum trạng thái, FK/index mapping khớp schema | SQLAlchemy |
| db/ | EngineFactory, SessionFactory, UnitOfWork; transaction ownership duy nhất | config, SQLAlchemy/pyodbc |
| config/ | Settings từ environment, validation, timezone/TTL; không in credential | stdlib/python-dotenv |
| utils/ | QRCodec, PDFExporter, chart adapters, UTC helpers, logger redaction | qrcode/OpenCV/ReportLab/Matplotlib |

## Luồng và hợp đồng
View phát signal → Controller tạo command DTO gồm RequestKey/RowVersion → worker chạy Service → UnitOfWork mở session/transaction → Repository/procedure → SQL Server → ResultDTO/error code → signal GUI cập nhật. Service không import QWidget. Repository không commit riêng lẻ. Một command sở hữu đúng một UnitOfWork. Cursor/PDF/camera không giữ DB lock.
DTO dự kiến: SessionContext, RegistrationCommand(event_id, items, request_key), RegistrationResult, CheckInCommand(event_id, token), CheckInResult, ErrorDTO(code, message, correlation_id). Không đưa PasswordHash/QRTokenHash vào DTO danh sách.

## Concurrency và background jobs
Qt QThreadPool/QRunnable cho DB/export; session không share qua thread. Camera QThread riêng và signal frame/decoded text có debounce, stop/join khi rời trang. Không gọi UI widget từ worker. Job expiry mỗi 60 giây ở client tổ chức hoặc worker vận hành; khi không có job, reserve mới vẫn cleanup dưới event lock. Cleanup nhiều instance an toàn khi cùng khóa event. Client clock không quyết định hết hạn.

## Quyền ở ranh giới DB
Đồ án trusted LAN có thể dùng Windows Integrated Authentication. Trước mở cho Participant không tin cậy: ánh xạ SQL principal mỗi user, stored procedure kiểm role/scope dựa principal (không tin user_id truyền từ client), deny DML trực tiếp, chỉ grant EXECUTE cần thiết. Nếu không thể ánh xạ per-user, cần middle-tier xác thực; đây là rủi ro kiến trúc cần quyết định trước production, không thay stack desktop GD1.
Không ship credential SQL admin trong binary/.env. PyInstaller không bảo vệ secrets. Query report cũng phải scope server-side khi triển khai trust boundary thật.

## Cấu hình và migration
SQL bootstrap chạy thủ công 01→04 bằng DBA; runtime không gọi create_all để sửa schema. GD2 cân nhắc Alembic migration có version và backup. URL kết nối dùng `URL.create('mssql+pyodbc', query={'odbc_connect': ...})` tránh tự ghép password; TLS encrypt yes/trust server certificate no; ODBC là thành phần OS ngoài pip. `.env.example` là mẫu chưa được load trong scaffold.

## ADR
ADR-01: serialize ghi theo event thay vì cache counter — đơn giản và tránh drift cho quy mô đồ án; event nóng bị giới hạn throughput, đo NFR trước tối ưu.
ADR-02: hash token thay lưu raw — giảm lộ bearer credential từ DB; xem QR lần sau cần rotate, các bản PDF cũ hết hiệu lực. User phải được cảnh báo.
ADR-03: 11 bảng thay 8 — thêm EventOrganizers, RegistrationStatusHistory, AuditLogs để đáp ứng phân công và truy vết.
ADR-04: không mô phỏng SQL Server bằng SQLite cho concurrency; filtered indexes, locking và DATETIME2 cần SQL Server thực.

## Tài liệu tham chiếu chính thức
- [Qt Model/View](https://doc.qt.io/qtforpython-6/overviews/qtwidgets-model-view-programming.html).
- [SQLAlchemy SQL Server + pyodbc](https://docs.sqlalchemy.org/en/20/dialects/mssql.html).
- [SQL Server UPDLOCK/HOLDLOCK](https://learn.microsoft.com/en-us/sql/t-sql/queries/hints-transact-sql-table?view=sql-server-ver17).
Nguồn được tra cứu khi soạn GD1 ngày 16/11/2026; phiên bản dependency vẫn phải lock sau integration.
