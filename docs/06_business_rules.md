# 06. Business Rules và transaction contract

## Quy tắc chuẩn
| ID | Quy tắc | Nơi cưỡng chế |
|---|---|---|
| BR-01 | Không plaintext; Argon2id; tài khoản locked không tạo phiên/ghi; seed locked không password | AuthService, Users CHECK, DB boundary GD2 |
| BR-02 | Admin A, Organizer E, Participant O/P; kiểm active/role lại khi ghi | Service + scope query + SQL principal mapping GD2 |
| BR-03 | Event end>start; registration close<=start; sales của type nằm trong registration window | Event CHECK, cross-table service transaction |
| BR-04 | Held=sum(details của Pending); Allocated=sum(details của Confirmed); Available=min(Quota-HeldType-AllocatedType, Capacity-HeldEvent-AllocatedEvent); không được âm | Event UPDLOCK,HOLDLOCK trong mọi writer; kiểm SUM rồi insert/update |
| BR-05 | Quota>0, Price>=0; sum quota <= event capacity; giảm capacity/quota không dưới commitments | CHECK + service lock event |
| BR-06 | Một đơn một event, nhiều details; Quantity 1..100; giá snapshot bất biến sau commit; TotalAmount=SUM(Quantity*UnitPrice) | Composite FK, CHECK + transaction |
| BR-07 | Pending giữ tối đa 15 phút theo UTC DB; ExpiresAt=min(now+15 phút, event close, mọi type sales close trong giỏ); hết hạn chỉ trở thành Available sau cleanup Expired commit; payment không xác nhận tại/qua ExpiresAt | Transaction + periodic cleanup mỗi 60 giây và cleanup trước reserve |
| BR-08 | Free Confirmed ngay không tạo Payment amount=0; Paid full amount mới Confirmed/issue; Confirmed và toàn bộ issue cùng transaction | Service/SQL boundary GD2 |
| BR-09 | RequestKey unique theo user; retry cùng key cùng payload trả cùng đơn; khác payload trả IDEMPOTENCY_CONFLICT | UNIQUE + service so sánh details/event |
| BR-10 | Mỗi vé có code/hash unique; mỗi detail có Quantity slot 1..Quantity, không tái dùng slot sau hủy | UNIQUE slot, composite FK Quantity, CHECK Ordinal |
| BR-11 | Token 32 byte random, QR ETM1 hex, DB chỉ SHA-256; rotate trước Used có audit, token cũ hết hiệu lực | TicketService; UNIQUE hash; không log raw token |
| BR-12 | Check-in chỉ vé Active, đơn Confirmed, đúng event Published/Closed, trong window, free/đủ Paid và user quản lý event | CheckInService transaction reread sau lock |
| BR-13 | Một TicketId chỉ một CheckIns, insert và Used atomically; duplicate giữ kết quả cũ | UNIQUE CheckIns.TicketId + transaction |
| BR-14 | Hủy trước Used; Pending/Confirmed free có thể Cancelled; Paid cần Refunded cùng transaction rồi hủy đơn/vé; không tái kích hoạt | Cancel/Refund transaction, history |
| BR-15 | Payment Pending→Paid hoặc Failed; Paid→Refunded; Failed/Refunded terminal; một Paid/registration; amount=total; không partial payment/refund | CHECK trạng thái + filtered UNIQUE + service transition |
| BR-16 | Event Draft→Published→Closed→Completed; Draft/Published/Closed→Cancelled theo policy; không Cancelled còn đơn Confirmed/giữ chỗ | EventService phối hợp cleanup/refund; không bulk UPDATE phá invariant |
| BR-17 | Báo cáo không join trực tiếp nhiều fact để SUM; ghi cutoff, UTC range [from,to), không đếm cancelled vào vé hợp lệ | ReportingService |
| BR-18 | Không khóa/hạ quyền Admin active cuối; không đổi role Organizer đang owner/assigned trước chuyển giao | UserService khóa quản trị toàn hệ thống bằng sp_getapplock trong transaction |

## State machines
- Không hủy từng vé riêng lẻ hoặc giảm Quantity sau commit trong baseline: thao tác hủy vé ở UI thực hiện hủy toàn đơn theo policy và cảnh báo tất cả vé liên quan. Cần partial cancellation thì phải mở rộng mô hình allocation trước GD2.
- Registration: tạo Pending → Confirmed / Cancelled / Expired. Confirmed → Cancelled. Cancelled/Expired terminal. Free cũng ghi Pending→Confirmed trong cùng transaction để audit đầy đủ.
- Ticket: Active → Used / Cancelled. Used và Cancelled terminal. Muốn cấp lại QR chỉ đổi hash vé Active, không tạo slot mới.
- Payment: Pending → Paid / Failed; Paid → Refunded. Expire/cancel đơn chuyển mọi Payment Pending sang Failed với audit HOLD_EXPIRED/CANCELLED. Không tạo attempt mới cho terminal registration.
- Event: theo BR-16. Closed chặn đăng ký nhưng vẫn check-in trong window. Completed chỉ sau EndsAt. Hủy event do Organizer chỉ hoàn tất khi không còn paid cần refund; Admin xử lý từng đơn rồi mới Cancelled.

## Transaction đăng ký
`SET XACT_ABORT ON`, TRY/CATCH + ROLLBACK + THROW. Dùng giờ `SYSUTCDATETIME()` sau khi đã lấy khóa, tránh thời gian stale khi đợi. Bắt đầu transaction; đọc user active và quyền; SELECT Events WITH(UPDLOCK,HOLDLOCK) theo PK. Mọi writer ảnh hưởng tồn kho/giá/event/cancel/payment/check-in bắt buộc khóa cùng event trước, cả khi optimistic UI có RowVersion.
Sau khóa: tìm lại RequestKey; nếu đã tồn tại so payload và trả kết quả; cleanup các Pending của event có ExpiresAt<=now, ghi history và fail payment pending. Khóa TicketTypes theo TicketTypeId tăng dần, validate tất cả items và cửa sổ, kiểm SUM chiếm chỗ của Pending+Confirmed (không dựa vào số Tickets). Insert header/details/history; free xác nhận và phát hành; paid giữ Pending. Commit rồi render QR/PDF. Không tính còn chỗ bằng SELECT không khóa rồi INSERT ở transaction khác. Giữ event lock đến commit giúp hai client lấy vé cuối tuần tự; một client đọc tồn kho sau commit của client trước và bị SOLD_OUT.

## Transaction xác nhận/issue và refund
Lookup ID để biết event bên ngoài transaction chỉ là gợi ý; sau lock event phải đọc lại registration/payment và kiểm quan hệ/status. Confirm giữ nguyên commitment: Pending→Confirmed không cộng thêm tồn kho. Xác nhận phải trước ExpiresAt; không trả ghế cho một đơn đã trả tiền nhưng chưa commit phát hành. Unique slot khiến retry không sinh thêm vé. Quantity/details bất biến; mọi chỉnh sửa giỏ dùng hủy đơn cũ và tạo đơn mới.
Refund kiểm không tồn tại CheckIns dưới cùng event lock; Paid→Refunded, Cancelled registration/tickets, history/audit trong một transaction. Tiền thật thủ công và DB không có distributed atomicity: đối soát qua Reference/AttemptKey, không tự chuyển tiền khi retry.

## Transaction check-in và khóa
Lookup hash → event ID; khóa event trước, registration rồi ticket; đọc lại hash sau lock để chống rotate đồng thời. Kiểm scope/event/window/registration/payment/status; INSERT CheckIns rồi UPDATE Tickets. CHECK UNIQUE là lớp bảo vệ cuối. Nếu lỗi SQL hoặc crash trước commit, cả hai bị rollback. Quét thất bại audit bằng transaction riêng sau rollback, gồm mã lý do và metadata tối thiểu, không token. Không log toàn bộ QR.
Thứ tự khóa chung: event PK → ticket types tăng ID nếu cần → registration → detail/payment/ticket tăng ID. Mỗi transaction chỉ một event. Admin chuyển event hàng loạt chia từng event; tác vụ admin cuối dùng khóa quản trị riêng và không giữ event lock. Retry 1205 tối đa 3 lần với cùng key; lock timeout trả BUSY, không hiển thị thành công.

## Giới hạn cưỡng chế GD1
Schema không tự bảo đảm tổng tiền, tổng capacity, quyền, hoặc state transition liên bảng. Các transaction trên và mẫu SQL 05 là hợp đồng bắt buộc để triển khai stored procedures/repositories GD2; chưa có runtime nghiệp vụ. Không cấp quyền ghi trực tiếp cho client vận hành. Tài khoản DBA vẫn có thể phá chính sách bằng DML; 06_verify_schema.sql giúp phát hiện drift/invariant.

## Chỉ số tồn kho và báo cáo
IssuedLifetime=COUNT(Tickets), IssuedEligible=COUNT(Tickets với Status Active/Used của đơn Confirmed hợp lệ), Used=COUNT(CheckIns). Cancelled giữ record lịch sử, không chiếm chỗ. Sau hủy có thể IssuedLifetime > Capacity theo thời gian; điều cấm là commitments hiện tại > Capacity. AttendanceRate=Used/IssuedEligible*100 tại cutoff, mẫu số 0→0%. Doanh thu thuần trong kỳ = khoản thu có PaidAt trong kỳ (kể cả sau đó Refunded) trừ hoàn có RefundedAt trong kỳ; tổng toàn đời = SUM(Paid.Amount), không tính Pending/Failed/Refunded. Báo cáo hồi cứu commitments/eligible cần history trạng thái; snapshot hiện tại không tự phản ánh quá khứ.
