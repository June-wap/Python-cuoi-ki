# GD3 — Business Rules và RBAC

Kế thừa BR-01..BR-18 GD1; các quyết định cụ thể cho phần cấu hình GD3:

| Nhóm | Quy tắc |
|---|---|
| Categories | Name Unicode NVARCHAR(100), trim/collapse whitespace, unique theo Vietnamese_100_CI_AS: không phân biệt hoa thường, phân biệt dấu; Description<=1000; chỉ Admin ghi |
| Venues | Name<=150 unique, Address<=300 bắt buộc, Description<=1000, Capacity int 1..2147483647; chỉ Admin ghi |
| Soft deactivation | Không DELETE từ service/UI. Không ngừng category/venue còn event Draft/Published/Closed tham chiếu. Cancelled/Completed giữ FK/lịch sử; inactive names vẫn unique, có thể mở lại qua sửa |
| Venue capacity | Event.Capacity<=Venue.Capacity; không giảm capacity venue dưới event active lớn nhất đang tham chiếu |
| Venue calendar | GD1 không định nghĩa địa điểm độc quyền hoặc lịch phòng/khung trùng; GD3 không tự cấm overlap. Capacity áp dụng từng event, chưa cộng đồng thời nhiều event tại cùng venue |
| Event create/edit | Category/venue active và tồn tại; Owner active Admin/Organizer; mã unique<=40, title<=200, organizer<=200, mô tả giới hạn ứng dụng 10000; dùng đúng cột core |
| Event dates | UTC aware ở service; opens<closes<=starts<ends. DB UTC DATETIME2(3), GUI UTC+07. Khi còn commitments không đổi starts/ends/venue |
| Event capacity | Không dưới tổng quota mọi loại (kể cả inactive), commitments Pending/Confirmed hoặc live tickets Active/Used. Không double-count issued và quantity của cùng đơn |
| Workflow | Draft→Published→Closed→Completed; Draft/Published/Closed→Cancelled theo policy; terminal không edit/khôi phục. Không tự phát sinh enum mới hoặc auto chuyển trạng thái theo đồng hồ client |
| Publish | Catalog/venue hợp lệ, capacity hợp lệ; ít nhất 1 active type có thời hạn bán chưa kết thúc, registration close còn trong tương lai; clock SQL Server |
| Complete/cancel | Completed chỉ sau EndsAt; Cancelled chỉ khi không còn commitments hoặc live tickets. Không tự hủy/refund đơn để ép event cancellation; thuộc GD4 |
| Types | Name<=100 unique trong event, Quota>=1 theo CHECK core, Price DECIMAL(18,2)>=0, không float, không fixed list names. Quota 0 dùng ngừng bán thay vì đổi schema |
| Type allocation | Tổng quota mọi type<=capacity, update riêng type không dưới max(commitments type, live issued count). Giá mới không sửa RegistrationDetails.UnitPrice snapshot |
| Type window | Event.registration_open<=sales_open<sales_close<=event.registration_close. Không sửa type thuộc event Cancelled/Completed |
| Type deactivation | IsActive=false, giữ lịch sử và quota; không tự giải phóng chỗ/cancel ticket. Type có dữ liệu vẫn không hard-delete |
| Concurrency | Mọi quota writers khóa event đến commit; hai người tăng hai loại cạnh tranh room cuối chỉ một thành công nếu tổng sẽ vượt capacity |

## Permission Matrix GD3
| Thao tác | Administrator | Organizer | Participant |
|---|---|---|---|
| Đọc categories/venues active | Có | Có | Có cho filter/options |
| Ghi/sửa/ngừng categories/venues | Có | Không | Không |
| Đọc inactive catalog | Có | Qua event detail được phép, không list global | Không |
| Xem event | Tất cả | E + Published | Published |
| Tạo event | Chọn owner hợp lệ | Owner bản thân | Không |
| Edit/status/type config | Tất cả theo policy | Owner/EventOrganizers | Không |
| Chuyển owner qua edit | Có, event còn cho edit | Không | Không |
| Đọc types | Tất cả | E tất cả; public chỉ active | Event Published, type active |

Không mở rộng quyền chỉ vì người dùng truyền EventId/OwnerId. Public event không cho Organizer ngoài E sửa cấu hình. Scope dựa dữ liệu DB, token/session GD2. Không triển khai assignment UI mới; EventOrganizers hiện hữu vẫn có hiệu lực. Owner transfer cho archived terminal event chưa có UI riêng, theo giới hạn hiện tại.
