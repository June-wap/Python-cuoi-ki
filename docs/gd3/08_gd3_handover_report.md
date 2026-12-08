# GD3 — Handover

**Đã triển khai GD3** trên project hiện hữu. Chốt tại 2026-11-16T23:15:38+07:00. [Test report](06_test_report.md): **147 Passed / 0 Failed / 0 Skipped**; native GUI và persistence restart PASS. GD4 chưa triển khai.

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
| [src/models/catalogs.py](../../src/models/catalogs.py) | New |
| [src/db/gd3_migration.py](../../src/db/gd3_migration.py) | New |
| [src/repositories/events.py](../../src/repositories/events.py) | New |
| [src/services/events.py](../../src/services/events.py) | New |
| [src/ui/event_pages.py](../../src/ui/event_pages.py) | New |
| [database/gd3_schema_manifest.json](../../database/gd3_schema_manifest.json) | New |
| [database/migrations/001_event_catalogs.sql](../../database/migrations/001_event_catalogs.sql) | New |
| [tests/conftest.py](../../tests/conftest.py) | New |
| [tests/gd3/conftest.py](../../tests/gd3/conftest.py) | New |
| [tests/gd3/test_validation.py](../../tests/gd3/test_validation.py) | New |
| [tests/gd3/test_gd3_gui.py](../../tests/gd3/test_gd3_gui.py) | New |
| [tests/gd3/test_services_sql.py](../../tests/gd3/test_services_sql.py) | New |
| [tools/build_gd3_schema.py](../../tools/build_gd3_schema.py) | New |
| [tools/verify_gd3_runtime.py](../../tools/verify_gd3_runtime.py) | New |
| [tools/report_gd3.py](../../tools/report_gd3.py) | New |
| [tools/check_gd3.py](../../tools/check_gd3.py) | New |
| [docs/gd3/01_existing_system_analysis.md](../../docs/gd3/01_existing_system_analysis.md) | New |
| [docs/gd3/02_gd3_architecture.md](../../docs/gd3/02_gd3_architecture.md) | New |
| [docs/gd3/03_event_business_rules.md](../../docs/gd3/03_event_business_rules.md) | New |
| [docs/gd3/04_database_changes.md](../../docs/gd3/04_database_changes.md) | New |
| [docs/gd3/05_gui_implementation.md](../../docs/gd3/05_gui_implementation.md) | New |
| [docs/gd3/06_test_report.md](../../docs/gd3/06_test_report.md) | New |
| [docs/gd3/07_user_guide.md](../../docs/gd3/07_user_guide.md) | New |
| [docs/gd3/08_gd3_handover_report.md](../../docs/gd3/08_gd3_handover_report.md) | New |
| [src/main.py](../../src/main.py) | Modified |
| [src/ui/windows.py](../../src/ui/windows.py) | Modified |
| [src/db/bootstrap.py](../../src/db/bootstrap.py) | Modified |
| [README.md](../../README.md) | Modified |
| [requirements.txt](../../requirements.txt) | Modified |

8 tài liệu yêu cầu tại docs/gd3/01–08 và các JSON/XML/PNG chứng cứ trong cùng thư mục đã được tạo. Không chạy lại generator GD1 để ghi đè baseline.

## Kiểm chứng và sửa lỗi
Đã chạy SQL CRUD/RBAC/constraints/rollback/capacity và 3 races thật, toàn bộ 92 regression tests, native GUI với test accounts ngẫu nhiên và persistence sau restart. Chi tiết count, lỗi Qt/event/timezone/Decimal/modal và giới hạn test tại [06](06_test_report.md). Không có secret hardcode; .env giữ nguyên credential hiện hữu, không đổi Argon2id/session hoặc security settings.

## Giới hạn còn lại
Không hard-delete category/venue/type/event; dùng trạng thái ngừng/hủy giữ FK/lịch sử. Quota=0 bị schema core từ chối, dùng deactivate. Venue overlap chưa có policy độc quyền trong GD1 nên không tự cấm. Owner transfer cho terminal archived events chưa có UI riêng. Bulk redistribution nhiều type chưa có form atomic riêng; mỗi edit được serialize và không vượt quota tổng. Direct DB desktop vẫn trusted LAN, chưa có production principal mapping/EXECUTE-only boundary. Không có migration ledger/Alembic chính thức; lộ trình đề xuất ở [04](04_database_changes.md). Backup/restore rehearsal và packaging không thực hiện trong GD3.

## Chạy ứng dụng
```powershell
Set-Location D:\Pytho\EventTicketManagement
.\.venv\Scripts\python.exe -m src.main --migrate-gd3
.\.venv\Scripts\python.exe -m src.main --verify-gd3
.\.venv\Scripts\python.exe -m src.main
```
Nếu chưa có Admin active: `.\.venv\Scripts\python.exe -m src.main --setup-admin`. Dùng password của người vận hành, không dùng accounts disposable. [User guide](07_user_guide.md) có Docker/test commands và thứ tự create category→venue→event→types→publish.

## Sẵn sàng cho GD4
Event/catalog/type IDs, scope/RBAC, UTC windows, commitments queries, quota locking, Decimal và detail DTO đã sẵn để xây registration reservation/expiry/payment confirmation/QR ở bước sau. Không nối workflow chưa có hoặc hiển thị placeholder như chức năng hoàn tất.

## Checklist
- [x] Audit và kế hoạch từ schema thực tế.
- [x] Bốn module và validation/RBAC/service/repository đã triển khai.
- [x] Migration bổ sung có lý do, core/data/volume không mất.
- [x] MainWindow cũ tích hợp GUI, commands cũ giữ tương thích.
- [x] SQL/concurrency/regression tests và native persistence đã chạy, báo kết quả thật.
- [x] Đủ 8 tài liệu GD3, user guide, source files và evidence.
