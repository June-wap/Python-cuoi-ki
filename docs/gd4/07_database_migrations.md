# GD4 — Database migrations

**Không có migration DDL GD4.** Đã kiểm schema thật 14 bảng: 11 core + Categories/Venues/EventCatalogLinks GD3. Existing columns, FK/composite FK, indexes, filtered one Paid, ticket slot bounds đáp ứng workflow GD4. Không thêm token plaintext/encrypted-token column hoặc gateway fields không cần thiết.

Không sửa SQL bootstrap 01–06, manifest/ORM core hoặc migration 001 GD3; không DROP/ALTER/reset volume, không xóa lịch sử. RegistrationDetails immutable sau commit; dùng Quantity FK/bound hiện hữu. Mọi thay đổi runtime trong transaction UnitOfWork. App startup không tự migrate; --init-db và --migrate-gd3 vẫn là CLI riêng. Expiry CLI chỉ là maintenance data transition, không schema migration.

Rollback lỗi operation bằng transaction SQL, không bằng xóa DB/volume. Nếu deployment rollback code, giữ 14 bảng/data; registrations/payments/tickets GD4 đã commit vẫn có trạng thái hợp schema GD1. Token cache RAM mất thì user rotate có xác nhận, không phá tickets để phục hồi. Trước migration thực ở giai đoạn sau cần backup và rehearsal theo docs/gd2/07_docker_setup.md.
