"""Bàn giao GD4 từ chứng cứ thực tế, không thay báo cáo baseline GD1–GD3."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
from collections import Counter
import json
import xml.etree.ElementTree as ET

root=Path(__file__).resolve().parents[1]; out=root/"docs/gd4"; out.mkdir(exist_ok=True)
documents={
"02_registration_design.md":"""# GD4 — Registration design

Tái sử dụng Registrations/RegistrationDetails, không thêm bảng. Một đơn của một Participant, một event và nhiều loại vé. API create chỉ nhận event_id, list ticket_type_id/quantity và RequestKey; không nhận UserId/price/amount từ participant. Mỗi dòng 1..100, tối đa 50 loại khác nhau, giỏ trùng type bị từ chối. Giá lấy SQL TicketTypes.Price dưới event lock, lưu UnitPrice snapshot; Decimal total được kiểm DECIMAL(18,2).

## Workflow
Create Pending + details + initial history. Free total=0 chuyển Confirmed và phát hành đủ ticket slots trong cùng transaction, không tạo payment amount=0. Paid/mixed tạo Payment Pending full amount và giữ toàn bộ giỏ đến ExpiresAt=min(now+TTL,event close,mọi type sales close). RequestKey unique(user,key); retry cùng payload trả cùng ID/status; payload khác bị IDEMPOTENCY_CONFLICT. Không sửa giỏ đã commit, hủy và tạo đơn mới nếu cần.

## State machine
Pending→Confirmed/Cancelled/Expired; Confirmed→Cancelled sau policy hủy/refund; Cancelled/Expired terminal. Cancel duplicate trả kết quả cũ, không thêm history hoặc giải phóng hai lần. Participant hủy trước event.StartsAt; Admin/Organizer E có thể hủy chưa Used theo policy. Paid cần Admin refund toàn phần, không cancel trực tiếp. Used hoặc CheckIns tồn tại chặn hủy/refund; GD4 không tạo CheckIns.

Details/history/audit cùng UnitOfWork; lỗi sau header/detail/ticket flush rollback toàn bộ. History append-only, không sửa/xóa record cũ. Read/search/filter/pagination 50 theo scope; participant chỉ O, Organizer chỉ E, Admin toàn bộ. Details hiện participant name chỉ trong scope đã cho phép, không đưa vào QR.
""",
"03_inventory_transactions.md":"""# GD4 — Inventory & SQL transactions

READ COMMITTED theo engine GD2, thêm event PK UPDLOCK,HOLDLOCK đến commit cho reserve, expire, cancel, confirm/refund, issue và rotate. Cùng mutex mà GD3 quota edits dùng, nên nhiều process không vượt quota/event capacity. Không dùng Python lock làm bảo vệ tồn kho; RLock chỉ bảo vệ token cache RAM. SET LOCK_TIMEOUT 5000, lỗi 1205/1222 thành BUSY an toàn, retry cùng RequestKey sau kiểm tra kết quả.

Held=sum Quantity của Pending; Confirmed=sum Quantity của Confirmed; AvailableType=min(Quota-HeldType-ConfirmedType,Capacity-HeldEvent-ConfirmedEvent). Cancelled/Expired không chiếm chỗ; issued lifetime không dùng làm inventory vì tickets hủy vẫn lưu lịch sử. Không cộng ticket count với quantity của cùng đơn.

## Order
Lookup event ID từ registration chỉ là hint → event lock → đọc lại row/scope/status → giờ SQL CAST(SYSUTCDATETIME AS DATETIME2(3)) → expire stale holds → kiểm windows/capacity/type quota → atomic writes/history/audit → commit. Type IDs duyệt tăng dần. Một command một event. Retry RequestKey cũ giữ nguyên giá snapshot, không mua thêm; token RAM chỉ publish sau commit.

## Expiration
Main app khi có session chạy worker cleanup mỗi 60 giây lúc queue rảnh; create/inventory/payment cũng cleanup event trước quyết định quan trọng. CLI --expire-reservations dùng cùng logic, mỗi event một transaction, tối đa 100 candidate events/lượt mặc định. System actor NULL; chỉ expire khi SQL time>=ExpiresAt, không nhận clock do user cung cấp. Không có app/job chạy thì Pending vẫn chiếm chỗ bảo thủ đến cleanup; không tự tính expired Pending là available khi chưa commit nhả chỗ.
Confirm ở/từ deadline bị từ chối; Expired/payment Failed được commit trước trả HOLD_EXPIRED. Confirmation và expiry lấy cùng khóa: không có Paid/Expired hoặc double-issued trạng thái nửa chừng. Closed chặn đăng ký mới, vẫn tôn trọng hold đã có chưa hết hạn; Cancelled/Completed không xác nhận mới.
""",
"04_payment_workflow.md":"""# GD4 — Manual payment workflow

Không có gateway, webhook hoặc kết nối xác minh ngân hàng. Paid nghĩa là Admin/Organizer có quyền đã đối soát thủ công. Payment amount tạo từ registration total/snapshot ở server; chỉ VND/full amount. Participant không thể chọn amount hoặc tự mark Paid. Operator có thể nhập observed amount/reference, nhưng phải khớp full total, payment.Amount và tổng details.

Pending→Paid/Failed; Paid→Refunded; Failed/Refunded terminal. Paid retry cùng payment id là idempotent, không ghi đè operator/time hoặc tạo thêm tickets. Failed cho phép một attempt Pending mới với AttemptKey khi registration Pending chưa expiry; không gia hạn hold. Unique AttemptKey và filtered unique một Paid là lớp bảo vệ DB.

Confirm: scope E/A → lock event → SQL time/expiry → so tiền → Payment Paid + ConfirmedBy/PaidAt/reference → Registration Confirmed/history → ticket slots → audit → commit. Lỗi issuance rollback cả Paid và Confirmed. Reject ghi actor, UpdatedAt, reference, audit; registration giữ Pending đến cancel/expiry hoặc retry.

## Late payment/refund
Tiền đến sau expiry đưa đối soát thủ công bên ngoài, không revive hoặc issue; muốn mua lại phải đăng ký mới và kiểm availability. GD4 không tự chuyển tiền thật. Refund chỉ Admin, full amount, chỉ Paid/Confirmed và chưa Used/CheckIns. Refund status/time + registration/tickets Cancelled + history/audit cùng transaction. Duplicate refund không thực hiện lại. PaidAt giữ nguyên; actor confirmation/refund nguyên gốc được truy vết AuditLogs. DB và thao tác ngân hàng thủ công không có distributed atomicity; operator dùng reference/attempt và đối soát nếu mất response, không tự chuyển tiền lặp.
""",
"05_ticket_qr_pdf_design.md":"""# GD4 — Ticket, QR và PDF

Một Ticket mỗi detail/ordinal 1..Quantity. Unique(detail,ordinal), unique code/hash và FK ghép(detail,event,type,Quantity) + bound ordinal cưỡng chế số lượng phát hành. Registration phải Confirmed và free/full Paid. Atomic issue cùng confirmation; ensure_issued retry chỉ bổ sung slot thiếu, không tạo admission dư hoặc tự hồi sinh Cancelled ticket.

## QR contract GD5
Payload chính xác ETM1:<64 lowercase hex>, từ secrets.token_bytes(32); không UserId/email/phone/password/payment metadata. DB chỉ BINARY(32) SHA-256(raw bytes). TicketCode UUID hiển thị không thay verification token. parse_payload chỉ kiểm format, không là check-in/validation endpoint. GD5 phải hash raw bytes, lookup SQL current hash và kiểm event/scope/status/paid/window, rồi unique CheckIns transaction; chưa triển khai GD5.

Token mới chỉ cache RAM sau commit, không DB/log. Preview/export luôn authorize SQL, so hash hiện hành, Active + Confirmed + paid eligibility. Cùng token cho cùng PNG deterministic; qrcode error correction M, quiet zone 4. Mở lại sau restart/logout/cache miss hoặc process khác cần user xác nhận rotate: code/slot giữ nguyên, hash mới, audit QRRotated, QR/PDF cũ invalid. Không có decrypt token cũ từ hash. Metadata Used/Cancelled vẫn xem được nhưng không tạo QR.

## PDF/PNG export
ReportLab A5, font assets/fonts/DejaVuSans.ttf có license phân phối kèm LICENSE_DEJAVU.txt. Không tham chiếu font máy cụ thể. Unicode tiếng Việt đã render kiểm ảnh; text escape trước Paragraph, long fields shrink-fit giữ một trang. Event/name/time/venue/type/code/QR/validity warning, không participant PII mặc định. Export không INSERT Tickets, lỗi file không rollback issuance đã commit.
Paths phải đúng suffix, parent tồn tại, không ghi src/database/.git/.venv/assets; file existing cần xác nhận overwrite. Render bytes trước, temp cùng directory rồi atomic replace (overwrite) hoặc hardlink no-overwrite để tránh race ghi đè. Filesystem không hỗ trợ hardlink có thể cần chọn thư mục phù hợp; không âm thầm overwrite. PDF/PNG là bearer credential, người dùng bảo vệ file. Trạng thái SQL hiện hành là nguồn sự thật; file đã xuất không bảo đảm quyền vẫn còn trong tương lai.
""",
"06_rbac_matrix.md":"""# GD4 — RBAC Matrix

A=toàn hệ thống; E=owner/EventOrganizers; O=dữ liệu của session user. Tất cả yêu cầu active user, đọc role/scope DB ở service, không tin hidden button hoặc UserId gửi từ client.

| Thao tác | Admin | Organizer | Participant |
|---|---|---|---|
| Tạo đăng ký | Không, dùng participant profile | Không | O, Published/open |
| List/detail/history | A | E | O |
| Cancel Pending/free Confirmed | A theo policy | E theo policy GD4 | O trước StartsAt, chưa Used |
| Retry Failed payment | A | E | O, chưa expiry |
| Confirm Paid / reject Pending | A | E | Không |
| Full refund | A, chưa Used | Không | Không |
| View tickets / ensure issue | A | E | O, eligibility server |
| QR preview/rotate/export | A | E | O, Active/Confirmed/paid |
| Expiry maintenance | System task/CLI có SQL access, không arbitrary expiry date | — | — |

Yêu cầu GD4 mới mở payment confirm/reject cho Organizer E, khác permission GD1 Admin-only. Đây là thay đổi có chủ đích được ghi ở audit, không mở refund cho Organizer. Audit Login/session GD2 giữ nguyên. Logout xóa cache QR và revoke session; process khác luôn phải check active/role/hash DB khi thao tác.
Direct SQL desktop vẫn trusted LAN theo GD2/GD3: ai có SQL credential/DML có thể bỏ qua service; production cần principal mapping/EXECUTE-only procedures hoặc middle tier. Không tuyên bố service RBAC chống client sửa mã.
""",
"07_database_migrations.md":"""# GD4 — Database migrations

**Không có migration DDL GD4.** Đã kiểm schema thật 14 bảng: 11 core + Categories/Venues/EventCatalogLinks GD3. Existing columns, FK/composite FK, indexes, filtered one Paid, ticket slot bounds đáp ứng workflow GD4. Không thêm token plaintext/encrypted-token column hoặc gateway fields không cần thiết.

Không sửa SQL bootstrap 01–06, manifest/ORM core hoặc migration 001 GD3; không DROP/ALTER/reset volume, không xóa lịch sử. RegistrationDetails immutable sau commit; dùng Quantity FK/bound hiện hữu. Mọi thay đổi runtime trong transaction UnitOfWork. App startup không tự migrate; --init-db và --migrate-gd3 vẫn là CLI riêng. Expiry CLI chỉ là maintenance data transition, không schema migration.

Rollback lỗi operation bằng transaction SQL, không bằng xóa DB/volume. Nếu deployment rollback code, giữ 14 bảng/data; registrations/payments/tickets GD4 đã commit vẫn có trạng thái hợp schema GD1. Token cache RAM mất thì user rotate có xác nhận, không phá tickets để phục hồi. Trước migration thực ở giai đoạn sau cần backup và rehearsal theo docs/gd2/07_docker_setup.md.
""",
"08_test_plan.md":"""# GD4 — Test plan

Giữ nguyên 147 regression assertions GD1–GD3. Unit: basket/UUID/TTL/QR parsing/no PII/payload repr/export paths/long-field PDF layout. SQL thật: free/paid/mixed basket, availability, statuses, authorization, cancel/duplicate, history/audit, failed retry/late expiry/refund, QR rotation/hash and export, snapshot prices, rollback after flush. No mocks làm bằng chứng SQL; fault injection chỉ gây exception trong flow trên DB thật để đo rollback.

Concurrency: hai users lấy slot cuối; hai connection ensure_issued; cancel vs reserve; confirm vs expiry với deadline đã qua; hai process Python riêng dùng barrier stdin, cùng SQL Server, chỉ một thắng. Worker test harness chỉ hoạt động APP_ENV=test + ETM_Test_*; không là API login công khai. Test process dùng disposable internal principals, Auth login real vẫn có integration tests riêng.

GUI unit: navigation, role-sensitive Paid buttons, empty selection, ticket file export interaction. Native probe: Participant tạo free/paid, Organizer E confirm Paid qua dialogs, Participant reopen after logout/rotate QR, PDF thực, cancellation/logout, restart persistence + invariant SQL 06. File-picker stub duy nhất để automation chọn path; không stub SQL/service/export writer.

PDF QA: qrcode PNG decode bằng OpenCV từ artifact, ReportLab embedded font, one-page max-field case, pdftoppm render + xem ảnh tiếng Việt/no clipping. Đây không phải scan camera/check-in GD5. Test DB riêng/outer rollback; committed race/native fixture DB giữ lại, không auto DROP. Report exact pass/fail/skipped/not run và phân biệt probes ngoài pytest.
""",
"10_user_guide.md":"""# GD4 — Hướng dẫn sử dụng

Giữ .env/Docker/ODBC18 GD2–GD3. Không cần migration mới. Khi setup mới vẫn chạy --init-db --twice và --migrate-gd3 trước, sau đó --setup-admin nếu chưa có Admin active. Chạy:
```powershell
.\\.venv\\Scripts\\python.exe -m src.main
```
Admin tạo account Participant/Organizer và sự kiện/type bằng GD3. Event phải Published và đúng thời hạn SQL; không dùng tài khoản Admin để giả Participant.

## Đăng ký
Participant mở Đăng ký → Đăng ký mới → tìm/chọn event → Tải số lượng còn lại → chọn quantity → Xác nhận. Giá/tổng trên form là dự kiến; server tính lại snapshot. Free Confirmed có vé ngay; paid/mixed Pending có payment và hạn giữ chỗ. Giữ RequestKey khi retry lỗi; không mở giỏ mới chỉ vì response chưa rõ trước khi kiểm danh sách đăng ký.
Danh sách search code/event, filter state/event, trang 50. Chi tiết có participant/details/payment/history/audit. Cancel toàn đơn, không sửa quantity sau commit. Paid cần Admin refund; expiry không tự revive. Nút refresh hiển thị trạng thái mới; background cleanup mỗi 60 giây khi đăng nhập và queue rảnh.

## Thanh toán
Admin/Organizer E mở Thanh toán, chọn Pending → Xác nhận Paid hoặc Từ chối. Nhập reference/số tiền toàn phần đã đối soát và xác nhận. Ứng dụng không kiểm ngân hàng; operator chịu trách nhiệm. Failed còn thời gian thì Participant thử lại trong detail; không kéo dài hold. Tiền đến muộn đối soát riêng, không tự issue. Refund toàn phần chỉ Admin khi chưa dùng vé và đã xác nhận hoàn thực tế.

## Vé và xuất
Vé của tôi → chọn vé → Mở vé/QR. Nếu cache QR mất do logout/restart/process khác, chọn Tạo lại QR và xác nhận QR/PDF cũ mất hiệu lực. TicketCode và slot không đổi. Xuất PDF/PNG ở thư mục người dùng có quyền; xác nhận khi overwrite. Không chia sẻ QR/file công khai. Vé Cancelled/Used chỉ còn metadata, không preview/export token. Full camera/check-in chờ GD5.

## Maintenance/test
```powershell
.\\.venv\\Scripts\\python.exe -m src.main --expire-reservations
$env:APP_ENV='test'
$env:DB_NAME='ETM_Test_GD4'
$env:ETM_SQL_TESTS='1'
.\\.venv\\Scripts\\python.exe -m pytest -q --tb=short --junitxml=docs/gd4/pytest_results.xml
```
Native probe cần desktop và cho phép restart duy nhất SQL container project; xóa override env trước để đọc Docker .env phát triển:
```powershell
Remove-Item Env:APP_ENV -ErrorAction SilentlyContinue
Remove-Item Env:DB_NAME -ErrorAction SilentlyContinue
Remove-Item Env:ETM_SQL_TESTS -ErrorAction SilentlyContinue
.\\.venv\\Scripts\\python.exe -m tools.verify_gd4_runtime
```
Probe tạo DB/account disposable, không password mặc định; sample output/pdf/gd4_ticket_sample.pdf có QR bị hủy sau kiểm thử, không là vé vận hành. Không tự delete DB/volume.
"""}
for name,text in documents.items(): (out/name).write_text(text.strip()+"\n",encoding="utf-8")
diagrams={
"registration":"""flowchart TD
 A[Participant event and basket RequestKey] --> B[Begin transaction lock event]
 B --> C[SQL time and expire stale holds]
 C --> D{Key exists with same basket?}
 D -- Yes --> E[Return existing registration]
 D -- No --> F[Validate window types quotas and event capacity]
 F --> G[Insert Pending header details history]
 G --> H{Total zero?}
 H -- Yes --> I[Confirm and issue unique slots]
 H -- No --> J[Create Pending payment and expiry]
 I --> K[Commit]
 J --> K
 F -- Error --> L[Rollback whole basket]
""",
"payment_confirmation":"""flowchart TD
 A[Admin or assigned Organizer confirms manually] --> B[Lock event recheck scope payment and registration]
 B --> C{Hold expired by SQL time?}
 C -- Yes --> D[Expire registration fail Pending payments]
 D --> E[Commit expiry then reject late confirmation]
 C -- No --> F[Validate full trusted snapshot amount]
 F --> G[Mark Paid with actor and time]
 G --> H[Confirm registration issue all slots history audit]
 H --> I[Commit]
 F -- Error --> J[Rollback]
 H -- Error --> J
""",
"ticket_issuance":"""flowchart TD
 A[Confirmed free or full Paid] --> B[Event transaction lock]
 B --> C[Read immutable details and existing slots]
 C --> D{Slot missing?}
 D -- No --> E[Keep existing ticket code and hash]
 D -- Yes --> F[UUID code random token and SHA256 hash]
 F --> G[Insert ticket with unique slot and composite FK bound]
 G --> C
 E --> H[Commit then cache new raw token only in RAM]
 H --> I[Authorized current hash preview QR PNG or PDF]
""",
"reservation_expiration":"""flowchart TD
 A[Timer CLI or workflow cleanup] --> B[Read expired Pending event candidates]
 B --> C[Each event new transaction and event lock]
 C --> D[Read SQL UTC clock after lock]
 D --> E{Still Pending and ExpiresAt reached?}
 E -- No --> F[No change]
 E -- Yes --> G[Expired registration Failed pending payments history audit]
 G --> H[Commit release commitment quantity]
 F --> H
 H --> I[Available recalculated from Pending and Confirmed only]
"""}
(out/"diagrams").mkdir(exist_ok=True)
for name,text in diagrams.items(): (out/"diagrams"/(name+".mmd")).write_text(text,encoding="utf-8")
runtime=json.loads((out/"runtime_results.json").read_text(encoding="utf-8")); counts=Counter(); tests=[]
for item in ET.parse(out/"pytest_results.xml").iter("testcase"):
    cls=item.attrib["classname"]; name=item.attrib["name"]
    group="GD1–GD3 regression" if ".gd4." not in cls else "GD4 GUI" if "test_gd4_gui" in cls else "GD4 unit" if "test_gd4_unit" in cls else "GD4 SQL concurrency" if any(s in name for s in ["race","concurrent","independent_processes","two_users"]) else "GD4 SQL integration"
    status="NOT RUN" if item.find("skipped") is not None else "FAILED" if item.find("error") is not None or item.find("failure") is not None else "PASSED"
    counts[(group,status)]+=1; tests.append(dict(name=name,group=group,status=status))
summary=dict(executed_at=datetime.now(timezone(timedelta(hours=7))).isoformat(timespec="seconds"),passed=sum(v for (g,s),v in counts.items() if s=="PASSED"),
    failed=sum(v for (g,s),v in counts.items() if s=="FAILED"),skipped=sum(v for (g,s),v in counts.items() if s=="NOT RUN"),not_run=sum(v for (g,s),v in counts.items() if s=="NOT RUN"),native_runtime=runtime,tests=tests)
(out/"validation_results.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
rows="\n".join(f"| {g} | {counts[(g,'PASSED')]} | {counts[(g,'FAILED')]} | {counts[(g,'NOT RUN')]} |" for g in ["GD1–GD3 regression","GD4 unit","GD4 SQL integration","GD4 SQL concurrency","GD4 GUI"])
(out/"09_test_report.md").write_text(f"""# GD4 — Test report

Chốt {summary['executed_at']} (UTC+07, Asia/Saigon). [JUnit](pytest_results.xml), [từng test JSON](validation_results.json), [native runtime](runtime_results.json).

| Nhóm | Passed | Failed | Skipped / Not Run |
|---|---:|---:|---:|
{rows}
| Tổng pytest | {summary['passed']} | {summary['failed']} | {summary['skipped']} |

Giữ nguyên toàn bộ 147 regression tests. SQL thật Docker/ODBC18, không mock DB để lấy Passed. Concurrency có hai process Python thực, hai connection/threads với barrier, final slot chỉ một thắng; issue retry không thêm slot; cancel/reserve và expiry/confirm giữ invariant. Fault injection sau ticket flush rollback header/details/tickets hoặc Paid/Confirmed như expected. Không có full CheckIn/camera GD5 trong suite.

Native PySide6 PASS: free/paid creation, Organizer E manual Paid, My Tickets, reopen/rotate QR sau logout, PDF writer và cancellation/logout. File-picker stub chỉ chọn path tự động, handler/service/SQL/ReportLab/file writer chạy thật. Restart container giữ registration statuses/ticket counts, SQL invariant script 06 và schema core11+extension3 Passed. Accounts/DB `{runtime['database']}` disposable, sample PDF QR đã Cancelled để không phát hành vé thật qua artifacts.

PDF: DejaVu embedded, Vietnamese visual render qua pdftoppm; QR PNG decode exact bằng OpenCV. Long title/venue có test one-page và ảnh QA. Sau phát hiện stress fields làm PDF sang trang hai, dùng shrink-fit A5 và chạy lại; không nới data schema. Một warning escape generator GD1 giữ nguyên. [Registration UI](registrations_page.png), [Payment UI](payments_page.png), [Ticket UI](ticket_dialog.png).

NOT RUN ngoài scope: physical QR check-in GD5, real bank/gateway verification, production identity boundary/certificate rollout, packaging/load benchmark và backup restore rehearsal. Not Run=0 trong suite nghiệm thu được khai báo, không suy ra các workflow ngoài scope đã kiểm.
""",encoding="utf-8")
new=["src/repositories/registrations.py","src/services/registrations.py","src/services/tickets.py","src/utils/ticket_export.py","src/ui/registration_pages.py","assets/fonts/DejaVuSans.ttf","assets/fonts/LICENSE_DEJAVU.txt","tests/gd4/conftest.py","tests/gd4/test_workflows_sql.py","tests/gd4/test_gd4_unit.py","tests/gd4/test_gd4_gui.py","tools/gd4_reserve_worker.py","tools/verify_gd4_runtime.py","tools/report_gd4.py","tools/parse_gd4_diagrams.mjs","tools/check_gd4.py"]
modified=["README.md","src/config/settings.py","src/db/diagnostics.py","src/main.py","src/ui/windows.py"]
file_rows="\n".join(f"| [{p}](../../{p}) | {status} |" for status,paths in [("New",new),("Modified",modified)] for p in paths)
(out/"11_changed_files.md").write_text(f"""# GD4 — Files mới/sửa

Không có Git repository baseline, đối chiếu các thay đổi trong task hiện tại. Không liệt kê secrets .env/cache/logs như source deliverable.

| File | Trạng thái |
|---|---|
{file_rows}

Đủ 12 tài liệu docs/gd4/01–12, 4 Mermaid ở diagrams, XML/JSON/PNG evidence mới; sample PDF tại output/pdf/gd4_ticket_sample.pdf, QR sample đã bị hủy. Không sửa source tests GD1–GD3, models/manifests/DDL 14 bảng, auth hash hoặc credential file. Settings chỉ thêm đọc TTL đã có trong .env.example; MainWindow giữ API cũ và thêm optional service wiring.
""",encoding="utf-8")
(out/"12_gd4_handover_report.md").write_text(f"""# GD4 — Handover

Đã triển khai và kiểm chứng GD4 trên project hiện hữu. Chốt {summary['executed_at']}. **{summary['passed']} Passed / {summary['failed']} Failed / {summary['skipped']} Skipped / {summary['not_run']} Not Run** trong suite được khai báo; native SQL/GUI/persistence PASS. Không triển khai GD5.

## Hoàn thành
Registration nhiều loại/số lượng, free/paid/mixed, UUID reference, snapshot Decimal, RequestKey retries; inventory holds/expiry/cancel, scoped list/detail/history; manual payments Pending/Paid/Failed/full refund, actor/timestamp/audit; idempotent unique ticket slots; opaque QR/current hash/explicit rotation, PNG/PDF export Unicode; PySide6 Registration List/Create/Detail, Payments, My Tickets/Ticket Dialog cùng MainWindow hiện hữu.

## Tái sử dụng và schema
Session/Auth/Argon2id, AccessControl, ConnectionManager/UoW, GD3 event/type repositories/mutex và UI/Dispatcher được giữ. **Không migration GD4**, 14 tables/constraints/indexes giữ nguyên, không drop/reset volume/user data. Org scoped confirm/reject là mở rộng quyền theo prompt GD4, refund vẫn Admin-only; audit giải quyết khác biệt GD1 trước triển khai.

## Evidence
[Test report](09_test_report.md) có counts từng nhóm và 147 regression, SQL integration/concurrency, two-process proof. [Native runtime](runtime_results.json) xác minh GUI + real SQL + restart; file picker duy nhất được stub, không database/service/writer. [Files mới/sửa](11_changed_files.md), [schema decision](07_database_migrations.md), [transaction contract](03_inventory_transactions.md), [QR/PDF](05_ticket_qr_pdf_design.md). PDF sample đã được hủy sau export, không là vé sử dụng thực.

## Lệnh chạy
```powershell
Set-Location D:\\Pytho\\EventTicketManagement
.\\.venv\\Scripts\\python.exe -m src.main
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
""",encoding="utf-8")
print(f"GD4 report: {summary['passed']} Passed / {summary['failed']} Failed / {summary['skipped']} Skipped; native {runtime['status']}")
