# GD4 — Registration design

Tái sử dụng Registrations/RegistrationDetails, không thêm bảng. Một đơn của một Participant, một event và nhiều loại vé. API create chỉ nhận event_id, list ticket_type_id/quantity và RequestKey; không nhận UserId/price/amount từ participant. Mỗi dòng 1..100, tối đa 50 loại khác nhau, giỏ trùng type bị từ chối. Giá lấy SQL TicketTypes.Price dưới event lock, lưu UnitPrice snapshot; Decimal total được kiểm DECIMAL(18,2).

## Workflow
Create Pending + details + initial history. Free total=0 chuyển Confirmed và phát hành đủ ticket slots trong cùng transaction, không tạo payment amount=0. Paid/mixed tạo Payment Pending full amount và giữ toàn bộ giỏ đến ExpiresAt=min(now+TTL,event close,mọi type sales close). RequestKey unique(user,key); retry cùng payload trả cùng ID/status; payload khác bị IDEMPOTENCY_CONFLICT. Không sửa giỏ đã commit, hủy và tạo đơn mới nếu cần.

## State machine
Pending→Confirmed/Cancelled/Expired; Confirmed→Cancelled sau policy hủy/refund; Cancelled/Expired terminal. Cancel duplicate trả kết quả cũ, không thêm history hoặc giải phóng hai lần. Participant hủy trước event.StartsAt; Admin/Organizer E có thể hủy chưa Used theo policy. Paid cần Admin refund toàn phần, không cancel trực tiếp. Used hoặc CheckIns tồn tại chặn hủy/refund; GD4 không tạo CheckIns.

Details/history/audit cùng UnitOfWork; lỗi sau header/detail/ticket flush rollback toàn bộ. History append-only, không sửa/xóa record cũ. Read/search/filter/pagination 50 theo scope; participant chỉ O, Organizer chỉ E, Admin toàn bộ. Details hiện participant name chỉ trong scope đã cho phép, không đưa vào QR.
