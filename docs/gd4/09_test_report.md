# GD4 — Test report

Chốt 2026-11-16T23:51:35+07:00 (UTC+07, Asia/Saigon). [JUnit](pytest_results.xml), [từng test JSON](validation_results.json), [native runtime](runtime_results.json).

| Nhóm | Passed | Failed | Skipped / Not Run |
|---|---:|---:|---:|
| GD1–GD3 regression | 147 | 0 | 0 |
| GD4 unit | 17 | 0 | 0 |
| GD4 SQL integration | 16 | 0 | 0 |
| GD4 SQL concurrency | 3 | 0 | 0 |
| GD4 GUI | 5 | 0 | 0 |
| Tổng pytest | 188 | 0 | 0 |

Giữ nguyên toàn bộ 147 regression tests. SQL thật Docker/ODBC18, không mock DB để lấy Passed. Concurrency có hai process Python thực, hai connection/threads với barrier, final slot chỉ một thắng; issue retry không thêm slot; cancel/reserve và expiry/confirm giữ invariant. Fault injection sau ticket flush rollback header/details/tickets hoặc Paid/Confirmed như expected. Không có full CheckIn/camera GD5 trong suite.

Native PySide6 PASS: free/paid creation, Organizer E manual Paid, My Tickets, reopen/rotate QR sau logout, PDF writer và cancellation/logout. File-picker stub chỉ chọn path tự động, handler/service/SQL/ReportLab/file writer chạy thật. Restart container giữ registration statuses/ticket counts, SQL invariant script 06 và schema core11+extension3 Passed. Accounts/DB `ETM_Test_GD4GUI_dc71d844fe` disposable, sample PDF QR đã Cancelled để không phát hành vé thật qua artifacts.

PDF: DejaVu embedded, Vietnamese visual render qua pdftoppm; QR PNG decode exact bằng OpenCV. Long title/venue có test one-page và ảnh QA. Sau phát hiện stress fields làm PDF sang trang hai, dùng shrink-fit A5 và chạy lại; không nới data schema. Một warning escape generator GD1 giữ nguyên. [Registration UI](registrations_page.png), [Payment UI](payments_page.png), [Ticket UI](ticket_dialog.png).

NOT RUN ngoài scope: physical QR check-in GD5, real bank/gateway verification, production identity boundary/certificate rollout, packaging/load benchmark và backup restore rehearsal. Not Run=0 trong suite nghiệm thu được khai báo, không suy ra các workflow ngoài scope đã kiểm.
