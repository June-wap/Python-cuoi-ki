# 10. Testing Strategy và test cases

## Phân tầng
Unit pytest: policy quyền/state transitions, tính tiền Decimal, QR parse/hash, DTO validation; mock repository chỉ kiểm quyết định. Integration pytest + SQL Server riêng: transaction/constraint/locking/idempotency; hai connection thật và barrier, không dùng SQLite để thay. GUI: Qt signal/worker, keyboard, DPI và camera trên máy đích. End-to-end: event→register→pay→QR→check-in→report.

## Dữ liệu và cô lập
Không dùng production. Tạo DB test riêng bằng cách sửa tên trong bản sao scripts, backup nếu có dữ liệu. Test thường chạy transaction và rollback; concurrency dùng fixtures commit độc lập có mã run UUID, teardown child→parent ở test DB. Không chạy destructive cleanup trên DB phát triển có dữ liệu thật. Fixture tự sinh password chỉ trong RAM để tạo Argon2id; không commit credential.
Barrier hai connection đã sẵn sàng trước submit, timeout 10 giây, ghi outcome từng connection và DB facts sau commit. Với race vé cuối, fixture capacity/quota=1 và chưa commitment; lặp 100 lần fixtures riêng. Với mixed basket, thiếu bất kỳ loại nào phải rollback cả giỏ. Lỗi injection tại các ranh giới trước commit; timeout sau commit kiểm tra lại bằng key.

## Danh mục test
Tất cả case nghiệp vụ dưới đây **Not Run trong GD1**, chờ triển khai GD2 và SQL Server. Đây là test plan, không phải kết quả đã chạy.

| ID | FR | Tình huống | Input/steps | Expected | Cấp kiểm thử |
|---|---|---|---|---|---|
| TC-01 | FR-01 | Đăng nhập hợp lệ | User active có Argon2id hash; nhập đúng | Dashboard đúng role; không log password | Unit + integration |
| TC-02 | FR-01 | Đăng nhập sai/locked | Sai password, email không tồn tại, seed locked; thử 6 lần | Không session; generic error; throttle 15 phút | Unit + integration |
| TC-03 | FR-01 | Đăng xuất | Login rồi logout, gọi command bằng context cũ | Về Login; context cũ bị từ chối | Integration + GUI |
| TC-04 | FR-01, FR-02 | Sai quyền | Organizer B gọi service sửa event A; participant gọi admin command | FORBIDDEN; DB không đổi; audit phù hợp | Integration |
| TC-05 | FR-02 | Tạo event hợp lệ | Nhập dữ liệu Unicode và time/capacity hợp lệ | Draft persisted; ID ổn định; owner đúng | Integration |
| TC-06 | FR-02 | Sai thời gian | EndsAt<=StartsAt hoặc close>start; thử DML riêng | CHECK 547 hoặc validation; không lưu | SQL negative + integration |
| TC-07 | FR-03, FR-04 | Số lượng/giá âm | Quota -1, Price -1, Detail Quantity 0/-1/101 | CHECK 547 hoặc reject; không commit | SQL negative |
| TC-08 | FR-04 | Đăng ký miễn phí thành công | Event Published còn vé; giỏ 2 loại; submit | Confirmed, đủ details/tickets/history cùng commit; no Payment 0 | Integration |
| TC-09 | FR-04 | Đăng ký hết vé | Commitments=Quota hoặc Capacity; reserve | SOLD_OUT; không header/detail rác | Integration |
| TC-10 | FR-04 | Cạnh tranh vé cuối | 2 connection/barrier, còn 1 slot, hai RequestKey khác nhau | Đúng một commit; một SOLD_OUT; commitments<=cap/quota; lặp 100 vòng | SQL concurrency |
| TC-11 | FR-05 | Mã vé và slot duy nhất | Ép trùng TicketCode/QRHash/slot; thử Ordinal>Quantity | UNIQUE 2601/2627 hoặc CHECK 547; không vượt Quantity | SQL negative + unit token |
| TC-12 | FR-06, FR-07 | Chưa thanh toán | Đơn Pending; Payment Pending/Failed; yêu cầu issue hoặc check-in | NOT_PAID/NOT_CONFIRMED; không vé usable/CheckIns | Integration |
| TC-13 | FR-06 | QR hợp lệ | Active ticket, Confirmed paid/free; đúng event/window/operator | 1 CheckIns; Ticket Used; success audit atomically | Integration + camera |
| TC-14 | FR-06 | QR trùng | Quét lại token đã Used; thêm 2 scan đồng thời | ALREADY_USED; đúng một CheckIns | SQL concurrency |
| TC-15 | FR-06 | Sai sự kiện | Token event A quét tại B dù operator có cả 2 event | WRONG_EVENT; không CheckIns; FK ghép cũng chặn DML sai | Integration + SQL negative |
| TC-16 | FR-06 | Vé bị hủy | Cancelled ticket; hoặc cancellation cạnh tranh scan | Bị từ chối nếu hủy commit trước; nếu Used trước thì hủy bị từ chối | SQL concurrency |
| TC-17 | FR-04 | Rollback giỏ hàng | Inject lỗi sau header/detail hoặc giữa issuance | Không header/details/payment/tickets/history/audit success dư; quota không đổi | Integration fault injection |
| TC-18 | FR-09 | Quan hệ và unique email | Insert owner/user/type không tồn tại, detail sai event; duplicate email khác hoa thường | FK 547/UNIQUE 2601/2627; NO ACTION không xóa cha đã dùng | SQL negative |
| TC-19 | FR-04 | Expiry và race thanh toán | TTL qua hạn; cleanup và confirm ở hai connection | Theo khóa event; tại/qua expiry không Paid; Expired nhả đúng quantity; pending payment Failed | SQL concurrency |
| TC-20 | FR-04 | Retry RequestKey | Gửi lại cùng key payload cũ; rồi cùng key giỏ khác | Cùng ID, không reserve thêm; giỏ khác IDEMPOTENCY_CONFLICT | Integration |
| TC-21 | FR-06 | Commit check-in lỗi | Inject exception sau INSERT CheckIns trước UPDATE Used | Rollback cả hai; lần retry tiếp theo được Accepted | Integration fault injection |
| TC-22 | FR-05 | Retry phát hành | Gọi confirm/issue lặp key hoặc mất response sau commit | Không thêm slot/đổi token âm thầm; số vé đúng Quantity | Integration |
| TC-23 | FR-05 | QR privacy/rotate/PDF | Decode QR; rotate token; thử QR cũ và mới; cancel/Used rotate | Không PII; cũ invalid, mới valid; Used/Cancelled không rotate; PDF tiếng Việt đọc được | Unit + integration + visual |
| TC-24 | FR-07 | Thanh toán đúng/sai số tiền | Amount khác total; đúng total; lặp AttemptKey; Paid lần hai | Sai từ chối; đúng Confirmed+issue; retry không trùng; một Paid duy nhất | Integration + SQL negative |
| TC-25 | FR-07 | Refund và check-in | Refund full chưa Used; lặp refund; refund với Used; chạy race | Hủy atomically và nhả chỗ một lần; Used không refund; revenue đúng | Integration + concurrency |
| TC-26 | FR-08 | Báo cáo và phân quyền | Fixture 2 event, nhiều details/payments; refund qua kỳ; mẫu số 0 | Không nhân dòng; net theo mốc thu/refund; scope E; 0% khi denominator=0 | Integration + report visual |
| TC-27 | FR-08 | Lịch sử cá nhân | Hai participant có cả cancelled/used; xem history | Chỉ O; đủ status transition và tham dự; không mất record | Integration |
| TC-28 | FR-09 | Admin cuối/role/RowVersion | 2 admin cùng hạ quyền; organizer còn ownership; sửa version cũ | Luôn còn một active Admin; owner yêu cầu transfer; stale bị từ chối | SQL concurrency + integration |
| TC-29 | FR-02, FR-03 | Giảm quota/capacity cạnh tranh | Cùng lúc reserve và giảm giới hạn; quota tổng>capacity | Serialize event; không dưới commitments; không có Available âm | SQL concurrency |
| TC-30 | FR-06 | Mất DB/camera và QR độc hại | Disconnect DB, thiếu camera; QR URL/oversized/bad hex; ngoài window | Không accept offline; nhập tay khi thiếu camera; không tải URL; lỗi rõ | Integration + GUI |

## Kiểm tra có thể chạy ngay GD1
`python -m unittest discover -s tests -v` kiểm hợp đồng schema, FK/index, tập tài liệu, liên kết, nguồn Python và artifact bắt buộc. Các static checks không xác nhận parser/compiler SQL Server, semantics stored procedure hay concurrency. `python tools/validate_gd1.py` ghi báo cáo JSON và báo cáo Markdown thực tế. Mermaid parse nếu có parser local; nếu không, ghi Not Run và cung cấp CLI trong diagrams/README.

## Tiêu chí qua GD2
Tất cả TC bắt buộc passed trên SQL Server, không lỗi oversell/duplicate, report đối chiếu facts, security negative passed, NFR đo đạt mục tiêu, PyInstaller smoke trên máy sạch. Khi failed: lưu CorrelationId/fixture và observed vs expected; không sửa expected để bỏ qua lỗi.
