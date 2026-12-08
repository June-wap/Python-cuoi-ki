# GD3 — GUI Implementation

Tiếp tục PySide6/theme/sidebar GD2. MainWindow giữ Dashboard và Users; thay placeholder Sự kiện bằng EventsPage, thêm Danh mục/Địa điểm/Loại vé cho Admin/Organizer. Participant chỉ có trang Events read-only trong phạm vi Published, các mutation button disabled. Organizer thấy catalog read-only, service vẫn từ chối write.

| Trang/dialog | Chức năng thực tế |
|---|---|
| CatalogPage(category) | Bảng tên/mô tả/active; search name, trang 50 dòng; add/edit/reactivate/stop với xác nhận; inactive checkbox Admin |
| CatalogPage(venue) | Tên/địa chỉ/capacity/mô tả/active; search + minimum capacity; add/edit/stop với xác nhận và lỗi in-use |
| EventsPage | Search title, category/venue/status filter, sort trường allowlist và chiều tăng/giảm, pagination; create/edit/detail/type config/publish/close/complete/cancel |
| Event EditDialog | Code/title/description/organizer/owner/category/venue/capacity; date fields giây+UTC+07; options/detail đọc mới trên worker |
| EventDetailDialog | Metadata, category/venue/address, thời gian, status/capacity/tổng quota và bảng types; hiển thị plain text |
| TicketTypesPage | Chọn/tìm event E, list/create/edit/deactivate; Decimal price text, quota, sales window; summary capacity/quota/commitments |

Tất cả nút có service tương ứng; không gọi SQL từ UI. Các trang GD4 đăng ký/payment/QR/check-in vẫn có nhãn giai đoạn sau, không được coi là tính năng GD3. Type page tìm event theo tên để truy cập sự kiện ngoài 50 lựa chọn đầu; Events→Loại vé chuyển đúng EventId đang chọn.

UI validate required/length/date/money trước submit; service kiểm lại DB constraints/permissions/time/stock. Error inline, loading/disable controls khi worker đang chạy; refresh sau commit, stale version yêu cầu reload. Không hiển thị traceback, credential hoặc raw database error.

Tên trường payload event_context không ghi đè Qt.event virtual method. QDateTimeEdit timeZone explicit Asia/Ho_Chi_Minh, không dùng system timezone implicit hoặc cộng UTC+07 hai lần. Form edit giá Decimal zero giữ nguyên "0.00". Native probe tạo dữ liệu disposable và chạy form/save/filter/status/type/deactivate/logout; ảnh và kết quả được liên kết trong báo cáo kiểm thử khi đã thực thi.
