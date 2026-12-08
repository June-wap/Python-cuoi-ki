# GD2 — Audit chuyển SQL Server sang Docker

Đã đọc README, requirements, .env.example, setup.ps1, Settings, engine/UoW, bootstrap, AuthService, Admin bootstrap, 11 ORM model, SQL scripts 01–06, integration/concurrency tests và báo cáo GD2 02/04/05 trước khi sửa. Không có Compose/Dockerfile hoặc .env hiện hữu lúc audit.

## Cấu hình thực tế trước migration
- Tên biến: APP_ENV, DB_SERVER, DB_NAME, DB_DRIVER, DB_TRUSTED_CONNECTION, DB_USER, DB_PASSWORD, DB_ENCRYPT, DB_TRUST_SERVER_CERTIFICATE, DB_CONNECT_TIMEOUT, SESSION_TTL_MINUTES.
- Settings.load dùng python-dotenv rồi environment ghi đè; SQLAlchemy URL.create với `odbc_connect`; quote ODBC values và hide_parameters. Integrated auth mặc định trỏ localhost\\SQLEXPRESS.
- GUI không tự tạo schema. `--init-db --twice` dùng master/autocommit chạy 01→04, verify 11 bảng + 06, fingerprint seed rồi chạy lại; không DROP/DELETE. Script 05 không được tự chạy. DDL từng batch không là transaction toàn bootstrap.
- UoW session per command, commit/rollback/close; Argon2id/session/service RBAC giữ nguyên. 11 entities map manifest, PK/unique/check/composite FK và RowVersion.
- 71 pytest Passed, 6 SQL/concurrency Not Run ở bàn giao trước. 6 tests opt-in ETM_SQL_TESTS=1 và chỉ ghi APP_ENV=test, DB_NAME=ETM_Test_*.

## Probe môi trường ban đầu
- Docker CLI 29.8.0, Compose v5.5.1 có sẵn; context desktop-linux.
- Docker Linux daemon ban đầu không có named pipe; kiểm tra ngoài sandbox cũng thất bại. Đã yêu cầu `docker desktop start`, CLI trả Starting Docker Desktop. Chưa coi đây là bằng chứng daemon/SQL đã sẵn sàng.
- Host AMD64/Python x64. pyodbc chưa thấy `ODBC Driver 18 for SQL Server`; driver legacy `SQL Server` không thay thế cấu hình mục tiêu.
- Container/volume chưa thể liệt kê khi daemon không khả dụng. Không được suy ra không có dữ liệu; script startup phải kiểm tra lại trước up.
- Chưa có backup trong project; không biết dữ liệu ngoài workspace. Không di chuyển/xóa volume, không tự restore đè DB.

## Thay đổi cần thiết
1. Compose riêng project eventticketmanagement, SQL2022 Developer, chỉ 127.0.0.1:14333, named volume, không privileged/host mount/unverified healthcheck.
2. .env.example chuyển sang Docker SQL Auth. Dùng MSSQL_SA_PASSWORD là secret nguồn cho sa khi DB_PASSWORD để trống; giữ DB_PASSWORD cho tài khoản khác/legacy. Không nhân đôi secret, không tin Compose tự đưa biến vào Python host.
3. CLI readiness kết nối master với bounded timeout, phân biệt lỗi driver/auth/TLS/transport an toàn; giữ pool/UoW/models.
4. Setup Docker kiểm daemon/Linux/x86-64/resources, container/volume labels/mount/port, ODBC18 và .env trước up; không thay container lạ hoặc tự dùng volume chưa đánh giá.
5. Thêm integration coverage Admin bootstrap, user CRUD, role visibility và persisted transaction; restart persistence là opt-in riêng chỉ container thuộc project.
6. Thực thi SQL/integration/GUI khi môi trường cho phép; nếu không, báo BLOCKED/NOT RUN, giữ nguyên evidence GD2 trước đó.

## Phát hiện khi chạy thực tế và sửa tối thiểu
- Docker daemon đã khởi động được, backend Linux x86-64/12 CPU/~9.7 GiB. Không có container/volume đích trước migration; các container/volume khác không bị sửa hoặc xóa.
- Installer ODBC18 x64 ký Microsoft hợp lệ: lần silent không admin trả 1603; UAC Administrator đã được cho phép và hoàn tất exit 0. Không thay Windows security policy hoặc restart máy.
- SQLAlchemy MSSQL 2.1 không triển khai Inspector.get_unique_constraints/get_check_constraints. Verifier chuyển sang sys.key_constraints/sys.check_constraints, không đổi constraint thật.
- Reflection thêm COLLATE vào NVARCHAR, mất precision DATETIME2 và render INTEGER. Verifier dùng sys.columns/sys.types để đối chiếu length/scale/precision/collation chính xác.
- `IsActive.is_(True)` render `IS 1`, và SELECT EXISTS không hợp lệ T-SQL. Repository dùng BIT `= 1` và SELECT TOP 1, giữ nguyên policy Admin cuối/ownership. Có regression tests và SQL tests thật.
- Fixture EventCode đầu tiên dài 41 ký tự vượt NVARCHAR(40); sửa fixture thành UUID hex, không nới schema. Hai lỗi test ban đầu được chẩn đoán và chạy lại; kết quả cuối theo report 08.

## Rủi ro
Docker SQL Server không cài ODBC vào Windows host. Tự ký TLS chỉ trust rõ ràng trong development/test; production vẫn verify certificate. sa chỉ để bootstrap/local development, không là credential phân phối production. Password trong Compose environment có thể được người có quyền Docker inspect đọc; không in docker inspect/config đầy đủ. Thay password .env không tự đổi sa trong volume đã tồn tại. Tag 2022-latest có thể cập nhật; ghi image digest khi nghiệm thu và pin digest khi triển khai ổn định.
