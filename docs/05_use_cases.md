# 05. Use Cases và Permission Matrix

## Permission Matrix
Ký hiệu: A = toàn hệ thống; E = event owner hoặc được gán trong EventOrganizers; O = dữ liệu do user sở hữu; P = sự kiện Published công khai; — = từ chối. Administrator không được bỏ qua điều kiện thời gian, tồn kho, thanh toán, vé hợp lệ. Mọi quyền yêu cầu tài khoản active.

| Chức năng | ADMINISTRATOR | ORGANIZER | PARTICIPANT |
|---|---|---|---|
| Đăng nhập/đăng xuất, sửa profile/mật khẩu cá nhân | O | O | O |
| Tìm kiếm sự kiện công khai | A | E + P | P |
| Tạo sự kiện | A, chọn owner | E, tự làm owner | — |
| Sửa/xuất bản/đóng/hủy sự kiện | A | E | — |
| Phân công Organizer / chuyển owner | A | — | — |
| Quản lý loại vé | A | E | — |
| Tạo đăng ký cho bản thân | — | — | O + P |
| Xem đăng ký / lịch sử | A | E | O |
| Hủy đăng ký chưa check-in | A | — | O, trước StartsAt |
| Xem vé / xuất QR/PDF | A | E | O |
| Hủy vé / xoay token QR | A | E, cùng policy đơn | O chỉ xoay token trước check-in |
| Check-in | A | E | — |
| Xem thanh toán | A | E | O |
| Xác nhận Paid/Failed/Refunded | A | — | — |
| Báo cáo event / toàn hệ thống | A | E / — | — |
| Lịch sử tham dự cá nhân | O | O | O |
| Tạo/khóa user, đổi role | A | — | — |
| Xem audit bảo mật | A | E, chỉ check-in event | — |

Không gọi chức năng có quyền rộng chỉ vì button bị ẩn. Repository query phải có scope; service kiểm lại ownership và trạng thái trên dữ liệu DB mới nhất. Gán Organizer chỉ cho Users.Role=ORGANIZER active. Thay role owner cần chuyển ownership trước. Audit quyền xem vé/PDF vì có bearer token.

## Quy ước đặc tả
Mỗi use case có trigger, tiền điều kiện, luồng chính, ngoại lệ và hậu điều kiện. Include: kiểm quyền, validate, transaction, audit khi thay đổi quan trọng. Mọi lỗi ghi phải rollback; lỗi quét bị từ chối có audit riêng sau rollback, không lưu token thô.
## UC-01 — Đăng nhập

- **Actor:** Tất cả.
- **Trigger:** Mở Login và chọn Đăng nhập.
- **Tiền điều kiện:** User active, DB khả dụng.
- **Luồng chính:** 1) Nhập email/password; 2) verify hash; 3) kiểm role; 4) tạo SessionContext; 5) mở Dashboard.
- **Ngoại lệ:** Sai credential: thông báo chung; quá ngưỡng: chờ 15 phút; user locked không tạo session.
- **Hậu điều kiện:** Có session trong RAM, password không log.
- **Liên kết:** FR-01; BR-01; TC-01, TC-02.

## UC-02 — Đăng xuất

- **Actor:** Tất cả.
- **Trigger:** Chọn Đăng xuất.
- **Tiền điều kiện:** Có session.
- **Luồng chính:** 1) Xác nhận bỏ thay đổi chưa lưu; 2) dừng camera/worker; 3) clear context; 4) về Login.
- **Ngoại lệ:** Worker đang commit: đợi kết quả hoặc tra idempotency key trước đóng.
- **Hậu điều kiện:** Không còn quyền dùng session cũ.
- **Liên kết:** FR-01; BR-01; TC-03.

## UC-03 — Tra cứu sự kiện

- **Actor:** Tất cả.
- **Trigger:** Chọn menu Events hoặc tìm kiếm.
- **Tiền điều kiện:** Có session.
- **Luồng chính:** 1) Áp scope; 2) nhập filter; 3) phân trang; 4) xem detail.
- **Ngoại lệ:** Không kết quả: empty state; không có quyền: FORBIDDEN.
- **Hậu điều kiện:** Không thay đổi dữ liệu.
- **Liên kết:** FR-02; BR-02; TC-04.

## UC-04 — Quản lý sự kiện

- **Actor:** Admin/Organizer.
- **Trigger:** Tạo/Sửa/Xuất bản/Đóng/Hủy.
- **Tiền điều kiện:** Có quyền event; RowVersion khi sửa.
- **Luồng chính:** 1) Nhập form; 2) validate; 3) khóa event; 4) kiểm allocations; 5) lưu và audit; 6) refresh.
- **Ngoại lệ:** Sai thời gian/capacity: từ chối; stale version: reload; hủy event có Paid: cần Admin giải quyết hoàn tiền trước hoàn tất.
- **Hậu điều kiện:** Draft hoặc trạng thái hợp lệ; không xóa registration/payment.
- **Liên kết:** FR-02; BR-03, BR-16; TC-05, TC-06.

## UC-05 — Quản lý loại vé

- **Actor:** Admin/Organizer.
- **Trigger:** Chọn Ticket Types trong event.
- **Tiền điều kiện:** Có quyền E/A, event chưa Completed/Cancelled.
- **Luồng chính:** 1) Nhập giá/quota/sales; 2) kiểm thời gian và tổng quota; 3) lock event; 4) lưu; 5) refresh tồn kho.
- **Ngoại lệ:** Âm, trùng tên, quota dưới allocations: từ chối; loại đã dùng chỉ vô hiệu.
- **Hậu điều kiện:** Loại vé hợp lệ, snapshot đơn cũ bất biến.
- **Liên kết:** FR-03; BR-04, BR-05; TC-07.

## UC-06 — Đăng ký tham dự

- **Actor:** Participant.
- **Trigger:** Chọn Đăng ký trên event detail.
- **Tiền điều kiện:** Active, Published, trong cửa sổ bán.
- **Luồng chính:** 1) Chọn loại/số lượng; 2) phát RequestKey; 3) lock event, cleanup; 4) kiểm stock và tính tiền; 5) insert header/details/history; 6) free: Confirmed+issue, paid: Pending; 7) commit và trả kết quả.
- **Ngoại lệ:** Hết vé hoặc một loại sai: rollback toàn giỏ; retry key cũ trả đơn cũ; lỗi PDF sau commit cho retry export.
- **Hậu điều kiện:** Toàn bộ giỏ được giữ/allocated, không oversell.
- **Liên kết:** FR-04; BR-04..BR-09; TC-08..TC-10.

## UC-07 — Xem/hủy đăng ký

- **Actor:** Participant/Admin; Organizer chỉ xem.
- **Trigger:** Mở Registrations hoặc Hủy.
- **Tiền điều kiện:** O/A cho hủy; chưa có Used; participant trước StartsAt.
- **Luồng chính:** 1) Scope query; 2) xem history; 3) lock event; 4) nếu Pending thì Cancelled, payment pending→Failed; 5) nếu Confirmed free thì cancel vé; 6) Paid chuyển UC-12; 7) ghi history.
- **Ngoại lệ:** Used: từ chối; Paid chưa refund: không nhả chỗ; stale: reload.
- **Hậu điều kiện:** Đơn terminal không chiếm chỗ, lịch sử giữ nguyên.
- **Liên kết:** FR-04; BR-09, BR-14; TC-17.

## UC-08 — Phát hành vé

- **Actor:** Hệ thống.
- **Trigger:** Đơn vừa Confirmed.
- **Tiền điều kiện:** Free hoặc đủ Paid; lock event đang giữ.
- **Luồng chính:** 1) Duyệt details; 2) lấy slot chưa có; 3) sinh code/token; 4) insert hash và Active; 5) commit với confirmation; 6) trả token một lần cho GUI.
- **Ngoại lệ:** Collision: sinh lại; lỗi giữa chừng: rollback cả Paid/Confirmed; retry không tạo thêm slot.
- **Hậu điều kiện:** Mỗi Quantity có đủ vé, token không lưu plaintext.
- **Liên kết:** FR-05; BR-08, BR-10; TC-11, TC-22.

## UC-09 — Xem/xuất vé QR

- **Actor:** Participant/Admin/Organizer.
- **Trigger:** Chọn QR hoặc Xuất PDF.
- **Tiền điều kiện:** O/A/E và vé Active; muốn xem lại QR cần rotate.
- **Luồng chính:** 1) Xác nhận QR cũ vô hiệu nếu rotate; 2) lock event và vé; 3) sinh token mới và replace hash; 4) audit; 5) commit; 6) render QR/PDF tại máy.
- **Ngoại lệ:** Đã Used/Cancelled: chỉ metadata, không rotate; lỗi ghi file: chọn đường dẫn khác; retry phải cảnh báo token cũ đã đổi.
- **Hậu điều kiện:** PDF có bearer token; DB chỉ giữ hash; các bản cũ không dùng được.
- **Liên kết:** FR-05; BR-11; TC-23.

## UC-10 — Check-in QR

- **Actor:** Admin/Organizer.
- **Trigger:** Camera decode hoặc nhấn Xác minh token.
- **Tiền điều kiện:** A/E; event Published/Closed, trong window.
- **Luồng chính:** 1) Parse/hash; 2) lookup metadata; 3) lock event→registration→ticket; 4) đọc lại điều kiện; 5) insert CheckIns; 6) update Used; 7) audit success; 8) commit.
- **Ngoại lệ:** Sai event/QR/cancel/unpaid/window: reject và audit riêng; duplicate trả ALREADY_USED; mất DB không chấp nhận offline.
- **Hậu điều kiện:** Một CheckIns duy nhất; Ticket Used hoặc hoàn toàn không đổi.
- **Liên kết:** FR-06; BR-12, BR-13; TC-12..TC-16, TC-21.

## UC-11 — Xác nhận thanh toán

- **Actor:** Admin.
- **Trigger:** Đối soát khoản thu và chọn Xác nhận.
- **Tiền điều kiện:** Đơn Pending chưa hết hạn; amount khớp.
- **Luồng chính:** 1) lock event→registration→payment; 2) kiểm deadline; 3) Paid; 4) Confirmed+history; 5) issue; 6) audit và commit.
- **Ngoại lệ:** Hết hạn: tiền đến muộn đưa đối soát ngoài workflow, không Confirmed; retry AttemptKey không issue trùng.
- **Hậu điều kiện:** Paid và vé có hiệu lực cùng lúc.
- **Liên kết:** FR-07; BR-07, BR-08, BR-15; TC-12, TC-24.

## UC-12 — Hoàn tiền/hủy đơn Paid

- **Actor:** Admin.
- **Trigger:** Đã xác nhận hoàn thực tế và chọn Hoàn tiền.
- **Tiền điều kiện:** Paid, chưa check-in; lý do bắt buộc.
- **Luồng chính:** 1) lock event và đơn; 2) kiểm không CheckIns; 3) Payment Refunded; 4) Registration Cancelled; 5) Tickets Cancelled; 6) history/audit; 7) commit.
- **Ngoại lệ:** Có Used: từ chối; refund trùng trả kết quả cũ; DB lỗi sau chuyển tiền: cần đối soát, không tự chuyển thêm.
- **Hậu điều kiện:** Không còn vé có hiệu lực; không xóa payment/history.
- **Liên kết:** FR-07; BR-14, BR-15; TC-25.

## UC-13 — Báo cáo thống kê

- **Actor:** Admin/Organizer.
- **Trigger:** Chọn Reports và filter.
- **Tiền điều kiện:** A/E.
- **Luồng chính:** 1) Scope; 2) chốt cutoff; 3) aggregate từng fact; 4) hiển thị KPI/chart; 5) tùy chọn PDF.
- **Ngoại lệ:** Mẫu số 0: 0%; lỗi export không đổi DB; event ngoài scope không xuất.
- **Hậu điều kiện:** Báo cáo đối chiếu được với facts.
- **Liên kết:** FR-08; BR-17; TC-26.

## UC-14 — Xem lịch sử tham dự

- **Actor:** Tất cả.
- **Trigger:** Chọn My History.
- **Tiền điều kiện:** O.
- **Luồng chính:** 1) Query đơn cá nhân; 2) nhóm event; 3) xem trạng thái/các CheckIns; 4) mở vé metadata.
- **Ngoại lệ:** Chưa có lịch sử: empty state.
- **Hậu điều kiện:** Không thấy user khác; lịch sử cancelled vẫn có.
- **Liên kết:** FR-08; BR-02; TC-27.

## UC-15 — Quản trị tài khoản và phân công

- **Actor:** Admin; tự sửa profile với tất cả.
- **Trigger:** Mở Users hoặc Profile.
- **Tiền điều kiện:** A hoặc O đúng chức năng.
- **Luồng chính:** 1) Search/create/edit; 2) validate/RowVersion; 3) kiểm Admin cuối và ownership; 4) hash khi đổi password; 5) audit; 6) invalidate quyền phiên cũ; 7) phân công Organizer khi cần.
- **Ngoại lệ:** Email trùng/last admin/owner chưa chuyển: reject; role participant không tự nâng quyền.
- **Hậu điều kiện:** User/assignment được thay đổi có audit; hash không ra DTO.
- **Liên kết:** FR-09; BR-18; TC-18, TC-28.
