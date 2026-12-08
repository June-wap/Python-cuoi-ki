# GD2 — Audit ban đầu

Đã đối chiếu README, SRS, BR, Dictionary, UI, roadmap, validation/deliverables, ERD, Permission Matrix, 6 SQL scripts, manifest, toàn bộ package Python và static tests. Không có AGENTS.md trong workspace, không có Git repository hiện hữu.

| Hạng mục | Hiện trạng trước GD2 |
|---|---|
| Cấu trúc | docs/01–13, 8 Mermaid, database/01–06 + manifest, src/7 packages, tests/, tools/ |
| Python | main chỉ print; các package chỉ docstring; chưa ORM/session/service/GUI |
| Database | 11 bảng; BIGINT PK, composite FK ngăn sai event, unique slot/hash/code/check-in, filtered one Paid, UTC/Decimal/RowVersion |
| Bootstrap | 01 database, 02 tables/constraints, 03 indexes, 04 locked seed; 05 opt-in examples; 06 readonly verifier; không DROP |
| Connection | SQL Server 2019+, ODBC18, integrated auth mặc định, encrypt=yes, verify certificate |
| Tests | 15 artifact checks passed GD1; 8 parser passed; 30 business TC chưa chạy |
| Môi trường ban đầu | Không sqlcmd; PowerShell ODBC/registry không trả driver/instance; cần xác minh bằng pyodbc sau cài deps |
| Dependencies | requirements có đủ stack bắt buộc nhưng chưa cài/lock; tạo .venv riêng |

## Quyết định GD2
- Username đăng nhập là Email theo schema GD1; không thêm cột username/đổi PK.
- Giữ nguyên 11 bảng và bootstrap SQL GD1; ORM map đúng manifest, không gọi create_all khi startup.
- Session token ngẫu nhiên chỉ trong RAM; mỗi service đọc lại user/role/active từ DB; UserService chỉ Admin, event scope dùng owner và EventOrganizers.
- GUI chỉ Login, shell, Dashboard và Users có nghiệp vụ; các module khác có nhãn giai đoạn sau. Không triển khai full registration/payment/QR.
- Bootstrap Admin bằng CLI getpass; không có mật khẩu mặc định, khóa app toàn cục chống race Admin cuối.
- Trusted LAN vẫn là giả định: service-layer RBAC không chống client sửa mã hoặc tài khoản SQL có DML. Phân phối cho người dùng không tin cậy cần SQL principal mapping/EXECUTE-only procedures hoặc middle tier trước production.
- Nền tảng transaction gồm UoW, event mutex, quản trị mutex, history/audit helpers; khóa SQL thật chỉ được báo Passed khi integration thực sự chạy.

## Thay đổi được phép có lý do
src/main.py từ scaffold sang entrypoint Qt/CLI; requirements/.env.example thêm cấu hình đã triển khai; README cập nhật hướng dẫn GD2. docs GD1, schema/seed và tests GD1 giữ nguyên. Tài liệu/chứng cứ GD2 nằm docs/gd2, không ghi đè báo cáo GD1.
