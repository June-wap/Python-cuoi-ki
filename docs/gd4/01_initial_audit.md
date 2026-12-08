# GD4 — Audit và quyết định trước triển khai

Đã kiểm README/requirements/.env.example/Compose, 14 ORM tables, repositories/services/RBAC/UoW, MainWindow/Dispatcher, schema core/extension/migration, GD1 SRS/BR/dictionary/UI và báo cáo GD3. SQL verifier thực tế xác nhận core11+extension3 trước sửa. Baseline 147 tests đã chạy; GD4 sẽ giữ nguyên assertions và chạy regression.

## Tái sử dụng và schema thực
Registrations có RequestKey unique(user,key), code UUID, status Pending/Confirmed/Cancelled/Expired, ExpiresAt/ConfirmedAt/Decimal total. Details unique(reg,type), Quantity 1..100, UnitPrice snapshot, FK ghép đúng event/type. Tickets unique code/hash/(detail,ordinal), FK ghép Quantity và ordinal bound, Active/Used/Cancelled. Payments Pending/Paid/Failed/Refunded, one Paid filtered unique, AttemptKey unique, full amount VND. History/Audit có actor/time/reason. Không cần migration GD4; không thay 14 bảng, indexes, credentials hay SQL bootstrap.

## Phạm vi và giải quyết khác biệt
- GD1 chỉ Admin xác nhận thanh toán; yêu cầu GD4 mới cho phép Organizer theo E. GD4 mở confirm/reject cho Admin + Organizer owner/EventOrganizers, Participant không có quyền. Refund toàn phần vẫn Admin-only theo policy GD1.
- Đăng ký mới Participant cho chính mình, Admin/Organizer quản lý scoped records; không giả mạo UserId qua GUI. Organizer được hủy Pending/free trong E theo yêu cầu mới, không tự refund Paid.
- Pending giữ tối đa TTL cấu hình 15 phút và chặn bởi registration/sales close. Hết hạn chuyển Expired, payment Pending→Failed và nhả chỗ cùng transaction; không tự revive.
- Free confirm+issue ngay. Paid/mixed basket giữ toàn bộ chỗ, Pending payment, confirm full amount từ snapshot; tất cả issue sau paid trong cùng transaction. Chỉ là đối soát thủ công, không ngân hàng/gateway.
- QR ETM1:64 lower hex từ 32 random bytes, DB chỉ SHA-256. Token hiện hành giữ RAM sau commit, phải auth + đối chiếu hash mỗi preview/export. Mở lại ở process khác cần rotate có xác nhận, QR cũ hết hiệu lực. Không lưu token thô vào DB/log; PNG/PDF là bearer credential do user chủ động xuất.
- Không sửa details sau commit; thay giỏ bằng hủy và đăng ký mới. Cancel không Used/CheckIns; Paid phải qua Admin refund atomically cancel. Không scan/check-in GD5.

## Transaction và rủi ro
Mọi writer reserve/expire/cancel/pay/issue/rotate lấy event UPDLOCK,HOLDLOCK trước; giờ SQL đọc sau lock, READ COMMITTED + event mutex serialize nhiều process. Recheck scope/status/payment/hash dưới lock. RequestKey retry kiểm payload snapshot, không chiếm thêm quota. Candidate IDs đọc trước lock chỉ là hint, dữ liệu phải đọc lại bằng session mới/refresh.
Race với GD3 quota edits dùng cùng event mutex. Không dựa Python lock để giữ inventory. TTL worker/UI expiry cleanup nhiều instance an toàn; không có process chạy thì pending vẫn chiếm chỗ bảo thủ cho đến cleanup tiếp theo. Direct DB runtime trusted LAN còn là giả định GD2, chưa là production identity boundary.

## Triển khai dự kiến
Thêm repositories/registrations.py, services/registrations.py và tickets.py, utils/ticket_export.py, ui/registration_pages.py, assets/fonts + license, tests/gd4 và docs/gd4/01–12/diagrams. Sửa Settings TTL, MainWindow/main wiring + expiry CLI/timer. Không tạo MainWindow mới, không sửa GD1–GD3 schema hoặc thay test baseline.
