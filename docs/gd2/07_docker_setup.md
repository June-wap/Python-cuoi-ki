# GD2 — SQL Server 2022 trong Docker Desktop Windows

## Điều kiện
- Windows x64, Docker Desktop chạy Linux containers trên WSL2 hoặc Hyper-V backend tương thích; SQL image cần Linux x86-64. Tối thiểu 2 GB RAM cho SQL, nên cấp backend 4–8 GB và ít nhất 2 CPU; chừa tài nguyên cho Windows/PySide6.
- Python 3.11 x64, pyodbc trong .venv và **Microsoft ODBC Driver 18 x64 cài trên Windows host**. Container chỉ chạy SQL Server, không cung cấp driver cho Windows Python.
- Tải driver từ [Microsoft ODBC18 Windows](https://learn.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server). Kiểm chữ ký Microsoft và cài bằng quyền Administrator/UAC được người dùng cho phép. Script setup không tự cài driver hoặc phần mềm hệ thống. Cần runtime C++ nếu phiên bản installer yêu cầu; xem trang Microsoft cho phiên bản đã chọn.
- Cổng localhost 14333 chưa bị ứng dụng khác sử dụng. Project không thay đổi/xóa container hoặc volume của các dự án khác.

## Khởi tạo mới
```powershell
Set-Location D:\Pytho\EventTicketManagement
.\setup.ps1 -InstallOnly
docker desktop start
.\setup_docker_db.ps1 -CreateEnv -Initialize -Verify
.\.venv\Scripts\python.exe -m src.main --setup-admin
.\.venv\Scripts\python.exe -m src.main
```
`-CreateEnv` chỉ tạo .env nếu chưa tồn tại và chưa có SQL storage đích. Secret SQL sa được sinh ngẫu nhiên, không in ra. `.env` và `.local-tools` bị Git ignore. Nếu đã có .env/container/volume, giữ credential đang dùng; không ghi đè file và không tự đổi mật khẩu.
`setup.ps1 -InstallOnly` chỉ cài dependencies, không tạo .env placeholder. Nếu đã từng copy .env.example, hãy tự điền secret thật vào file local trước startup. Không dùng chuỗi `<strong-development-password>` làm mật khẩu.

## Compose và cấu hình host
Compose project `eventticketmanagement`, container `eventticket_sqlserver`, image `mcr.microsoft.com/mssql/server:2022-latest`, Developer edition, `restart: unless-stopped`, port `127.0.0.1:14333:1433`, named volume `eventticketmanagement_sqlserver_data` gắn `/var/opt/mssql`. Không privileged, không host-directory mount, không healthcheck giả định sqlcmd có sẵn. Readiness dùng ODBC18 host truy vấn master; không cần sqlcmd trong container.

Các biến trong .env local:
```dotenv
APP_ENV=development
DB_SERVER=127.0.0.1,14333
DB_NAME=EventTicketManagementDB
DB_DRIVER=ODBC Driver 18 for SQL Server
DB_TRUSTED_CONNECTION=no
DB_USER=sa
DB_PASSWORD=
MSSQL_SA_PASSWORD=<tự đặt secret mạnh chỉ trong .env local>
DB_ENCRYPT=yes
DB_TRUST_SERVER_CERTIFICATE=yes
DB_CONNECT_TIMEOUT=5
SESSION_TTL_MINUTES=30
```
`DB_PASSWORD` trống thì Settings dùng MSSQL_SA_PASSWORD cho user sa; hai biến đều có nhưng khác nhau bị từ chối. Tài khoản SQL khác vẫn dùng DB_PASSWORD. Settings đọc .env bằng python-dotenv không interpolation rồi environment ghi đè; Compose cũng dùng .env cho interpolation. Shell environment có ưu tiên cao hơn file ở cả hai phía. Không dùng `${...}` bên trong password và trông chờ Python tự expand; với secret chứa `$` hãy quote single trong .env theo dotenv/Compose.
Không cần export password ra CLI. Không chạy `docker compose config` hoặc `docker inspect` đầy đủ vào log vì có thể lộ environment; dùng `config --quiet` và inspect chỉ metadata cần thiết.

TrustServerCertificate=yes là **ngoại lệ local development/test** cho certificate tự ký của container. Production bắt buộc no, cert tin cậy và tên server khớp SAN; Settings từ chối production trust exception. sa là quyền bootstrap/dev, không phải tài khoản runtime production; service RBAC hiện vẫn có giả định trusted LAN như GD2.

## Kiểm tra và chạy lại an toàn
```powershell
.\setup_docker_db.ps1 -CheckOnly
.\setup_docker_db.ps1 -Initialize -Verify -TimeoutSeconds 120
.\.venv\Scripts\python.exe -m src.main --wait-db --wait-timeout 120
.\.venv\Scripts\python.exe -m src.main --diagnose
```
Readiness kết nối master trước khi DB ứng dụng tồn tại. Bootstrap giữ nguyên SQL GD1: 01→02→03→04, verify catalog + 06, rồi lặp để xác nhận idempotence. Không tự chạy 05 và không runtime create_all. Catalog verifier đọc UNIQUE/CHECK/sys.columns trực tiếp do API MSSQL reflection không hỗ trợ đầy đủ. Không đổi PK/type/schema để làm test qua.
Script nhận diện container bằng Compose project/service/image/mount/port. Tên bị chiếm bởi container khác thì dừng. Volume tồn tại mà không có container nhận diện yêu cầu đánh giá/backup trước khi dùng `-ReuseExistingData`; ownership label không khớp vẫn từ chối. `up --no-recreate` giữ nguyên container đã đánh giá. Nếu đổi image/port/mount, phải review thay đổi trước, không tự force recreate.
Thay MSSQL_SA_PASSWORD trong .env **không** đổi password sa đã lưu trong volume. Dùng credential cũ hoặc quy trình ALTER LOGIN do DBA thực hiện có chủ đích; không reset volume để sửa lỗi đăng nhập.

## Kiểm thử thật
```powershell
$env:APP_ENV='test'
$env:DB_NAME='ETM_Test_DockerGD2'
$env:ETM_SQL_TESTS='1'
.\.venv\Scripts\python.exe -m pytest -q --tb=short --junitxml=docs/gd2/docker_pytest_results.xml
```
Settings lấy server/sa secret/TLS local từ .env. Tests từ chối ghi ngoài test environment/DB prefix. Hai connection thật kiểm event/admin locks; fixtures auth/users/roles/dashboard dùng savepoints + outer rollback. Không SQLite/mocks làm bằng chứng integration. Các test unit dùng mock chỉ để cô lập logic. 30 business TC GD1 không tự trở thành Passed: chỉ acceptance nền tảng được kiểm, full event/registration/payment/QR thuộc giai đoạn sau.

Các probe có tác động được yêu cầu riêng:
```powershell
Remove-Item Env:APP_ENV -ErrorAction SilentlyContinue
Remove-Item Env:DB_NAME -ErrorAction SilentlyContinue
Remove-Item Env:ETM_SQL_TESTS -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe -m tools.verify_docker_persistence --restart
.\.venv\Scripts\python.exe -m tools.verify_docker_gui
```
Probe persistence chỉ restart container thuộc project, tạo một audit record commit trước restart và xác nhận cùng ID sau restart. Không xóa dữ liệu. Probe GUI mở Login/Main/Dashboard/Users với SQL thật, tạo DB riêng `ETM_Test_GUI_*`, Admin/user disposable ngẫu nhiên và kiểm create/edit/logout. Không thay user vận hành; không xuất password lên ảnh/log. DB test được giữ lại, không tự DROP.

## Dừng, khởi động và persistence
```powershell
docker compose --env-file .env -f docker-compose.yml stop sqlserver
docker compose --env-file .env -f docker-compose.yml start sqlserver
.\.venv\Scripts\python.exe -m src.main --wait-db --wait-timeout 120
```
Stop/start/restart giữ named volume. Không có volume cleanup trong script. Không dùng reset storage để xử lý lỗi bootstrap; sửa nguyên nhân rồi rerun. Tag latest có thể thay đổi; ghi image ID/digest từ report và cân nhắc pin digest trước nâng cấp.

## Backup và restore
Named volume không thay thế backup. Trước nâng cấp hoặc dùng lại storage cũ, tạo backup bằng DBA/SSMS. Ví dụ tạo directory trong container, sau đó chạy SQL trong SSMS kết nối `127.0.0.1,14333`:
```powershell
docker exec eventticket_sqlserver mkdir -p /var/opt/mssql/backup
```
```sql
BACKUP DATABASE [EventTicketManagementDB]
TO DISK=N'/var/opt/mssql/backup/ETM_20261116_unique.bak'
WITH CHECKSUM;
RESTORE VERIFYONLY FROM DISK=N'/var/opt/mssql/backup/ETM_20261116_unique.bak';
```
Chọn tên file mới cho từng lần backup, không tự ghi đè bản cũ. Sao lưu ra thư mục được quản lý ngoài volume:
```powershell
New-Item -ItemType Directory -Path backups -Force
docker cp eventticket_sqlserver:/var/opt/mssql/backup/ETM_20261116_unique.bak backups/ETM_20261116_unique.bak
```
Khi restore, DBA chạy RESTORE FILELISTONLY để biết logical file names, chọn **database mới và file paths mới**, RESTORE với MOVE tương ứng. Không dùng WITH REPLACE hoặc tự restore đè DB hiện hữu. Thực hiện restore rehearsal vào DB riêng rồi đối chiếu schema/counts/invariants trước quyết định chuyển sử dụng. Chưa tự chạy backup/restore trên dữ liệu người dùng trong migration này.

## Troubleshooting
- Docker pipe missing/access denied: Docker Desktop phải chạy; agent/shell cần quyền Docker API. Không kết luận daemon absent chỉ từ lỗi sandbox.
- Sai OS/architecture: chuyển Linux x86-64 backend, không ép chạy image SQL Linux trên Windows containers/ARM emulation.
- DRIVER_MISSING: cài driver **host x64** bằng Microsoft installer; pip pyodbc và driver OS là hai thành phần khác nhau.
- DB_AUTH_FAILED: kiểm .env/environment và credential volume; không in password hoặc đổi volume.
- DB_TLS_ERROR: cấu hình cert đúng; chỉ local test/dev mới trust exception.
- DB_READY_TIMEOUT: kiểm container state, RAM, port và server log có chọn lọc; không in toàn bộ Config.Env.
- SCHEMA_MISMATCH: dừng và lập migration được review; không DROP/recreate bảng đã có dữ liệu.

Nguồn: [Microsoft SQL container quickstart](https://learn.microsoft.com/en-us/sql/linux/quickstart-install-connect-docker?view=sql-server-ver16), [Docker Compose env precedence](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/).
