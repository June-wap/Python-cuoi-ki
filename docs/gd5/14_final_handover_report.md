# GD5 — Final handover

Implemented: QR webcam/manual/image verification, atomic check-in, scoped immutable history, attendance dashboard, event/type/revenue/attendance reports, typed Excel/Unicode PDF export, Matplotlib charts, PySide6 navigation, one-folder Windows EXE. Reuse Auth/Argon2id/session/AccessControl, UoW/ConnectionManager, GD3 event/type mutex, GD4 registration/payment/token contract/fonts/export writer. 14 tables unchanged, no GD5 migration, no reset/data overwrite. [Files mới/sửa](13_changed_files.md), [audit](01_initial_audit.md).

Verified status runtime **PASS**. Pytest **216 Passed / 0 Failed / 0 Skipped / 0 Not Run**, gồm đủ188 baseline. Acceptance plan tổng **221 Passed / 0 Failed / 0 Skipped / 1 Not Run** với5 operationalprobes và1 physicalcamera. [Test report](10_test_report.md) phân biệt test thực với synthetic camera. Two independent Python processes: exactly1 successful CheckIns, duplicate rejected; rollback preserves Active/noCheckIn; rotation/cancel/wrong event/payment/time/RBAC denial verified. Native Python và external EXE dùng LoginWindow thật, verify khôngcommit, confirm ghiSQL, duplicate/history/report/export/logout. Persistence restart containerproject, schema14/invariants rechecked, không userbusinessdata test.

Financial: confirmed receipt includes PaidAt even laterRefunded; minus refunds byRefundedAt, no Pending/Failed, no multi-type doublecount. Manual payment khônggateway. Rate denominator eligible Active/Used + Confirmed + free/fullPaid,0=>0%. Participant sees own facts/names, no globalcapacity; Organizer onlyE. [Reporting contract](05_reporting_design.md), [security](08_rbac_security_review.md).

Known limitations: **physical QR webcam acceptance NOT RUN**; camera QThread lifecycle/decode/fallback verified synthetic/image, hardware support phải kiểm tại máy vận hành. Không tuyên bố hoàn tất toàn bộ Definition of Done khi hardware acceptance còn thiếu. Camera driver read có thể block shutdown. SQL desktop credential trust limitation cũ cần middle tier/DBprincipal cho production; EXE chưa signed/cleanVM-tested; no heavy load benchmark. Snapshot reports không historical state reconstruction; date semantics UTC được ghi rõ. History export cap5000 báo lỗi, atomic nooverwrite cần filesystemhardlink. CopyQR lần đầu có thể gian lận, cần identitycheck; unique chỉ chống lần2. Paid/refund manual cần đối soát ngân hàng riêng. EXE không có credential, ODBCinstaller haySQLServer; Qt runtime/fonts bundled, configexternal.

Bản build: `dist/EventTicketManagement/EventTicketManagement.exe`, copy cảfolder. [Installation](INSTALL_WINDOWS.md), [build](11_windows_exe_build.md), [hướng dẫn](12_user_guide.md). [Runtime results](runtime_results.json) có testdatabase, externalpath, configcleanup vàcamera status. Final checks lưuSHA256 khi chạychecker. Project đủ luồng phần mềm đã triển khai/kiểm chứng nêu trên; vận hành production cần kiểm hardware, cấu hìnhTLS/DBpermission, deployment signing vàbackup riêng. Không mở thêm feature ngoàiGD5.


## Lệnh Windows
```powershell
Set-Location D:\Pytho\EventTicketManagement
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
docker compose up -d
.\.venv\Scripts\python.exe -m src.main --diagnose
.\.venv\Scripts\python.exe -m src.main
$env:APP_ENV='test'; $env:DB_NAME='ETM_Test_GD5'; $env:ETM_SQL_TESTS='1'
.\.venv\Scripts\python.exe -m pytest -q --junitxml=docs/gd5/pytest_results.xml
# New shell without test overrides for native probe
powershell -File build_windows.ps1
.\.venv\Scripts\python.exe -m tools.verify_gd5_runtime
```
Không chạy setup/reset hoặc docker down -v trên dữ liệu đang dùng. GD5 không migration.
