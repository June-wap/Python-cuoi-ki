# 01. Tổng quan dự án

**DEVELOPMENT OF EVENT REGISTRATION AND TICKET MANAGEMENT SOFTWARE** — Phần mềm quản lý đăng ký sự kiện và vé tham dự.

## Mục tiêu và kết quả GD1
Thiết kế ứng dụng desktop Python 3.11+ chạy Windows cho Admin, Organizer và Participant. Chu trình: xuất bản sự kiện → lựa chọn loại vé → giữ chỗ → xác nhận miễn phí/thanh toán → phát hành QR → check-in → thống kê. Chín module được phân tích tại 03; chưa triển khai nghiệp vụ hay GUI GD2.

## Phạm vi
Trong phạm vi: tài khoản/RBAC, sự kiện, loại vé, đăng ký nhiều loại vé trong cùng sự kiện, giữ chỗ 15 phút, vé QR/PDF, check-in online SQL Server, thanh toán toàn phần thủ công, hoàn tiền toàn phần, báo cáo và lịch sử.
Ngoài phạm vi: website, gateway thật, offline check-in, chia thanh toán, chuyển nhượng vé, ghế đánh số theo sơ đồ sân khấu, nhiều tiền tệ, email/SMS và hệ thống nhiều tenant. Ordinal là thứ tự vé trong đơn, không là số ghế.

## Giả định cần xác nhận trước GD2
- Một user có một vai trò chính. Organizer được phân công nhiều sự kiện qua EventOrganizers; OwnerId cũng được quyền quản lý.
- Participant có thể mua nhiều vé; người giữ QR được xem là người sử dụng vé. Chưa thu thập danh tính từng người đi cùng. Không hỗ trợ chuyển chủ đơn.
- VND duy nhất, không thuế/phí/giảm giá. TotalAmount = SUM(Quantity * UnitPrice); Decimal Python, DECIMAL SQL. Giá là snapshot.
- Tất cả ngày giờ DB là UTC, GUI chuyển sang Asia/Ho_Chi_Minh. Khoảng bán dạng [opens, closes), check-in [StartsAt - 60 phút, EndsAt).
- Pending hết hạn vẫn chiếm chỗ cho đến khi transaction cleanup đổi thành Expired. Cách này bảo thủ, không bán vượt nếu worker ngừng.
- Không hủy đơn đã có check-in. Hủy đơn Paid là yêu cầu nghiệp vụ phải hoàn tiền và hủy vé trong cùng transaction sau khi Admin xác nhận đã hoàn thực tế; chưa có cổng hoàn tiền.
- Chỉ môi trường quản lý tin cậy kết nối trực tiếp DB trong đồ án. Phân phối desktop cho người dùng không tin cậy cần bổ sung service trung gian trước production.

## Chỉ số thành công
Không bán vượt sức chứa/hạn mức; mỗi vé check-in tối đa một lần; không lộ credential trong QR/log; đầy đủ traceability FR → UC → BR → test; mọi thay đổi trạng thái quan trọng có audit.

## Rủi ro chính
Direct DB client không tạo ranh giới bảo mật mạnh nếu lộ tài khoản DB. Giảm thiểu bằng Windows identity theo người dùng và stored procedure có xác thực quyền server-side; không tin ActorId do client gửi. Phải thiết kế ánh xạ SQL principal → Users ở GD2 trước triển khai thật.
SQL Server/ODBC/Qt packaging và camera cần kiểm tra trên máy đích. Bộ bàn giao không chứng minh integration thành công khi chưa có môi trường.
