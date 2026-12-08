# GD4 — Hướng dẫn sử dụng

Giữ .env/Docker/ODBC18 GD2–GD3. Không cần migration mới. Khi setup mới vẫn chạy --init-db --twice và --migrate-gd3 trước, sau đó --setup-admin nếu chưa có Admin active. Chạy:
```powershell
.\.venv\Scripts\python.exe -m src.main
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
.\.venv\Scripts\python.exe -m src.main --expire-reservations
$env:APP_ENV='test'
$env:DB_NAME='ETM_Test_GD4'
$env:ETM_SQL_TESTS='1'
.\.venv\Scripts\python.exe -m pytest -q --tb=short --junitxml=docs/gd4/pytest_results.xml
```
Native probe cần desktop và cho phép restart duy nhất SQL container project; xóa override env trước để đọc Docker .env phát triển:
```powershell
Remove-Item Env:APP_ENV -ErrorAction SilentlyContinue
Remove-Item Env:DB_NAME -ErrorAction SilentlyContinue
Remove-Item Env:ETM_SQL_TESTS -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe -m tools.verify_gd4_runtime
```
Probe tạo DB/account disposable, không password mặc định; sample output/pdf/gd4_ticket_sample.pdf có QR bị hủy sau kiểm thử, không là vé vận hành. Không tự delete DB/volume.
