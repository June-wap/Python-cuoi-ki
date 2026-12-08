# GD5 — Audit trước triển khai

Workspace hiện hữu Python 3.11/PySide6, SQLAlchemy 2/pyodbc ODBC18, SQL Server 2022 Docker `eventticket_sqlserver`. GD4 baseline 188 test đã chạy; không có Git baseline. Không tạo lại project, không sửa model/DDL/schema. 11 bảng lõi + 3 extension GD3 = 14 bảng. Không reset volume hoặc sửa business records cho test; mọi fixture SQL GD5 dùng ETM_Test_*.

## Contracts đã kiểm tra

CheckIns có UNIQUE TicketId, FK ghép TicketId/EventId, CheckedInBy FK Users, CheckedInAt DATETIME2(3), DeviceName tùy chọn, index Event_Time. Tickets có QRTokenHash BINARY(32) unique, TicketCode UUID, unique detail/ordinal, Status Active/Used/Cancelled và RowVersion. Cấu trúc đủ GD5, không migration cần thiết.

QR GD4 chính xác ETM1:64 lowercase hex; secrets 32 byte, SHA256 raw bytes trong SQL. Không signature/HMAC vì opaque token có entropy 256 bit và xác thực bằng hash lookup DB. Cache RAM chỉ phục vụ hiển thị/export; logout/restart làm mất cache, explicit rotate đổi hash và vô hiệu QR/PDF cũ. GD5 không cần raw cache, không nhận UserId/EventId/giá từ QR. QR cũ không lookup được nên UNKNOWN_TICKET, không phân biệt bị xoay với token ngẫu nhiên.

GD4 workflow event mutex UPDLOCK,HOLDLOCK; tất cả cancel/refund/rotate/payment cùng mutex, UnitOfWork commit hoặc rollback, SQL clock DATETIME2(3), lock timeout 5s. Check-in sẽ dùng cùng event mutex, đọc lại current hash trong transaction, ghi CheckIns và Used/audit atomically. Database unique là lớp cuối; GUI debounce không bảo vệ đa process. Verification tách khỏi commit; GUI không báo thành công check-in khi chỉ verify VALID.

## Quyết định nghiệp vụ và quyền

BR12/GD1 cho Published hoặc Closed và đúng window. SQL transaction example GD1 quy định DATEADD(minute,-60,StartsAt) <= SQL now < EndsAt; GD5 giữ window mở trước 60 phút này, không thêm cột cấu hình. Completed/Cancelled/Draft không vào. Đơn Confirmed và total=0 hoặc đúng một khoản Paid full amount. Admin toàn hệ thống, Organizer owner/EventOrganizers, Participant không verify/check-in; lịch sử và reports chỉ own registration. Không có quyền Staff mới. Used chặn refund/cancel theo GD4 hiện hữu. Không chức năng undo/delete check-in.

Reporting hiện có Dashboard 4 counters cơ bản, navigation Check-in/Reports placeholder. GD5 thay placeholder, giữ Users Admin index và constructor optional services. Mọi SQL/export qua Dispatcher worker; camera capture/decode QThread riêng không SQL. Stop khi đổi trang/logout/đóng app; fallback manual QR hoặc PNG/JPG khi thiết bị không có.

## Metrics và packaging

Current eligible denominator = Active/Used + Confirmed + free/full Paid + event không Cancelled. Current commitments Pending/Confirmed quantities, không cộng Tickets lần hai. Thu trong kỳ bao gồm payment PaidAt dù sau đó Refunded; trừ hoàn RefundedAt trong kỳ, multi-type phân bổ qua snapshot detail UnitPrice*Quantity. Không partial refund vì GD4 chỉ full refund. Date filter rõ theo event StartsAt và cashflow/timeline UTC, snapshot attendance không được gọi historical snapshot.

PyInstaller đã cài; cấu hình ROOT hiện source-relative cần tách immutable assets và external .env cạnh EXE. Không đóng gói .env/password/SQL Server/ODBC installer; chỉ font kèm license và SQL manifest/scripts không secret. EXE one-folder cần smoke ngoài source và login SQL thật. App desktop SQL credential vẫn trusted LAN; không tuyên bố service RBAC chống client sửa mã/DBA.

## Rủi ro cần kiểm chứng

Physical camera availability chưa biết, phải báo NOT RUN nếu không có hardware. QR copy đầu tiên vẫn có thể gian lận nếu chưa identity check; unique check-in chỉ chặn admission lần hai. Driver camera read có thể blocking theo thiết bị; đóng app cần chờ thread release, không terminate thread cưỡng bức. Report export có thể lớn; history export cap 5000 và yêu cầu thu hẹp filter thay vì âm thầm truncate. Build/test cần xác minh actual runtime fonts/Qt/OpenCV/ODBC và external config; chưa được coi PASS trước khi chạy.
