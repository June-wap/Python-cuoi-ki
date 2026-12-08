# GD4 — Test plan

Giữ nguyên 147 regression assertions GD1–GD3. Unit: basket/UUID/TTL/QR parsing/no PII/payload repr/export paths/long-field PDF layout. SQL thật: free/paid/mixed basket, availability, statuses, authorization, cancel/duplicate, history/audit, failed retry/late expiry/refund, QR rotation/hash and export, snapshot prices, rollback after flush. No mocks làm bằng chứng SQL; fault injection chỉ gây exception trong flow trên DB thật để đo rollback.

Concurrency: hai users lấy slot cuối; hai connection ensure_issued; cancel vs reserve; confirm vs expiry với deadline đã qua; hai process Python riêng dùng barrier stdin, cùng SQL Server, chỉ một thắng. Worker test harness chỉ hoạt động APP_ENV=test + ETM_Test_*; không là API login công khai. Test process dùng disposable internal principals, Auth login real vẫn có integration tests riêng.

GUI unit: navigation, role-sensitive Paid buttons, empty selection, ticket file export interaction. Native probe: Participant tạo free/paid, Organizer E confirm Paid qua dialogs, Participant reopen after logout/rotate QR, PDF thực, cancellation/logout, restart persistence + invariant SQL 06. File-picker stub duy nhất để automation chọn path; không stub SQL/service/export writer.

PDF QA: qrcode PNG decode bằng OpenCV từ artifact, ReportLab embedded font, one-page max-field case, pdftoppm render + xem ảnh tiếng Việt/no clipping. Đây không phải scan camera/check-in GD5. Test DB riêng/outer rollback; committed race/native fixture DB giữ lại, không auto DROP. Report exact pass/fail/skipped/not run và phân biệt probes ngoài pytest.
