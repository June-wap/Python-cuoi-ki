# GD3 — Hướng dẫn sử dụng

## Chuẩn bị và khởi chạy
```powershell
Set-Location D:\Pytho\EventTicketManagement
.\setup_docker_db.ps1 -Initialize -Verify
.\.venv\Scripts\python.exe -m src.main --migrate-gd3
.\.venv\Scripts\python.exe -m src.main --verify-gd3
.\.venv\Scripts\python.exe -m src.main --setup-admin
.\.venv\Scripts\python.exe -m src.main
```
Chỉ setup-admin nếu chưa có Admin active. Dùng credential hiện hữu nếu đã có, không reset password/volume để dùng GD3. Migration cần quyền DDL, chạy riêng trước dùng trang mới; mở app không tự migrate. Lệnh --init-db và Admin setup GD2 vẫn hoạt động. Cần ODBC18 trên host Windows và SQL Docker đang chạy.

## Thứ tự vận hành
1. Admin mở **Danh mục**, chọn Thêm, nhập tên/mô tả, Lưu. Tìm kiếm/sửa/ngừng dùng theo quyền; tên ngừng dùng vẫn unique, muốn dùng lại thì sửa bật active.
2. Admin mở **Địa điểm**, tạo tên/địa chỉ/sức chứa dương. Chỉ giảm sức chứa khi không nhỏ hơn các event active liên quan. Ngừng địa điểm đang tham chiếu event active sẽ bị từ chối.
3. Admin/Organizer mở **Sự kiện**, Thêm. Chọn category/venue, nhập code/title/organizer/capacity và lịch UTC+07. Organizer chỉ tạo owner bản thân; Admin chọn owner active hợp lệ. Event tạo Draft.
4. Chọn event → **Loại vé**, thêm tên tùy ý, giá dạng 150000.00 hoặc 0.00, quota>=1 và cửa sổ bán trong registration window. Tổng quota mọi loại<=event capacity.
5. Trở lại Events, refresh nếu phiên bản thay đổi, chọn **Xuất bản**. Cần ít nhất 1 active type còn thời gian bán và thông tin hợp lệ. Participant thấy Published, không thể sửa.
6. **Đóng** dừng event theo workflow; **Hoàn tất** chỉ sau EndsAt; **Hủy** chỉ khi không có đăng ký/vé còn hiệu lực. GD3 không tự giải quyết thanh toán/hoàn tiền.
7. Xem detail để đối chiếu quota/capacity. Search/filter/sort/pagination thao tác trên SQL scope của người dùng. Khi nhận STALE_DATA, tải lại rồi sửa, không gửi lặp form cũ.

## Legacy và giới hạn
Sự kiện GD1/GD2 chưa có category/venue link vẫn đọc được; muốn save/publish qua module GD3 phải chọn catalog thực, không tự gán default giả. Core Venue là snapshot tên; detail hiển thị venue chuẩn hóa hiện tại.
Ngừng type không xóa vé/đăng ký cũ và không tự hoàn hạn mức. Giá cập nhật chỉ cho cấu hình mới, không đổi UnitPrice của đơn cũ. Quota=0 không phù hợp schema core; dùng Ngừng bán.
Catalog/venue không hard-delete; FK giữ lịch sử. Chưa có policy độc quyền lịch venue; event cùng địa điểm có thể chồng thời gian. Không có bán vé/QR/payment/check-in trong GD3.

## Chạy test và native probe
```powershell
$env:APP_ENV='test'
$env:DB_NAME='ETM_Test_GD3'
$env:ETM_SQL_TESTS='1'
.\.venv\Scripts\python.exe -m pytest -q --tb=short --junitxml=docs/gd3/pytest_results.xml
```
Tests chỉ được ghi DB ETM_Test_*; category/event/type fixtures rollback. Concurrency dùng DB test riêng cho records committed, không ảnh hưởng Admin bootstrap tests GD2. Không tự DROP test DB.
Probe GUI/persistence cần native desktop và cho phép restart container dự án; chạy khi không có thao tác ghi khác:
```powershell
Remove-Item Env:APP_ENV -ErrorAction SilentlyContinue
Remove-Item Env:DB_NAME -ErrorAction SilentlyContinue
Remove-Item Env:ETM_SQL_TESTS -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe -m tools.verify_gd3_runtime
```
Probe tạo DB disposable mới, không in credentials, chỉ restart eventticket_sqlserver sau xác minh ownership, không xóa volume.
