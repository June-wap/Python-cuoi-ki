# EventTicketManagement — Windows installation

Copy toàn bộ thư mục EventTicketManagement, gồm EXE và _internal. Không chỉ copy EXE. Bản build không chứa .env/credential, SQL Server hoặc ODBC installer. Chạy trên Windows x64 có Microsoft ODBC Driver 18 x64 và network tới SQL Server. SQL Server Development Docker chỉ phục vụ development theo license Microsoft.

Copy .env.example thành .env **cạnh EXE**, sửa DB_SERVER/DB_NAME/DB_USER và credential của database đã triển khai. Không dùng placeholder; dùng credential quản trị đã có để thiết lập local, production cần principal mapping và TLS certificate hợp lệ theo security review. Không commit/chia sẻ .env. Log ở %LOCALAPPDATA%\EventTicketManagement\logs. Không ghi QR/password trong log.

Chạy EventTicketManagement.exe --diagnose để kiểm ODBC và kết nối. Sau đó EventTicketManagement.exe mở màn hình Login. Không có mật khẩu mặc định; --setup-admin chỉ bootstrap nếu chưa có Admin. GUI không tự tạo/migrate/drop DB. Schema mới cần bootstrap GD2 và migration GD3 opt-in bằng công cụ quản trị. GD4/GD5 không thêm migration.

Camera: cấp quyền Windows Privacy > Camera cho desktop apps, chọn device index phù hợp rồi Bắt đầu. Không camera vẫn nhập QR hoặc mở PNG/JPG được. Mỗi scan chỉ verify, cần Xác nhận check-in để ghi dữ liệu. Quét tiếp để resume sau kết quả. Đổi trang/logout/đóng app dừng capture; device driver bị treo có thể làm release chậm.

Build từ source: `.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt`, sau đó `powershell -File build_windows.ps1`. Bản one-folder không ký mã; chính sách SmartScreen/antivirus tổ chức có thể yêu cầu signing riêng. Không bundle ODBC installer; cài từ Microsoft. Bản test ngoài source và kết quả thực tế xem 10_test_report.md/14_final_handover_report.md trong source handover.
