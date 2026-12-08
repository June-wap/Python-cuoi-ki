# GD4 — RBAC Matrix

A=toàn hệ thống; E=owner/EventOrganizers; O=dữ liệu của session user. Tất cả yêu cầu active user, đọc role/scope DB ở service, không tin hidden button hoặc UserId gửi từ client.

| Thao tác | Admin | Organizer | Participant |
|---|---|---|---|
| Tạo đăng ký | Không, dùng participant profile | Không | O, Published/open |
| List/detail/history | A | E | O |
| Cancel Pending/free Confirmed | A theo policy | E theo policy GD4 | O trước StartsAt, chưa Used |
| Retry Failed payment | A | E | O, chưa expiry |
| Confirm Paid / reject Pending | A | E | Không |
| Full refund | A, chưa Used | Không | Không |
| View tickets / ensure issue | A | E | O, eligibility server |
| QR preview/rotate/export | A | E | O, Active/Confirmed/paid |
| Expiry maintenance | System task/CLI có SQL access, không arbitrary expiry date | — | — |

Yêu cầu GD4 mới mở payment confirm/reject cho Organizer E, khác permission GD1 Admin-only. Đây là thay đổi có chủ đích được ghi ở audit, không mở refund cho Organizer. Audit Login/session GD2 giữ nguyên. Logout xóa cache QR và revoke session; process khác luôn phải check active/role/hash DB khi thao tác.
Direct SQL desktop vẫn trusted LAN theo GD2/GD3: ai có SQL credential/DML có thể bỏ qua service; production cần principal mapping/EXECUTE-only procedures hoặc middle tier. Không tuyên bố service RBAC chống client sửa mã.
