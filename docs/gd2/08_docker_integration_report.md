# GD2 — Báo cáo Docker Integration & Validation

Thời điểm chốt: 2026-11-16T22:35:19+07:00 (UTC+07, Asia/Saigon). **Kết luận: PASS cho môi trường local development GD2**, dựa trên SQL Server Docker thật và ODBC18 Windows host. Không bắt đầu GD3.

## 1. Trạng thái ban đầu
GD1 11 bảng/tài liệu đã có; GD2 71 pytest Passed và 6 SQL tests chưa chạy. Docker CLI/Compose có nhưng daemon chưa chạy, Windows thiếu ODBC18, không có Compose/.env/container/volume SQL đích. Đã audit trước chỉnh sửa tại [06_docker_migration_audit.md](06_docker_migration_audit.md).

## 2. File mới/sửa
| File | Thay đổi |
|---|---|
| [docker-compose.yml](../../docker-compose.yml) | New |
| [setup_docker_db.ps1](../../setup_docker_db.ps1) | New |
| [src/db/diagnostics.py](../../src/db/diagnostics.py) | New |
| [tools/docker_env.py](../../tools/docker_env.py) | New |
| [tools/verify_docker_persistence.py](../../tools/verify_docker_persistence.py) | New |
| [tools/verify_docker_gui.py](../../tools/verify_docker_gui.py) | New |
| [tools/collect_docker_evidence.py](../../tools/collect_docker_evidence.py) | New |
| [tools/report_docker.py](../../tools/report_docker.py) | New |
| [tests/gd2/test_docker_config.py](../../tests/gd2/test_docker_config.py) | New |
| [tests/gd2/test_docker_sql.py](../../tests/gd2/test_docker_sql.py) | New |
| [docs/gd2/06_docker_migration_audit.md](../../docs/gd2/06_docker_migration_audit.md) | New |
| [docs/gd2/07_docker_setup.md](../../docs/gd2/07_docker_setup.md) | New |
| [docs/gd2/08_docker_integration_report.md](../../docs/gd2/08_docker_integration_report.md) | New |
| [.env.example](../../.env.example) | Modified |
| [.gitignore](../../.gitignore) | Modified |
| [setup.ps1](../../setup.ps1) | Modified |
| [README.md](../../README.md) | Modified |
| [src/config/settings.py](../../src/config/settings.py) | Modified |
| [src/db/connection.py](../../src/db/connection.py) | Modified |
| [src/db/bootstrap.py](../../src/db/bootstrap.py) | Modified |
| [src/main.py](../../src/main.py) | Modified |
| [src/repositories/foundation.py](../../src/repositories/foundation.py) | Modified |
| [docs/gd2/02_operations.md](../../docs/gd2/02_operations.md) | Modified |
| [docs/gd2/03_gd1_business_test_status.md](../../docs/gd2/03_gd1_business_test_status.md) | Modified |
| [docs/gd2/04_handover.md](../../docs/gd2/04_handover.md) | Modified |

Ngoài ra có .env local chứa secret ngẫu nhiên và .local-tools installer/log; đều Git ignore, không nằm bộ source bàn giao. Không in/chụp password. SQL scripts, 11-table schema/manifest, ORM entities, Argon2id/session và Permission Matrix giữ nguyên. Báo cáo GD2 04 được thêm link đến kết quả mới, không thay các số lịch sử.

Chứng cứ mới: [pytest XML](docker_pytest_results.xml), [từng test JSON](docker_validation_results.json), [Docker/SQL metadata](docker_runtime_evidence.json), [persistence](docker_persistence_results.json), [native GUI](docker_gui_results.json), [ảnh Dashboard](docker_dashboard_smoke.png). [Bootstrap JSON](docker_bootstrap_results.json) ghi kết quả init hai lần thực tế.

## 3. Docker/environment
Docker version 29.8.0, build 88096ef; Docker Compose version v5.5.1. Backend linux/x86_64, 12 CPU, 9.7 GiB RAM.
Image mcr.microsoft.com/mssql/server:2022-latest, image ID `sha256:4525e3efac9f3e241cb003bb2ff2a82818b502f37e12049d788b1a9fa7e13b7f`. Container `eventticket_sqlserver`, localhost **127.0.0.1:14333**, Developer edition, restart unless-stopped. Named volume `eventticketmanagement_sqlserver_data` gắn `/var/opt/mssql`. Không privileged/host mount; không thêm unverified healthcheck. Các container/volume khác không bị stop/replace/remove.
Python x64 dùng ODBC18 host; SQL Auth sa chỉ local/bootstrap. `.env` là nguồn secret, Settings tự đọc file và environment override, dùng MSSQL_SA_PASSWORD khi DB_PASSWORD trống cho sa. Production vẫn từ chối trust exception. Không in Compose config đầy đủ hoặc inspect Config.Env.

ODBC18 installer ký Microsoft hợp lệ đã được cho phép cài. Silent install đầu thiếu admin: 1603; UAC chuẩn sau đó exit 0, driver có trong pyodbc.drivers. Không sửa Windows security policy hoặc tự reboot máy.

## 4. SQL Server và schema
SQL Server version `16.0.4325.4`, edition `Developer Edition (64-bit)`, database `EventTicketManagementDB`. Connection/readiness master: **PASS**. Bootstrap command `--init-db --twice`: **PASS**, không DROP/DELETE/reset volume. Seed users hiện có: 3; event Draft và 2 types giữ ID/giá/quota qua rerun.
11 bảng: AuditLogs, CheckIns, EventOrganizers, Events, Payments, RegistrationDetails, Registrations, RegistrationStatusHistory, Tickets, TicketTypes, Users. Kiểm type/length/precision/scale/collation/null/default/identity, PK, UNIQUE, composite FK, CHECK, indexes, filtered one Paid và trusted constraints: **PASS**. Audit/history tồn tại. `--verify-db` và GD1 invariant script 06: **PASS**.

Sửa tối thiểu khi integration thật phát hiện lỗi GD2: MSSQL Inspector UNIQUE/CHECK chưa hỗ trợ → sys catalogs; reflection kiểu cột → sys.columns/sys.types; BIT `IS 1` → `= 1`; SELECT EXISTS → SELECT TOP 1. Không nới schema để che lỗi. Fixture EventCode 41 ký tự sửa thành UUID hex đúng NVARCHAR(40). Các failure trung gian đã được chẩn đoán; kết quả dưới đây là lần chạy cuối, không bỏ qua test lỗi.

## 5. Authentication và RBAC
**PASS trên SQL thật**, accounts disposable trong DB `ETM_Test_*`: initial Admin bootstrap, từ chối bootstrap lần hai, login đúng/sai, disabled account rejection, logout/token revoke, load role, Argon2id persisted hash, Admin list/search/create/edit/enable/disable/change role, Last Admin protection, assignment/ownership guard, service reject Organizer/Participant ở Admin API.
Dashboard SQL facts được kiểm với 2 events/participants, issued tickets/check-in thật trong fixture: Participant chỉ thấy O; Organizer thấy owner + EventOrganizers, outsider thấy 0 và bị reject event access. Fixtures rollback/không sửa tài khoản thật. Main app DB chỉ seed locked users; người vận hành tự đặt mật khẩu Admin bằng getpass trước dùng app, không có password mặc định.

## 6. Commit/rollback/concurrency/persistence
**PASS:** real UoW rollback sau flush, commit audit record được đọc từ session mới; two-connection event lock và transaction-scoped Admin applock. Probe restart chỉ SQL container thuộc project, xác nhận audit ID `1` vẫn tồn tại sau restart. Volume được giữ nguyên; không có destructive SQL/storage cleanup. Đây là nền tảng concurrency, chưa là test full reserve vé cuối/QR workflow GD3.

## 7. GUI
**PASS native Windows Qt + SQL Docker thật**: Login mở, Admin login, Main Window, Dashboard query, Users list/create/edit/disable, logout và revoked token. Probe DB riêng `ETM_Test_GUI_a8b626b5f033`; tài khoản/password ngẫu nhiên không in log/ảnh, DB test giữ lại không auto DROP. Worker hoàn tất, cửa sổ đóng và manager/session dispose. GUI unit tests vẫn offscreen; không dùng chúng thay chứng cứ SQL/native probe.

## 8. Automated tests cuối
| Nhóm | Passed | Failed | Skipped / Not Run |
|---|---:|---:|---:|
| GD1 static | 15 | 0 | 0 |
| Unit | 62 | 0 | 0 |
| GUI offscreen | 7 | 0 | 0 |
| SQL integration/concurrency | 8 | 0 | 0 |
| Tổng pytest | 92 | 0 | 0 |

Sáu SQL/integration/concurrency tests trước đây bị skip đều **PASS**, ngoài ra có 2 SQL tests mở rộng. Persistence và native GUI là 2 probes thực riêng, không cộng vào số pytest. Có một warning kế thừa từ escape string generator GD1; không thay artifact baseline để che warning. Compile/import/pip checks được thực hiện riêng theo checklist cuối.
Scan source/tests/docs/application logs: **PASS**, không thấy secret SQL trong các file đã kiểm (không xuất giá trị secret). Chi tiết số file tại runtime evidence; secret được giữ ở .env local ignored.

## 9. NOT RUN / BLOCKED / giới hạn
- **BLOCKED:** không còn blocker cho SQL Docker local GD2 đã kiểm.
- **NOT RUN:** backup/restore rehearsal (đã có hướng dẫn), production certificate/least-privilege SQL principal mapping và packaging/performance chưa thuộc lần kiểm chứng này.
- Full 30 business TC GD1 vẫn không đồng nghĩa 30 end-to-end Passed; trạng thái lịch sử và phạm vi ở [03_gd1_business_test_status.md](03_gd1_business_test_status.md). Nền tảng auth/RBAC/DB đã kiểm, complete event/registration/payment/QR chưa triển khai.
- Không có dữ liệu Windows SQL cũ đã được xác minh để chuyển; migration này chuyển cấu hình/runtime sang Docker mới, không tuyên bố đã chuyển dữ liệu lịch sử từ instance khác.
- sa chỉ local development. Service RBAC chưa là ranh giới chống client sửa mã/DML credential; production cần principal mapping/EXECUTE-only procedures hoặc middle tier theo GD2 audit.
- 2022-latest mutable: image ID đã ghi; review/pin digest và backup trước nâng cấp. Volume persistence không thay backup. Test DB `ETM_Test_*` được giữ lại theo quy tắc không xóa tự động.

## 10. Lệnh vận hành Windows
```powershell
Set-Location D:\Pytho\EventTicketManagement
.\setup.ps1 -InstallOnly
docker desktop start
.\setup_docker_db.ps1 -CreateEnv -Initialize -Verify
.\.venv\Scripts\python.exe -m src.main --setup-admin
.\.venv\Scripts\python.exe -m src.main
```
Với .env hiện có, script giữ credential hiện tại. Nếu cần chạy tests:
```powershell
$env:APP_ENV='test'
$env:DB_NAME='ETM_Test_DockerGD2'
$env:ETM_SQL_TESTS='1'
.\.venv\Scripts\python.exe -m pytest -q --tb=short --junitxml=docs/gd2/docker_pytest_results.xml
```
Chi tiết stop/start an toàn, config, backup và troubleshooting tại [07_docker_setup.md](07_docker_setup.md).

## 11. Definition of Done
- [x] Compose SQL2022 Developer, localhost-only, persistent named volume.
- [x] Container chạy, restart giữ dữ liệu và không can thiệp container khác.
- [x] Windows ODBC18 host kết nối được, secret local/TLS policy rõ ràng.
- [x] Bootstrap hai lần + schema 11 bảng và seed được xác minh SQL thật.
- [x] Auth/RBAC/UserService/Dashboard trên SQL thật.
- [x] Native PySide6 Login/Main/Dashboard/Users/logout được kiểm.
- [x] 6 tests trước đây chưa chạy đã thực thi; regression suite không mất tính năng GD1/GD2.
- [x] Audit/setup/operations/handover và evidence cập nhật trung thực.

GD2 Docker foundation sẵn sàng để người dùng bắt đầu GD3; không tự triển khai GD3 trong task này.
