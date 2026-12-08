# GD5 — Test report

Chốt 2026-11-16T17:26:47.257556+00:00. [JUnit](pytest_results.xml), [từng test](validation_results.json), [native evidence](runtime_results.json).

| Nhóm | Passed | Failed | Skipped | Not Run |
|---|---:|---:|---:|---:|
| Pytest regression GD1–GD4 | 188 | 0 | 0 | 0 |
| Pytest GD5 | 28 | 0 | 0 | 0 |
| Tổng pytest | 216 | 0 | 0 | 0 |
| Native Python workflow, external EXE workflow, ODBC diagnose, missing-driver error, Docker persistence (5 probes) | 5 | 0 | 0 | 0 |
| Physical webcam QR acceptance | 0 | 0 | 0 | 1 |
| Tổng acceptance plan | 221 | 0 | 0 | 1 |

Runtime status **PASS**. Pytest GD5 phân loại: 15 SQL integration, 3 SQL concurrency (two-process check-in, refund race, QR rotation race), 10 export/scanner/GUI tests. Unit camera sử dụng synthetic device có finally release, không gọi hardware PASS. SQL thật không mock để lấy Passed. [Scan design](02_qr_scanning_design.md), [test plan](09_test_plan.md). Native screenshots dưới native/ và packaged/; normal LoginWindow/AuthService password, SQL thật, Qt visible; export từ service tương tự GUI handler. EXE copied Temp ngoài source, config ngoài EXE removed finally. [Installation](INSTALL_WINDOWS.md).

Excel sample đã được thư viện artifact-tool độc lập import/read và render đủ5 sheet, xem xlsx_inspection.json. PDF mẫu render đủ2 trang qua pdftoppm và review trực quan tiếng Việt/heading/table/page number; ticket sample cũng render và QR đã Used qua test, không thể admission thêm. GUI screenshot packaged/reports.png xác minh KPI không bị cắt sau sửa minimum height. Parser Mermaid4 sơ đồ PASS trong diagrams/parse_results.json. Các kiểm tra artifacts này không cộng vào tổng acceptance plan để tránh đếm trùng.

Các lỗi đã phát hiện và sửa: test refund gọi nhầm API thay bằng decide Refunded hiện hữu; PDF test dùng QtPdf đã có thay dependency pypdf chưa cài. EXE QtCore procedure load failure: đầu tiên đồng bộ VC runtime Python/Qt nhưng chưa đủ; đối chiếu import/export tìm ra ICU của Poppler trên PATH có cùng filename và API khác Windows ICU. Build sanitize PATH và loại DLL từ WindowsApps native tools, dùng system ICU. Sau rebuild, external EXE login/workflow thực PASS. Source KPI từng bị co chiều cao; đặt minimum height, PDF giữ heading cùng bảng trang sau, Excel wrap/row heights và numeric/date types. Không che FAIL bằng mock. Giữ warning escape GD1 cũ.

Physical camera: xem device0 availability/frame_read trong runtime JSON; chưa operator-held QR scan end-to-end nên NOT RUN kể cả mở được camera. Các workflow ngoài plan chưa claim: clean WindowsVM, code signing/SmartScreen, large load benchmark, first-fraud identity verification, bankgateway/settlement. Native creation event/types/users/registration/payment dùng services thật, check-in/history/reports nativeGUI; không claim click tất cả màn hình configuration lần nữa.
