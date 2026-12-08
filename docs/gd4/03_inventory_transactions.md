# GD4 — Inventory & SQL transactions

READ COMMITTED theo engine GD2, thêm event PK UPDLOCK,HOLDLOCK đến commit cho reserve, expire, cancel, confirm/refund, issue và rotate. Cùng mutex mà GD3 quota edits dùng, nên nhiều process không vượt quota/event capacity. Không dùng Python lock làm bảo vệ tồn kho; RLock chỉ bảo vệ token cache RAM. SET LOCK_TIMEOUT 5000, lỗi 1205/1222 thành BUSY an toàn, retry cùng RequestKey sau kiểm tra kết quả.

Held=sum Quantity của Pending; Confirmed=sum Quantity của Confirmed; AvailableType=min(Quota-HeldType-ConfirmedType,Capacity-HeldEvent-ConfirmedEvent). Cancelled/Expired không chiếm chỗ; issued lifetime không dùng làm inventory vì tickets hủy vẫn lưu lịch sử. Không cộng ticket count với quantity của cùng đơn.

## Order
Lookup event ID từ registration chỉ là hint → event lock → đọc lại row/scope/status → giờ SQL CAST(SYSUTCDATETIME AS DATETIME2(3)) → expire stale holds → kiểm windows/capacity/type quota → atomic writes/history/audit → commit. Type IDs duyệt tăng dần. Một command một event. Retry RequestKey cũ giữ nguyên giá snapshot, không mua thêm; token RAM chỉ publish sau commit.

## Expiration
Main app khi có session chạy worker cleanup mỗi 60 giây lúc queue rảnh; create/inventory/payment cũng cleanup event trước quyết định quan trọng. CLI --expire-reservations dùng cùng logic, mỗi event một transaction, tối đa 100 candidate events/lượt mặc định. System actor NULL; chỉ expire khi SQL time>=ExpiresAt, không nhận clock do user cung cấp. Không có app/job chạy thì Pending vẫn chiếm chỗ bảo thủ đến cleanup; không tự tính expired Pending là available khi chưa commit nhả chỗ.
Confirm ở/từ deadline bị từ chối; Expired/payment Failed được commit trước trả HOLD_EXPIRED. Confirmation và expiry lấy cùng khóa: không có Paid/Expired hoặc double-issued trạng thái nửa chừng. Closed chặn đăng ký mới, vẫn tôn trọng hold đã có chưa hết hạn; Cancelled/Completed không xác nhận mới.
