# GD2 — Cài đặt, cấu hình và kiểm chứng

**Cập nhật Docker:** cấu hình hiện tại dùng SQL Server 2022 Developer container tại 127.0.0.1:14333, SQL Auth/ODBC18 host; `.env.example` đã đổi theo Docker. Theo [07_docker_setup.md](07_docker_setup.md) để khởi tạo mới và [08_docker_integration_report.md](08_docker_integration_report.md) cho kết quả kiểm chứng mới. Các hướng dẫn SQL Server cài trực tiếp/Integrated auth bên dưới được giữ làm tham chiếu thay thế, không là cấu hình mặc định hiện tại.

## Cài đặt
Windows 10/11 x64, Python 3.11+, SQL Server 2019+ hoặc 2022 Developer/Express. Cài Microsoft ODBC Driver 18 x64 từ [Microsoft](https://learn.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server). Cài SQL instance/certificate thuộc cấu hình hạ tầng của người vận hành; ứng dụng không tự cài SQL Server hoặc thay TLS.

Chạy từ root:
```powershell
.\setup.ps1 -InstallOnly
```
Nếu không dùng script:
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
Copy-Item .env.example .env
```
Không ghi đè .env sẵn có. Secret SQL Authentication chỉ đặt trong .env local hoặc environment, không nhập CLI argument. Integrated auth mặc định dùng Windows identity của process. Connection string escape giá trị ODBC; SQLAlchemy hide_parameters và không bật echo.

## SQL bootstrap và schema drift
```powershell
.\.venv\Scripts\python.exe -m src.main --diagnose
.\.venv\Scripts\python.exe -m src.main --init-db --twice
.\.venv\Scripts\python.exe -m src.main --verify-db
```
Bootstrap dùng connection master autocommit cho CREATE DATABASE, chạy 01→02→03→04, rồi 06. Không chạy 05 vì đó là ví dụ opt-in. Hai lần init so fingerprint ID/type/quota/giá của demo event, kiểm 3 user seed tồn tại và chạy catalog/invariant verification. Không xóa database; dữ liệu hiện hữu không được reset. Seed không khóa lại user mà Admin đã chủ động kích hoạt.

Schema verification kiểm 11 bảng, bộ cột/type/null/default/identity, PK tên/cột, UNIQUE, composite FK, hành vi NO ACTION, CHECK, secondary indexes và filtered UNIQUE Paid; default constraint names đối chiếu catalog. Boolean normal form xử lý SQL Server rewrite IN/BETWEEN sang OR/AND. Biểu thức ngoài grammar cần review, verifier fail closed; không tự ALTER để che khác biệt. Script 06 còn kiểm trusted constraints và các invariant liên bảng.
Không có transaction gói toàn bộ CREATE DATABASE + DDL; lỗi giữa bootstrap có thể để lại các bảng đã tạo. Sửa nguyên nhân rồi chạy lại; không DROP để phục hồi. DDL schema thay đổi cần migration được review ở giai đoạn sau.

## Admin và tài khoản
```powershell
.\.venv\Scripts\python.exe -m src.main --setup-admin
.\.venv\Scripts\python.exe -m src.main
```
Đọc email/tên ở terminal và mật khẩu 12–256 ký tự qua getpass hai lần. Chỉ thực hiện khi chưa có Admin active, khóa `sp_getapplock` cùng phạm vi với UserService để tránh race. Tài khoản SQL bootstrap phải có quyền cần thiết và chỉ cấp cho người vận hành tin cậy; cơ chế này không là chức năng tạo Admin công khai từ UI.
Mật khẩu Argon2id m=19456 KiB, t=2, p=1; kiểm hash, rehash khi cần, không lưu/log plaintext. Session 30 phút cố định, chỉ RAM; logout thu hồi ngay trước audit DB. Lock/role được đọc lại mỗi service call; update user thu hồi token local của user bị sửa. Nhiều desktop process không chia sẻ session/throttle, nhưng active/role mới được đọc DB ở thao tác tiếp theo.

UserService có phân trang 50, search literal escape LIKE, tạo/sửa email/tên/role/active/password, không trả PasswordHash ra DTO. Edit yêu cầu RowVersion, ngăn stale update; không khóa/hạ quyền Admin active cuối; không đổi role Organizer còn ownership/assignment. Không có xóa cứng Users hoặc tự chuyển giao event.

## SQL Server tests thật, chỉ DB riêng
```powershell
$env:APP_ENV = 'test'
$env:DB_NAME = 'ETM_Test_GD2'
$env:DB_SERVER = 'localhost\SQLEXPRESS'
$env:ETM_SQL_TESTS = '1'
.\.venv\Scripts\python.exe -m pytest tests/gd2/test_sql_server.py -v
```
Certificate của instance test vẫn phải tin cậy. Nếu dùng cert tự ký trong development/test và đã hiểu tác động, có thể chọn `$env:DB_TRUST_SERVER_CERTIFICATE='yes'`; production từ chối lựa chọn này. Không lưu lựa chọn bỏ xác minh thành mặc định triển khai.
Tests từ chối ghi nếu APP_ENV không test hoặc DB_NAME không bắt đầu `ETM_Test_`. Fixture chạy init hai lần, không DROP DB. Tests có outer rollback/savepoints để không giữ lại user/audit fixture. Test concurrency dùng hai connection độc lập kiểm mutex event/admin, không tuyên bố đã kiểm oversell workflow chưa tồn tại. Khi bật ETM_SQL_TESTS=1 mà kết nối thất bại, test fail thay vì âm thầm skip.

## Giới hạn và error handling
DRIVER_MISSING: cài ODBC18 đúng kiến trúc. DB_UNAVAILABLE: kiểm server/instance, TCP/IP, Windows login/database permissions, certificate. SCHEMA_MISMATCH: đối chiếu GD1, không tự rebuild. LAST_ADMIN/OWNER_TRANSFER_REQUIRED/STALE_DATA: giữ nguyên DB và điều chỉnh thao tác.
UoW mở session mới mỗi command/worker, transaction commit một lần, failure rollback/close. GUI DB/hash chạy ngoài GUI thread, signal về main thread; không giữ ORM session trên widget. Timeout sau commit của thao tác create user: tìm lại email trước khi thử lại để tránh hiểu nhầm kết quả; schema unique vẫn chặn trùng. Retry nghiệp vụ registration dùng RequestKey thuộc GD3, chưa triển khai trong GD2.
Audit Login/Logout/UserCreated/UserUpdated/RoleChanged/AccountStatusChanged/PasswordReset lưu DB cùng transaction phù hợp. Login sai được commit audit trước trả lỗi. Permission reject log JSON local vì transaction bị rollback; actor/code/correlation được whitelist, không credential/token/raw exception/SQL. Worker lỗi bất ngờ log correlation và mã, không traceback chứa bind parameters.

## Phạm vi bảo mật
Service RBAC được kiểm thử cho Admin/Organizer/Participant và EventOrganizers. Nó không ngăn client sửa mã hoặc người giữ SQL DML credential gọi trực tiếp DB. Chưa có mapping SQL principal → Users hay production stored procedures/EXECUTE-only grants. Không phân phối bản này với tài khoản SQL dùng chung cho Participant không tin cậy. Local throttle 5 lần/15 phút không là distributed rate limiter. Các chính sách lưu trữ và backup production cần triển khai riêng.

## Nguồn kỹ thuật
[SQLAlchemy MSSQL/ROWVERSION](https://docs.sqlalchemy.org/en/20/dialects/mssql.html), [Qt threading](https://doc.qt.io/qtforpython-6/overviews/qtdoc-threads-qobject.html), [SQL Server applock](https://learn.microsoft.com/en-us/sql/relational-databases/system-stored-procedures/sp-getapplock-transact-sql).
