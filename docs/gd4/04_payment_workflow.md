# GD4 — Manual payment workflow

Không có gateway, webhook hoặc kết nối xác minh ngân hàng. Paid nghĩa là Admin/Organizer có quyền đã đối soát thủ công. Payment amount tạo từ registration total/snapshot ở server; chỉ VND/full amount. Participant không thể chọn amount hoặc tự mark Paid. Operator có thể nhập observed amount/reference, nhưng phải khớp full total, payment.Amount và tổng details.

Pending→Paid/Failed; Paid→Refunded; Failed/Refunded terminal. Paid retry cùng payment id là idempotent, không ghi đè operator/time hoặc tạo thêm tickets. Failed cho phép một attempt Pending mới với AttemptKey khi registration Pending chưa expiry; không gia hạn hold. Unique AttemptKey và filtered unique một Paid là lớp bảo vệ DB.

Confirm: scope E/A → lock event → SQL time/expiry → so tiền → Payment Paid + ConfirmedBy/PaidAt/reference → Registration Confirmed/history → ticket slots → audit → commit. Lỗi issuance rollback cả Paid và Confirmed. Reject ghi actor, UpdatedAt, reference, audit; registration giữ Pending đến cancel/expiry hoặc retry.

## Late payment/refund
Tiền đến sau expiry đưa đối soát thủ công bên ngoài, không revive hoặc issue; muốn mua lại phải đăng ký mới và kiểm availability. GD4 không tự chuyển tiền thật. Refund chỉ Admin, full amount, chỉ Paid/Confirmed và chưa Used/CheckIns. Refund status/time + registration/tickets Cancelled + history/audit cùng transaction. Duplicate refund không thực hiện lại. PaidAt giữ nguyên; actor confirmation/refund nguyên gốc được truy vết AuditLogs. DB và thao tác ngân hàng thủ công không có distributed atomicity; operator dùng reference/attempt và đối soát nếu mất response, không tự chuyển tiền lặp.
