# 09. GUI Screen Planning và wireframes

Đặc tả PySide6 Qt Widgets, chưa lập trình full GUI. Mọi màn hình dùng theme sáng: background #F5F7FB, surface #FFFFFF, primary #2563EB, text #172033, success #15803D, warning #B45309, error #B91C1C. Font Segoe UI 10–11pt, spacing 8/16/24px; trạng thái luôn có text/icon, không chỉ dựa vào màu. Shell tối thiểu 1280×800, sidebar 220px, topbar 64px; cho resize và DPI 150%. Bảng QTableView zebra rows, sort server-side, pagination 50; loading/error/empty state rõ ràng. Form có inline error, toast success và focus vào lỗi đầu tiên.

Wireframe ký tự trong từng màn hình để đưa vào báo cáo mà không cần công cụ render. Table Columns là tập cột khả dụng, có thể ẩn theo vai trò/kích thước; field hệ thống read-only.

## UI-01 — Login Screen

- **Mục đích:** Xác thực trước khi mở shell.
- **Layout:** Card giữa màn hình, logo/tên app, thông báo bên dưới.
- **UI Components:** QLineEdit email/password echo Password; QLabel; QCheckBox hiện mật khẩu không ghi nhớ mật khẩu.
- **Fields:** Email, Password.
- **Buttons:** Đăng nhập; Thoát; hiện/ẩn password.
- **Table Columns:** Không có bảng.
- **User Actions:** Nhập, Enter để login; disable nút khi worker chạy.
- **Validation Rules:** Email bắt buộc <=254, password không trim; generic error.
- **Permissions:** Tất cả trước session.
- **Navigation:** Thành công → UI-02; logout → UI-01.

```text
+----------------------------------------------------+
|              EVENT TICKET MANAGEMENT               |
|                 [Email__________]                  |
|                 [Password_______] [Show]            |
|                 [Dang nhap] [Thoat]                 |
|                 Loi / dang xu ly                    |
+----------------------------------------------------+
```

## UI-02 — Main Dashboard

- **Mục đích:** Tóm tắt theo vai trò.
- **Layout:** Sidebar trái 220px, topbar search/profile, 4 KPI và recent table.
- **UI Components:** QMainWindow, QStackedWidget, cards, QTableView.
- **Fields:** Search; date range; event scope.
- **Buttons:** Refresh; xem chi tiết; logout.
- **Table Columns:** Event, StartsAt, Registrations, IssuedEligible, Used, Status.
- **User Actions:** Chọn event, mở tác vụ, filter.
- **Validation Rules:** Khoảng ngày from<to; scope không lấy từ UI đơn thuần.
- **Permissions:** Admin A; Organizer E; Participant O/P, KPI cá nhân.
- **Navigation:** Sidebar UI-03/06/08/09/10/11 theo quyền.

```text
+----------+------------------------------------------------+
|          | Search / Profile                     Logout    |
| SIDEBAR  +------------------------------------------------+
| Dashboard| UI-02: Main Dashboard                      |
| Events   | [Filters / event / date] [Primary action]       |
| Register | [Main table / form / camera]                   |
| Check-in | [Details / summary / QR / results]             |
| Reports  | [Status / validation]               [Back]     |
+----------+------------------------------------------------+
```

## UI-03 — Event Management Screen

- **Mục đích:** Tìm, tạo và quản lý event.
- **Layout:** Filter hàng trên, toolbar, bảng và pagination.
- **UI Components:** QLineEdit, QComboBox, QDateTimeEdit, QTableView, edit dialog.
- **Fields:** Title, Description, Venue, OrganizerName, OwnerId, Opens/Closes, Starts/Ends, Capacity, Status.
- **Buttons:** Tạo; Sửa; Xuất bản; Đóng; Hủy; Tìm; Reset.
- **Table Columns:** Code, Title, Venue, Organizer, StartsAt, Capacity, Available, Status.
- **User Actions:** Search/filter thời gian, trạng thái, sức chứa, địa điểm, tổ chức; sort; CRUD có soft delete.
- **Validation Rules:** Required/length; end>start; cửa sổ hợp lệ; capacity>0 và >= commitments; RowVersion.
- **Permissions:** Admin A, Organizer E; Participant chỉ danh sách Published.
- **Navigation:** Double click → UI-04; type action → UI-05.

```text
+----------+------------------------------------------------+
|          | Search / Profile                     Logout    |
| SIDEBAR  +------------------------------------------------+
| Dashboard| UI-03: Event Management Screen             |
| Events   | [Filters / event / date] [Primary action]       |
| Register | [Main table / form / camera]                   |
| Check-in | [Details / summary / QR / results]             |
| Reports  | [Status / validation]               [Back]     |
+----------+------------------------------------------------+
```

## UI-04 — Event Detail Screen

- **Mục đích:** Xem thông tin và bắt đầu đăng ký.
- **Layout:** Header event; thông tin trái; chọn vé phải; tổng tiền dưới.
- **UI Components:** QLabel rich text an toàn/plain text, QSpinBox, type table, summary card.
- **Fields:** Event metadata read-only; TicketTypeId, Quantity; countdown từ server.
- **Buttons:** Đăng ký; Quản lý loại vé; Danh sách đăng ký; Quay lại.
- **Table Columns:** Type, Price, Quota, Held, Allocated, Available, SalesClosesAt.
- **User Actions:** Chọn nhiều loại, xem tổng, submit RequestKey một lần.
- **Validation Rules:** Quantity 1..100; ít nhất một dòng; server tính lại giá/stock; không dùng countdown làm quyền.
- **Permissions:** P đọc/đăng ký; A/E quản lý theo matrix.
- **Navigation:** Đăng ký → UI-06; miễn phí vé → UI-07.

```text
+----------+------------------------------------------------+
|          | Search / Profile                     Logout    |
| SIDEBAR  +------------------------------------------------+
| Dashboard| UI-04: Event Detail Screen                 |
| Events   | [Filters / event / date] [Primary action]       |
| Register | [Main table / form / camera]                   |
| Check-in | [Details / summary / QR / results]             |
| Reports  | [Status / validation]               [Back]     |
+----------+------------------------------------------------+
```

## UI-05 — Ticket Type Management Screen

- **Mục đích:** Thiết lập giá và hạn mức.
- **Layout:** Bảng trái, form type phải.
- **UI Components:** QTableView, QDoubleSpinBox decimals=2, QSpinBox, QDateTimeEdit, QCheckBox.
- **Fields:** Name, Price, Quota, SalesOpensAt, SalesClosesAt, IsActive.
- **Buttons:** Thêm; Lưu; Vô hiệu; Hủy sửa.
- **Table Columns:** Name, Price, Quota, Held, Allocated, Available, Active.
- **User Actions:** Tạo/sửa giá mới, không đổi snapshot; vô hiệu loại đã dùng.
- **Validation Rules:** Price>=0; quota>0 và tổng<=capacity; time trong event; unique name; RowVersion.
- **Permissions:** A/E.
- **Navigation:** UI-04/03 → UI-05 → UI-04.

```text
+----------+------------------------------------------------+
|          | Search / Profile                     Logout    |
| SIDEBAR  +------------------------------------------------+
| Dashboard| UI-05: Ticket Type Management Screen       |
| Events   | [Filters / event / date] [Primary action]       |
| Register | [Main table / form / camera]                   |
| Check-in | [Details / summary / QR / results]             |
| Reports  | [Status / validation]               [Back]     |
+----------+------------------------------------------------+
```

## UI-06 — Registration Management Screen

- **Mục đích:** Xem đơn, trạng thái và lịch sử.
- **Layout:** Filter trên; master table; details/history tabs dưới.
- **UI Components:** QTableView, QTabWidget, QLabel countdown, status badges.
- **Fields:** RegistrationCode, event, user, date, status filter; reason khi cancel.
- **Buttons:** Xem; Hủy đơn; Thanh toán; Xem vé; Refresh.
- **Table Columns:** Code, Participant, Event, Quantity, TotalAmount, Status, ExpiresAt, CreatedAt.
- **User Actions:** Xem history/from/to/reason; cancel; xem hướng dẫn chuyển khoản thủ công.
- **Validation Rules:** Ownership; chưa Used; payment paid chuyển Admin refund; reason bắt buộc.
- **Permissions:** A toàn bộ; E xem; O xem/hủy theo policy.
- **Navigation:** UI-04 → UI-06 → UI-07/09.

```text
+----------+------------------------------------------------+
|          | Search / Profile                     Logout    |
| SIDEBAR  +------------------------------------------------+
| Dashboard| UI-06: Registration Management Screen      |
| Events   | [Filters / event / date] [Primary action]       |
| Register | [Main table / form / camera]                   |
| Check-in | [Details / summary / QR / results]             |
| Reports  | [Status / validation]               [Back]     |
+----------+------------------------------------------------+
```

## UI-07 — Ticket Detail & QR Screen

- **Mục đích:** Xem metadata, lấy QR và PDF.
- **Layout:** Metadata trái, QR lớn phải, cảnh báo rotate ở dưới.
- **UI Components:** QLabel QR pixmap, read-only fields, file dialog.
- **Fields:** TicketCode, Event, Type, Status, IssuedAt; token chỉ memory.
- **Buttons:** Tạo lại QR; Xuất PDF; Quay lại.
- **Table Columns:** Danh sách nếu nhiều vé: Code, Type, Status, Ordinal.
- **User Actions:** Chọn vé; xác nhận rotate sẽ vô hiệu PDF/QR cũ; chọn file export.
- **Validation Rules:** Chỉ Active rotate; A/E/O; file path writable; không ghi đè im lặng.
- **Permissions:** A/E/O có audit; Used/Cancelled chỉ metadata.
- **Navigation:** UI-06 → UI-07; trở lại danh sách.

```text
+----------+------------------------------------------------+
|          | Search / Profile                     Logout    |
| SIDEBAR  +------------------------------------------------+
| Dashboard| UI-07: Ticket Detail & QR Screen           |
| Events   | [Filters / event / date] [Primary action]       |
| Register | [Main table / form / camera]                   |
| Check-in | [Details / summary / QR / results]             |
| Reports  | [Status / validation]               [Back]     |
+----------+------------------------------------------------+
```

## UI-08 — Check-in Screen

- **Mục đích:** Quét nhanh và phản hồi rõ.
- **Layout:** Event selector trên; preview camera trái; kết quả lớn phải; recent log dưới.
- **UI Components:** QComboBox event, QLabel video, QLineEdit manual token, QTableView log, text+icon result.
- **Fields:** EventId, camera device, ETM1 token, DeviceName.
- **Buttons:** Bắt đầu; Dừng; Xác minh; Chọn camera; Xóa ô.
- **Table Columns:** Time, TicketCode, Type, Result, ReasonCode, Operator.
- **User Actions:** Scan/debounce, nhập tay, chọn event trước quét; stop camera khi rời trang.
- **Validation Rules:** ETM1 + 64 hex; không query token lỗi; đúng window/event/paid; không accept offline.
- **Permissions:** A/E.
- **Navigation:** Dashboard → UI-08; metadata link UI-07.

```text
+----------+------------------------------------------------+
|          | Search / Profile                     Logout    |
| SIDEBAR  +------------------------------------------------+
| Dashboard| UI-08: Check-in Screen                     |
| Events   | [Filters / event / date] [Primary action]       |
| Register | [Main table / form / camera]                   |
| Check-in | [Details / summary / QR / results]             |
| Reports  | [Status / validation]               [Back]     |
+----------+------------------------------------------------+
```

## UI-09 — Payment Management Screen

- **Mục đích:** Xem và đối soát giao dịch.
- **Layout:** Filter và bảng attempts; panel detail đối soát.
- **UI Components:** QTableView, QComboBox status/method, read-only amount, confirmation dialog.
- **Fields:** RegistrationCode, Amount, Method, Reference, Status, PaidAt, RefundedAt, Reason.
- **Buttons:** Xác nhận Paid; Đánh Failed; Xác nhận Refunded; Refresh.
- **Table Columns:** AttemptKey, Registration, Amount, Status, Method, Reference, ConfirmedBy, PaidAt.
- **User Actions:** Admin đối soát chứng từ bên ngoài; không thu tiền trong app GD1.
- **Validation Rules:** Amount=total; pending chưa expiry; refund full và không Used; idempotency.
- **Permissions:** A sửa; E/O chỉ xem scoped.
- **Navigation:** UI-06 → UI-09; xem vé sau Paid → UI-07.

```text
+----------+------------------------------------------------+
|          | Search / Profile                     Logout    |
| SIDEBAR  +------------------------------------------------+
| Dashboard| UI-09: Payment Management Screen           |
| Events   | [Filters / event / date] [Primary action]       |
| Register | [Main table / form / camera]                   |
| Check-in | [Details / summary / QR / results]             |
| Reports  | [Status / validation]               [Back]     |
+----------+------------------------------------------------+
```

## UI-10 — Reports Screen

- **Mục đích:** Đọc KPI, biểu đồ và xuất báo cáo.
- **Layout:** Filter ngày/event; KPI; chart; bảng đối chiếu dưới.
- **UI Components:** QDateTimeEdit, QComboBox, FigureCanvasQTAgg, QTableView.
- **Fields:** Event, from/to, report type; cutoff UTC/zone hiển thị.
- **Buttons:** Áp dụng; Reset; Xuất PDF; Refresh.
- **Table Columns:** Event, RegisteredQty, Held, Allocated, IssuedLifetime, IssuedEligible, Used, Gross, Refund, Net, AttendanceRate.
- **User Actions:** So sánh event trong scope, lọc kỳ, xuất.
- **Validation Rules:** from<to; mẫu số 0=0%; aggregate không nhân dòng; export có quyền.
- **Permissions:** A toàn hệ thống; E event; O lịch sử ở UI-06.
- **Navigation:** Dashboard → UI-10 → UI-04.

```text
+----------+------------------------------------------------+
|          | Search / Profile                     Logout    |
| SIDEBAR  +------------------------------------------------+
| Dashboard| UI-10: Reports Screen                      |
| Events   | [Filters / event / date] [Primary action]       |
| Register | [Main table / form / camera]                   |
| Check-in | [Details / summary / QR / results]             |
| Reports  | [Status / validation]               [Back]     |
+----------+------------------------------------------------+
```

## UI-11 — User Management Screen

- **Mục đích:** Quản trị tài khoản/phân công; profile cá nhân.
- **Layout:** Admin: filter+bảng+form; profile: form riêng trong shell.
- **UI Components:** QTableView, QLineEdit, role combo, active toggle, assignment dialog.
- **Fields:** Email, DisplayName, Role, IsActive, password mới không echo; EventOrganizers.
- **Buttons:** Tạo; Lưu; Khóa/Mở; Đổi password; Phân công; Chuyển owner.
- **Table Columns:** Email, DisplayName, Role, Active, CreatedAt; không PasswordHash.
- **User Actions:** Search, chỉnh profile, admin đổi role/assign event.
- **Validation Rules:** Unique email; last admin; ownership transfer; RowVersion; hash trước lưu; password tối thiểu 12 ký tự.
- **Permissions:** A quản trị; mọi user O profile, role/active read-only.
- **Navigation:** Sidebar → UI-11; profile topbar → own form.

```text
+----------+------------------------------------------------+
|          | Search / Profile                     Logout    |
| SIDEBAR  +------------------------------------------------+
| Dashboard| UI-11: User Management Screen              |
| Events   | [Filters / event / date] [Primary action]       |
| Register | [Main table / form / camera]                   |
| Check-in | [Details / summary / QR / results]             |
| Reports  | [Status / validation]               [Back]     |
+----------+------------------------------------------------+
```

## Lỗi và khả năng thao tác

Giá từ QDoubleSpinBox phải chuyển qua chuỗi số đã chuẩn hóa locale sang Decimal; không dùng Decimal(float) hoặc tính tổng bằng float. Service tính lại toàn bộ tổng từ giá DB, không tin số tiền GUI gửi.

Disable double-submit khi worker chạy nhưng vẫn dựa idempotency server. Hủy dialog không cancel transaction đã commit. Dialog thao tác hủy/refund/rotate nêu rõ tác động và yêu cầu lý do khi phù hợp. Không hiển thị traceback/SQL; có CorrelationId. Khi session mất quyền, đóng màn hình nhạy cảm và về Login. Đường tab/focus theo thứ tự đọc, có accessibleName cho nút icon, không chỉ dùng hover.
