"""Tổng hợp chứng cứ pytest đã chạy; không đổi status SQL/business thành Passed."""
from pathlib import Path
import json
import re
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timezone, timedelta

root = Path(__file__).resolve().parents[1]
out = root / "docs/gd2"
out.mkdir(exist_ok=True)
xml = ET.parse(out / "pytest_results.xml")
counts = Counter()
cases = []
for item in xml.iter("testcase"):
    cls = item.attrib["classname"]
    group = "GD1 static" if "test_gd1" in cls else "GUI offscreen" if "test_gui" in cls else "SQL integration/concurrency" if "test_sql_server" in cls else "Unit"
    status = "Not Run" if item.find("skipped") is not None else "Failed" if item.find("error") is not None or item.find("failure") is not None else "Passed"
    counts[(group, status)] += 1
    cases.append(dict(name=item.attrib["name"], group=group, status=status))
now = datetime.now(timezone(timedelta(hours=7))).isoformat(timespec="seconds")
probe = json.loads((out / "environment_probe.json").read_text(encoding="utf-8"))
report = dict(executed_at=now, tests=cases, passed=sum(v for (g,s),v in counts.items() if s=="Passed"),
              failed=sum(v for (g,s),v in counts.items() if s=="Failed"), not_run=sum(v for (g,s),v in counts.items() if s=="Not Run"), environment=probe)
(out / "validation_results.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

rows = re.findall(r"^\| (TC-\d+) \| (.*?) \| (.*?) \|.*$", (root / "docs/10_test_plan.md").read_text(encoding="utf-8"), re.M)
lines = ["# GD2 — Trạng thái 30 business tests GD1", "", "Đây là trạng thái full business test, tách biệt unit tests cô lập. Không đánh dấu Passed chỉ vì mock/metadata/GUI test đạt. SQL Server integration hiện chưa chạy vì thiếu ODBC18; workflow ngoài phạm vi GD2 được lên lịch giai đoạn sau.", "", "| ID | FR | Test case | Trạng thái full workflow | Phạm vi/chứng cứ GD2 |", "|---|---|---|---|---|"]
notes = {
 "TC-01":"Login service unit + GUI worker/signal Passed; real SQL login chưa chạy",
 "TC-02":"Sai password/disabled/throttle unit Passed; real SQL chưa chạy",
 "TC-03":"Logout/revoke/expiry/audit failure unit Passed; real SQL chưa chạy",
 "TC-04":"Admin deny và owner/EventOrganizers scope unit Passed; event mutation chưa triển khai",
 "TC-07":"Quantity/quota/price constraints map/compile Passed; DML negative SQL chưa chạy",
 "TC-11":"Unique code/hash/slot và bound map tĩnh Passed; issue workflow GD3",
 "TC-18":"Composite FK/unique map tĩnh Passed; DML negative SQL chưa chạy",
 "TC-21":"UoW rollback isolated unit Passed; check-in workflow GD3",
 "TC-26":"Dashboard scoped query unit Passed; full report/revenue GD3",
 "TC-28":"Last Admin, ownership, stale and role edit unit Passed; real race SQL chưa chạy",
 "TC-29":"Event mutex helper và concurrency test đã chuẩn bị; chưa chạy SQL",
 "TC-30":"DB failure handling và GUI initialization Passed; camera/QR workflow GD3",
}
for ident, fr, title in rows:
    lines.append(f"| {ident} | {fr} | {title} | Not Run | {notes.get(ident, 'Scheduled giai đoạn tiếp theo: nghiệp vụ event/registration/payment/QR đầy đủ ngoài GD2')} |")
lines += ["", "Tổng full business tests: **0 Passed / 0 Failed / 30 Not Run**. Các unit/gui/static kết quả riêng tại [bàn giao](04_handover.md). Không tự động chuyển sang GD3."]
(out / "03_gd1_business_test_status.md").write_text("\n".join(lines)+"\n",encoding="utf-8")

group_rows = "\n".join(f"| {group} | {counts[(group,'Passed')]} | {counts[(group,'Failed')]} | {counts[(group,'Not Run')]} |" for group in ["GD1 static","Unit","GUI offscreen","SQL integration/concurrency"])
(out / "04_handover.md").write_text(f"""# GD2 — Handover và kết quả xác minh

Thời điểm tổng hợp: {now} (UTC+07, Asia/Saigon). Chứng cứ thực tế: [pytest XML](pytest_results.xml), [kết quả JSON](validation_results.json), [environment probe](environment_probe.json), [ảnh Login](login_smoke.png).

## Đã triển khai
- Settings từ .env/environment có validation, TLS production, ODBC escaping, secret không xuất repr/log.
- SQLAlchemy + pyodbc connection manager, session per command, UnitOfWork commit/rollback/close, error code an toàn và structured rotating log.
- 11 ORM entities khớp bộ cột/default/constraint/index/PK/FK ghép GD1; RowVersion version check, read-only relationships, không runtime create_all.
- Bootstrap SQL theo thứ tự 01→04 rồi 06; tùy chọn hai lần; metadata/schema/seed verifier, không DROP/reset data.
- Argon2id login theo Email; invalid/locked account rejection; local throttle 5/15 phút; session RAM TTL 30 phút; logout thu hồi trước DB audit.
- AccessControl đọc active/role lại từ DB; Admin permissions, event owner/EventOrganizers scope. UserService không phụ thuộc Qt.
- Admin create/search/list/edit/enable/disable/change role/password; RowVersion, bảo vệ Admin cuối, chặn đổi role khi còn ownership/assignment; audit và revoke local sessions.
- Dashboard đếm facts riêng, scopes Admin toàn hệ thống/Organizer E/Participant O, recent events; không có số liệu mẫu fallback.
- PySide6 Login, show/hide password, worker errors, shell/sidebar/header/logout, Dashboard, Users form và pagination. Các trang còn lại có nhãn giai đoạn sau.
- Foundation event mutex, admin applock, history/audit helpers, payment/registration transition guards. Không triển khai full reserve/issue/payment/QR.
- Windows setup.ps1, requirements.lock.txt và hướng dẫn vận hành.

## Kết quả đã chạy
| Nhóm | Passed | Failed | Not Run |
|---|---:|---:|---:|
{group_rows}
| Tổng pytest | {report['passed']} | {report['failed']} | {report['not_run']} |

GUI tests dùng Qt offscreen, mock service chỉ cho các test widget cô lập. Worker callback thread, Login signal, validation, role-sensitive navigation và Dashboard update đã chạy. Native Windows Login đã được mở/đóng tự động bằng `python -m src.main --smoke`, exit 0, có ảnh; không đăng nhập thật vào SQL Server trong lần smoke.
`compileall src` và import/configure 11 mappers thành công. `pip check`: no broken requirements. Một DeprecationWarning inherited từ chuỗi escape trong tools/build_gd1.py; không sửa generator GD1 chỉ để làm sạch warning.

## Database: phần chưa xác minh
Configured ODBC18 available: **{probe['configured_driver_available']}**. Driver tên `SQL Server` legacy có sẵn nhưng không thay thế mặc định bảo mật ODBC18. `--diagnose` trả DRIVER_MISSING, exit 2 đúng thiết kế. TCP localhost:1433 probe có mã {probe['tcp_result']}; kết quả không xác nhận được instance, không được suy ra chắc chắn SQL Server không cài. Named instance/certificate/permissions chưa xác minh.
**Not Run:** SQL bootstrap thực, schema reflection thực, seed repeatability, real auth/user/dashboard queries, rollback DB thật và 2-connection locking. Có 6 tests SQL integration/concurrency được chuẩn bị và skip rõ lý do khi chưa opt in. Bật ETM_SQL_TESTS=1 phải có DB test riêng; lỗi thực sẽ Failed, không bị skip.
CHECK compare có normal form hỗ trợ grammar GD1; vẫn cần kiểm trên SQL Server để xác nhận catalog driver/version thực tế. Không tự thay constraint để vượt qua verifier.

## 30 business tests GD1
Xem [trạng thái từng TC](03_gd1_business_test_status.md): 0 full Passed / 0 full Failed / 30 Not Run. Một số acceptance đã có unit evidence, chưa đủ công bố full workflow passed.

## Thay đổi và bảo toàn GD1
[Audit ban đầu](01_initial_audit.md), [file mới/sửa](05_changed_files.md). README/main/requirements/.env.example được cập nhật có lý do để chạy GD2. Tài liệu yêu cầu, SQL schema/seed/manifest và tests GD1 giữ nguyên; không tạo lại từ đầu, không migrate ngầm database.

## Giới hạn và rủi ro
Direct DB desktop vẫn yêu cầu trusted LAN và SQL credential được quản lý. Chưa triển khai SQL principal mapping/EXECUTE-only production procedures; service RBAC không chống client sửa mã. Throttle/session local không phân tán; đổi role/active được kiểm lại ở DB khi gọi service nhưng phiên ở process khác chưa bị thu hồi vật lý. CLI bootstrap Admin là công cụ vận hành tin cậy, yêu cầu quyền SQL thích hợp. User editing tự thay thông tin làm phiên hiện tại hết hiệu lực.
Dashboard có số liệu lifetime hiện tại (tickets gồm record đã hủy), không phải báo cáo doanh thu/attendance hoàn chỉnh. Chưa có event CRUD, assignment UI, registration, payment, QR, camera hoặc full report. Các trang placeholder không gọi là tính năng nghiệp vụ hoàn tất.
SQL bootstrap từng batch không là migration atomic toàn DB; nếu lỗi giữa chừng, sửa nguyên nhân rồi rerun. Không tích hợp đóng gói PyInstaller ở GD2. Background DB timeout giới hạn kết nối; truy vấn đang chạy không có nút cancel cưỡng bức an toàn.

## Cách vận hành và bước tiếp theo
Theo [02_operations.md](02_operations.md): setup dependencies → cấu hình ODBC18/SQL Server/TLS → diagnose → init --twice → verify → setup-admin qua getpass → mở GUI → bật SQL test environment để chạy integration. Bổ sung SQL execution evidence trước khi nghiệm thu deployment.
GD3 tiếp theo: event/type CRUD và phân công, transaction reserve/expiry/confirm/refund/check-in với idempotency, QR/PDF/camera, test race vé cuối/duplicate scan/rollback và báo cáo. Không tự động triển khai GD3 trong lượt này.

## Definition of Done
- [x] Audit GD1 và giữ nguyên schema.
- [x] Database integration code + ORM/repository/UoW và lỗi an toàn.
- [x] Login/logout/session, service RBAC, Admin user management đã triển khai và unit-tested.
- [x] Main window/Dashboard/Users đã triển khai và Qt-tested; native Login smoke chạy được.
- [x] Setup/launch commands, locked dependencies, tests và limitations được ghi trung thực.
- [ ] SQL Server runtime validation bị chặn bởi ODBC18/môi trường SQL chưa xác nhận; có hướng dẫn chính xác và tests sẵn.
- [ ] Full GD1 business workflows thuộc giai đoạn sau, không đánh dấu Passed.

GD2 hoàn tất phần triển khai có thể thực hiện trong môi trường hiện tại; nghiệm thu vận hành với SQL Server còn cần chạy phần Not Run.
""",encoding="utf-8")

baseline = set(re.findall(r"\| \[([^\]]+)\]\(\.\./",(root / "docs/13_deliverables.md").read_text(encoding="utf-8")))
modified = {"README.md":"Hướng dẫn GD2 và giữ liên kết GD1", "src/main.py":"CLI/GUI entrypoint", "requirements.txt":"Chú thích lock + tzdata", ".env.example":"Timeout/session/SQL auth và TLS policy"}
inventory_path = out / "05_changed_files.md"
inventory_path.touch(exist_ok=True)
files = sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file() and not ({".venv","node_modules","__pycache__",".pytest_cache","logs",".git"} & set(p.relative_to(root).parts)))
lines = ["# GD2 — File mới và sửa", "", "Không có Git repository ở thời điểm audit; phân loại so với danh sách 50 file GD1 và các thay đổi được thực hiện trong lượt GD2. Không liệt kê .venv, package cache, logs hoặc secrets.", "", "| File | Trạng thái | Lý do |", "|---|---|---|"]
for path in files:
    if path in modified or path not in baseline:
        lines.append(f"| [{path}](../../{path}) | {'Modified' if path in modified else 'New'} | {modified.get(path,'Implementation/test/documentation/evidence GD2')} |")
lines += ["", "Các file SQL/manifest, tài liệu GD1 01–13, Mermaid và tests/test_gd1_artifacts.py được bảo toàn. Không chạy lại tools/build_gd1.py hay tools/validate_gd1.py để ghi đè báo cáo baseline GD1."]
inventory_path.write_text("\n".join(lines)+"\n",encoding="utf-8")
print(f"GD2 results: {report['passed']} Passed / {report['failed']} Failed / {report['not_run']} Not Run")
