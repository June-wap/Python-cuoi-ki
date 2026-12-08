# GD3 — Test Report

Thời điểm chốt: 2026-11-16T23:15:38+07:00 (UTC+07, Asia/Saigon). Chứng cứ: [pytest XML](pytest_results.xml), [từng case JSON](validation_results.json), [SQL-only run](sql_test_results.xml), [native GUI/persistence](runtime_results.json).

| Nhóm | Passed | Failed | Skipped / Not Run |
|---|---:|---:|---:|
| GD1–GD2 regression | 92 | 0 | 0 |
| GD3 unit | 25 | 0 | 0 |
| GD3 integration SQL | 18 | 0 | 0 |
| GD3 concurrency SQL | 3 | 0 | 0 |
| GD3 GUI offscreen | 9 | 0 | 0 |
| Tổng pytest | 147 | 0 | 0 |

Toàn bộ 92 tests baseline được giữ assertions và chạy lại, gồm SQL/integration/concurrency GD2 thật. GD3 integration dùng SQL2022 Docker/ODBC18, không dùng SQLite hoặc mock repository để tuyên bố Passed. Unit/widget tests có mock chỉ cho phần cô lập. SQL fault injection sau flush vẫn dùng database thật và kiểm transaction rollback.

## Nội dung đã chạy
Catalog Unicode/trim/unique/CRUD/soft deactivate; venue capacity và in-use; event create/edit/detail/search/filter/status/owner/EventOrganizers; participant denied; Decimal và sales window/quota; commitments/price snapshot; extension FK/unique và referenced DELETE bị DB chặn trong disposable fixture; rollback sau lỗi; 3 lượt race mỗi lượt 2 connection tăng hai type từ 4+4 thành 6+6 khi capacity=10. Mỗi lượt đúng một commit và một CAPACITY_CONFLICT, tổng quota SQL cuối=10.

## Native GUI và persistence
Native Qt + SQL thật **PASS**, DB disposable `ETM_Test_GD3GUI_45933f23dd`. Đã tạo/tìm category, tạo/lọc venue, tạo/sửa/lọc/xuất bản/detail event, tạo/sửa/ngừng/mở lại ticket type, logout. Sau đóng GUI, restart chỉ container dự án và đối chiếu row event/link/category/venue/type trước-sau: **PASS**. Core 11+extension3 verify sau restart. [Events screenshot](events_page.png), [detail screenshot](event_detail.png).

## Lỗi phát hiện và sửa
- INTEGER là alias INT trong manifest extension: chuẩn hóa khi sinh manifest, không ALTER column thật.
- Qt crash do payload tên event che virtual QObject.event(): đổi event_context; có regression assertion.
- DateTimeEdit mặc định system timezone gây cộng UTC+07 hai lần: explicit Asia/Ho_Chi_Minh, giữ giây/ms, test roundtrip UTC chính xác.
- Decimal zero trong form không được coi là empty; prefetch/modal mở sau worker finished để không mất save-refresh.
- Probe native chờ idle phải xét modal đang mở; confirm bằng click nút Yes thật thay vì đặt kết quả dialog trực tiếp. Đây là sửa harness, không thay assertions nghiệp vụ.
Một warning baseline escape trong tools/build_gd1.py được giữ; không che warnings hay thay tests GD2 để đổi kết quả. QApplication được giữ một instance trong pytest session.

## Không được suy ra
Chưa kiểm full bán vé/registration/payment/QR/check-in GD4, production SQL principal boundary, packaging hoặc performance load lớn. Không đánh dấu 30 business workflows GD1 đều passed chỉ vì nền tảng GD3 passed. Test DB được giữ, không tự xóa volume/DB. Native probe và restart là evidence riêng, không cộng thêm vào tổng pytest.
