# GD2 — Trạng thái 30 business tests GD1

**Snapshot GD2 ban đầu:** bảng dưới giữ nguyên kết quả ở thời điểm chưa có SQL Server. Các kiểm chứng auth/RBAC/database thực tế sau migration xem [08_docker_integration_report.md](08_docker_integration_report.md). Không dùng các Not Run lịch sử này để suy ra SQL integration hiện tại chưa chạy, cũng không suy ra toàn bộ workflow GD3 đã hoàn tất.

Đây là trạng thái full business test, tách biệt unit tests cô lập. Không đánh dấu Passed chỉ vì mock/metadata/GUI test đạt. SQL Server integration hiện chưa chạy vì thiếu ODBC18; workflow ngoài phạm vi GD2 được lên lịch giai đoạn sau.

| ID | FR | Test case | Trạng thái full workflow | Phạm vi/chứng cứ GD2 |
|---|---|---|---|---|
| TC-01 | FR-01 | Đăng nhập hợp lệ | Not Run | Login service unit + GUI worker/signal Passed; real SQL login chưa chạy |
| TC-02 | FR-01 | Đăng nhập sai/locked | Not Run | Sai password/disabled/throttle unit Passed; real SQL chưa chạy |
| TC-03 | FR-01 | Đăng xuất | Not Run | Logout/revoke/expiry/audit failure unit Passed; real SQL chưa chạy |
| TC-04 | FR-01, FR-02 | Sai quyền | Not Run | Admin deny và owner/EventOrganizers scope unit Passed; event mutation chưa triển khai |
| TC-05 | FR-02 | Tạo event hợp lệ | Not Run | Scheduled giai đoạn tiếp theo: nghiệp vụ event/registration/payment/QR đầy đủ ngoài GD2 |
| TC-06 | FR-02 | Sai thời gian | Not Run | Scheduled giai đoạn tiếp theo: nghiệp vụ event/registration/payment/QR đầy đủ ngoài GD2 |
| TC-07 | FR-03, FR-04 | Số lượng/giá âm | Not Run | Quantity/quota/price constraints map/compile Passed; DML negative SQL chưa chạy |
| TC-08 | FR-04 | Đăng ký miễn phí thành công | Not Run | Scheduled giai đoạn tiếp theo: nghiệp vụ event/registration/payment/QR đầy đủ ngoài GD2 |
| TC-09 | FR-04 | Đăng ký hết vé | Not Run | Scheduled giai đoạn tiếp theo: nghiệp vụ event/registration/payment/QR đầy đủ ngoài GD2 |
| TC-10 | FR-04 | Cạnh tranh vé cuối | Not Run | Scheduled giai đoạn tiếp theo: nghiệp vụ event/registration/payment/QR đầy đủ ngoài GD2 |
| TC-11 | FR-05 | Mã vé và slot duy nhất | Not Run | Unique code/hash/slot và bound map tĩnh Passed; issue workflow GD3 |
| TC-12 | FR-06, FR-07 | Chưa thanh toán | Not Run | Scheduled giai đoạn tiếp theo: nghiệp vụ event/registration/payment/QR đầy đủ ngoài GD2 |
| TC-13 | FR-06 | QR hợp lệ | Not Run | Scheduled giai đoạn tiếp theo: nghiệp vụ event/registration/payment/QR đầy đủ ngoài GD2 |
| TC-14 | FR-06 | QR trùng | Not Run | Scheduled giai đoạn tiếp theo: nghiệp vụ event/registration/payment/QR đầy đủ ngoài GD2 |
| TC-15 | FR-06 | Sai sự kiện | Not Run | Scheduled giai đoạn tiếp theo: nghiệp vụ event/registration/payment/QR đầy đủ ngoài GD2 |
| TC-16 | FR-06 | Vé bị hủy | Not Run | Scheduled giai đoạn tiếp theo: nghiệp vụ event/registration/payment/QR đầy đủ ngoài GD2 |
| TC-17 | FR-04 | Rollback giỏ hàng | Not Run | Scheduled giai đoạn tiếp theo: nghiệp vụ event/registration/payment/QR đầy đủ ngoài GD2 |
| TC-18 | FR-09 | Quan hệ và unique email | Not Run | Composite FK/unique map tĩnh Passed; DML negative SQL chưa chạy |
| TC-19 | FR-04 | Expiry và race thanh toán | Not Run | Scheduled giai đoạn tiếp theo: nghiệp vụ event/registration/payment/QR đầy đủ ngoài GD2 |
| TC-20 | FR-04 | Retry RequestKey | Not Run | Scheduled giai đoạn tiếp theo: nghiệp vụ event/registration/payment/QR đầy đủ ngoài GD2 |
| TC-21 | FR-06 | Commit check-in lỗi | Not Run | UoW rollback isolated unit Passed; check-in workflow GD3 |
| TC-22 | FR-05 | Retry phát hành | Not Run | Scheduled giai đoạn tiếp theo: nghiệp vụ event/registration/payment/QR đầy đủ ngoài GD2 |
| TC-23 | FR-05 | QR privacy/rotate/PDF | Not Run | Scheduled giai đoạn tiếp theo: nghiệp vụ event/registration/payment/QR đầy đủ ngoài GD2 |
| TC-24 | FR-07 | Thanh toán đúng/sai số tiền | Not Run | Scheduled giai đoạn tiếp theo: nghiệp vụ event/registration/payment/QR đầy đủ ngoài GD2 |
| TC-25 | FR-07 | Refund và check-in | Not Run | Scheduled giai đoạn tiếp theo: nghiệp vụ event/registration/payment/QR đầy đủ ngoài GD2 |
| TC-26 | FR-08 | Báo cáo và phân quyền | Not Run | Dashboard scoped query unit Passed; full report/revenue GD3 |
| TC-27 | FR-08 | Lịch sử cá nhân | Not Run | Scheduled giai đoạn tiếp theo: nghiệp vụ event/registration/payment/QR đầy đủ ngoài GD2 |
| TC-28 | FR-09 | Admin cuối/role/RowVersion | Not Run | Last Admin, ownership, stale and role edit unit Passed; real race SQL chưa chạy |
| TC-29 | FR-02, FR-03 | Giảm quota/capacity cạnh tranh | Not Run | Event mutex helper và concurrency test đã chuẩn bị; chưa chạy SQL |
| TC-30 | FR-06 | Mất DB/camera và QR độc hại | Not Run | DB failure handling và GUI initialization Passed; camera/QR workflow GD3 |

Tổng full business tests: **0 Passed / 0 Failed / 30 Not Run**. Các unit/gui/static kết quả riêng tại [bàn giao](04_handover.md). Không tự động chuyển sang GD3.
