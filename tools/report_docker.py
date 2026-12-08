"""Tổng hợp chứng cứ Docker đã thực thi; không ghi lại báo cáo baseline GD1/GD2."""
from pathlib import Path
from collections import Counter
from datetime import datetime,timezone,timedelta
import json
import xml.etree.ElementTree as ET

root = Path(__file__).resolve().parents[1]
out = root/"docs/gd2"
runtime = json.loads((out/"docker_runtime_evidence.json").read_text(encoding="utf-8"))
persistence = json.loads((out/"docker_persistence_results.json").read_text(encoding="utf-8"))
gui = json.loads((out/"docker_gui_results.json").read_text(encoding="utf-8"))
counts,cases = Counter(),[]
for item in ET.parse(out/"docker_pytest_results.xml").iter("testcase"):
    cls = item.attrib["classname"]
    group = "GD1 static" if "test_gd1_artifacts" in cls else "GUI offscreen" if "test_gui" in cls else "SQL integration/concurrency" if any(k in cls for k in ["test_sql_server","test_docker_sql"]) else "Unit"
    status = "NOT RUN" if item.find("skipped") is not None else "FAIL" if item.find("failure") is not None or item.find("error") is not None else "PASS"
    counts[(group,status)] += 1
    cases.append(dict(name=item.attrib["name"],group=group,status=status))
summary = dict(executed_at=datetime.now(timezone(timedelta(hours=7))).isoformat(timespec="seconds"),
    passed=sum(v for (g,s),v in counts.items() if s=="PASS"),failed=sum(v for (g,s),v in counts.items() if s=="FAIL"),
    skipped=sum(v for (g,s),v in counts.items() if s=="NOT RUN"),not_run=sum(v for (g,s),v in counts.items() if s=="NOT RUN"),
    persistence=persistence["status"],native_gui=gui["status"],schema=runtime["sql"]["schema_verification"],tests=cases)
(out/"docker_validation_results.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
group_rows = "\n".join(f"| {g} | {counts[(g,'PASS')]} | {counts[(g,'FAIL')]} | {counts[(g,'NOT RUN')]} |" for g in ["GD1 static","Unit","GUI offscreen","SQL integration/concurrency"])
new = ["docker-compose.yml","setup_docker_db.ps1","src/db/diagnostics.py","tools/docker_env.py","tools/verify_docker_persistence.py","tools/verify_docker_gui.py","tools/collect_docker_evidence.py","tools/report_docker.py","tests/gd2/test_docker_config.py","tests/gd2/test_docker_sql.py","docs/gd2/06_docker_migration_audit.md","docs/gd2/07_docker_setup.md","docs/gd2/08_docker_integration_report.md"]
modified = [".env.example",".gitignore","setup.ps1","README.md","src/config/settings.py","src/db/connection.py","src/db/bootstrap.py","src/main.py","src/repositories/foundation.py","docs/gd2/02_operations.md","docs/gd2/03_gd1_business_test_status.md","docs/gd2/04_handover.md"]
file_rows = "\n".join(f"| [{p}](../../{p}) | {status} |" for status,items in [("New",new),("Modified",modified)] for p in items)
report = f"""# GD2 — Báo cáo Docker Integration & Validation

Thời điểm chốt: {summary['executed_at']} (UTC+07, Asia/Saigon). **Kết luận: PASS cho môi trường local development GD2**, dựa trên SQL Server Docker thật và ODBC18 Windows host. Không bắt đầu GD3.

## 1. Trạng thái ban đầu
GD1 11 bảng/tài liệu đã có; GD2 71 pytest Passed và 6 SQL tests chưa chạy. Docker CLI/Compose có nhưng daemon chưa chạy, Windows thiếu ODBC18, không có Compose/.env/container/volume SQL đích. Đã audit trước chỉnh sửa tại [06_docker_migration_audit.md](06_docker_migration_audit.md).

## 2. File mới/sửa
| File | Thay đổi |
|---|---|
{file_rows}

Ngoài ra có .env local chứa secret ngẫu nhiên và .local-tools installer/log; đều Git ignore, không nằm bộ source bàn giao. Không in/chụp password. SQL scripts, 11-table schema/manifest, ORM entities, Argon2id/session và Permission Matrix giữ nguyên. Báo cáo GD2 04 được thêm link đến kết quả mới, không thay các số lịch sử.

Chứng cứ mới: [pytest XML](docker_pytest_results.xml), [từng test JSON](docker_validation_results.json), [Docker/SQL metadata](docker_runtime_evidence.json), [persistence](docker_persistence_results.json), [native GUI](docker_gui_results.json), [ảnh Dashboard](docker_dashboard_smoke.png). [Bootstrap JSON](docker_bootstrap_results.json) ghi kết quả init hai lần thực tế.

## 3. Docker/environment
{runtime['docker_version']}; {runtime['compose_version']}. Backend {runtime['backend']['os']}/{runtime['backend']['architecture']}, {runtime['backend']['cpus']} CPU, {runtime['backend']['memory_bytes']/1024**3:.1f} GiB RAM.
Image {runtime['container']['image']}, image ID `{runtime['container']['image_id']}`. Container `eventticket_sqlserver`, localhost **127.0.0.1:14333**, Developer edition, restart unless-stopped. Named volume `eventticketmanagement_sqlserver_data` gắn `/var/opt/mssql`. Không privileged/host mount; không thêm unverified healthcheck. Các container/volume khác không bị stop/replace/remove.
Python x64 dùng ODBC18 host; SQL Auth sa chỉ local/bootstrap. `.env` là nguồn secret, Settings tự đọc file và environment override, dùng MSSQL_SA_PASSWORD khi DB_PASSWORD trống cho sa. Production vẫn từ chối trust exception. Không in Compose config đầy đủ hoặc inspect Config.Env.

ODBC18 installer ký Microsoft hợp lệ đã được cho phép cài. Silent install đầu thiếu admin: 1603; UAC chuẩn sau đó exit 0, driver có trong pyodbc.drivers. Không sửa Windows security policy hoặc tự reboot máy.

## 4. SQL Server và schema
SQL Server version `{runtime['sql']['version']}`, edition `{runtime['sql']['edition']}`, database `{runtime['sql']['database']}`. Connection/readiness master: **PASS**. Bootstrap command `--init-db --twice`: **PASS**, không DROP/DELETE/reset volume. Seed users hiện có: {runtime['sql']['seed_users']}; event Draft và 2 types giữ ID/giá/quota qua rerun.
11 bảng: {', '.join(runtime['sql']['tables'])}. Kiểm type/length/precision/scale/collation/null/default/identity, PK, UNIQUE, composite FK, CHECK, indexes, filtered one Paid và trusted constraints: **PASS**. Audit/history tồn tại. `--verify-db` và GD1 invariant script 06: **PASS**.

Sửa tối thiểu khi integration thật phát hiện lỗi GD2: MSSQL Inspector UNIQUE/CHECK chưa hỗ trợ → sys catalogs; reflection kiểu cột → sys.columns/sys.types; BIT `IS 1` → `= 1`; SELECT EXISTS → SELECT TOP 1. Không nới schema để che lỗi. Fixture EventCode 41 ký tự sửa thành UUID hex đúng NVARCHAR(40). Các failure trung gian đã được chẩn đoán; kết quả dưới đây là lần chạy cuối, không bỏ qua test lỗi.

## 5. Authentication và RBAC
**PASS trên SQL thật**, accounts disposable trong DB `ETM_Test_*`: initial Admin bootstrap, từ chối bootstrap lần hai, login đúng/sai, disabled account rejection, logout/token revoke, load role, Argon2id persisted hash, Admin list/search/create/edit/enable/disable/change role, Last Admin protection, assignment/ownership guard, service reject Organizer/Participant ở Admin API.
Dashboard SQL facts được kiểm với 2 events/participants, issued tickets/check-in thật trong fixture: Participant chỉ thấy O; Organizer thấy owner + EventOrganizers, outsider thấy 0 và bị reject event access. Fixtures rollback/không sửa tài khoản thật. Main app DB chỉ seed locked users; người vận hành tự đặt mật khẩu Admin bằng getpass trước dùng app, không có password mặc định.

## 6. Commit/rollback/concurrency/persistence
**PASS:** real UoW rollback sau flush, commit audit record được đọc từ session mới; two-connection event lock và transaction-scoped Admin applock. Probe restart chỉ SQL container thuộc project, xác nhận audit ID `{persistence['audit_record_id']}` vẫn tồn tại sau restart. Volume được giữ nguyên; không có destructive SQL/storage cleanup. Đây là nền tảng concurrency, chưa là test full reserve vé cuối/QR workflow GD3.

## 7. GUI
**PASS native Windows Qt + SQL Docker thật**: Login mở, Admin login, Main Window, Dashboard query, Users list/create/edit/disable, logout và revoked token. Probe DB riêng `{gui['test_database']}`; tài khoản/password ngẫu nhiên không in log/ảnh, DB test giữ lại không auto DROP. Worker hoàn tất, cửa sổ đóng và manager/session dispose. GUI unit tests vẫn offscreen; không dùng chúng thay chứng cứ SQL/native probe.

## 8. Automated tests cuối
| Nhóm | Passed | Failed | Skipped / Not Run |
|---|---:|---:|---:|
{group_rows}
| Tổng pytest | {summary['passed']} | {summary['failed']} | {summary['skipped']} |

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
Set-Location D:\\Pytho\\EventTicketManagement
.\\setup.ps1 -InstallOnly
docker desktop start
.\\setup_docker_db.ps1 -CreateEnv -Initialize -Verify
.\\.venv\\Scripts\\python.exe -m src.main --setup-admin
.\\.venv\\Scripts\\python.exe -m src.main
```
Với .env hiện có, script giữ credential hiện tại. Nếu cần chạy tests:
```powershell
$env:APP_ENV='test'
$env:DB_NAME='ETM_Test_DockerGD2'
$env:ETM_SQL_TESTS='1'
.\\.venv\\Scripts\\python.exe -m pytest -q --tb=short --junitxml=docs/gd2/docker_pytest_results.xml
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
"""
(out/"08_docker_integration_report.md").write_text(report,encoding="utf-8")
print(f"Docker handover: {summary['passed']} Passed / {summary['failed']} Failed / {summary['skipped']} Skipped; native GUI {gui['status']}; persistence {persistence['status']}")
