# 08. Data Dictionary và quan hệ

Nguồn hợp đồng: `database/schema_manifest.json`; DDL sinh đồng nhất từ manifest. SQL Server 2019+; collation `Vietnamese_100_CI_AS`, Unicode có dấu, thời gian UTC. BIGINT IDENTITY là khóa nội bộ; mã nghiệp vụ không thay thế PK.

Mọi FK dùng NO ACTION (mặc định), không cascade delete. CreatedAt/UpdatedAt mặc định UTC; UpdatedAt do service ghi, RowVersion do SQL Server tạo. Không xóa đối tượng đã có lịch sử. Mọi cột không ghi nullable đều NOT NULL.

## Users

Tài khoản, vai trò và trạng thái khóa

| Cột | Kiểu SQL Server | NULL | DEFAULT | Ý nghĩa |
|---|---|---|---|---|
| UserId | BIGINT IDENTITY(1,1) | Không | — | ID ổn định; primary key |
| CreatedAt | DATETIME2(3) | Không | SYSUTCDATETIME() | Thời gian tạo UTC |
| UpdatedAt | DATETIME2(3) | Không | SYSUTCDATETIME() | Ứng dụng cập nhật trong cùng transaction |
| RowVersion | ROWVERSION | Không | — | Optimistic concurrency; không phải timestamp thời gian |
| Email | NVARCHAR(254) | Không | — | Trim + lowercase ở service; collation không phân biệt hoa thường |
| DisplayName | NVARCHAR(150) | Không | — | Tên hiển thị tiếng Việt |
| PasswordHash | NVARCHAR(512) | Có | — | Argon2id encoded hash gồm salt, tham số; NULL chỉ cho seed bị khóa |
| Role | NVARCHAR(20) | Không | N'PARTICIPANT' | Một vai trò chính trên mỗi tài khoản |
| IsActive | BIT | Không | 0 | Chỉ mở sau khi có mật khẩu hợp lệ |

PK: `UserId`. Các ràng buộc khai báo:

- `CONSTRAINT UQ_Users_Email UNIQUE (Email)`
- `CONSTRAINT CK_Users_Role CHECK (Role IN (N'ADMINISTRATOR', N'ORGANIZER', N'PARTICIPANT'))`
- `CONSTRAINT CK_Users_ActivePassword CHECK (IsActive = 0 OR PasswordHash IS NOT NULL)`
- `CONSTRAINT CK_Users_Name CHECK (LEN(LTRIM(RTRIM(DisplayName))) > 0)`

Indexes: clustered PK; mọi UNIQUE constraint tự tạo unique index; không có secondary index ngoài UNIQUE.

## Events

Sự kiện và giới hạn tổng sức chứa

| Cột | Kiểu SQL Server | NULL | DEFAULT | Ý nghĩa |
|---|---|---|---|---|
| EventId | BIGINT IDENTITY(1,1) | Không | — | ID ổn định; primary key |
| CreatedAt | DATETIME2(3) | Không | SYSUTCDATETIME() | Thời gian tạo UTC |
| UpdatedAt | DATETIME2(3) | Không | SYSUTCDATETIME() | Ứng dụng cập nhật trong cùng transaction |
| RowVersion | ROWVERSION | Không | — | Optimistic concurrency; không phải timestamp thời gian |
| EventCode | NVARCHAR(40) | Không | — | Mã nghiệp vụ duy nhất |
| Title | NVARCHAR(200) | Không | — | Tên sự kiện |
| Description | NVARCHAR(MAX) | Có | — | Nội dung |
| Venue | NVARCHAR(300) | Không | — | Địa điểm |
| OrganizerName | NVARCHAR(200) | Không | — | Đơn vị tổ chức |
| OwnerId | BIGINT | Không | — | Người phụ trách; phải là Organizer/Admin tại service |
| StartsAt | DATETIME2(3) | Không | — | Bắt đầu UTC |
| EndsAt | DATETIME2(3) | Không | — | Kết thúc UTC |
| RegistrationOpensAt | DATETIME2(3) | Không | — | Mở đăng ký UTC |
| RegistrationClosesAt | DATETIME2(3) | Không | — | Đóng đăng ký UTC |
| Capacity | INT | Không | — | Sức chứa thực tế |
| Status | NVARCHAR(20) | Không | N'Draft' | Draft/Published/Closed/Completed/Cancelled |

PK: `EventId`. Các ràng buộc khai báo:

- `CONSTRAINT UQ_Events_Code UNIQUE (EventCode)`
- `CONSTRAINT FK_Events_Owner FOREIGN KEY (OwnerId) REFERENCES dbo.Users(UserId)`
- `CONSTRAINT CK_Events_Capacity CHECK (Capacity > 0)`
- `CONSTRAINT CK_Events_Time CHECK (EndsAt > StartsAt AND RegistrationOpensAt < RegistrationClosesAt AND RegistrationClosesAt <= StartsAt)`
- `CONSTRAINT CK_Events_Status CHECK (Status IN (N'Draft',N'Published',N'Closed',N'Completed',N'Cancelled'))`

Indexes: clustered PK; mọi UNIQUE constraint tự tạo unique index; `IX_Events_Status_Start` (Status, StartsAt) ; `IX_Events_Owner` (OwnerId) .

## EventOrganizers

Phân quyền nhiều người tổ chức; owner luôn có quyền

| Cột | Kiểu SQL Server | NULL | DEFAULT | Ý nghĩa |
|---|---|---|---|---|
| EventOrganizerId | BIGINT IDENTITY(1,1) | Không | — | ID ổn định; primary key |
| CreatedAt | DATETIME2(3) | Không | SYSUTCDATETIME() | Thời gian tạo UTC |
| UpdatedAt | DATETIME2(3) | Không | SYSUTCDATETIME() | Ứng dụng cập nhật trong cùng transaction |
| RowVersion | ROWVERSION | Không | — | Optimistic concurrency; không phải timestamp thời gian |
| EventId | BIGINT | Không | — | Sự kiện được phân công |
| UserId | BIGINT | Không | — | Organizer được phân công |

PK: `EventOrganizerId`. Các ràng buộc khai báo:

- `CONSTRAINT UQ_EventOrganizers_Pair UNIQUE (EventId, UserId)`
- `CONSTRAINT FK_EventOrganizers_Event FOREIGN KEY (EventId) REFERENCES dbo.Events(EventId)`
- `CONSTRAINT FK_EventOrganizers_User FOREIGN KEY (UserId) REFERENCES dbo.Users(UserId)`

Indexes: clustered PK; mọi UNIQUE constraint tự tạo unique index; `IX_EventOrganizers_User` (UserId, EventId) .

## TicketTypes

Loại vé; service kiểm tra cửa sổ bán nằm trong cửa sổ sự kiện

| Cột | Kiểu SQL Server | NULL | DEFAULT | Ý nghĩa |
|---|---|---|---|---|
| TicketTypeId | BIGINT IDENTITY(1,1) | Không | — | ID ổn định; primary key |
| CreatedAt | DATETIME2(3) | Không | SYSUTCDATETIME() | Thời gian tạo UTC |
| UpdatedAt | DATETIME2(3) | Không | SYSUTCDATETIME() | Ứng dụng cập nhật trong cùng transaction |
| RowVersion | ROWVERSION | Không | — | Optimistic concurrency; không phải timestamp thời gian |
| EventId | BIGINT | Không | — | Sự kiện sở hữu |
| Name | NVARCHAR(100) | Không | — | Tên loại vé |
| Price | DECIMAL(18,2) | Không | 0 | VND; 0 là miễn phí |
| Quota | INT | Không | — | Hạn mức loại vé |
| SalesOpensAt | DATETIME2(3) | Không | — | Mở bán UTC |
| SalesClosesAt | DATETIME2(3) | Không | — | Đóng bán UTC |
| IsActive | BIT | Không | 1 | Cho phép đăng ký mới |

PK: `TicketTypeId`. Các ràng buộc khai báo:

- `CONSTRAINT FK_TicketTypes_Event FOREIGN KEY (EventId) REFERENCES dbo.Events(EventId)`
- `CONSTRAINT UQ_TicketTypes_EventId UNIQUE (TicketTypeId, EventId)`
- `CONSTRAINT UQ_TicketTypes_Name UNIQUE (EventId, Name)`
- `CONSTRAINT CK_TicketTypes_Quota CHECK (Quota > 0)`
- `CONSTRAINT CK_TicketTypes_Price CHECK (Price >= 0)`
- `CONSTRAINT CK_TicketTypes_Sales CHECK (SalesOpensAt < SalesClosesAt)`

Indexes: clustered PK; mọi UNIQUE constraint tự tạo unique index; không có secondary index ngoài UNIQUE.

## Registrations

Đơn đăng ký kiêm giữ chỗ; không xóa lịch sử

| Cột | Kiểu SQL Server | NULL | DEFAULT | Ý nghĩa |
|---|---|---|---|---|
| RegistrationId | BIGINT IDENTITY(1,1) | Không | — | ID ổn định; primary key |
| CreatedAt | DATETIME2(3) | Không | SYSUTCDATETIME() | Thời gian tạo UTC |
| UpdatedAt | DATETIME2(3) | Không | SYSUTCDATETIME() | Ứng dụng cập nhật trong cùng transaction |
| RowVersion | ROWVERSION | Không | — | Optimistic concurrency; không phải timestamp thời gian |
| RegistrationCode | UNIQUEIDENTIFIER | Không | NEWID() | Mã đăng ký |
| RequestKey | UNIQUEIDENTIFIER | Không | — | Idempotency key cho retry yêu cầu |
| UserId | BIGINT | Không | — | Chủ đăng ký |
| EventId | BIGINT | Không | — | Một đăng ký chỉ thuộc một sự kiện |
| Status | NVARCHAR(20) | Không | N'Pending' | Pending/Confirmed/Cancelled/Expired |
| TotalAmount | DECIMAL(18,2) | Không | — | Tổng snapshot detail; service bảo đảm bằng tổng dòng |
| ExpiresAt | DATETIME2(3) | Không | — | Hạn giữ chỗ; dùng cho Pending |
| ConfirmedAt | DATETIME2(3) | Có | — | Thời điểm xác nhận |

PK: `RegistrationId`. Các ràng buộc khai báo:

- `CONSTRAINT UQ_Registrations_Code UNIQUE (RegistrationCode)`
- `CONSTRAINT UQ_Registrations_Request UNIQUE (UserId, RequestKey)`
- `CONSTRAINT UQ_Registrations_Event UNIQUE (RegistrationId, EventId)`
- `CONSTRAINT FK_Registrations_User FOREIGN KEY (UserId) REFERENCES dbo.Users(UserId)`
- `CONSTRAINT FK_Registrations_Event FOREIGN KEY (EventId) REFERENCES dbo.Events(EventId)`
- `CONSTRAINT CK_Registrations_Status CHECK (Status IN (N'Pending',N'Confirmed',N'Cancelled',N'Expired'))`
- `CONSTRAINT CK_Registrations_Total CHECK (TotalAmount >= 0)`
- `CONSTRAINT CK_Registrations_Expiry CHECK (ExpiresAt > CreatedAt)`
- `CONSTRAINT CK_Registrations_Confirmation CHECK (Status <> N'Confirmed' OR ConfirmedAt IS NOT NULL)`

Indexes: clustered PK; mọi UNIQUE constraint tự tạo unique index; `IX_Registrations_Inventory` (EventId, Status, ExpiresAt) ; `IX_Registrations_User` (UserId, CreatedAt) .

## RegistrationDetails

Dòng đặt vé; từ 1 đến 100 vé mỗi loại mỗi đăng ký

| Cột | Kiểu SQL Server | NULL | DEFAULT | Ý nghĩa |
|---|---|---|---|---|
| RegistrationDetailId | BIGINT IDENTITY(1,1) | Không | — | ID ổn định; primary key |
| CreatedAt | DATETIME2(3) | Không | SYSUTCDATETIME() | Thời gian tạo UTC |
| UpdatedAt | DATETIME2(3) | Không | SYSUTCDATETIME() | Ứng dụng cập nhật trong cùng transaction |
| RowVersion | ROWVERSION | Không | — | Optimistic concurrency; không phải timestamp thời gian |
| RegistrationId | BIGINT | Không | — | Đăng ký cha |
| EventId | BIGINT | Không | — | Khóa ghép ngăn đăng ký sai sự kiện |
| TicketTypeId | BIGINT | Không | — | Loại vé |
| Quantity | INT | Không | — | Số lượng; bất biến sau commit |
| UnitPrice | DECIMAL(18,2) | Không | — | Đơn giá snapshot; không đổi theo giá bán mới |

PK: `RegistrationDetailId`. Các ràng buộc khai báo:

- `CONSTRAINT FK_RegistrationDetails_Registration FOREIGN KEY (RegistrationId, EventId) REFERENCES dbo.Registrations(RegistrationId, EventId)`
- `CONSTRAINT FK_RegistrationDetails_Type FOREIGN KEY (TicketTypeId, EventId) REFERENCES dbo.TicketTypes(TicketTypeId, EventId)`
- `CONSTRAINT UQ_RegistrationDetails_Type UNIQUE (RegistrationId, TicketTypeId)`
- `CONSTRAINT UQ_RegistrationDetails_IssueBound UNIQUE (RegistrationDetailId, EventId, TicketTypeId, Quantity)`
- `CONSTRAINT CK_RegistrationDetails_Quantity CHECK (Quantity BETWEEN 1 AND 100)`
- `CONSTRAINT CK_RegistrationDetails_Price CHECK (UnitPrice >= 0)`

Indexes: clustered PK; mọi UNIQUE constraint tự tạo unique index; `IX_RegistrationDetails_Type` (TicketTypeId, RegistrationId) .

## Tickets

Một dòng là một vé; UNIQUE slot giới hạn phát hành ngay tại DB

| Cột | Kiểu SQL Server | NULL | DEFAULT | Ý nghĩa |
|---|---|---|---|---|
| TicketId | BIGINT IDENTITY(1,1) | Không | — | ID ổn định; primary key |
| CreatedAt | DATETIME2(3) | Không | SYSUTCDATETIME() | Thời gian tạo UTC |
| UpdatedAt | DATETIME2(3) | Không | SYSUTCDATETIME() | Ứng dụng cập nhật trong cùng transaction |
| RowVersion | ROWVERSION | Không | — | Optimistic concurrency; không phải timestamp thời gian |
| RegistrationDetailId | BIGINT | Không | — | Dòng đăng ký gốc |
| EventId | BIGINT | Không | — | Sự kiện phải khớp dòng |
| TicketTypeId | BIGINT | Không | — | Loại vé phải khớp dòng |
| DetailQuantity | INT | Không | — | Lặp Quantity để FK + CHECK giới hạn số vé |
| Ordinal | INT | Không | — | Vị trí 1..Quantity; không tái sử dụng khi hủy |
| TicketCode | UNIQUEIDENTIFIER | Không | NEWID() | Mã hiển thị, không dùng làm QR credential |
| QRTokenHash | BINARY(32) | Không | — | SHA-256 của 32 byte ngẫu nhiên; chỉ hash lưu DB |
| Status | NVARCHAR(20) | Không | N'Active' | Active/Used/Cancelled |
| IssuedAt | DATETIME2(3) | Không | SYSUTCDATETIME() | Thời điểm phát hành UTC |

PK: `TicketId`. Các ràng buộc khai báo:

- `CONSTRAINT FK_Tickets_Detail FOREIGN KEY (RegistrationDetailId, EventId, TicketTypeId, DetailQuantity) REFERENCES dbo.RegistrationDetails(RegistrationDetailId, EventId, TicketTypeId, Quantity)`
- `CONSTRAINT UQ_Tickets_Code UNIQUE (TicketCode)`
- `CONSTRAINT UQ_Tickets_QRHash UNIQUE (QRTokenHash)`
- `CONSTRAINT UQ_Tickets_Slot UNIQUE (RegistrationDetailId, Ordinal)`
- `CONSTRAINT UQ_Tickets_Event UNIQUE (TicketId, EventId)`
- `CONSTRAINT CK_Tickets_Ordinal CHECK (Ordinal >= 1 AND Ordinal <= DetailQuantity)`
- `CONSTRAINT CK_Tickets_Status CHECK (Status IN (N'Active',N'Used',N'Cancelled'))`

Indexes: clustered PK; mọi UNIQUE constraint tự tạo unique index; `IX_Tickets_Event_Status` (EventId, Status) .

## Payments

Nhiều attempt, tối đa một Paid; Refunded là toàn phần và hủy đơn, không tái xác nhận

| Cột | Kiểu SQL Server | NULL | DEFAULT | Ý nghĩa |
|---|---|---|---|---|
| PaymentId | BIGINT IDENTITY(1,1) | Không | — | ID ổn định; primary key |
| CreatedAt | DATETIME2(3) | Không | SYSUTCDATETIME() | Thời gian tạo UTC |
| UpdatedAt | DATETIME2(3) | Không | SYSUTCDATETIME() | Ứng dụng cập nhật trong cùng transaction |
| RowVersion | ROWVERSION | Không | — | Optimistic concurrency; không phải timestamp thời gian |
| RegistrationId | BIGINT | Không | — | Đăng ký thanh toán |
| AttemptKey | UNIQUEIDENTIFIER | Không | — | Idempotency cho mỗi lần thanh toán |
| Amount | DECIMAL(18,2) | Không | — | Thanh toán toàn bộ một đơn; không thanh toán từng phần |
| Currency | NVARCHAR(3) | Không | N'VND' | Chỉ VND trong phạm vi đồ án |
| Status | NVARCHAR(20) | Không | N'Pending' | Pending/Paid/Failed/Refunded |
| Method | NVARCHAR(20) | Không | N'Manual' | Manual/BankTransfer; chưa có gateway |
| Reference | NVARCHAR(100) | Có | — | Mã đối soát; không chứa số thẻ |
| ConfirmedBy | BIGINT | Có | — | Admin xác nhận, hoàn tiền hoặc thất bại |
| PaidAt | DATETIME2(3) | Có | — | Mốc đã thu tiền; giữ nguyên khi refund |
| RefundedAt | DATETIME2(3) | Có | — | Mốc hoàn tiền toàn phần |

PK: `PaymentId`. Các ràng buộc khai báo:

- `CONSTRAINT FK_Payments_Registration FOREIGN KEY (RegistrationId) REFERENCES dbo.Registrations(RegistrationId)`
- `CONSTRAINT FK_Payments_Confirmer FOREIGN KEY (ConfirmedBy) REFERENCES dbo.Users(UserId)`
- `CONSTRAINT UQ_Payments_Attempt UNIQUE (AttemptKey)`
- `CONSTRAINT CK_Payments_Amount CHECK (Amount > 0)`
- `CONSTRAINT CK_Payments_Currency CHECK (Currency = N'VND')`
- `CONSTRAINT CK_Payments_Method CHECK (Method IN (N'Manual', N'BankTransfer'))`
- `CONSTRAINT CK_Payments_Status CHECK (Status IN (N'Pending',N'Paid',N'Failed',N'Refunded'))`
- `CONSTRAINT CK_Payments_Paid CHECK (Status NOT IN (N'Paid',N'Refunded') OR (PaidAt IS NOT NULL AND ConfirmedBy IS NOT NULL))`
- `CONSTRAINT CK_Payments_Refund CHECK ((Status = N'Refunded' AND RefundedAt IS NOT NULL AND RefundedAt >= PaidAt) OR (Status <> N'Refunded' AND RefundedAt IS NULL))`

Indexes: clustered PK; mọi UNIQUE constraint tự tạo unique index; `UX_Payments_OnePaid` (RegistrationId) WHERE Status = N'Paid'; `IX_Payments_Registration_Status` (RegistrationId, Status) .

## CheckIns

Chỉ lưu lượt thành công; lần quét bị từ chối ghi AuditLogs

| Cột | Kiểu SQL Server | NULL | DEFAULT | Ý nghĩa |
|---|---|---|---|---|
| CheckInId | BIGINT IDENTITY(1,1) | Không | — | ID ổn định; primary key |
| CreatedAt | DATETIME2(3) | Không | SYSUTCDATETIME() | Thời gian tạo UTC |
| UpdatedAt | DATETIME2(3) | Không | SYSUTCDATETIME() | Ứng dụng cập nhật trong cùng transaction |
| RowVersion | ROWVERSION | Không | — | Optimistic concurrency; không phải timestamp thời gian |
| TicketId | BIGINT | Không | — | Một lần check-in thành công duy nhất |
| EventId | BIGINT | Không | — | Phải khớp vé |
| CheckedInBy | BIGINT | Không | — | Admin/Organizer phụ trách |
| CheckedInAt | DATETIME2(3) | Không | SYSUTCDATETIME() | Thời gian UTC |
| DeviceName | NVARCHAR(100) | Có | — | Tên thiết bị, không chứa QR |

PK: `CheckInId`. Các ràng buộc khai báo:

- `CONSTRAINT UQ_CheckIns_Ticket UNIQUE (TicketId)`
- `CONSTRAINT FK_CheckIns_TicketEvent FOREIGN KEY (TicketId, EventId) REFERENCES dbo.Tickets(TicketId, EventId)`
- `CONSTRAINT FK_CheckIns_User FOREIGN KEY (CheckedInBy) REFERENCES dbo.Users(UserId)`

Indexes: clustered PK; mọi UNIQUE constraint tự tạo unique index; `IX_CheckIns_Event_Time` (EventId, CheckedInAt) .

## RegistrationStatusHistory

Lịch sử append-only, cùng transaction với chuyển trạng thái

| Cột | Kiểu SQL Server | NULL | DEFAULT | Ý nghĩa |
|---|---|---|---|---|
| HistoryId | BIGINT IDENTITY(1,1) | Không | — | ID ổn định; primary key |
| CreatedAt | DATETIME2(3) | Không | SYSUTCDATETIME() | Thời gian tạo UTC |
| UpdatedAt | DATETIME2(3) | Không | SYSUTCDATETIME() | Ứng dụng cập nhật trong cùng transaction |
| RowVersion | ROWVERSION | Không | — | Optimistic concurrency; không phải timestamp thời gian |
| RegistrationId | BIGINT | Không | — | Đăng ký |
| FromStatus | NVARCHAR(20) | Có | — | NULL khi tạo |
| ToStatus | NVARCHAR(20) | Không | — | Trạng thái mới |
| ChangedBy | BIGINT | Có | — | NULL khi tác vụ hệ thống |
| Reason | NVARCHAR(300) | Không | — | Lý do thay đổi; không chứa bí mật |

PK: `HistoryId`. Các ràng buộc khai báo:

- `CONSTRAINT FK_History_Registration FOREIGN KEY (RegistrationId) REFERENCES dbo.Registrations(RegistrationId)`
- `CONSTRAINT FK_History_User FOREIGN KEY (ChangedBy) REFERENCES dbo.Users(UserId)`
- `CONSTRAINT CK_History_From CHECK (FromStatus IS NULL OR FromStatus IN (N'Pending',N'Confirmed',N'Cancelled',N'Expired'))`
- `CONSTRAINT CK_History_To CHECK (ToStatus IN (N'Pending',N'Confirmed',N'Cancelled',N'Expired'))`

Indexes: clustered PK; mọi UNIQUE constraint tự tạo unique index; `IX_History_Registration` (RegistrationId, CreatedAt) .

## AuditLogs

Nhật ký bảo mật; append-only trong GD2

| Cột | Kiểu SQL Server | NULL | DEFAULT | Ý nghĩa |
|---|---|---|---|---|
| AuditLogId | BIGINT IDENTITY(1,1) | Không | — | ID ổn định; primary key |
| CreatedAt | DATETIME2(3) | Không | SYSUTCDATETIME() | Thời gian tạo UTC |
| UpdatedAt | DATETIME2(3) | Không | SYSUTCDATETIME() | Ứng dụng cập nhật trong cùng transaction |
| RowVersion | ROWVERSION | Không | — | Optimistic concurrency; không phải timestamp thời gian |
| ActorId | BIGINT | Có | — | NULL cho đăng nhập thất bại hoặc tác vụ hệ thống |
| EventId | BIGINT | Có | — | Ngữ cảnh sự kiện khi có |
| Action | NVARCHAR(80) | Không | — | Ví dụ CheckInRejected, RoleChanged |
| Outcome | NVARCHAR(20) | Không | — | Success/Rejected/Failure |
| CorrelationId | UNIQUEIDENTIFIER | Không | NEWID() | Liên kết thao tác UI và transaction |
| EntityId | BIGINT | Có | — | ID đối tượng, không phải FK vì đa loại; Action xác định loại |
| ReasonCode | NVARCHAR(60) | Không | — | Mã lỗi, tuyệt đối không log password/token |

PK: `AuditLogId`. Các ràng buộc khai báo:

- `CONSTRAINT FK_AuditLogs_Actor FOREIGN KEY (ActorId) REFERENCES dbo.Users(UserId)`
- `CONSTRAINT FK_AuditLogs_Event FOREIGN KEY (EventId) REFERENCES dbo.Events(EventId)`
- `CONSTRAINT CK_AuditLogs_Outcome CHECK (Outcome IN (N'Success',N'Rejected',N'Failure'))`

Indexes: clustered PK; mọi UNIQUE constraint tự tạo unique index; `IX_AuditLogs_Correlation` (CorrelationId) ; `IX_AuditLogs_Event_Time` (EventId, CreatedAt) .

## Tính toàn vẹn ngoài CHECK

CHECK không thể bảo đảm SUM ở bảng khác. Tổng hạn mức đang sử dụng, tổng tiền, trạng thái thanh toán và quyền truy cập phải kiểm tra trong transaction có khóa event (BR-04 đến BR-15). UNIQUE slot + FK snapshot chặn phát hành vượt Quantity ngay cả khi ghi trực tiếp; schema không thay thế transaction cấp phát sức chứa. DML trực tiếp chỉ dành DBA; tài khoản phát hành thực tế GD2 phải chỉ được EXECUTE các stored procedure có kiểm tra RBAC, chưa cấp quyền DML rộng.

Không dùng rowversion làm thời gian. Không lưu ảnh QR/token thô trong bảng. Không tự động xóa Payments/CheckIns/History khi hủy.
