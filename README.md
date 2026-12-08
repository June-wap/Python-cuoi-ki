# EventTicketManagement — GD5

**Phần mềm quản lý đăng ký sự kiện và vé tham dự** — DEVELOPMENT OF EVENT REGISTRATION AND TICKET MANAGEMENT SOFTWARE.

## GD5 — QR check-in, analytics và Windows EXE
GD5 thêm webcam/manual/image QR verification bằng hash hiện hành trong SQL, xác nhận check-in atomically với unique admission, lịch sử theo quyền, dashboard attendance và báo cáo sự kiện/loại vé/thu-hoàn/checked-notchecked. Excel typed OOXML và PDF tiếng Việt xuất từ ứng dụng. Participant chỉ thấy dữ liệu của mình; Organizer chỉ event được giao; Admin toàn hệ thống. Check-in Published/Closed mở trước StartsAt 60 phút đến EndsAt exclusive; quét VALID chưa ghi nhận, cần xác nhận.

Không migration GD5, giữ 14 bảng và dữ liệu hiện có. [Bàn giao GD5](docs/gd5/14_final_handover_report.md), [kết quả thực tế và phần chưa kiểm](docs/gd5/10_test_report.md), [hướng dẫn](docs/gd5/12_user_guide.md), [cài EXE](docs/gd5/INSTALL_WINDOWS.md). Physical webcam acceptance tách khỏi kiểm thử ảnh/synthetic frames; xem trạng thái NOT RUN trong báo cáo.

```powershell
.\.venv\Scripts\python.exe -m src.main
powershell -File build_windows.ps1
.\dist\EventTicketManagement\EventTicketManagement.exe --diagnose
```

Copy cả thư mục dist/EventTicketManagement để triển khai. Cấu hình `.env` nằm ngoài, cạnh EXE; build không chứa credential. Máy đích cần ODBC Driver 18 x64 và kết nối SQL Server. Native runtime probe chỉ dùng DB disposable `ETM_Test_*`, đăng nhập thật; không chạy trên dữ liệu vận hành.

## GD4 — Registration, manual payments, tickets và QR/PDF
GD4 đã tích hợp đăng ký nhiều loại vé, giữ chỗ có thời hạn, hủy/expiry, thanh toán thủ công theo quyền và phát hành vé idempotent vào ứng dụng PySide6. Participant đăng ký/xem vé của mình; Organizer xử lý payment trong event được phân quyền; Admin có quyền refund toàn phần. Paid là xác nhận đối soát thủ công của operator. QR opaque chỉ lưu hash trong SQL; khi mất cache sau logout/restart, người dùng xác nhận tạo QR mới và QR/PDF cũ hết hiệu lực.

Không có migration GD4: giữ nguyên 14 bảng sau GD3. Chạy ứng dụng bằng `.\.venv\Scripts\python.exe -m src.main`; chạy cleanup bằng `--expire-reservations`. Chưa triển khai scanner/check-in GD5.

Xem [hướng dẫn GD4](docs/gd4/10_user_guide.md), [kiểm thử](docs/gd4/09_test_report.md), [bàn giao](docs/gd4/12_gd4_handover_report.md) và [thiết kế QR/PDF](docs/gd4/05_ticket_qr_pdf_design.md).

## GD3 — Events, Categories, Venues, Ticket Types
GD3 mở rộng MainWindow hiện hữu với bốn module cấu hình, service RBAC, RowVersion, soft deactivation và quota transaction có khóa event.
```powershell
.\.venv\Scripts\python.exe -m src.main --migrate-gd3
.\.venv\Scripts\python.exe -m src.main --verify-gd3
.\.venv\Scripts\python.exe -m src.main
```
Migration 001 bổ sung **Categories, Venues, EventCatalogLinks**, giữ nguyên 11 bảng lõi, schema/seed/ORM GD1–GD2 và dữ liệu cũ. Database có 14 bảng sau migration. Không tự migrate khi mở GUI, không DROP/reset volume. Legacy event không có link vẫn xem được; khi save/publish cần catalog và venue hợp lệ.
Xem [phân tích GD3](docs/gd3/01_existing_system_analysis.md), [database changes](docs/gd3/04_database_changes.md), [hướng dẫn sử dụng](docs/gd3/07_user_guide.md), [test report](docs/gd3/06_test_report.md) và [bàn giao GD3](docs/gd3/08_gd3_handover_report.md). Hướng dẫn Docker bên dưới vẫn áp dụng; command --setup-admin không đổi.

GD2 đã triển khai nền tảng desktop: ORM 11 bảng, cấu hình SQL Server, UoW/repositories, Argon2id login/logout/session, service RBAC, Dashboard theo quyền, quản lý Users và bootstrap Admin an toàn. Các luồng đăng ký/thanh toán/QR đầy đủ thuộc giai đoạn tiếp theo. Tài liệu và SQL GD1 được giữ nguyên.

## SQL Server trong Docker — cấu hình hiện tại
SQL Server 2022 Developer chạy trong `eventticket_sqlserver`, chỉ truy cập `127.0.0.1,14333`; dữ liệu ở named volume `eventticketmanagement_sqlserver_data`. Windows Python dùng ODBC18 host và SQL Authentication. Secret nguồn `MSSQL_SA_PASSWORD` nằm trong .env local bị Git ignore; DB_PASSWORD trống sẽ dùng cùng secret cho sa. Không có password mặc định.
```powershell
.\setup.ps1 -InstallOnly
docker desktop start
.\setup_docker_db.ps1 -CreateEnv -Initialize -Verify
.\.venv\Scripts\python.exe -m src.main --setup-admin
.\.venv\Scripts\python.exe -m src.main
```
Đã có .env thì script giữ nguyên; với volume cũ phải dùng credential cũ, không sinh password mới để thay thế. Production vẫn bắt buộc verify TLS; trust exception chỉ dùng local dev/test. `setup.ps1 -InstallOnly` không tự tạo .env placeholder.

Xem [audit Docker](docs/gd2/06_docker_migration_audit.md), [hướng dẫn Docker/backup](docs/gd2/07_docker_setup.md) và [báo cáo integration Docker mới nhất](docs/gd2/08_docker_integration_report.md). Các số Not Run trong báo cáo GD1/GD2 ban đầu là lịch sử; kết quả SQL thật cập nhật ở báo cáo Docker.

## Cài đặt và khởi chạy GD2 trên Windows
```powershell
.\setup.ps1 -InstallOnly
# Chỉnh .env: DB_SERVER, DB_NAME, authentication và certificate.
.\.venv\Scripts\python.exe -m src.main --diagnose
.\.venv\Scripts\python.exe -m src.main --init-db --twice
.\.venv\Scripts\python.exe -m src.main --verify-db
.\.venv\Scripts\python.exe -m src.main --setup-admin
.\.venv\Scripts\python.exe -m src.main
```
Nếu PowerShell chặn script, mở bằng `powershell -ExecutionPolicy Bypass -File .\setup.ps1 -InstallOnly` cho tiến trình này; không đổi policy toàn máy. `setup.ps1` cũng hỗ trợ `-Diagnose`, `-InitDatabase`, `-SetupAdmin`; không tham số sẽ mở GUI. Không chạy SQL bootstrap bằng tài khoản runtime bị hạn chế.

Username chính là Email, không thêm cột mới vào schema GD1. CLI `--setup-admin` đọc mật khẩu bằng getpass, chỉ chạy khi chưa có Admin active; có thể kích hoạt Admin seed bị khóa hoặc tạo Admin mới. Không có password mặc định. `--init-db` là hành động riêng được yêu cầu rõ ràng, GUI không tự tạo/migrate DB. Chỉ chạy trong môi trường được quản lý; không chạy lại generator GD1.

Máy cần **Microsoft ODBC Driver 18 for SQL Server x64** và SQL Server instance khả dụng. Driver tên `SQL Server` đời cũ không đáp ứng cấu hình ODBC18. Production yêu cầu certificate tin cậy, `DB_ENCRYPT=yes`, `DB_TRUST_SERVER_CERTIFICATE=no`; chỉ development/test mới có thể chọn trust exception rõ ràng trong .env. Không tự động cài/thay cấu hình SQL Server hoặc mở khóa seed trong lúc cài pip.

## Kiểm thử và bàn giao GD2
```powershell
.\.venv\Scripts\python.exe -m pytest -q --junitxml=docs/gd2/pytest_results.xml
.\.venv\Scripts\python.exe -m compileall -q src
.\.venv\Scripts\python.exe -m pip check
```
Xem [audit](docs/gd2/01_initial_audit.md), [hướng dẫn vận hành](docs/gd2/02_operations.md), [báo cáo 30 TC GD1](docs/gd2/03_gd1_business_test_status.md), [bàn giao/kết quả thực tế](docs/gd2/04_handover.md), [danh sách thay đổi](docs/gd2/05_changed_files.md). Màn hình ngoài Dashboard/Users có nhãn giai đoạn sau; Dashboard luôn query DB, không dùng số liệu mẫu làm dữ liệu thật.

`requirements.lock.txt` ghi resolver thực trên Python 3.11.9/Windows x64; SQL integration với ODBC18/Docker đã được kiểm chứng tại báo cáo Docker mới nhất. `.venv`, .env và logs không commit. RBAC service hiện phù hợp trusted LAN; chưa có SQL principal mapping/EXECUTE-only boundary cho client không tin cậy.

## Bắt đầu đọc
- [Tổng quan/phạm vi/giả định](docs/01_project_overview.md), [SRS](docs/02_srs.md).
- [9 module](docs/03_functional_requirements.md), [NFR](docs/04_nonfunctional_requirements.md).
- [15 use cases + Permission Matrix](docs/05_use_cases.md), [Business Rules/transaction contract](docs/06_business_rules.md).
- [Architecture](docs/07_system_architecture.md), [Data Dictionary 11 bảng](docs/08_database_dictionary.md), [ERD](docs/diagrams/erd.mmd).
- [11 màn hình và wireframes](docs/09_ui_design.md), [30 test cases](docs/10_test_plan.md), [Roadmap](docs/11_roadmap.md).
- [Kết quả kiểm tra và checklist GD1](docs/12_validation_report.md), [Danh sách file](docs/13_deliverables.md).

## Technology stack
Python 3.11+, PySide6 Qt Widgets, Microsoft SQL Server 2019+, SQLAlchemy 2, pyodbc/ODBC18, qrcode, OpenCV, ReportLab, Matplotlib, pytest, PyInstaller. Argon2id cho mật khẩu. Windows x64 là máy đích. GD1 không dựng website.

## Chạy khung và kiểm tra tĩnh
```powershell
python -m src.main
python -m unittest discover -s tests -v
python tools/validate_gd1.py
```
Các tests dùng stdlib unittest nên chạy được khi chưa cài pytest; pytest cũng có thể discover cùng test suite. Chúng kiểm artifact GD1, không chứng minh concurrency SQL Server.

Kiểm lại cú pháp Mermaid bằng công cụ Node chỉ phục vụ phát triển (không thuộc GUI ứng dụng):
```powershell
npm ci --prefix tools/mermaid-validator --ignore-scripts --no-audit --no-fund
node tools/parse_mermaid.mjs
python tools/validate_gd1.py
```
`parse_results.json` lưu kết quả parser ở thời điểm chạy; sau khi sửa `.mmd` phải chạy lại parser trước khi tổng hợp báo cáo.

## Chuẩn bị môi trường GD2
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```
Chỉnh cấu hình local; không commit .env. Dependency ranges chưa lock/resolve trong GD1. Cài ODBC Driver 18 và SQL Server riêng ngoài pip. Không có tài khoản đăng nhập hoạt động được seed; không có mật khẩu mặc định. Admin bootstrap GD2 phải yêu cầu password tại máy và băm Argon2id trước kích hoạt.

## SQL Server Management Studio
Kết nối instance bằng tài khoản DBA được phép CREATE DATABASE. Mở từng file và Execute toàn bộ theo thứ tự; `GO` là batch separator của SSMS/sqlcmd, không phải T-SQL để gửi qua SQLAlchemy nguyên khối.
1. `database/01_create_database.sql` — tạo DB nếu chưa có, không DROP.
2. `database/02_create_tables.sql` — 11 bảng, constraints trong CREATE; bỏ qua bảng đã tồn tại.
3. `database/03_constraints_indexes.sql` — indexes (gồm filtered UNIQUE one Paid).
4. `database/04_seed_data.sql` — 3 user locked, 1 event Draft, phân công, 2 loại vé; lookup khóa tự nhiên, không dùng ID cố định.
5. `database/06_verify_schema.sql` — kiểm catalog/constraints và invariants, xem mọi resultset. `05_transaction_examples.sql` là mẫu transaction tắt mặc định, KHÔNG phải migration, không phải stored procedure production.

Ví dụ khi `sqlcmd` đã có (Integrated Authentication, thay server nếu cần):
```powershell
sqlcmd -S 'localhost\SQLEXPRESS' -E -b -i database/01_create_database.sql
sqlcmd -S 'localhost\SQLEXPRESS' -E -b -i database/02_create_tables.sql
sqlcmd -S 'localhost\SQLEXPRESS' -E -b -i database/03_constraints_indexes.sql
sqlcmd -S 'localhost\SQLEXPRESS' -E -b -i database/04_seed_data.sql
sqlcmd -S 'localhost\SQLEXPRESS' -E -b -i database/06_verify_schema.sql
```
Không dùng tùy chọn bỏ qua certificate như giải pháp mặc định. Trong SSMS mở Object Explorer → Tables/Keys/Constraints/Indexes, đối chiếu 08; kiểm `sys.foreign_keys.is_not_trusted=0`. Chạy lại 01→04 và xác nhận seed counts giữ nguyên, dữ liệu sẵn có không bị xóa/sửa. Bootstrap không tự sửa schema cũ; nếu đã có bảng khác cấu trúc, dừng và lập migration được review thay vì coi rerun là nâng cấp.

## Lưu ý triển khai
QR là bearer credential, chỉ chứa random token và DB giữ hash. Xem lại QR cần rotate nên bản QR/PDF cũ hết hiệu lực. Reserve/confirm/refund/check-in phải khóa event trong cùng transaction, xem 06. Quyền ghi trực tiếp runtime không được cấp trước khi có server-side authorization ở GD2. Không tuyên bố SQL scripts/concurrency đã passed nếu chỉ kiểm tĩnh.

## Cấu trúc
```text
EventTicketManagement/
  README.md, requirements.txt, .env.example, .gitignore
  docs/                 01–13 tài liệu và diagrams/ (8 .mmd)
  database/             01–06 SQL và schema_manifest.json
  src/                  main.py + config/db/models/repositories/services/ui/utils
  tests/                static artifact checks tương thích unittest/pytest
  tools/                tác vụ kiểm tra và generator GD1 bảo vệ ghi đè
```
`tools/build_gd1.py` chỉ dùng khởi tạo bộ GD1 trên thư mục trống, fail nếu file đích tồn tại. Không chạy lại để sửa tài liệu; chỉnh file thực tế và đồng bộ manifest/DDL/dictionary khi thay schema.
