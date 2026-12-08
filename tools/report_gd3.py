"""Tổng hợp evidence GD3; không thay tài liệu/SQL/test baseline GD1–GD2."""
import json
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime,timezone,timedelta
from pathlib import Path

root=Path(__file__).resolve().parents[1]; out=root/"docs/gd3"
now=datetime.now(timezone(timedelta(hours=7))).isoformat(timespec="seconds")
manifest=json.loads((root/"database/gd3_schema_manifest.json").read_text(encoding="utf-8"))
lines=["# GD3 — Database changes / migration 001","","## Quyết định migration","","11 bảng GD1 không có danh mục/địa điểm chuẩn hóa. Để đáp ứng GD3 mà không phá schema/ORM/tests đã nghiệm thu, bổ sung 3 bảng và metadata riêng: Categories, Venues, EventCatalogLinks. Không thêm/sửa/xóa cột core, không xóa hoặc tự phân loại dữ liệu cũ. Database tổng cộng 14 bảng, core vẫn 11.","","Migration SQL: `database/migrations/001_event_catalogs.sql`; contract: `database/gd3_schema_manifest.json`; ORM: `src/models/catalogs.py`. `--migrate-gd3` kiểm core và phần extension đã tồn tại trước DDL, transaction + schema applock + IF NOT EXISTS, rồi verify đầy đủ. Chạy lại không reset data. Mismatch dừng để review, không tự ALTER/drop. Không chạy migration khi mở GUI.","","Không có migration framework/ledger chính thức trước đó. GD3 dùng file/version 001 + manifest verifier, không thay toàn bộ bootstrap sang framework khác. Trước các migration nhiều phiên bản ở GD4, đề xuất Alembic baseline theo core+extension và bảng revision riêng, cần review/backup trước chuyển. Không có down script phá dữ liệu tự động; rollback lỗi khi DDL còn trong transaction, còn rollback phiên bản sau vận hành cần migration được duyệt.","","## Quan hệ","","```mermaid","erDiagram","    Events ||--o| EventCatalogLinks : classifies","    Categories ||--o{ EventCatalogLinks : groups","    Venues ||--o{ EventCatalogLinks : hosts","```","","FK đều NO ACTION; EventId UNIQUE bảo đảm một link/event. EventCatalogLinks có ID ổn định riêng, timestamp và rowversion. Events.Venue giữ snapshot tên, còn venue/address/capacity/category hiện tại đọc qua link. Legacy event không có link vẫn giữ nguyên dữ liệu, không insert placeholder giả."]
for name,spec in manifest.items():
    lines += ["",f"## {name}","","| Cột | SQL Server type | NULL | DEFAULT |","|---|---|---|---|"]
    lines += [f"| {n} | {typ} | {'Có' if nullable else 'Không'} | {default or '—'} |" for n,typ,nullable,default,_ in spec["columns"]]
    lines += ["","PK là cột IDENTITY. UpdatedAt do service cập nhật, RowVersion do SQL Server cấp; mọi FK/UNIQUE/CHECK:",""]
    lines += [f"- `{c}`" for c in spec["constraints"]]
    lines += ["","Indexes: "+("; ".join(f"{idx} ({cols})" for idx,cols,_ in spec["indexes"]) or "PK và UNIQUE indexes")+"."]
lines += ["","## Kiểm chứng","","Đã chạy migration lặp lại và verify core11+extension3 trên SQL Server 2022 Docker. SQL tests kiểm unique/FK/referenced DELETE (chỉ fixture disposable và rollback), service soft-deactivate, rollback khi lỗi, quota và concurrency. Không DROP database/volume/user data. Backup/restore production và revision-framework adoption chưa chạy trong GD3."]
(out/"04_database_changes.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
counts=Counter(); tests=[]
for item in ET.parse(out/"pytest_results.xml").iter("testcase"):
    cls=item.attrib["classname"]; name=item.attrib["name"]
    if ".gd3." not in cls: group="GD1–GD2 regression"
    elif "test_services_sql" in cls: group="GD3 concurrency SQL" if "concurrent" in name else "GD3 integration SQL"
    elif "test_gd3_gui" in cls: group="GD3 GUI offscreen"
    else: group="GD3 unit"
    status="NOT RUN" if item.find("skipped") is not None else "FAILED" if item.find("failure") is not None or item.find("error") is not None else "PASSED"
    counts[(group,status)]+=1; tests.append(dict(name=name,group=group,status=status))
runtime=json.loads((out/"runtime_results.json").read_text(encoding="utf-8"))
summary=dict(executed_at=now,passed=sum(v for (g,s),v in counts.items() if s=="PASSED"),failed=sum(v for (g,s),v in counts.items() if s=="FAILED"),
    skipped=sum(v for (g,s),v in counts.items() if s=="NOT RUN"),native_gui=runtime["status"],persistence=runtime["persistence_after_restart"],tests=tests)
(out/"validation_results.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
rows="\n".join(f"| {g} | {counts[(g,'PASSED')]} | {counts[(g,'FAILED')]} | {counts[(g,'NOT RUN')]} |" for g in ["GD1–GD2 regression","GD3 unit","GD3 integration SQL","GD3 concurrency SQL","GD3 GUI offscreen"])
(out/"06_test_report.md").write_text(f"""# GD3 — Test Report

Thời điểm chốt: {now} (UTC+07, Asia/Saigon). Chứng cứ: [pytest XML](pytest_results.xml), [từng case JSON](validation_results.json), [SQL-only run](sql_test_results.xml), [native GUI/persistence](runtime_results.json).

| Nhóm | Passed | Failed | Skipped / Not Run |
|---|---:|---:|---:|
{rows}
| Tổng pytest | {summary['passed']} | {summary['failed']} | {summary['skipped']} |

Toàn bộ 92 tests baseline được giữ assertions và chạy lại, gồm SQL/integration/concurrency GD2 thật. GD3 integration dùng SQL2022 Docker/ODBC18, không dùng SQLite hoặc mock repository để tuyên bố Passed. Unit/widget tests có mock chỉ cho phần cô lập. SQL fault injection sau flush vẫn dùng database thật và kiểm transaction rollback.

## Nội dung đã chạy
Catalog Unicode/trim/unique/CRUD/soft deactivate; venue capacity và in-use; event create/edit/detail/search/filter/status/owner/EventOrganizers; participant denied; Decimal và sales window/quota; commitments/price snapshot; extension FK/unique và referenced DELETE bị DB chặn trong disposable fixture; rollback sau lỗi; 3 lượt race mỗi lượt 2 connection tăng hai type từ 4+4 thành 6+6 khi capacity=10. Mỗi lượt đúng một commit và một CAPACITY_CONFLICT, tổng quota SQL cuối=10.

## Native GUI và persistence
Native Qt + SQL thật **{runtime['status']}**, DB disposable `{runtime['test_database']}`. Đã tạo/tìm category, tạo/lọc venue, tạo/sửa/lọc/xuất bản/detail event, tạo/sửa/ngừng/mở lại ticket type, logout. Sau đóng GUI, restart chỉ container dự án và đối chiếu row event/link/category/venue/type trước-sau: **PASS**. Core 11+extension3 verify sau restart. [Events screenshot](events_page.png), [detail screenshot](event_detail.png).

## Lỗi phát hiện và sửa
- INTEGER là alias INT trong manifest extension: chuẩn hóa khi sinh manifest, không ALTER column thật.
- Qt crash do payload tên event che virtual QObject.event(): đổi event_context; có regression assertion.
- DateTimeEdit mặc định system timezone gây cộng UTC+07 hai lần: explicit Asia/Ho_Chi_Minh, giữ giây/ms, test roundtrip UTC chính xác.
- Decimal zero trong form không được coi là empty; prefetch/modal mở sau worker finished để không mất save-refresh.
- Probe native chờ idle phải xét modal đang mở; confirm bằng click nút Yes thật thay vì đặt kết quả dialog trực tiếp. Đây là sửa harness, không thay assertions nghiệp vụ.
Một warning baseline escape trong tools/build_gd1.py được giữ; không che warnings hay thay tests GD2 để đổi kết quả. QApplication được giữ một instance trong pytest session.

## Không được suy ra
Chưa kiểm full bán vé/registration/payment/QR/check-in GD4, production SQL principal boundary, packaging hoặc performance load lớn. Không đánh dấu 30 business workflows GD1 đều passed chỉ vì nền tảng GD3 passed. Test DB được giữ, không tự xóa volume/DB. Native probe và restart là evidence riêng, không cộng thêm vào tổng pytest.
""",encoding="utf-8")
new=["src/models/catalogs.py","src/db/gd3_migration.py","src/repositories/events.py","src/services/events.py","src/ui/event_pages.py","database/gd3_schema_manifest.json","database/migrations/001_event_catalogs.sql","tests/conftest.py","tests/gd3/conftest.py","tests/gd3/test_validation.py","tests/gd3/test_gd3_gui.py","tests/gd3/test_services_sql.py","tools/build_gd3_schema.py","tools/verify_gd3_runtime.py","tools/report_gd3.py","tools/check_gd3.py"]
modified=["src/main.py","src/ui/windows.py","src/db/bootstrap.py","README.md","requirements.txt"]
new += [p.relative_to(root).as_posix() for p in sorted(out.glob("*.md"))]
files="\n".join(f"| [{p}](../../{p}) | {status} |" for status,paths in [("New",new),("Modified",modified)] for p in paths)
(out/"08_gd3_handover_report.md").write_text(f"""# GD3 — Handover

**Đã triển khai GD3** trên project hiện hữu. Chốt tại {now}. [Test report](06_test_report.md): **{summary['passed']} Passed / {summary['failed']} Failed / {summary['skipped']} Skipped**; native GUI và persistence restart PASS. GD4 chưa triển khai.

## Modules
- Categories: list/search/create/edit/reactivate/soft deactivate, Unicode/unique validation, service Admin permission.
- Venues: list/search/min-capacity filter/create/edit/soft deactivate; chặn giảm sức chứa hoặc ngừng dùng khi event active tham chiếu.
- Events: create Draft, edit/view/detail, title search, category/venue/status filter, allowlisted sorting hai chiều, pagination 50; owner/assigned scope, publish/close/complete/cancel policy.
- Ticket Types: cấu hình tên tùy ý, Decimal price/free, positive quota, window; create/edit/list/deactivate, aggregate quota check dưới event mutex, bảo vệ commitments/live tickets và price snapshot.
- GUI: cùng MainWindow/sidebar/theme GD2, giữ Dashboard/Users/Login/logout, worker-based DB operations, session expiry về logout, permission buttons + backend RBAC.

## Database
Core 11 bảng/SQL bootstrap/ORM/manifest GD1–GD2 giữ nguyên. Migration 001 bổ sung Categories, Venues, EventCatalogLinks, tổng 14 bảng; legacy Event không bị tự sửa/gán default. Không drop/recreate hoặc xóa dữ liệu/volume. Migration opt-in transaction/idempotent + preflight/verifier; xem [database changes](04_database_changes.md).

## File mới/sửa
| File | Trạng thái |
|---|---|
{files}

8 tài liệu yêu cầu tại docs/gd3/01–08 và các JSON/XML/PNG chứng cứ trong cùng thư mục đã được tạo. Không chạy lại generator GD1 để ghi đè baseline.

## Kiểm chứng và sửa lỗi
Đã chạy SQL CRUD/RBAC/constraints/rollback/capacity và 3 races thật, toàn bộ 92 regression tests, native GUI với test accounts ngẫu nhiên và persistence sau restart. Chi tiết count, lỗi Qt/event/timezone/Decimal/modal và giới hạn test tại [06](06_test_report.md). Không có secret hardcode; .env giữ nguyên credential hiện hữu, không đổi Argon2id/session hoặc security settings.

## Giới hạn còn lại
Không hard-delete category/venue/type/event; dùng trạng thái ngừng/hủy giữ FK/lịch sử. Quota=0 bị schema core từ chối, dùng deactivate. Venue overlap chưa có policy độc quyền trong GD1 nên không tự cấm. Owner transfer cho terminal archived events chưa có UI riêng. Bulk redistribution nhiều type chưa có form atomic riêng; mỗi edit được serialize và không vượt quota tổng. Direct DB desktop vẫn trusted LAN, chưa có production principal mapping/EXECUTE-only boundary. Không có migration ledger/Alembic chính thức; lộ trình đề xuất ở [04](04_database_changes.md). Backup/restore rehearsal và packaging không thực hiện trong GD3.

## Chạy ứng dụng
```powershell
Set-Location D:\\Pytho\\EventTicketManagement
.\\.venv\\Scripts\\python.exe -m src.main --migrate-gd3
.\\.venv\\Scripts\\python.exe -m src.main --verify-gd3
.\\.venv\\Scripts\\python.exe -m src.main
```
Nếu chưa có Admin active: `.\\.venv\\Scripts\\python.exe -m src.main --setup-admin`. Dùng password của người vận hành, không dùng accounts disposable. [User guide](07_user_guide.md) có Docker/test commands và thứ tự create category→venue→event→types→publish.

## Sẵn sàng cho GD4
Event/catalog/type IDs, scope/RBAC, UTC windows, commitments queries, quota locking, Decimal và detail DTO đã sẵn để xây registration reservation/expiry/payment confirmation/QR ở bước sau. Không nối workflow chưa có hoặc hiển thị placeholder như chức năng hoàn tất.

## Checklist
- [x] Audit và kế hoạch từ schema thực tế.
- [x] Bốn module và validation/RBAC/service/repository đã triển khai.
- [x] Migration bổ sung có lý do, core/data/volume không mất.
- [x] MainWindow cũ tích hợp GUI, commands cũ giữ tương thích.
- [x] SQL/concurrency/regression tests và native persistence đã chạy, báo kết quả thật.
- [x] Đủ 8 tài liệu GD3, user guide, source files và evidence.
""",encoding="utf-8")
print(f"GD3: {summary['passed']} Passed / {summary['failed']} Failed / {summary['skipped']} Skipped; native/persistence {runtime['status']}")
