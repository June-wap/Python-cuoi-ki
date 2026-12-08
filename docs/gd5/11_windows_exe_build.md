# GD5 — Windows EXE build

Chạy build_windows.ps1 với Pythonvenv đã cài requirements.lock. EventTicketManagement.spec Analysis launch.py, datas fonts+license/database manifests/scripts, QtAgg backend, one-folder console để --diagnose có output. Không .env/tests/tools credential/testfixture trong distro. Qt wheel 6.12 dùng VC runtime mới hơn Python3.11; root runtime ưu tiên bản wheel Qt compatible để bootloader không preload runtime cũ. One-folder EXE cần cả _internal. Đã đối chiếu official runtime paths [PyInstaller documentation](https://pyinstaller.org/en/stable/runtime-information.html): resources __file__, external config sys.executable parent. Settings.CONFIG_ROOT tách khỏi immutable ROOT, logs LocalAppData. Target Windowsx64/ODBC18/SQLServernetwork/TLS phù hợp. Không đóng gói SQLServer hoặc ODBCinstaller. [Installation](INSTALL_WINDOWS.md). Build output và SHA256/final checks ở final_checks.json khi chạy checker; chưa ký mã, chưa cleanVM/antivirus matrix. Build và login acceptance chỉ PASS khi runtime_results.json actualPASS. Root cause QtCore procedure-not-found là ICU của Poppler từ PATH build có ABI khác system Windows ICU; build script sanitize PATH và spec không lấy DLL WindowsApps native tools. Không phân phối ICU/ODBC của máy build. Kết quả external EXE sau sửa ở runtime_results.json.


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
