# 11. Roadmap và bắt đầu GD2

| Giai đoạn | Công việc / đầu ra | Điều kiện kết thúc |
|---|---|---|
| GD1 — hiện tại | Baseline phân tích, SQL schema, 8 diagrams, 11 screens, 30 TC và khung package | Checklist 12 đầy đủ, công khai phần chưa chạy |
| GD2-A — nền tảng (tuần 1) | Chốt assumptions, provision SQL Server test/ODBC18/TLS; lock dependencies; config/engine/session; ORM mapping; migration baseline; bootstrap Admin bằng quy trình local an toàn | Chạy 01→04 hai lần không đổi dữ liệu; verify schema; kiểm SQL identity/RBAC boundary |
| GD2-B — auth và event (tuần 2) | Argon2id, session/RBAC, Users, Organizer assignments, Qt shell/Login/Events/Types; optimistic RowVersion | TC-01..07, TC-18, TC-28 và TC-29 đạt |
| GD2-C — tồn kho và thanh toán (tuần 3) | Stored procedures/UnitOfWork theo BR, expiry worker, idempotency, manual payment/refund, history/audit | Race cuối vé/rollback/expiry/payment/refund đạt trên 2 connections |
| GD2-D — vé và check-in (tuần 4) | QR hash/rotation, qrcode, ReportLab, camera OpenCV, atomic CheckIns | TC-11..16, TC-21..25, TC-30 đạt; PDF tiếng Việt được render QA |
| GD3 — báo cáo và hardening (tuần 5) | Matplotlib/report aggregates, audit privacy, performance, backup restore, accessibility | TC-26/27 và NFR đạt số đo |
| GD4 — đóng gói và nghiệm thu (tuần 6) | PyInstaller, ODBC/setup guide, clean-machine smoke, demo/report | Toàn bộ acceptance và checklist triển khai đạt |

Ước lượng học thuật cho một người phát triển; điều chỉnh theo lịch học và mức phức tạp trust boundary. Không triển khai GUI/nghiệp vụ trong GD1.

## Trình tự bắt đầu GD2 cụ thể
1. Duyệt policy: multi-ticket bearer, rotate QR, manual refund, single-role, cancellation window, trusted LAN.
2. Chọn SQL Server 2019+/2022 Developer hoặc Express cho học thuật; provision test DB, ODBC Driver 18 và certificate tin cậy. Không bật TrustServerCertificate tùy tiện để che lỗi production.
3. Cài venv/deps; tạo lock file từ resolver thực, không coi requirements hiện tại là lock đã kiểm.
4. Thực thi SQL bootstrap bằng DBA, kiểm constraints/index/trusted FK; ghi log phiên bản và chạy invariant report.
5. Xây transaction API trước màn hình đăng ký: reserve/expire/confirm/issue/cancel/refund/check-in; deny DML runtime, kiểm SQL principal theo người dùng nếu client không tin cậy.
6. Chạy concurrency tests rồi mới nối Qt controller. Không demo thành công UI để thay chứng cứ đúng dữ liệu.
