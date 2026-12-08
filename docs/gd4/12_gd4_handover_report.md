# GD4 — Handover

Đã triển khai và kiểm chứng GD4 trên project hiện hữu. Chốt 2026-11-16T23:51:35+07:00. **188 Passed / 0 Failed / 0 Skipped / 0 Not Run** trong suite được khai báo; native SQL/GUI/persistence PASS. Không triển khai GD5.

## Hoàn thành
Registration nhiều loại/số lượng, free/paid/mixed, UUID reference, snapshot Decimal, RequestKey retries; inventory holds/expiry/cancel, scoped list/detail/history; manual payments Pending/Paid/Failed/full refund, actor/timestamp/audit; idempotent unique ticket slots; opaque QR/current hash/explicit rotation, PNG/PDF export Unicode; PySide6 Registration List/Create/Detail, Payments, My Tickets/Ticket Dialog cùng MainWindow hiện hữu.

## Tái sử dụng và schema
Session/Auth/Argon2id, AccessControl, ConnectionManager/UoW, GD3 event/type repositories/mutex và UI/Dispatcher được giữ. **Không migration GD4**, 14 tables/constraints/indexes giữ nguyên, không drop/reset volume/user data. Org scoped confirm/reject là mở rộng quyền theo prompt GD4, refund vẫn Admin-only; audit giải quyết khác biệt GD1 trước triển khai.

## Evidence
[Test report](09_test_report.md) có counts từng nhóm và 147 regression, SQL integration/concurrency, two-process proof. [Native runtime](runtime_results.json) xác minh GUI + real SQL + restart; file picker duy nhất được stub, không database/service/writer. [Files mới/sửa](11_changed_files.md), [schema decision](07_database_migrations.md), [transaction contract](03_inventory_transactions.md), [QR/PDF](05_ticket_qr_pdf_design.md). PDF sample đã được hủy sau export, không là vé sử dụng thực.

## Lệnh chạy
```powershell
Set-Location D:\Pytho\EventTicketManagement
.\.venv\Scripts\python.exe -m src.main
```
Admin bootstrap cũ giữ nguyên `--setup-admin`, không tạo password mặc định. Maintenance `--expire-reservations`. [User guide](10_user_guide.md) có test commands và workflow từng role. Không cần DDL migration thêm sau GD3.

## Giới hạn/rủi ro còn lại
Manual Paid không là xác minh ngân hàng. Late money cần đối soát/refund ngoài hệ thống, không revive hold. QR cache RAM mất thì user rotate có cảnh báo, QR/PDF cũ invalid; SQL không lưu raw token. PDF/PNG có bearer token nên người dùng bảo vệ file, trạng thái SQL quyết định hiệu lực cuối. Cleanup chỉ khi app/job chạy; nếu ngừng process, expired Pending giữ chỗ bảo thủ đến cleanup tiếp. Read list cần refresh để thấy state mới, mutations luôn kiểm SQL clock.
Direct SQL desktop vẫn trusted LAN, chưa production principal mapping/EXECUTE-only boundary; không ship sa credential cho client không tin cậy. Không partial payment/refund/cancel/transfer ticket; whole registration cancellation. Large baskets chưa benchmark; export no-overwrite cần filesystem hardlink. Production packaging phải bundle assets/fonts; chưa đóng gói GD4. Không claim full physical check-in/camera hoặc tất cả 30 business TC GD1 đã passed.

## Sẵn sàng GD5
Token ETM1 format, hash storage, event/detail FK, Active/Used/Cancelled, payment eligibility, unique CheckIns và lock contract đã sẵn cho scanner/check-in ở task sau. GD4 chỉ tạo/hiển thị QR, không ghi nhận tham dự.

## Checklist
- [x] Audit schema/source/policy thực tế, không tạo lại project.
- [x] Free/paid registration, TTL, cancel, retries, history/audit.
- [x] Manual payment RBAC, amount guard, late expiry, refund.
- [x] Unique/idempotent tickets, secure QR/rotation, PNG/PDF.
- [x] Native GUI integrated, worker I/O, role controls + service authorization.
- [x] 147 regression và GD4 unit/SQL/concurrency/GUI executed, evidence trung thực.
- [x] 14-table compatibility, persistence, documentation và source handover.
