# GD5 — Hướng dẫn GD5

Admin/Organizer đăng nhập, chọn Check-in và event thuộc quyền. QR mask có thể nhập tay, mở ảnh hoặc chọn camera deviceindex rồi Bắt đầu. Camera pause khi detect; đọc kết quả, chỉ bấm Xác nhận check-in khi VALID. Success nghĩa là SQLcommit; duplicate hiển thị vé đã check-in, không admission lần2. Quét tiếp để resume, Dừng/đổi trang/logout đóng camera. UNKNOWN_TICKET có thể QR đã đổi; yêu cầu vé mới từ participant, không bypass bằng TicketCode. EVENT_NOT_OPEN: chỉ mở trước StartsAt60phút đến EndsAt; DBerror không cho vào, thửverify lại khi kết nối trởlại. History lọc event/ngàyUTC/operator/search, pagination50, Excel/PDF cap5000 yêu cầu thu hẹpfilter. Participant history chỉown. Reports chọn event/all/date, Làm mới, xem KPIs và chart, Excel/PDF chọn đườngdẫn và xác nhậnoverwrite. Participant report chỉown, remaining khônghiện. NgàyGUI end gồmngày, chuyển UTC exclusive ngày tiếp theo. Paid manual khôngbank integration. QR/PDF cũ invalid sau rotateGD4, Used vé khôngexport QR mới.


## Lệnh Windows
```powershell
Set-Location D:\Pytho\EventTicketManagement
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
docker compose up -d
.\.venv\Scripts\python.exe -m src.main --diagnose
.\.venv\Scripts\python.exe -m src.main
$env:APP_ENV='test'; $env:DB_NAME='ETM_Test_GD5'; $env:ETM_SQL_TESTS='1'
.\.venv\Scripts\python.exe -m pytest -q --junitxml=docs/gd5/pytest_results.xml
# New shell without test overrides for native probe
powershell -File build_windows.ps1
.\.venv\Scripts\python.exe -m tools.verify_gd5_runtime
```
Không chạy setup/reset hoặc docker down -v trên dữ liệu đang dùng. GD5 không migration.
