# 02. Software Requirements Specification — baseline GD1 v1.0

## Bối cảnh và bên liên quan
Nhà trường/đơn vị tổ chức là chủ hệ thống, Admin quản trị vận hành, Organizer quản lý các sự kiện được giao, Participant đăng ký và dùng vé. DBA quản lý SQL Server, không là vai trò ứng dụng. Phần mềm gồm một desktop client và SQL Server trên LAN; Internet không bắt buộc cho chức năng cốt lõi.

## Thuật ngữ
Registration: một đơn thuộc một user và một event. RegistrationDetail: loại vé, số lượng và giá snapshot. Held: số lượng thuộc đơn Pending (kể cả chờ cleanup). Allocated: số lượng đơn Confirmed. Issued: số bản ghi Tickets đã sinh, kể cả sau hủy nếu báo cáo lịch sử. Available: min(hạn mức loại trừ held/allocated, sức chứa event trừ held/allocated). Paid: đã được Admin xác nhận, không suy ra từ ảnh biên lai. Check-in: một lần chấp nhận vé và ghi CheckIns.

## Hợp đồng yêu cầu
FR-01..FR-09 trong 03 là yêu cầu chức năng bắt buộc. NFR-01..NFR-10 trong 04 là yêu cầu chất lượng mục tiêu GD2. BR-01..BR-18 trong 06 là chính sách dữ liệu. UC-01..UC-15 trong 05 mô tả tương tác; ma trận 10 liên kết kiểm thử.

## Input/output và giao tiếp ngoài
- Người dùng nhập Unicode; giới hạn theo Data Dictionary, trim trước validation, không cắt ngầm dữ liệu.
- Scanner OpenCV nhận khung hình webcam, giải mã QR qua QRCodeDetector; nhập token thủ công cùng validation khi không có camera. Không tải URL hay thực thi nội dung QR.
- QR định dạng `ETM1:<64 ký tự hex thường>`; token là secrets.token_bytes(32). Hash SHA-256 raw bytes để lookup. TicketCode chỉ phục vụ tra cứu hiển thị; không chấp nhận thay token.
- ReportLab xuất PDF A4/vé; qrcode tạo bitmap tại memory; Matplotlib nhúng FigureCanvasQTAgg. Lưu file do user chọn, xác nhận nếu ghi đè, hạn chế file chứa dữ liệu cá nhân.
- SQLAlchemy 2.x + pyodbc, ODBC Driver 18, TLS xác thực chứng chỉ; session riêng mỗi worker, không dùng session trên GUI thread.

## Tính sẵn sàng và lỗi
Mất DB: ngừng thao tác ghi, báo rõ kết quả chưa biết khi timeout sau commit; retry dùng RequestKey/AttemptKey. Mất camera: cho nhập token. Không dùng cache offline để quyết định quyền check-in. Lỗi kỹ thuật hiển thị thông báo tiếng Việt + CorrelationId, không lộ SQL/connection string.

## Vòng đời và chấp nhận GD1
Chuyển trạng thái chỉ theo 06. Không xóa cứng dữ liệu đã liên kết. Tài liệu, 8 Mermaid, 11 bảng và SQL kiểm chứng phải tồn tại, các kết quả kiểm tra được ghi ở 12. Acceptance GD2 yêu cầu chạy test thực trên SQL Server; static tests GD1 không thay thế.

## Quản lý thay đổi
Thay đổi policy sức chứa/hoàn tiền/role phải cập nhật đồng thời 03/05/06/08/10, ERD và migration mới; script bootstrap không tự nâng cấp database có schema cũ. Duyệt baseline GD1 với giảng viên trước GD2.
