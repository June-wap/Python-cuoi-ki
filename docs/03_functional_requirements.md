# 03. Functional Requirements

Mỗi FR là một module bắt buộc; acceptance dưới đây là tiêu chí GD2, chưa tuyên bố đã chạy.

## FR-01 — Authentication & Authorization

- **Mục tiêu:** Xác thực và tạo SessionContext chỉ trong bộ nhớ.
- **Actor:** Tất cả; Admin quản lý credential.
- **Input:** Email, password, context thao tác.
- **Processing Logic:** Chuẩn hóa email, truy vấn user active, verify Argon2id; giới hạn 5 lần sai/15 phút theo tài khoản + máy; kiểm tra role/scope ở service và DB boundary; logout xóa context.
- **Output:** SessionContext(user_id, role), quyền và thông báo chung khi sai.
- **Business Rules:** BR-01, BR-02.
- **Error Handling:** AUTH_INVALID/AUTH_LOCKED/FORBIDDEN; không tiết lộ user có tồn tại; DB unavailable không đăng nhập.
- **Dependencies:** Users, AuditLogs, argon2-cffi.
- **Acceptance Criteria:** Mật khẩu đúng/active cho vào Dashboard; sai/locked bị từ chối; gọi thẳng service ngoài quyền vẫn thất bại.
- **Use Cases:** UC-01, UC-02.

## FR-02 — Event Management

- **Mục tiêu:** Quản lý vòng đời và tìm kiếm sự kiện.
- **Actor:** Admin; Organizer owner/assigned; Participant đọc Published.
- **Input:** Title, venue, organizer, thời gian, capacity, bộ lọc.
- **Processing Logic:** Validate Unicode/thời gian; lưu Draft; xuất bản khi có loại vé hợp lệ; lọc phân trang theo text, ngày, status, capacity, venue, OrganizerName; update kiểm RowVersion.
- **Output:** Danh sách/chi tiết và kết quả tạo/cập nhật/đóng/hủy.
- **Business Rules:** BR-02, BR-03, BR-04, BR-16.
- **Error Handling:** EVENT_TIME_INVALID/STALE_DATA/CAPACITY_CONFLICT; event có đăng ký chỉ hủy mềm.
- **Dependencies:** Events, TicketTypes, EventOrganizers.
- **Acceptance Criteria:** Không truy cập event ngoài scope; EndsAt <= StartsAt bị chặn DB; giảm capacity dưới allocations bị từ chối.
- **Use Cases:** UC-03, UC-04.

## FR-03 — Ticket Type Management

- **Mục tiêu:** Định nghĩa vé miễn phí/trả phí và hạn mức.
- **Actor:** Admin; Organizer theo event.
- **Input:** Name, Price, Quota, SalesOpensAt, SalesClosesAt.
- **Processing Logic:** Giá Decimal >=0, quota>0; cửa sổ bán nằm trong event; tổng quota <= capacity; thay đổi không tác động snapshot đơn cũ; vô hiệu thay xóa loại đã dùng.
- **Output:** Loại vé và số Held/Allocated/Available.
- **Business Rules:** BR-03, BR-04, BR-05.
- **Error Handling:** QUOTA_INVALID/SALE_WINDOW_INVALID/DUPLICATE_NAME; update xung đột trả STALE_DATA.
- **Dependencies:** TicketTypes, Events, Registrations, Details.
- **Acceptance Criteria:** Giá 0 hợp lệ; âm bị chặn; giảm quota thấp hơn held+allocated bị từ chối.
- **Use Cases:** UC-05.

## FR-04 — Registration Management

- **Mục tiêu:** Tạo đơn nguyên tử và theo dõi lịch sử.
- **Actor:** Participant; Admin quản lý; Organizer xem theo scope.
- **Input:** EventId, danh sách TicketTypeId/Quantity, RequestKey; lý do hủy.
- **Processing Logic:** Khóa event trước; kiểm active user/published/sales; cleanup Pending hết hạn; kiểm tổng theo event và từng loại; tính snapshot; tạo Pending + details + history; miễn phí xác nhận/phát hành trong cùng transaction; trả phí giữ 15 phút.
- **Output:** RegistrationCode, TotalAmount, ExpiresAt, trạng thái và lịch sử.
- **Business Rules:** BR-04..BR-09, BR-14.
- **Error Handling:** SOLD_OUT/EXPIRED/REGISTRATION_CLOSED/INVALID_QUANTITY; lỗi bất kỳ rollback; retry cùng key trả cùng đơn.
- **Dependencies:** Events, Types, Registrations, Details, History, PaymentService, TicketService.
- **Acceptance Criteria:** Hai kết nối lấy vé cuối: một đơn thành công, một SOLD_OUT; mixed basket không thành công một phần.
- **Use Cases:** UC-06, UC-07.

## FR-05 — Ticket Management

- **Mục tiêu:** Phát hành và xuất vé QR duy nhất.
- **Actor:** Hệ thống; Participant sở hữu; Admin/Organizer quản lý theo event.
- **Input:** Đơn Confirmed, slot detail/ordinal, yêu cầu PDF/QR.
- **Processing Logic:** Chỉ đơn miễn phí hoặc đủ Paid; mỗi quantity tạo một slot; sinh 32 random bytes, lưu SHA-256; TicketCode UUID unique; retry không thêm slot; xuất lại QR phải rotate token có audit và xác nhận cảnh báo QR cũ hết hiệu lực.
- **Output:** TicketCode, QR hiển thị, PDF và trạng thái.
- **Business Rules:** BR-08, BR-10, BR-11.
- **Error Handling:** NOT_PAID/NOT_CONFIRMED/TOKEN_COLLISION; collision retry có giới hạn; lỗi PDF không rollback vé đã commit.
- **Dependencies:** Tickets, RegistrationDetails, qrcode, ReportLab.
- **Acceptance Criteria:** Số Tickets <= Quantity được DB cưỡng chế; QR không chứa PII; user không đọc được vé của người khác.
- **Use Cases:** UC-08, UC-09.

## FR-06 — Check-in Management

- **Mục tiêu:** Xác minh và ghi nhận một lần tham dự.
- **Actor:** Admin; Organizer owner/assigned.
- **Input:** Event được chọn, ETM1 token từ camera/nhập tay.
- **Processing Logic:** Parse length/prefix/hex; hash bytes; khóa event rồi registration/ticket; kiểm scope, window, event status Published/Closed, registration Confirmed, thanh toán, ticket Active; INSERT CheckIns và UPDATE Used cùng transaction.
- **Output:** Kết quả Accepted hoặc mã từ chối và mốc UTC hiển thị giờ địa phương.
- **Business Rules:** BR-02, BR-08, BR-12, BR-13.
- **Error Handling:** QR_INVALID/WRONG_EVENT/ALREADY_USED/CANCELLED/NOT_PAID/OUTSIDE_WINDOW; không tạo CheckIns khi từ chối; AuditLogs lưu lý do.
- **Dependencies:** OpenCV QRCodeDetector, Tickets, Payments, CheckIns, AuditLogs.
- **Acceptance Criteria:** Quét đồng thời cùng vé chỉ một Accepted; hủy/refund đồng thời được tuần tự hóa bằng khóa event.
- **Use Cases:** UC-10.

## FR-07 — Payment Management

- **Mục tiêu:** Theo dõi xác nhận/hoàn tiền toàn phần thủ công.
- **Actor:** Admin xác nhận; Organizer xem theo event; Participant xem của mình.
- **Input:** RegistrationId, Amount, Method, Reference, AttemptKey.
- **Processing Logic:** Tạo Pending cho đơn trả phí; Admin xác nhận sau đối soát; khóa event kiểm chưa hết hạn và Amount=Total; Paid+Confirmed+issue+history cùng transaction; Failed cho phép attempt mới; Refunded hủy đơn/vé atomically.
- **Output:** Lịch sử attempts Pending/Paid/Failed/Refunded, biên nhận nội bộ.
- **Business Rules:** BR-07, BR-08, BR-14, BR-15.
- **Error Handling:** AMOUNT_MISMATCH/DUPLICATE_PAYMENT/HOLD_EXPIRED/REFUND_DENIED; tiền đến sau expiry đưa vào đối soát, không tự phát hành.
- **Dependencies:** Payments, Registrations, TicketService, AuditLogs.
- **Acceptance Criteria:** Pending không dùng được vé; callback/retry không thu/issue trùng; không partial refund và không refund đã check-in.
- **Use Cases:** UC-11, UC-12.

## FR-08 — Reporting & Statistics

- **Mục tiêu:** Báo cáo chính xác theo scope.
- **Actor:** Admin toàn hệ thống; Organizer theo event; Participant lịch sử riêng.
- **Input:** Khoảng thời gian, event, trạng thái.
- **Processing Logic:** Query aggregate riêng mỗi fact tránh nhân dòng join; net revenue = SUM(Paid.Amount) theo PaidAt, refund theo RefundedAt; attendance = CheckIns/eligible issued tại cutoff; query snapshot nhất quán hoặc report transaction ngắn.
- **Output:** Bảng KPI, Matplotlib chart, PDF, lịch sử tham dự.
- **Business Rules:** BR-02, BR-17.
- **Error Handling:** EMPTY_DATA cho mẫu số 0 hiển thị 0%; EXPORT_DENIED/DB_UNAVAILABLE; luôn ghi thời điểm cutoff.
- **Dependencies:** ReportingService, repositories, Matplotlib, ReportLab.
- **Acceptance Criteria:** Refund không tính doanh thu thuần; không cộng Quantity với số Tickets; organizer không thấy tổng event khác.
- **Use Cases:** UC-13, UC-14.

## FR-09 — User Management

- **Mục tiêu:** Quản trị thông tin, role và khóa tài khoản.
- **Actor:** Admin; tất cả sửa profile/mật khẩu của mình.
- **Input:** UserId, Email, DisplayName, Role, IsActive, RowVersion.
- **Processing Logic:** Tìm kiếm phân trang; unique email; hash mật khẩu mới; bảo vệ Admin active cuối cùng dưới khóa quản trị; role/lock thay đổi audit và buộc session refresh; user sở hữu event không đổi role tùy tiện.
- **Output:** Hồ sơ và trạng thái tài khoản đã kiểm quyền.
- **Business Rules:** BR-01, BR-02, BR-18.
- **Error Handling:** DUPLICATE_EMAIL/LAST_ADMIN/OWNER_TRANSFER_REQUIRED/STALE_DATA; không trả PasswordHash ra DTO.
- **Dependencies:** Users, EventOrganizers, Events, AuditLogs.
- **Acceptance Criteria:** Participant không đổi role; khóa user có hiệu lực ở lần ghi tiếp; không thể khóa Admin cuối.
- **Use Cases:** UC-15.
