"""Tạo bộ bàn giao GD1 từ đặc tả; chỉ dùng cho workspace GD1 mới."""
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]

def write(path, text):
    target = ROOT / path
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        raise FileExistsError(f"Không ghi đè: {target}")
    target.write_text(text.strip() + "\n", encoding="utf-8")

# Mỗi cột: tên, kiểu SQL, nullable, default, ý nghĩa.
tables = {}
def table(name, columns, constraints, indexes, purpose):
    tables[name] = dict(columns=columns, constraints=constraints, indexes=indexes, purpose=purpose)

def col(name, typ, nullable=False, default=None, note=""):
    return [name, typ, nullable, default, note]

def base(key):
    return [col(key, "BIGINT IDENTITY(1,1)", note="ID ổn định; primary key"),
            col("CreatedAt", "DATETIME2(3)", default="SYSUTCDATETIME()", note="Thời gian tạo UTC"),
            col("UpdatedAt", "DATETIME2(3)", default="SYSUTCDATETIME()", note="Ứng dụng cập nhật trong cùng transaction"),
            col("RowVersion", "ROWVERSION", note="Optimistic concurrency; không phải timestamp thời gian")]

table("Users", base("UserId") + [
    col("Email", "NVARCHAR(254)", note="Trim + lowercase ở service; collation không phân biệt hoa thường"),
    col("DisplayName", "NVARCHAR(150)", note="Tên hiển thị tiếng Việt"),
    col("PasswordHash", "NVARCHAR(512)", note="Argon2id encoded hash gồm salt, tham số; NULL chỉ cho seed bị khóa", nullable=True),
    col("Role", "NVARCHAR(20)", default="N'PARTICIPANT'", note="Một vai trò chính trên mỗi tài khoản"),
    col("IsActive", "BIT", default="0", note="Chỉ mở sau khi có mật khẩu hợp lệ")], [
    "CONSTRAINT UQ_Users_Email UNIQUE (Email)",
    "CONSTRAINT CK_Users_Role CHECK (Role IN (N'ADMINISTRATOR', N'ORGANIZER', N'PARTICIPANT'))",
    "CONSTRAINT CK_Users_ActivePassword CHECK (IsActive = 0 OR PasswordHash IS NOT NULL)",
    "CONSTRAINT CK_Users_Name CHECK (LEN(LTRIM(RTRIM(DisplayName))) > 0)"], [], "Tài khoản, vai trò và trạng thái khóa")

table("Events", base("EventId") + [
    col("EventCode", "NVARCHAR(40)", note="Mã nghiệp vụ duy nhất"), col("Title", "NVARCHAR(200)", note="Tên sự kiện"),
    col("Description", "NVARCHAR(MAX)", True, note="Nội dung"), col("Venue", "NVARCHAR(300)", note="Địa điểm"),
    col("OrganizerName", "NVARCHAR(200)", note="Đơn vị tổ chức"), col("OwnerId", "BIGINT", note="Người phụ trách; phải là Organizer/Admin tại service"),
    col("StartsAt", "DATETIME2(3)", note="Bắt đầu UTC"), col("EndsAt", "DATETIME2(3)", note="Kết thúc UTC"),
    col("RegistrationOpensAt", "DATETIME2(3)", note="Mở đăng ký UTC"), col("RegistrationClosesAt", "DATETIME2(3)", note="Đóng đăng ký UTC"),
    col("Capacity", "INT", note="Sức chứa thực tế"), col("Status", "NVARCHAR(20)", default="N'Draft'", note="Draft/Published/Closed/Completed/Cancelled")], [
    "CONSTRAINT UQ_Events_Code UNIQUE (EventCode)", "CONSTRAINT FK_Events_Owner FOREIGN KEY (OwnerId) REFERENCES dbo.Users(UserId)",
    "CONSTRAINT CK_Events_Capacity CHECK (Capacity > 0)",
    "CONSTRAINT CK_Events_Time CHECK (EndsAt > StartsAt AND RegistrationOpensAt < RegistrationClosesAt AND RegistrationClosesAt <= StartsAt)",
    "CONSTRAINT CK_Events_Status CHECK (Status IN (N'Draft',N'Published',N'Closed',N'Completed',N'Cancelled'))"],
    [("IX_Events_Status_Start", "Status, StartsAt", ""), ("IX_Events_Owner", "OwnerId", "")], "Sự kiện và giới hạn tổng sức chứa")

table("EventOrganizers", base("EventOrganizerId") + [col("EventId", "BIGINT", note="Sự kiện được phân công"), col("UserId", "BIGINT", note="Organizer được phân công")], [
    "CONSTRAINT UQ_EventOrganizers_Pair UNIQUE (EventId, UserId)",
    "CONSTRAINT FK_EventOrganizers_Event FOREIGN KEY (EventId) REFERENCES dbo.Events(EventId)",
    "CONSTRAINT FK_EventOrganizers_User FOREIGN KEY (UserId) REFERENCES dbo.Users(UserId)"],
    [("IX_EventOrganizers_User", "UserId, EventId", "")], "Phân quyền nhiều người tổ chức; owner luôn có quyền")

table("TicketTypes", base("TicketTypeId") + [
    col("EventId", "BIGINT", note="Sự kiện sở hữu"), col("Name", "NVARCHAR(100)", note="Tên loại vé"),
    col("Price", "DECIMAL(18,2)", default="0", note="VND; 0 là miễn phí"), col("Quota", "INT", note="Hạn mức loại vé"),
    col("SalesOpensAt", "DATETIME2(3)", note="Mở bán UTC"), col("SalesClosesAt", "DATETIME2(3)", note="Đóng bán UTC"),
    col("IsActive", "BIT", default="1", note="Cho phép đăng ký mới")], [
    "CONSTRAINT FK_TicketTypes_Event FOREIGN KEY (EventId) REFERENCES dbo.Events(EventId)",
    "CONSTRAINT UQ_TicketTypes_EventId UNIQUE (TicketTypeId, EventId)",
    "CONSTRAINT UQ_TicketTypes_Name UNIQUE (EventId, Name)",
    "CONSTRAINT CK_TicketTypes_Quota CHECK (Quota > 0)", "CONSTRAINT CK_TicketTypes_Price CHECK (Price >= 0)",
    "CONSTRAINT CK_TicketTypes_Sales CHECK (SalesOpensAt < SalesClosesAt)"], [], "Loại vé; service kiểm tra cửa sổ bán nằm trong cửa sổ sự kiện")

table("Registrations", base("RegistrationId") + [
    col("RegistrationCode", "UNIQUEIDENTIFIER", default="NEWID()", note="Mã đăng ký"),
    col("RequestKey", "UNIQUEIDENTIFIER", note="Idempotency key cho retry yêu cầu"),
    col("UserId", "BIGINT", note="Chủ đăng ký"), col("EventId", "BIGINT", note="Một đăng ký chỉ thuộc một sự kiện"),
    col("Status", "NVARCHAR(20)", default="N'Pending'", note="Pending/Confirmed/Cancelled/Expired"),
    col("TotalAmount", "DECIMAL(18,2)", note="Tổng snapshot detail; service bảo đảm bằng tổng dòng"),
    col("ExpiresAt", "DATETIME2(3)", note="Hạn giữ chỗ; dùng cho Pending"),
    col("ConfirmedAt", "DATETIME2(3)", True, note="Thời điểm xác nhận")], [
    "CONSTRAINT UQ_Registrations_Code UNIQUE (RegistrationCode)", "CONSTRAINT UQ_Registrations_Request UNIQUE (UserId, RequestKey)",
    "CONSTRAINT UQ_Registrations_Event UNIQUE (RegistrationId, EventId)",
    "CONSTRAINT FK_Registrations_User FOREIGN KEY (UserId) REFERENCES dbo.Users(UserId)",
    "CONSTRAINT FK_Registrations_Event FOREIGN KEY (EventId) REFERENCES dbo.Events(EventId)",
    "CONSTRAINT CK_Registrations_Status CHECK (Status IN (N'Pending',N'Confirmed',N'Cancelled',N'Expired'))",
    "CONSTRAINT CK_Registrations_Total CHECK (TotalAmount >= 0)",
    "CONSTRAINT CK_Registrations_Expiry CHECK (ExpiresAt > CreatedAt)",
    "CONSTRAINT CK_Registrations_Confirmation CHECK (Status <> N'Confirmed' OR ConfirmedAt IS NOT NULL)"],
    [("IX_Registrations_Inventory", "EventId, Status, ExpiresAt", ""), ("IX_Registrations_User", "UserId, CreatedAt", "")], "Đơn đăng ký kiêm giữ chỗ; không xóa lịch sử")

table("RegistrationDetails", base("RegistrationDetailId") + [
    col("RegistrationId", "BIGINT", note="Đăng ký cha"), col("EventId", "BIGINT", note="Khóa ghép ngăn đăng ký sai sự kiện"),
    col("TicketTypeId", "BIGINT", note="Loại vé"), col("Quantity", "INT", note="Số lượng; bất biến sau commit"),
    col("UnitPrice", "DECIMAL(18,2)", note="Đơn giá snapshot; không đổi theo giá bán mới")], [
    "CONSTRAINT FK_RegistrationDetails_Registration FOREIGN KEY (RegistrationId, EventId) REFERENCES dbo.Registrations(RegistrationId, EventId)",
    "CONSTRAINT FK_RegistrationDetails_Type FOREIGN KEY (TicketTypeId, EventId) REFERENCES dbo.TicketTypes(TicketTypeId, EventId)",
    "CONSTRAINT UQ_RegistrationDetails_Type UNIQUE (RegistrationId, TicketTypeId)",
    "CONSTRAINT UQ_RegistrationDetails_IssueBound UNIQUE (RegistrationDetailId, EventId, TicketTypeId, Quantity)",
    "CONSTRAINT CK_RegistrationDetails_Quantity CHECK (Quantity BETWEEN 1 AND 100)",
    "CONSTRAINT CK_RegistrationDetails_Price CHECK (UnitPrice >= 0)"],
    [("IX_RegistrationDetails_Type", "TicketTypeId, RegistrationId", "")], "Dòng đặt vé; từ 1 đến 100 vé mỗi loại mỗi đăng ký")

table("Tickets", base("TicketId") + [
    col("RegistrationDetailId", "BIGINT", note="Dòng đăng ký gốc"), col("EventId", "BIGINT", note="Sự kiện phải khớp dòng"),
    col("TicketTypeId", "BIGINT", note="Loại vé phải khớp dòng"), col("DetailQuantity", "INT", note="Lặp Quantity để FK + CHECK giới hạn số vé"),
    col("Ordinal", "INT", note="Vị trí 1..Quantity; không tái sử dụng khi hủy"),
    col("TicketCode", "UNIQUEIDENTIFIER", default="NEWID()", note="Mã hiển thị, không dùng làm QR credential"),
    col("QRTokenHash", "BINARY(32)", note="SHA-256 của 32 byte ngẫu nhiên; chỉ hash lưu DB"),
    col("Status", "NVARCHAR(20)", default="N'Active'", note="Active/Used/Cancelled"),
    col("IssuedAt", "DATETIME2(3)", default="SYSUTCDATETIME()", note="Thời điểm phát hành UTC")], [
    "CONSTRAINT FK_Tickets_Detail FOREIGN KEY (RegistrationDetailId, EventId, TicketTypeId, DetailQuantity) REFERENCES dbo.RegistrationDetails(RegistrationDetailId, EventId, TicketTypeId, Quantity)",
    "CONSTRAINT UQ_Tickets_Code UNIQUE (TicketCode)", "CONSTRAINT UQ_Tickets_QRHash UNIQUE (QRTokenHash)",
    "CONSTRAINT UQ_Tickets_Slot UNIQUE (RegistrationDetailId, Ordinal)", "CONSTRAINT UQ_Tickets_Event UNIQUE (TicketId, EventId)",
    "CONSTRAINT CK_Tickets_Ordinal CHECK (Ordinal >= 1 AND Ordinal <= DetailQuantity)",
    "CONSTRAINT CK_Tickets_Status CHECK (Status IN (N'Active',N'Used',N'Cancelled'))"],
    [("IX_Tickets_Event_Status", "EventId, Status", "")], "Một dòng là một vé; UNIQUE slot giới hạn phát hành ngay tại DB")

table("Payments", base("PaymentId") + [
    col("RegistrationId", "BIGINT", note="Đăng ký thanh toán"), col("AttemptKey", "UNIQUEIDENTIFIER", note="Idempotency cho mỗi lần thanh toán"),
    col("Amount", "DECIMAL(18,2)", note="Thanh toán toàn bộ một đơn; không thanh toán từng phần"),
    col("Currency", "NVARCHAR(3)", default="N'VND'", note="Chỉ VND trong phạm vi đồ án"),
    col("Status", "NVARCHAR(20)", default="N'Pending'", note="Pending/Paid/Failed/Refunded"),
    col("Method", "NVARCHAR(20)", default="N'Manual'", note="Manual/BankTransfer; chưa có gateway"),
    col("Reference", "NVARCHAR(100)", True, note="Mã đối soát; không chứa số thẻ"),
    col("ConfirmedBy", "BIGINT", True, note="Admin xác nhận, hoàn tiền hoặc thất bại"),
    col("PaidAt", "DATETIME2(3)", True, note="Mốc đã thu tiền; giữ nguyên khi refund"),
    col("RefundedAt", "DATETIME2(3)", True, note="Mốc hoàn tiền toàn phần")], [
    "CONSTRAINT FK_Payments_Registration FOREIGN KEY (RegistrationId) REFERENCES dbo.Registrations(RegistrationId)",
    "CONSTRAINT FK_Payments_Confirmer FOREIGN KEY (ConfirmedBy) REFERENCES dbo.Users(UserId)",
    "CONSTRAINT UQ_Payments_Attempt UNIQUE (AttemptKey)", "CONSTRAINT CK_Payments_Amount CHECK (Amount > 0)",
    "CONSTRAINT CK_Payments_Currency CHECK (Currency = N'VND')",
    "CONSTRAINT CK_Payments_Method CHECK (Method IN (N'Manual', N'BankTransfer'))",
    "CONSTRAINT CK_Payments_Status CHECK (Status IN (N'Pending',N'Paid',N'Failed',N'Refunded'))",
    "CONSTRAINT CK_Payments_Paid CHECK (Status NOT IN (N'Paid',N'Refunded') OR (PaidAt IS NOT NULL AND ConfirmedBy IS NOT NULL))",
    "CONSTRAINT CK_Payments_Refund CHECK ((Status = N'Refunded' AND RefundedAt IS NOT NULL AND RefundedAt >= PaidAt) OR (Status <> N'Refunded' AND RefundedAt IS NULL))"],
    [("UX_Payments_OnePaid", "RegistrationId", "WHERE Status = N'Paid'"), ("IX_Payments_Registration_Status", "RegistrationId, Status", "")],
    "Nhiều attempt, tối đa một Paid; Refunded là toàn phần và hủy đơn, không tái xác nhận")

table("CheckIns", base("CheckInId") + [
    col("TicketId", "BIGINT", note="Một lần check-in thành công duy nhất"), col("EventId", "BIGINT", note="Phải khớp vé"),
    col("CheckedInBy", "BIGINT", note="Admin/Organizer phụ trách"), col("CheckedInAt", "DATETIME2(3)", default="SYSUTCDATETIME()", note="Thời gian UTC"),
    col("DeviceName", "NVARCHAR(100)", True, note="Tên thiết bị, không chứa QR")], [
    "CONSTRAINT UQ_CheckIns_Ticket UNIQUE (TicketId)",
    "CONSTRAINT FK_CheckIns_TicketEvent FOREIGN KEY (TicketId, EventId) REFERENCES dbo.Tickets(TicketId, EventId)",
    "CONSTRAINT FK_CheckIns_User FOREIGN KEY (CheckedInBy) REFERENCES dbo.Users(UserId)"],
    [("IX_CheckIns_Event_Time", "EventId, CheckedInAt", "")], "Chỉ lưu lượt thành công; lần quét bị từ chối ghi AuditLogs")

table("RegistrationStatusHistory", base("HistoryId") + [
    col("RegistrationId", "BIGINT", note="Đăng ký"), col("FromStatus", "NVARCHAR(20)", True, note="NULL khi tạo"),
    col("ToStatus", "NVARCHAR(20)", note="Trạng thái mới"), col("ChangedBy", "BIGINT", True, note="NULL khi tác vụ hệ thống"),
    col("Reason", "NVARCHAR(300)", note="Lý do thay đổi; không chứa bí mật")], [
    "CONSTRAINT FK_History_Registration FOREIGN KEY (RegistrationId) REFERENCES dbo.Registrations(RegistrationId)",
    "CONSTRAINT FK_History_User FOREIGN KEY (ChangedBy) REFERENCES dbo.Users(UserId)",
    "CONSTRAINT CK_History_From CHECK (FromStatus IS NULL OR FromStatus IN (N'Pending',N'Confirmed',N'Cancelled',N'Expired'))",
    "CONSTRAINT CK_History_To CHECK (ToStatus IN (N'Pending',N'Confirmed',N'Cancelled',N'Expired'))"],
    [("IX_History_Registration", "RegistrationId, CreatedAt", "")], "Lịch sử append-only, cùng transaction với chuyển trạng thái")

table("AuditLogs", base("AuditLogId") + [
    col("ActorId", "BIGINT", True, note="NULL cho đăng nhập thất bại hoặc tác vụ hệ thống"),
    col("EventId", "BIGINT", True, note="Ngữ cảnh sự kiện khi có"), col("Action", "NVARCHAR(80)", note="Ví dụ CheckInRejected, RoleChanged"),
    col("Outcome", "NVARCHAR(20)", note="Success/Rejected/Failure"),
    col("CorrelationId", "UNIQUEIDENTIFIER", default="NEWID()", note="Liên kết thao tác UI và transaction"),
    col("EntityId", "BIGINT", True, note="ID đối tượng, không phải FK vì đa loại; Action xác định loại"),
    col("ReasonCode", "NVARCHAR(60)", note="Mã lỗi, tuyệt đối không log password/token")], [
    "CONSTRAINT FK_AuditLogs_Actor FOREIGN KEY (ActorId) REFERENCES dbo.Users(UserId)",
    "CONSTRAINT FK_AuditLogs_Event FOREIGN KEY (EventId) REFERENCES dbo.Events(EventId)",
    "CONSTRAINT CK_AuditLogs_Outcome CHECK (Outcome IN (N'Success',N'Rejected',N'Failure'))"],
    [("IX_AuditLogs_Correlation", "CorrelationId", ""), ("IX_AuditLogs_Event_Time", "EventId, CreatedAt", "")], "Nhật ký bảo mật; append-only trong GD2")

write("database/schema_manifest.json", json.dumps(tables, ensure_ascii=False, indent=2))
write("database/01_create_database.sql", """
-- Chạy riêng bằng SSMS/sqlcmd, ngoài transaction. Không DROP database.
USE master;
GO
IF DB_ID(N'EventTicketManagementDB') IS NULL
    EXEC(N'CREATE DATABASE EventTicketManagementDB COLLATE Vietnamese_100_CI_AS');
GO
USE EventTicketManagementDB;
GO
-- Không thay collation database đã tồn tại; kiểm tra trước khi dùng.
SELECT name, collation_name FROM sys.databases WHERE name = N'EventTicketManagementDB';
GO
""")
sql = ["USE EventTicketManagementDB;", "GO", "SET XACT_ABORT ON;", "GO", "-- Mỗi CREATE là một batch; rerun chỉ bỏ qua bảng tồn tại, KHÔNG tự migrate schema."]
dictionary = ["# 08. Data Dictionary và quan hệ", "", "Nguồn hợp đồng: `database/schema_manifest.json`; DDL sinh đồng nhất từ manifest. SQL Server 2019+; collation `Vietnamese_100_CI_AS`, Unicode có dấu, thời gian UTC. BIGINT IDENTITY là khóa nội bộ; mã nghiệp vụ không thay thế PK.", "", "Mọi FK dùng NO ACTION (mặc định), không cascade delete. CreatedAt/UpdatedAt mặc định UTC; UpdatedAt do service ghi, RowVersion do SQL Server tạo. Không xóa đối tượng đã có lịch sử. Mọi cột không ghi nullable đều NOT NULL."]
for name, t in tables.items():
    pk = t["columns"][0][0]
    lines = []
    for n, typ, null, default, note in t["columns"]:
        definition = f"    {n} {typ} {'NULL' if null else 'NOT NULL'}"
        if default:
            definition += f" CONSTRAINT DF_{name}_{n} DEFAULT ({default})"
        lines.append(definition)
    lines.append(f"    CONSTRAINT PK_{name} PRIMARY KEY ({pk})")
    lines.extend("    " + c for c in t["constraints"])
    sql.append(f"IF OBJECT_ID(N'dbo.{name}', N'U') IS NULL\nBEGIN\n    CREATE TABLE dbo.{name} (\n" + ",\n".join(lines) + "\n    );\nEND;\nGO")
    dictionary += ["", f"## {name}", "", t["purpose"], "", "| Cột | Kiểu SQL Server | NULL | DEFAULT | Ý nghĩa |", "|---|---|---|---|---|"]
    for n, typ, null, default, note in t["columns"]:
        dictionary.append(f"| {n} | {typ} | {'Có' if null else 'Không'} | {default or '—'} | {note} |")
    dictionary += ["", f"PK: `{pk}`. Các ràng buộc khai báo:", ""]
    dictionary += [f"- `{c}`" for c in t["constraints"]]
    dictionary += ["", "Indexes: clustered PK; mọi UNIQUE constraint tự tạo unique index; " + ("; ".join(f"`{i}` ({cols}) {where}" for i, cols, where in t["indexes"]) or "không có secondary index ngoài UNIQUE") + "."]
dictionary += ["", "## Tính toàn vẹn ngoài CHECK", "", "CHECK không thể bảo đảm SUM ở bảng khác. Tổng hạn mức đang sử dụng, tổng tiền, trạng thái thanh toán và quyền truy cập phải kiểm tra trong transaction có khóa event (BR-04 đến BR-15). UNIQUE slot + FK snapshot chặn phát hành vượt Quantity ngay cả khi ghi trực tiếp; schema không thay thế transaction cấp phát sức chứa. DML trực tiếp chỉ dành DBA; tài khoản phát hành thực tế GD2 phải chỉ được EXECUTE các stored procedure có kiểm tra RBAC, chưa cấp quyền DML rộng.", "", "Không dùng rowversion làm thời gian. Không lưu ảnh QR/token thô trong bảng. Không tự động xóa Payments/CheckIns/History khi hủy."]
write("database/02_create_tables.sql", "\n".join(sql))
write("docs/08_database_dictionary.md", "\n".join(dictionary))
idx = ["USE EventTicketManagementDB;", "GO", "-- PK/FK/UNIQUE/CHECK/DEFAULT được tạo nguyên tử cùng bảng trong 02.", "-- 03 chỉ bổ sung secondary indexes; không tạo lại constraint khi rerun."]
for name, t in tables.items():
    for index, columns, where in t["indexes"]:
        unique = "UNIQUE " if index.startswith("UX_") else ""
        idx.append(f"IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'{index}' AND object_id = OBJECT_ID(N'dbo.{name}'))\n    CREATE {unique}INDEX {index} ON dbo.{name} ({columns}) {where};\nGO")
write("database/03_constraints_indexes.sql", "\n".join(idx))
write("database/04_seed_data.sql", """
USE EventTicketManagementDB;
GO
SET XACT_ABORT ON;
BEGIN TRY
    BEGIN TRANSACTION;
    -- Chỉ seed tài khoản BỊ KHÓA, không có mật khẩu mặc định hay credential dùng thật.
    IF NOT EXISTS (SELECT 1 FROM dbo.Users WITH (UPDLOCK,HOLDLOCK) WHERE Email=N'admin@example.invalid')
        INSERT dbo.Users(Email,DisplayName,Role,IsActive) VALUES(N'admin@example.invalid',N'Quản trị mẫu',N'ADMINISTRATOR',0);
    IF NOT EXISTS (SELECT 1 FROM dbo.Users WITH (UPDLOCK,HOLDLOCK) WHERE Email=N'organizer@example.invalid')
        INSERT dbo.Users(Email,DisplayName,Role,IsActive) VALUES(N'organizer@example.invalid',N'Ban tổ chức mẫu',N'ORGANIZER',0);
    IF NOT EXISTS (SELECT 1 FROM dbo.Users WITH (UPDLOCK,HOLDLOCK) WHERE Email=N'participant@example.invalid')
        INSERT dbo.Users(Email,DisplayName,Role,IsActive) VALUES(N'participant@example.invalid',N'Người tham dự mẫu',N'PARTICIPANT',0);
    DECLARE @owner BIGINT=(SELECT UserId FROM dbo.Users WHERE Email=N'organizer@example.invalid');
    IF NOT EXISTS (SELECT 1 FROM dbo.Events WITH (UPDLOCK,HOLDLOCK) WHERE EventCode=N'DEMO-GD1')
        INSERT dbo.Events(EventCode,Title,Description,Venue,OrganizerName,OwnerId,StartsAt,EndsAt,RegistrationOpensAt,RegistrationClosesAt,Capacity,Status)
        VALUES(N'DEMO-GD1',N'Hội thảo Python mẫu',N'Dữ liệu thiết kế GD1, không dùng vận hành',N'TP. Hồ Chí Minh',N'Câu lạc bộ Công nghệ',@owner,
          DATEADD(day,30,SYSUTCDATETIME()),DATEADD(day,30,DATEADD(hour,4,SYSUTCDATETIME())),
          DATEADD(day,-1,SYSUTCDATETIME()),DATEADD(day,29,SYSUTCDATETIME()),100,N'Draft');
    DECLARE @event BIGINT=(SELECT EventId FROM dbo.Events WHERE EventCode=N'DEMO-GD1');
    IF NOT EXISTS (SELECT 1 FROM dbo.EventOrganizers WHERE EventId=@event AND UserId=@owner)
        INSERT dbo.EventOrganizers(EventId,UserId) VALUES(@event,@owner);
    IF NOT EXISTS (SELECT 1 FROM dbo.TicketTypes WHERE EventId=@event AND Name=N'Tiêu chuẩn')
        INSERT dbo.TicketTypes(EventId,Name,Price,Quota,SalesOpensAt,SalesClosesAt)
        SELECT @event,N'Tiêu chuẩn',0,80,RegistrationOpensAt,RegistrationClosesAt FROM dbo.Events WHERE EventId=@event;
    IF NOT EXISTS (SELECT 1 FROM dbo.TicketTypes WHERE EventId=@event AND Name=N'VIP')
        INSERT dbo.TicketTypes(EventId,Name,Price,Quota,SalesOpensAt,SalesClosesAt)
        SELECT @event,N'VIP',150000,20,RegistrationOpensAt,RegistrationClosesAt FROM dbo.Events WHERE EventId=@event;
    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;
GO
""")

for folder in ["config", "db", "models", "repositories", "services", "ui", "utils"]:
    write(f"src/{folder}/__init__.py", f'"""{folder}: khung package GD1; triển khai theo docs/07_system_architecture.md ở GD2."""')
write("src/__init__.py", '"""EventTicketManagement — GD1 design scaffold."""')
write("src/main.py", '''"""Điểm vào kiểm tra khung GD1; chưa khởi tạo GUI hoặc kết nối DB."""
def main() -> int:
    print("EventTicketManagement: GD1 hoàn thành thiết kế; xem README.md để bắt đầu GD2.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
''')
write("requirements.txt", """
# Khoảng phiên bản mục tiêu; chưa resolve/install. Chốt lock file sau integration GD2.
PySide6>=6.6,<7
SQLAlchemy>=2.0,<3
pyodbc>=5,<6
qrcode[pil]>=7.4,<9
opencv-python>=4.8,<5
reportlab>=4,<5
matplotlib>=3.8,<4
argon2-cffi>=23.1,<26
python-dotenv>=1,<2
pytest>=8,<10
PyInstaller>=6,<7
""")
write(".gitignore", """
.venv/
__pycache__/
*.py[cod]
.pytest_cache/
.env
.env.*
!.env.example
build/
dist/
*.spec
logs/
exports/
*.bak
*.mdf
*.ldf
.coverage
.idea/
.vscode/
""")
write(".env.example", """
# Mẫu không chứa bí mật; GD1 chưa đọc cấu hình hay kết nối DB.
APP_ENV=development
DB_SERVER=localhost\\SQLEXPRESS
DB_NAME=EventTicketManagementDB
DB_DRIVER=ODBC Driver 18 for SQL Server
DB_TRUSTED_CONNECTION=yes
DB_ENCRYPT=yes
DB_TRUST_SERVER_CERTIFICATE=no
APP_TIMEZONE=Asia/Ho_Chi_Minh
RESERVATION_TTL_MINUTES=15
LOG_LEVEL=INFO
""")

write("docs/01_project_overview.md", """
# 01. Tổng quan dự án

**DEVELOPMENT OF EVENT REGISTRATION AND TICKET MANAGEMENT SOFTWARE** — Phần mềm quản lý đăng ký sự kiện và vé tham dự.

## Mục tiêu và kết quả GD1
Thiết kế ứng dụng desktop Python 3.11+ chạy Windows cho Admin, Organizer và Participant. Chu trình: xuất bản sự kiện → lựa chọn loại vé → giữ chỗ → xác nhận miễn phí/thanh toán → phát hành QR → check-in → thống kê. Chín module được phân tích tại 03; chưa triển khai nghiệp vụ hay GUI GD2.

## Phạm vi
Trong phạm vi: tài khoản/RBAC, sự kiện, loại vé, đăng ký nhiều loại vé trong cùng sự kiện, giữ chỗ 15 phút, vé QR/PDF, check-in online SQL Server, thanh toán toàn phần thủ công, hoàn tiền toàn phần, báo cáo và lịch sử.
Ngoài phạm vi: website, gateway thật, offline check-in, chia thanh toán, chuyển nhượng vé, ghế đánh số theo sơ đồ sân khấu, nhiều tiền tệ, email/SMS và hệ thống nhiều tenant. Ordinal là thứ tự vé trong đơn, không là số ghế.

## Giả định cần xác nhận trước GD2
- Một user có một vai trò chính. Organizer được phân công nhiều sự kiện qua EventOrganizers; OwnerId cũng được quyền quản lý.
- Participant có thể mua nhiều vé; người giữ QR được xem là người sử dụng vé. Chưa thu thập danh tính từng người đi cùng. Không hỗ trợ chuyển chủ đơn.
- VND duy nhất, không thuế/phí/giảm giá. TotalAmount = SUM(Quantity * UnitPrice); Decimal Python, DECIMAL SQL. Giá là snapshot.
- Tất cả ngày giờ DB là UTC, GUI chuyển sang Asia/Ho_Chi_Minh. Khoảng bán dạng [opens, closes), check-in [StartsAt - 60 phút, EndsAt).
- Pending hết hạn vẫn chiếm chỗ cho đến khi transaction cleanup đổi thành Expired. Cách này bảo thủ, không bán vượt nếu worker ngừng.
- Không hủy đơn đã có check-in. Hủy đơn Paid là yêu cầu nghiệp vụ phải hoàn tiền và hủy vé trong cùng transaction sau khi Admin xác nhận đã hoàn thực tế; chưa có cổng hoàn tiền.
- Chỉ môi trường quản lý tin cậy kết nối trực tiếp DB trong đồ án. Phân phối desktop cho người dùng không tin cậy cần bổ sung service trung gian trước production.

## Chỉ số thành công
Không bán vượt sức chứa/hạn mức; mỗi vé check-in tối đa một lần; không lộ credential trong QR/log; đầy đủ traceability FR → UC → BR → test; mọi thay đổi trạng thái quan trọng có audit.

## Rủi ro chính
Direct DB client không tạo ranh giới bảo mật mạnh nếu lộ tài khoản DB. Giảm thiểu bằng Windows identity theo người dùng và stored procedure có xác thực quyền server-side; không tin ActorId do client gửi. Phải thiết kế ánh xạ SQL principal → Users ở GD2 trước triển khai thật.
SQL Server/ODBC/Qt packaging và camera cần kiểm tra trên máy đích. Bộ bàn giao không chứng minh integration thành công khi chưa có môi trường.
""")

write("docs/02_srs.md", """
# 02. Software Requirements Specification — baseline GD1 v1.0

## Bối cảnh và bên liên quan
Nhà trường/đơn vị tổ chức là chủ hệ thống, Admin quản trị vận hành, Organizer quản lý các sự kiện được giao, Participant đăng ký và dùng vé. DBA quản lý SQL Server, không là vai trò ứng dụng. Phần mềm gồm một desktop client và SQL Server trên LAN; Internet không bắt buộc cho chức năng cốt lõi.

## Thuật ngữ
Registration: một đơn thuộc một user và một event. RegistrationDetail: loại vé, số lượng và giá snapshot. Held: số lượng thuộc đơn Pending (kể cả chờ cleanup). Allocated: số lượng đơn Confirmed. Issued: số bản ghi Tickets đã sinh, kể cả sau hủy nếu báo cáo lịch sử. Available: min(hạn mức loại trừ held/allocated, sức chứa event trừ held/allocated). Paid: đã được Admin xác nhận, không suy ra từ ảnh biên lai. Check-in: một lần chấp nhận vé và ghi CheckIns.

## Hợp đồng yêu cầu
FR-01..FR-09 trong 03 là yêu cầu chức năng bắt buộc. NFR-01..NFR-10 trong 04 là yêu cầu chất lượng mục tiêu GD2. BR-01..BR-18 trong 06 là chính sách dữ liệu. UC-01..UC-15 trong 05 mô tả tương tác; ma trận 10 liên kết kiểm thử.

## Input/output và giao tiếp ngoài
- Người dùng nhập Unicode; giới hạn theo Data Dictionary, trim trước validation, không cắt ngầm dữ liệu.
- Scanner OpenCV nhận khung hình webcam, giải mã QR qua QRCodeDetector; nhập token thủ công cùng validation khi không có camera. Không tải URL hay thực thi nội dung QR.
- QR định dạng `ETM1:<64 ký tự hex thường>`; token là secrets.token_bytes(32). Hash SHA-256 raw bytes để lookup. TicketCode chỉ phục vụ tra cứu hiển thị; không chấp nhận thay token.
- ReportLab xuất PDF A4/vé; qrcode tạo bitmap tại memory; Matplotlib nhúng FigureCanvasQTAgg. Lưu file do user chọn, xác nhận nếu ghi đè, hạn chế file chứa dữ liệu cá nhân.
- SQLAlchemy 2.x + pyodbc, ODBC Driver 18, TLS xác thực chứng chỉ; session riêng mỗi worker, không dùng session trên GUI thread.

## Tính sẵn sàng và lỗi
Mất DB: ngừng thao tác ghi, báo rõ kết quả chưa biết khi timeout sau commit; retry dùng RequestKey/AttemptKey. Mất camera: cho nhập token. Không dùng cache offline để quyết định quyền check-in. Lỗi kỹ thuật hiển thị thông báo tiếng Việt + CorrelationId, không lộ SQL/connection string.

## Vòng đời và chấp nhận GD1
Chuyển trạng thái chỉ theo 06. Không xóa cứng dữ liệu đã liên kết. Tài liệu, 8 Mermaid, 11 bảng và SQL kiểm chứng phải tồn tại, các kết quả kiểm tra được ghi ở 12. Acceptance GD2 yêu cầu chạy test thực trên SQL Server; static tests GD1 không thay thế.

## Quản lý thay đổi
Thay đổi policy sức chứa/hoàn tiền/role phải cập nhật đồng thời 03/05/06/08/10, ERD và migration mới; script bootstrap không tự nâng cấp database có schema cũ. Duyệt baseline GD1 với giảng viên trước GD2.
""")

modules = [
 ("FR-01", "Authentication & Authorization", "Xác thực và tạo SessionContext chỉ trong bộ nhớ", "Tất cả; Admin quản lý credential", "Email, password, context thao tác", "Chuẩn hóa email, truy vấn user active, verify Argon2id; giới hạn 5 lần sai/15 phút theo tài khoản + máy; kiểm tra role/scope ở service và DB boundary; logout xóa context", "SessionContext(user_id, role), quyền và thông báo chung khi sai", "BR-01, BR-02", "AUTH_INVALID/AUTH_LOCKED/FORBIDDEN; không tiết lộ user có tồn tại; DB unavailable không đăng nhập", "Users, AuditLogs, argon2-cffi", "Mật khẩu đúng/active cho vào Dashboard; sai/locked bị từ chối; gọi thẳng service ngoài quyền vẫn thất bại", "UC-01, UC-02"),
 ("FR-02", "Event Management", "Quản lý vòng đời và tìm kiếm sự kiện", "Admin; Organizer owner/assigned; Participant đọc Published", "Title, venue, organizer, thời gian, capacity, bộ lọc", "Validate Unicode/thời gian; lưu Draft; xuất bản khi có loại vé hợp lệ; lọc phân trang theo text, ngày, status, capacity, venue, OrganizerName; update kiểm RowVersion", "Danh sách/chi tiết và kết quả tạo/cập nhật/đóng/hủy", "BR-02, BR-03, BR-04, BR-16", "EVENT_TIME_INVALID/STALE_DATA/CAPACITY_CONFLICT; event có đăng ký chỉ hủy mềm", "Events, TicketTypes, EventOrganizers", "Không truy cập event ngoài scope; EndsAt <= StartsAt bị chặn DB; giảm capacity dưới allocations bị từ chối", "UC-03, UC-04"),
 ("FR-03", "Ticket Type Management", "Định nghĩa vé miễn phí/trả phí và hạn mức", "Admin; Organizer theo event", "Name, Price, Quota, SalesOpensAt, SalesClosesAt", "Giá Decimal >=0, quota>0; cửa sổ bán nằm trong event; tổng quota <= capacity; thay đổi không tác động snapshot đơn cũ; vô hiệu thay xóa loại đã dùng", "Loại vé và số Held/Allocated/Available", "BR-03, BR-04, BR-05", "QUOTA_INVALID/SALE_WINDOW_INVALID/DUPLICATE_NAME; update xung đột trả STALE_DATA", "TicketTypes, Events, Registrations, Details", "Giá 0 hợp lệ; âm bị chặn; giảm quota thấp hơn held+allocated bị từ chối", "UC-05"),
 ("FR-04", "Registration Management", "Tạo đơn nguyên tử và theo dõi lịch sử", "Participant; Admin quản lý; Organizer xem theo scope", "EventId, danh sách TicketTypeId/Quantity, RequestKey; lý do hủy", "Khóa event trước; kiểm active user/published/sales; cleanup Pending hết hạn; kiểm tổng theo event và từng loại; tính snapshot; tạo Pending + details + history; miễn phí xác nhận/phát hành trong cùng transaction; trả phí giữ 15 phút", "RegistrationCode, TotalAmount, ExpiresAt, trạng thái và lịch sử", "BR-04..BR-09, BR-14", "SOLD_OUT/EXPIRED/REGISTRATION_CLOSED/INVALID_QUANTITY; lỗi bất kỳ rollback; retry cùng key trả cùng đơn", "Events, Types, Registrations, Details, History, PaymentService, TicketService", "Hai kết nối lấy vé cuối: một đơn thành công, một SOLD_OUT; mixed basket không thành công một phần", "UC-06, UC-07"),
 ("FR-05", "Ticket Management", "Phát hành và xuất vé QR duy nhất", "Hệ thống; Participant sở hữu; Admin/Organizer quản lý theo event", "Đơn Confirmed, slot detail/ordinal, yêu cầu PDF/QR", "Chỉ đơn miễn phí hoặc đủ Paid; mỗi quantity tạo một slot; sinh 32 random bytes, lưu SHA-256; TicketCode UUID unique; retry không thêm slot; xuất lại QR phải rotate token có audit và xác nhận cảnh báo QR cũ hết hiệu lực", "TicketCode, QR hiển thị, PDF và trạng thái", "BR-08, BR-10, BR-11", "NOT_PAID/NOT_CONFIRMED/TOKEN_COLLISION; collision retry có giới hạn; lỗi PDF không rollback vé đã commit", "Tickets, RegistrationDetails, qrcode, ReportLab", "Số Tickets <= Quantity được DB cưỡng chế; QR không chứa PII; user không đọc được vé của người khác", "UC-08, UC-09"),
 ("FR-06", "Check-in Management", "Xác minh và ghi nhận một lần tham dự", "Admin; Organizer owner/assigned", "Event được chọn, ETM1 token từ camera/nhập tay", "Parse length/prefix/hex; hash bytes; khóa event rồi registration/ticket; kiểm scope, window, event status Published/Closed, registration Confirmed, thanh toán, ticket Active; INSERT CheckIns và UPDATE Used cùng transaction", "Kết quả Accepted hoặc mã từ chối và mốc UTC hiển thị giờ địa phương", "BR-02, BR-08, BR-12, BR-13", "QR_INVALID/WRONG_EVENT/ALREADY_USED/CANCELLED/NOT_PAID/OUTSIDE_WINDOW; không tạo CheckIns khi từ chối; AuditLogs lưu lý do", "OpenCV QRCodeDetector, Tickets, Payments, CheckIns, AuditLogs", "Quét đồng thời cùng vé chỉ một Accepted; hủy/refund đồng thời được tuần tự hóa bằng khóa event", "UC-10"),
 ("FR-07", "Payment Management", "Theo dõi xác nhận/hoàn tiền toàn phần thủ công", "Admin xác nhận; Organizer xem theo event; Participant xem của mình", "RegistrationId, Amount, Method, Reference, AttemptKey", "Tạo Pending cho đơn trả phí; Admin xác nhận sau đối soát; khóa event kiểm chưa hết hạn và Amount=Total; Paid+Confirmed+issue+history cùng transaction; Failed cho phép attempt mới; Refunded hủy đơn/vé atomically", "Lịch sử attempts Pending/Paid/Failed/Refunded, biên nhận nội bộ", "BR-07, BR-08, BR-14, BR-15", "AMOUNT_MISMATCH/DUPLICATE_PAYMENT/HOLD_EXPIRED/REFUND_DENIED; tiền đến sau expiry đưa vào đối soát, không tự phát hành", "Payments, Registrations, TicketService, AuditLogs", "Pending không dùng được vé; callback/retry không thu/issue trùng; không partial refund và không refund đã check-in", "UC-11, UC-12"),
 ("FR-08", "Reporting & Statistics", "Báo cáo chính xác theo scope", "Admin toàn hệ thống; Organizer theo event; Participant lịch sử riêng", "Khoảng thời gian, event, trạng thái", "Query aggregate riêng mỗi fact tránh nhân dòng join; net revenue = SUM(Paid.Amount) theo PaidAt, refund theo RefundedAt; attendance = CheckIns/eligible issued tại cutoff; query snapshot nhất quán hoặc report transaction ngắn", "Bảng KPI, Matplotlib chart, PDF, lịch sử tham dự", "BR-02, BR-17", "EMPTY_DATA cho mẫu số 0 hiển thị 0%; EXPORT_DENIED/DB_UNAVAILABLE; luôn ghi thời điểm cutoff", "ReportingService, repositories, Matplotlib, ReportLab", "Refund không tính doanh thu thuần; không cộng Quantity với số Tickets; organizer không thấy tổng event khác", "UC-13, UC-14"),
 ("FR-09", "User Management", "Quản trị thông tin, role và khóa tài khoản", "Admin; tất cả sửa profile/mật khẩu của mình", "UserId, Email, DisplayName, Role, IsActive, RowVersion", "Tìm kiếm phân trang; unique email; hash mật khẩu mới; bảo vệ Admin active cuối cùng dưới khóa quản trị; role/lock thay đổi audit và buộc session refresh; user sở hữu event không đổi role tùy tiện", "Hồ sơ và trạng thái tài khoản đã kiểm quyền", "BR-01, BR-02, BR-18", "DUPLICATE_EMAIL/LAST_ADMIN/OWNER_TRANSFER_REQUIRED/STALE_DATA; không trả PasswordHash ra DTO", "Users, EventOrganizers, Events, AuditLogs", "Participant không đổi role; khóa user có hiệu lực ở lần ghi tiếp; không thể khóa Admin cuối", "UC-15")
]
content = ["# 03. Functional Requirements", "", "Mỗi FR là một module bắt buộc; acceptance dưới đây là tiêu chí GD2, chưa tuyên bố đã chạy."]
for ident, name, goal, actor, inp, logic, out, rules, errors, deps, ac, uc in modules:
    content += ["", f"## {ident} — {name}", ""]
    for label, value in [("Mục tiêu",goal),("Actor",actor),("Input",inp),("Processing Logic",logic),("Output",out),("Business Rules",rules),("Error Handling",errors),("Dependencies",deps),("Acceptance Criteria",ac),("Use Cases",uc)]:
        content.append(f"- **{label}:** {value}.")
write("docs/03_functional_requirements.md", "\n".join(content))

write("docs/04_nonfunctional_requirements.md", """
# 04. Non-functional Requirements

Các con số là mục tiêu nghiệm thu GD2 trên Windows 11, 4 CPU/8 GB RAM, SQL Server LAN RTT <=10 ms, 100.000 Tickets, 50.000 Registrations, 10 client đồng thời; chưa đo ở GD1.

| ID | Yêu cầu đo được | Cách xác minh |
|---|---|---|
| NFR-01 | List 50 dòng p95 <=2 giây; search dùng debounce 300 ms; query phân trang ổn định CreatedAt + ID | 100 lần query cold/warm và execution plan |
| NFR-02 | Check-in online p95 <=1 giây, đăng ký p95 <=3 giây; UI không block >100 ms | QSignalSpy + timer và đo DB dưới tải 10 client |
| NFR-03 | Argon2id tối thiểu memory 19 MiB, time 2, parallelism 1; salt thư viện; không plaintext/log hash | Review và test verify/hash; benchmark tăng cost nếu khả thi |
| NFR-04 | TLS DB có chứng chỉ tin cậy, parameterized SQL 100%, kiểm RBAC tất cả thao tác service và DB | Kiểm connection và negative permission tests |
| NFR-05 | 0 oversell, 0 duplicate success trong 100 lượt race hai connection; atomic rollback | Integration SQL Server thật; không thay SQLite |
| NFR-06 | Backup hằng ngày, mục tiêu RPO 24h/RTO 4h cho đồ án | Restore bản backup sang DB khác, đối chiếu count/checksum nghiệp vụ |
| NFR-07 | Python 3.11+, Windows 10/11 x64 có ODBC18; build PyInstaller chạy trên máy sạch | Smoke Qt platform plugins, camera, PDF, Matplotlib |
| NFR-08 | Tách UI/service/repository; type hints API; unit tests policy và transaction error paths | Review import dependencies; pytest và coverage phần logic quan trọng |
| NFR-09 | Unicode tiếng Việt, keyboard Tab/Enter, bảng có header, trạng thái có chữ/icon, font >=10 pt, DPI 100–150% | Kiểm UI bằng bàn phím và visual review |
| NFR-10 | Audit có UTC, actor, correlation, outcome; không token/password/PII dư thừa; log rotate và ACL | Test redaction và quyền đọc file |

## Lưu trữ và riêng tư
Chỉ giữ email/tên phục vụ chức năng. Giả định retention: audit 180 ngày, registration/payment theo chính sách đơn vị cần xác nhận trước vận hành; không tự tuyên bố đáp ứng luật. Xuất báo cáo cần quyền và cảnh báo dữ liệu cá nhân; directory export không commit Git. Không log ảnh camera. Camera giải phóng khi đóng màn hình; không gửi video ra mạng.

## Khả năng phục hồi
Retry deadlock 1205 tối đa 3 lần với jitter và cùng idempotency key. Timeout sau commit: tra key trước khi retry. Không retry tự động mọi lỗi SQL. Backup/restore có diễn tập; không dựa vào file .mdf copy khi SQL đang hoạt động.

Nguồn security policy: [OWASP Password Storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html); đây là baseline thiết kế, cần đối chiếu khi GD2 triển khai.
""")

write("docs/05_use_cases.md", """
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
""" + "\n\n".join(
    f"## {uid} — {title}\n\n- **Actor:** {actor}.\n- **Trigger:** {trigger}.\n- **Tiền điều kiện:** {pre}.\n- **Luồng chính:** {flow}.\n- **Ngoại lệ:** {alt}.\n- **Hậu điều kiện:** {post}.\n- **Liên kết:** {refs}."
    for uid,title,actor,trigger,pre,flow,alt,post,refs in [
      ("UC-01","Đăng nhập","Tất cả","Mở Login và chọn Đăng nhập","User active, DB khả dụng","1) Nhập email/password; 2) verify hash; 3) kiểm role; 4) tạo SessionContext; 5) mở Dashboard","Sai credential: thông báo chung; quá ngưỡng: chờ 15 phút; user locked không tạo session","Có session trong RAM, password không log","FR-01; BR-01; TC-01, TC-02"),
      ("UC-02","Đăng xuất","Tất cả","Chọn Đăng xuất","Có session","1) Xác nhận bỏ thay đổi chưa lưu; 2) dừng camera/worker; 3) clear context; 4) về Login","Worker đang commit: đợi kết quả hoặc tra idempotency key trước đóng","Không còn quyền dùng session cũ","FR-01; BR-01; TC-03"),
      ("UC-03","Tra cứu sự kiện","Tất cả","Chọn menu Events hoặc tìm kiếm","Có session","1) Áp scope; 2) nhập filter; 3) phân trang; 4) xem detail","Không kết quả: empty state; không có quyền: FORBIDDEN","Không thay đổi dữ liệu","FR-02; BR-02; TC-04"),
      ("UC-04","Quản lý sự kiện","Admin/Organizer","Tạo/Sửa/Xuất bản/Đóng/Hủy","Có quyền event; RowVersion khi sửa","1) Nhập form; 2) validate; 3) khóa event; 4) kiểm allocations; 5) lưu và audit; 6) refresh","Sai thời gian/capacity: từ chối; stale version: reload; hủy event có Paid: cần Admin giải quyết hoàn tiền trước hoàn tất","Draft hoặc trạng thái hợp lệ; không xóa registration/payment","FR-02; BR-03, BR-16; TC-05, TC-06"),
      ("UC-05","Quản lý loại vé","Admin/Organizer","Chọn Ticket Types trong event","Có quyền E/A, event chưa Completed/Cancelled","1) Nhập giá/quota/sales; 2) kiểm thời gian và tổng quota; 3) lock event; 4) lưu; 5) refresh tồn kho","Âm, trùng tên, quota dưới allocations: từ chối; loại đã dùng chỉ vô hiệu","Loại vé hợp lệ, snapshot đơn cũ bất biến","FR-03; BR-04, BR-05; TC-07"),
      ("UC-06","Đăng ký tham dự","Participant","Chọn Đăng ký trên event detail","Active, Published, trong cửa sổ bán","1) Chọn loại/số lượng; 2) phát RequestKey; 3) lock event, cleanup; 4) kiểm stock và tính tiền; 5) insert header/details/history; 6) free: Confirmed+issue, paid: Pending; 7) commit và trả kết quả","Hết vé hoặc một loại sai: rollback toàn giỏ; retry key cũ trả đơn cũ; lỗi PDF sau commit cho retry export","Toàn bộ giỏ được giữ/allocated, không oversell","FR-04; BR-04..BR-09; TC-08..TC-10"),
      ("UC-07","Xem/hủy đăng ký","Participant/Admin; Organizer chỉ xem","Mở Registrations hoặc Hủy","O/A cho hủy; chưa có Used; participant trước StartsAt","1) Scope query; 2) xem history; 3) lock event; 4) nếu Pending thì Cancelled, payment pending→Failed; 5) nếu Confirmed free thì cancel vé; 6) Paid chuyển UC-12; 7) ghi history","Used: từ chối; Paid chưa refund: không nhả chỗ; stale: reload","Đơn terminal không chiếm chỗ, lịch sử giữ nguyên","FR-04; BR-09, BR-14; TC-17"),
      ("UC-08","Phát hành vé","Hệ thống","Đơn vừa Confirmed","Free hoặc đủ Paid; lock event đang giữ","1) Duyệt details; 2) lấy slot chưa có; 3) sinh code/token; 4) insert hash và Active; 5) commit với confirmation; 6) trả token một lần cho GUI","Collision: sinh lại; lỗi giữa chừng: rollback cả Paid/Confirmed; retry không tạo thêm slot","Mỗi Quantity có đủ vé, token không lưu plaintext","FR-05; BR-08, BR-10; TC-11, TC-22"),
      ("UC-09","Xem/xuất vé QR","Participant/Admin/Organizer","Chọn QR hoặc Xuất PDF","O/A/E và vé Active; muốn xem lại QR cần rotate","1) Xác nhận QR cũ vô hiệu nếu rotate; 2) lock event và vé; 3) sinh token mới và replace hash; 4) audit; 5) commit; 6) render QR/PDF tại máy","Đã Used/Cancelled: chỉ metadata, không rotate; lỗi ghi file: chọn đường dẫn khác; retry phải cảnh báo token cũ đã đổi","PDF có bearer token; DB chỉ giữ hash; các bản cũ không dùng được","FR-05; BR-11; TC-23"),
      ("UC-10","Check-in QR","Admin/Organizer","Camera decode hoặc nhấn Xác minh token","A/E; event Published/Closed, trong window","1) Parse/hash; 2) lookup metadata; 3) lock event→registration→ticket; 4) đọc lại điều kiện; 5) insert CheckIns; 6) update Used; 7) audit success; 8) commit","Sai event/QR/cancel/unpaid/window: reject và audit riêng; duplicate trả ALREADY_USED; mất DB không chấp nhận offline","Một CheckIns duy nhất; Ticket Used hoặc hoàn toàn không đổi","FR-06; BR-12, BR-13; TC-12..TC-16, TC-21"),
      ("UC-11","Xác nhận thanh toán","Admin","Đối soát khoản thu và chọn Xác nhận","Đơn Pending chưa hết hạn; amount khớp","1) lock event→registration→payment; 2) kiểm deadline; 3) Paid; 4) Confirmed+history; 5) issue; 6) audit và commit","Hết hạn: tiền đến muộn đưa đối soát ngoài workflow, không Confirmed; retry AttemptKey không issue trùng","Paid và vé có hiệu lực cùng lúc","FR-07; BR-07, BR-08, BR-15; TC-12, TC-24"),
      ("UC-12","Hoàn tiền/hủy đơn Paid","Admin","Đã xác nhận hoàn thực tế và chọn Hoàn tiền","Paid, chưa check-in; lý do bắt buộc","1) lock event và đơn; 2) kiểm không CheckIns; 3) Payment Refunded; 4) Registration Cancelled; 5) Tickets Cancelled; 6) history/audit; 7) commit","Có Used: từ chối; refund trùng trả kết quả cũ; DB lỗi sau chuyển tiền: cần đối soát, không tự chuyển thêm","Không còn vé có hiệu lực; không xóa payment/history","FR-07; BR-14, BR-15; TC-25"),
      ("UC-13","Báo cáo thống kê","Admin/Organizer","Chọn Reports và filter","A/E","1) Scope; 2) chốt cutoff; 3) aggregate từng fact; 4) hiển thị KPI/chart; 5) tùy chọn PDF","Mẫu số 0: 0%; lỗi export không đổi DB; event ngoài scope không xuất","Báo cáo đối chiếu được với facts","FR-08; BR-17; TC-26"),
      ("UC-14","Xem lịch sử tham dự","Tất cả","Chọn My History","O","1) Query đơn cá nhân; 2) nhóm event; 3) xem trạng thái/các CheckIns; 4) mở vé metadata","Chưa có lịch sử: empty state","Không thấy user khác; lịch sử cancelled vẫn có","FR-08; BR-02; TC-27"),
      ("UC-15","Quản trị tài khoản và phân công","Admin; tự sửa profile với tất cả","Mở Users hoặc Profile","A hoặc O đúng chức năng","1) Search/create/edit; 2) validate/RowVersion; 3) kiểm Admin cuối và ownership; 4) hash khi đổi password; 5) audit; 6) invalidate quyền phiên cũ; 7) phân công Organizer khi cần","Email trùng/last admin/owner chưa chuyển: reject; role participant không tự nâng quyền","User/assignment được thay đổi có audit; hash không ra DTO","FR-09; BR-18; TC-18, TC-28")
    ]))

write("docs/06_business_rules.md", """
# 06. Business Rules và transaction contract

## Quy tắc chuẩn
| ID | Quy tắc | Nơi cưỡng chế |
|---|---|---|
| BR-01 | Không plaintext; Argon2id; tài khoản locked không tạo phiên/ghi; seed locked không password | AuthService, Users CHECK, DB boundary GD2 |
| BR-02 | Admin A, Organizer E, Participant O/P; kiểm active/role lại khi ghi | Service + scope query + SQL principal mapping GD2 |
| BR-03 | Event end>start; registration close<=start; sales của type nằm trong registration window | Event CHECK, cross-table service transaction |
| BR-04 | Held=sum(details của Pending); Allocated=sum(details của Confirmed); Available=min(Quota-HeldType-AllocatedType, Capacity-HeldEvent-AllocatedEvent); không được âm | Event UPDLOCK,HOLDLOCK trong mọi writer; kiểm SUM rồi insert/update |
| BR-05 | Quota>0, Price>=0; sum quota <= event capacity; giảm capacity/quota không dưới commitments | CHECK + service lock event |
| BR-06 | Một đơn một event, nhiều details; Quantity 1..100; giá snapshot bất biến sau commit; TotalAmount=SUM(Quantity*UnitPrice) | Composite FK, CHECK + transaction |
| BR-07 | Pending giữ 15 phút theo UTC DB; hết hạn chỉ trở thành Available sau cleanup Expired commit; payment không xác nhận tại/qua ExpiresAt | Transaction + periodic cleanup mỗi 60 giây và cleanup trước reserve |
| BR-08 | Free Confirmed ngay không tạo Payment amount=0; Paid full amount mới Confirmed/issue; Confirmed và toàn bộ issue cùng transaction | Service/SQL boundary GD2 |
| BR-09 | RequestKey unique theo user; retry cùng key cùng payload trả cùng đơn; khác payload trả IDEMPOTENCY_CONFLICT | UNIQUE + service so sánh details/event |
| BR-10 | Mỗi vé có code/hash unique; mỗi detail có Quantity slot 1..Quantity, không tái dùng slot sau hủy | UNIQUE slot, composite FK Quantity, CHECK Ordinal |
| BR-11 | Token 32 byte random, QR ETM1 hex, DB chỉ SHA-256; rotate trước Used có audit, token cũ hết hiệu lực | TicketService; UNIQUE hash; không log raw token |
| BR-12 | Check-in chỉ vé Active, đơn Confirmed, đúng event Published/Closed, trong window, free/đủ Paid và user quản lý event | CheckInService transaction reread sau lock |
| BR-13 | Một TicketId chỉ một CheckIns, insert và Used atomically; duplicate giữ kết quả cũ | UNIQUE CheckIns.TicketId + transaction |
| BR-14 | Hủy trước Used; Pending/Confirmed free có thể Cancelled; Paid cần Refunded cùng transaction rồi hủy đơn/vé; không tái kích hoạt | Cancel/Refund transaction, history |
| BR-15 | Payment Pending→Paid hoặc Failed; Paid→Refunded; Failed/Refunded terminal; một Paid/registration; amount=total; không partial payment/refund | CHECK trạng thái + filtered UNIQUE + service transition |
| BR-16 | Event Draft→Published→Closed→Completed; Draft/Published/Closed→Cancelled theo policy; không Cancelled còn đơn Confirmed/giữ chỗ | EventService phối hợp cleanup/refund; không bulk UPDATE phá invariant |
| BR-17 | Báo cáo không join trực tiếp nhiều fact để SUM; ghi cutoff, UTC range [from,to), không đếm cancelled vào vé hợp lệ | ReportingService |
| BR-18 | Không khóa/hạ quyền Admin active cuối; không đổi role Organizer đang owner/assigned trước chuyển giao | UserService khóa quản trị toàn hệ thống bằng sp_getapplock trong transaction |

## State machines
- Registration: tạo Pending → Confirmed / Cancelled / Expired. Confirmed → Cancelled. Cancelled/Expired terminal. Free cũng ghi Pending→Confirmed trong cùng transaction để audit đầy đủ.
- Ticket: Active → Used / Cancelled. Used và Cancelled terminal. Muốn cấp lại QR chỉ đổi hash vé Active, không tạo slot mới.
- Payment: Pending → Paid / Failed; Paid → Refunded. Expire/cancel đơn chuyển mọi Payment Pending sang Failed với audit HOLD_EXPIRED/CANCELLED. Không tạo attempt mới cho terminal registration.
- Event: theo BR-16. Closed chặn đăng ký nhưng vẫn check-in trong window. Completed chỉ sau EndsAt. Hủy event do Organizer chỉ hoàn tất khi không còn paid cần refund; Admin xử lý từng đơn rồi mới Cancelled.

## Transaction đăng ký
`SET XACT_ABORT ON`, TRY/CATCH + ROLLBACK + THROW. Dùng giờ `SYSUTCDATETIME()` sau khi đã lấy khóa, tránh thời gian stale khi đợi. Bắt đầu transaction; đọc user active và quyền; SELECT Events WITH(UPDLOCK,HOLDLOCK) theo PK. Mọi writer ảnh hưởng tồn kho/giá/event/cancel/payment/check-in bắt buộc khóa cùng event trước, cả khi optimistic UI có RowVersion.
Sau khóa: tìm lại RequestKey; nếu đã tồn tại so payload và trả kết quả; cleanup các Pending của event có ExpiresAt<=now, ghi history và fail payment pending. Khóa TicketTypes theo TicketTypeId tăng dần, validate tất cả items và cửa sổ, kiểm SUM chiếm chỗ của Pending+Confirmed (không dựa vào số Tickets). Insert header/details/history; free xác nhận và phát hành; paid giữ Pending. Commit rồi render QR/PDF. Không tính còn chỗ bằng SELECT không khóa rồi INSERT ở transaction khác. Giữ event lock đến commit giúp hai client lấy vé cuối tuần tự; một client đọc tồn kho sau commit của client trước và bị SOLD_OUT.

## Transaction xác nhận/issue và refund
Lookup ID để biết event bên ngoài transaction chỉ là gợi ý; sau lock event phải đọc lại registration/payment và kiểm quan hệ/status. Confirm giữ nguyên commitment: Pending→Confirmed không cộng thêm tồn kho. Xác nhận phải trước ExpiresAt; không trả ghế cho một đơn đã trả tiền nhưng chưa commit phát hành. Unique slot khiến retry không sinh thêm vé. Quantity/details bất biến; mọi chỉnh sửa giỏ dùng hủy đơn cũ và tạo đơn mới.
Refund kiểm không tồn tại CheckIns dưới cùng event lock; Paid→Refunded, Cancelled registration/tickets, history/audit trong một transaction. Tiền thật thủ công và DB không có distributed atomicity: đối soát qua Reference/AttemptKey, không tự chuyển tiền khi retry.

## Transaction check-in và khóa
Lookup hash → event ID; khóa event trước, registration rồi ticket; đọc lại hash sau lock để chống rotate đồng thời. Kiểm scope/event/window/registration/payment/status; INSERT CheckIns rồi UPDATE Tickets. CHECK UNIQUE là lớp bảo vệ cuối. Nếu lỗi SQL hoặc crash trước commit, cả hai bị rollback. Quét thất bại audit bằng transaction riêng sau rollback, gồm mã lý do và metadata tối thiểu, không token. Không log toàn bộ QR.
Thứ tự khóa chung: event PK → ticket types tăng ID nếu cần → registration → detail/payment/ticket tăng ID. Mỗi transaction chỉ một event. Admin chuyển event hàng loạt chia từng event; tác vụ admin cuối dùng khóa quản trị riêng và không giữ event lock. Retry 1205 tối đa 3 lần với cùng key; lock timeout trả BUSY, không hiển thị thành công.

## Giới hạn cưỡng chế GD1
Schema không tự bảo đảm tổng tiền, tổng capacity, quyền, hoặc state transition liên bảng. Các transaction trên và mẫu SQL 05 là hợp đồng bắt buộc để triển khai stored procedures/repositories GD2; chưa có runtime nghiệp vụ. Không cấp quyền ghi trực tiếp cho client vận hành. Tài khoản DBA vẫn có thể phá chính sách bằng DML; 06_verify_schema.sql giúp phát hiện drift/invariant.

## Chỉ số tồn kho và báo cáo
IssuedLifetime=COUNT(Tickets), IssuedEligible=COUNT(Tickets với Status Active/Used của đơn Confirmed hợp lệ), Used=COUNT(CheckIns). Cancelled giữ record lịch sử, không chiếm chỗ. Sau hủy có thể IssuedLifetime > Capacity theo thời gian; điều cấm là commitments hiện tại > Capacity. AttendanceRate=Used/IssuedEligible*100 tại cutoff, mẫu số 0→0%. Doanh thu thuần trong kỳ = khoản thu có PaidAt trong kỳ (kể cả sau đó Refunded) trừ hoàn có RefundedAt trong kỳ; tổng toàn đời = SUM(Paid.Amount), không tính Pending/Failed/Refunded. Báo cáo hồi cứu commitments/eligible cần history trạng thái; snapshot hiện tại không tự phản ánh quá khứ.
""")

write("docs/07_system_architecture.md", """
# 07. Kiến trúc hệ thống

Chọn Layered Architecture với MVC thích ứng Qt Model/View. Desktop PySide6 Qt Widgets là giao diện chính, không có web frontend. `QAbstractTableModel` là presentation model; SQLAlchemy ORM entity là persistence model riêng, không truyền ORM entity gắn session lên GUI.

| Layer/package | Trách nhiệm và lớp dự kiến | Dependency |
|---|---|---|
| ui/ | LoginWindow, MainWindow, EventPage, RegistrationPage, CheckInPage, Qt table models; controller nối signal/slot | services và DTO |
| services/ | AuthService, PermissionService, EventService, InventoryService, RegistrationService, TicketService, CheckInService, PaymentService, ReportingService, UserService; validate và điều phối UnitOfWork | repositories, domain DTO/policy |
| repositories/ | UserRepository, EventRepository, RegistrationRepository, PaymentRepository, TicketRepository; scoped query, parameterized statements, SQL proc calls | db, models |
| models/ | SQLAlchemy 2 DeclarativeBase, 11 entities, enum trạng thái, FK/index mapping khớp schema | SQLAlchemy |
| db/ | EngineFactory, SessionFactory, UnitOfWork; transaction ownership duy nhất | config, SQLAlchemy/pyodbc |
| config/ | Settings từ environment, validation, timezone/TTL; không in credential | stdlib/python-dotenv |
| utils/ | QRCodec, PDFExporter, chart adapters, UTC helpers, logger redaction | qrcode/OpenCV/ReportLab/Matplotlib |

## Luồng và hợp đồng
View phát signal → Controller tạo command DTO gồm RequestKey/RowVersion → worker chạy Service → UnitOfWork mở session/transaction → Repository/procedure → SQL Server → ResultDTO/error code → signal GUI cập nhật. Service không import QWidget. Repository không commit riêng lẻ. Một command sở hữu đúng một UnitOfWork. Cursor/PDF/camera không giữ DB lock.
DTO dự kiến: SessionContext, RegistrationCommand(event_id, items, request_key), RegistrationResult, CheckInCommand(event_id, token), CheckInResult, ErrorDTO(code, message, correlation_id). Không đưa PasswordHash/QRTokenHash vào DTO danh sách.

## Concurrency và background jobs
Qt QThreadPool/QRunnable cho DB/export; session không share qua thread. Camera QThread riêng và signal frame/decoded text có debounce, stop/join khi rời trang. Không gọi UI widget từ worker. Job expiry mỗi 60 giây ở client tổ chức hoặc worker vận hành; khi không có job, reserve mới vẫn cleanup dưới event lock. Cleanup nhiều instance an toàn khi cùng khóa event. Client clock không quyết định hết hạn.

## Quyền ở ranh giới DB
Đồ án trusted LAN có thể dùng Windows Integrated Authentication. Trước mở cho Participant không tin cậy: ánh xạ SQL principal mỗi user, stored procedure kiểm role/scope dựa principal (không tin user_id truyền từ client), deny DML trực tiếp, chỉ grant EXECUTE cần thiết. Nếu không thể ánh xạ per-user, cần middle-tier xác thực; đây là rủi ro kiến trúc cần quyết định trước production, không thay stack desktop GD1.
Không ship credential SQL admin trong binary/.env. PyInstaller không bảo vệ secrets. Query report cũng phải scope server-side khi triển khai trust boundary thật.

## Cấu hình và migration
SQL bootstrap chạy thủ công 01→04 bằng DBA; runtime không gọi create_all để sửa schema. GD2 cân nhắc Alembic migration có version và backup. URL kết nối dùng `URL.create('mssql+pyodbc', query={'odbc_connect': ...})` tránh tự ghép password; TLS encrypt yes/trust server certificate no; ODBC là thành phần OS ngoài pip. `.env.example` là mẫu chưa được load trong scaffold.

## ADR
ADR-01: serialize ghi theo event thay vì cache counter — đơn giản và tránh drift cho quy mô đồ án; event nóng bị giới hạn throughput, đo NFR trước tối ưu.
ADR-02: hash token thay lưu raw — giảm lộ bearer credential từ DB; xem QR lần sau cần rotate, các bản PDF cũ hết hiệu lực. User phải được cảnh báo.
ADR-03: 11 bảng thay 8 — thêm EventOrganizers, RegistrationStatusHistory, AuditLogs để đáp ứng phân công và truy vết.
ADR-04: không mô phỏng SQL Server bằng SQLite cho concurrency; filtered indexes, locking và DATETIME2 cần SQL Server thực.

## Tài liệu tham chiếu chính thức
- [Qt Model/View](https://doc.qt.io/qtforpython-6/overviews/qtwidgets-model-view-programming.html).
- [SQLAlchemy SQL Server + pyodbc](https://docs.sqlalchemy.org/en/20/dialects/mssql.html).
- [SQL Server UPDLOCK/HOLDLOCK](https://learn.microsoft.com/en-us/sql/t-sql/queries/hints-transact-sql-table?view=sql-server-ver17).
Nguồn được tra cứu khi soạn GD1 ngày 16/11/2026; phiên bản dependency vẫn phải lock sau integration.
""")

screens = [
 ("UI-01","Login Screen","Xác thực trước khi mở shell","Card giữa màn hình, logo/tên app, thông báo bên dưới","QLineEdit email/password echo Password; QLabel; QCheckBox hiện mật khẩu không ghi nhớ mật khẩu","Email, Password","Đăng nhập; Thoát; hiện/ẩn password","Không có bảng","Nhập, Enter để login; disable nút khi worker chạy","Email bắt buộc <=254, password không trim; generic error","Tất cả trước session","Thành công → UI-02; logout → UI-01"),
 ("UI-02","Main Dashboard","Tóm tắt theo vai trò","Sidebar trái 220px, topbar search/profile, 4 KPI và recent table","QMainWindow, QStackedWidget, cards, QTableView","Search; date range; event scope","Refresh; xem chi tiết; logout","Event, StartsAt, Registrations, IssuedEligible, Used, Status","Chọn event, mở tác vụ, filter","Khoảng ngày from<to; scope không lấy từ UI đơn thuần","Admin A; Organizer E; Participant O/P, KPI cá nhân","Sidebar UI-03/06/08/09/10/11 theo quyền"),
 ("UI-03","Event Management Screen","Tìm, tạo và quản lý event","Filter hàng trên, toolbar, bảng và pagination","QLineEdit, QComboBox, QDateTimeEdit, QTableView, edit dialog","Title, Description, Venue, OrganizerName, OwnerId, Opens/Closes, Starts/Ends, Capacity, Status","Tạo; Sửa; Xuất bản; Đóng; Hủy; Tìm; Reset","Code, Title, Venue, Organizer, StartsAt, Capacity, Available, Status","Search/filter thời gian, trạng thái, sức chứa, địa điểm, tổ chức; sort; CRUD có soft delete","Required/length; end>start; cửa sổ hợp lệ; capacity>0 và >= commitments; RowVersion","Admin A, Organizer E; Participant chỉ danh sách Published","Double click → UI-04; type action → UI-05"),
 ("UI-04","Event Detail Screen","Xem thông tin và bắt đầu đăng ký","Header event; thông tin trái; chọn vé phải; tổng tiền dưới","QLabel rich text an toàn/plain text, QSpinBox, type table, summary card","Event metadata read-only; TicketTypeId, Quantity; countdown từ server","Đăng ký; Quản lý loại vé; Danh sách đăng ký; Quay lại","Type, Price, Quota, Held, Allocated, Available, SalesClosesAt","Chọn nhiều loại, xem tổng, submit RequestKey một lần","Quantity 1..100; ít nhất một dòng; server tính lại giá/stock; không dùng countdown làm quyền","P đọc/đăng ký; A/E quản lý theo matrix","Đăng ký → UI-06; miễn phí vé → UI-07"),
 ("UI-05","Ticket Type Management Screen","Thiết lập giá và hạn mức","Bảng trái, form type phải","QTableView, QDoubleSpinBox decimals=2, QSpinBox, QDateTimeEdit, QCheckBox","Name, Price, Quota, SalesOpensAt, SalesClosesAt, IsActive","Thêm; Lưu; Vô hiệu; Hủy sửa","Name, Price, Quota, Held, Allocated, Available, Active","Tạo/sửa giá mới, không đổi snapshot; vô hiệu loại đã dùng","Price>=0; quota>0 và tổng<=capacity; time trong event; unique name; RowVersion","A/E","UI-04/03 → UI-05 → UI-04"),
 ("UI-06","Registration Management Screen","Xem đơn, trạng thái và lịch sử","Filter trên; master table; details/history tabs dưới","QTableView, QTabWidget, QLabel countdown, status badges","RegistrationCode, event, user, date, status filter; reason khi cancel","Xem; Hủy đơn; Thanh toán; Xem vé; Refresh","Code, Participant, Event, Quantity, TotalAmount, Status, ExpiresAt, CreatedAt","Xem history/from/to/reason; cancel; xem hướng dẫn chuyển khoản thủ công","Ownership; chưa Used; payment paid chuyển Admin refund; reason bắt buộc","A toàn bộ; E xem; O xem/hủy theo policy","UI-04 → UI-06 → UI-07/09"),
 ("UI-07","Ticket Detail & QR Screen","Xem metadata, lấy QR và PDF","Metadata trái, QR lớn phải, cảnh báo rotate ở dưới","QLabel QR pixmap, read-only fields, file dialog","TicketCode, Event, Type, Status, IssuedAt; token chỉ memory","Tạo lại QR; Xuất PDF; Quay lại","Danh sách nếu nhiều vé: Code, Type, Status, Ordinal","Chọn vé; xác nhận rotate sẽ vô hiệu PDF/QR cũ; chọn file export","Chỉ Active rotate; A/E/O; file path writable; không ghi đè im lặng","A/E/O có audit; Used/Cancelled chỉ metadata","UI-06 → UI-07; trở lại danh sách"),
 ("UI-08","Check-in Screen","Quét nhanh và phản hồi rõ","Event selector trên; preview camera trái; kết quả lớn phải; recent log dưới","QComboBox event, QLabel video, QLineEdit manual token, QTableView log, text+icon result","EventId, camera device, ETM1 token, DeviceName","Bắt đầu; Dừng; Xác minh; Chọn camera; Xóa ô","Time, TicketCode, Type, Result, ReasonCode, Operator","Scan/debounce, nhập tay, chọn event trước quét; stop camera khi rời trang","ETM1 + 64 hex; không query token lỗi; đúng window/event/paid; không accept offline","A/E","Dashboard → UI-08; metadata link UI-07"),
 ("UI-09","Payment Management Screen","Xem và đối soát giao dịch","Filter và bảng attempts; panel detail đối soát","QTableView, QComboBox status/method, read-only amount, confirmation dialog","RegistrationCode, Amount, Method, Reference, Status, PaidAt, RefundedAt, Reason","Xác nhận Paid; Đánh Failed; Xác nhận Refunded; Refresh","AttemptKey, Registration, Amount, Status, Method, Reference, ConfirmedBy, PaidAt","Admin đối soát chứng từ bên ngoài; không thu tiền trong app GD1","Amount=total; pending chưa expiry; refund full và không Used; idempotency","A sửa; E/O chỉ xem scoped","UI-06 → UI-09; xem vé sau Paid → UI-07"),
 ("UI-10","Reports Screen","Đọc KPI, biểu đồ và xuất báo cáo","Filter ngày/event; KPI; chart; bảng đối chiếu dưới","QDateTimeEdit, QComboBox, FigureCanvasQTAgg, QTableView","Event, from/to, report type; cutoff UTC/zone hiển thị","Áp dụng; Reset; Xuất PDF; Refresh","Event, RegisteredQty, Held, Allocated, IssuedLifetime, IssuedEligible, Used, Gross, Refund, Net, AttendanceRate","So sánh event trong scope, lọc kỳ, xuất","from<to; mẫu số 0=0%; aggregate không nhân dòng; export có quyền","A toàn hệ thống; E event; O lịch sử ở UI-06","Dashboard → UI-10 → UI-04"),
 ("UI-11","User Management Screen","Quản trị tài khoản/phân công; profile cá nhân","Admin: filter+bảng+form; profile: form riêng trong shell","QTableView, QLineEdit, role combo, active toggle, assignment dialog","Email, DisplayName, Role, IsActive, password mới không echo; EventOrganizers","Tạo; Lưu; Khóa/Mở; Đổi password; Phân công; Chuyển owner","Email, DisplayName, Role, Active, CreatedAt; không PasswordHash","Search, chỉnh profile, admin đổi role/assign event","Unique email; last admin; ownership transfer; RowVersion; hash trước lưu; password tối thiểu 12 ký tự","A quản trị; mọi user O profile, role/active read-only","Sidebar → UI-11; profile topbar → own form")
]
ui = ["# 09. GUI Screen Planning và wireframes", "", "Đặc tả PySide6 Qt Widgets, chưa lập trình full GUI. Mọi màn hình dùng theme sáng: background #F5F7FB, surface #FFFFFF, primary #2563EB, text #172033, success #15803D, warning #B45309, error #B91C1C. Font Segoe UI 10–11pt, spacing 8/16/24px; trạng thái luôn có text/icon, không chỉ dựa vào màu. Shell tối thiểu 1280×800, sidebar 220px, topbar 64px; cho resize và DPI 150%. Bảng QTableView zebra rows, sort server-side, pagination 50; loading/error/empty state rõ ràng. Form có inline error, toast success và focus vào lỗi đầu tiên.", "", "Wireframe ký tự trong từng màn hình để đưa vào báo cáo mà không cần công cụ render. Table Columns là tập cột khả dụng, có thể ẩn theo vai trò/kích thước; field hệ thống read-only."]
for sid,name,purpose,layout,components,fields,buttons,columns,actions,validation,permissions,navigation in screens:
    ui += ["",f"## {sid} — {name}",""]
    for label, val in [("Mục đích",purpose),("Layout",layout),("UI Components",components),("Fields",fields),("Buttons",buttons),("Table Columns",columns),("User Actions",actions),("Validation Rules",validation),("Permissions",permissions),("Navigation",navigation)]:
        ui.append(f"- **{label}:** {val}.")
    if sid == "UI-01":
        wire = "+----------------------------------------------------+\n|              EVENT TICKET MANAGEMENT               |\n|                 [Email__________]                  |\n|                 [Password_______] [Show]            |\n|                 [Dang nhap] [Thoat]                 |\n|                 Loi / dang xu ly                    |\n+----------------------------------------------------+"
    else:
        wire = f"+----------+------------------------------------------------+\n|          | Search / Profile                     Logout    |\n| SIDEBAR  +------------------------------------------------+\n| Dashboard| {sid}: {name[:35]:35} |\n| Events   | [Filters / event / date] [Primary action]       |\n| Register | [Main table / form / camera]                   |\n| Check-in | [Details / summary / QR / results]             |\n| Reports  | [Status / validation]               [Back]     |\n+----------+------------------------------------------------+"
    ui += ["", "```text", wire, "```"]
ui += ["", "## Lỗi và khả năng thao tác", "", "Disable double-submit khi worker chạy nhưng vẫn dựa idempotency server. Hủy dialog không cancel transaction đã commit. Dialog thao tác hủy/refund/rotate nêu rõ tác động và yêu cầu lý do khi phù hợp. Không hiển thị traceback/SQL; có CorrelationId. Khi session mất quyền, đóng màn hình nhạy cảm và về Login. Đường tab/focus theo thứ tự đọc, có accessibleName cho nút icon, không chỉ dùng hover."]
write("docs/09_ui_design.md", "\n".join(ui))

diagrams = {
"use_case": '''flowchart LR
    A[Administrator] --> U1([UC-01 Login])
    O[Organizer] --> U1
    P[Participant] --> U1
    A --> U2([UC-02 Logout])
    O --> U2
    P --> U2
    A --> U3([UC-03 Search events])
    O --> U3
    P --> U3
    A --> U4([UC-04 Manage events])
    O --> U4
    A --> U5([UC-05 Manage ticket types])
    O --> U5
    P --> U6([UC-06 Register])
    A --> U7([UC-07 View or cancel registration])
    O --> U7
    P --> U7
    U6 --> U8([UC-08 Issue tickets])
    A --> U9([UC-09 View QR and export PDF])
    O --> U9
    P --> U9
    A --> U10([UC-10 Check in])
    O --> U10
    A --> U11([UC-11 Confirm payment])
    U11 --> U8
    A --> U12([UC-12 Refund and cancel])
    A --> U13([UC-13 Reports])
    O --> U13
    A --> U14([UC-14 Own attendance history])
    O --> U14
    P --> U14
    A --> U15([UC-15 Manage users and assignments])
    O --> PROFILE([UC-15 Own profile only])
    P --> PROFILE
''',
"architecture": '''flowchart TB
    subgraph Desktop[Python Desktop - PySide6]
        V[Qt Widgets and QTableView] --> C[Controllers and Qt presentation models]
        C --> W[Worker threads and DTOs]
        W --> S[Services and permission policies]
        S --> U[UnitOfWork]
        U --> R[Repositories]
        R --> M[SQLAlchemy models and session]
        S --> Q[qrcode and OpenCV adapters]
        S --> E[ReportLab and Matplotlib adapters]
    end
    M --> D[pyodbc and ODBC Driver 18 TLS]
    D --> DB[(Microsoft SQL Server)]
    CFG[Environment settings] --> U
    S --> L[Redacted audit and application logs]
''',
"registration_flow": '''flowchart TD
    A[Participant selects event and basket] --> B[Validate active user and request key]
    B --> C[Begin transaction and lock event]
    C --> D{Request key exists?}
    D -- Yes --> D1{Same payload?}
    D1 -- Yes --> DONE[Return existing registration]
    D1 -- No --> ROLLBACK[Rollback and show reason]
    D -- No --> F[Expire old holds and validate sales window]
    F --> G[Lock types and calculate commitments]
    G --> H{Capacity and quota enough?}
    H -- No --> ROLLBACK
    H -- Yes --> I[Insert Pending header details and history]
    I --> J{Total equals zero?}
    J -- Yes --> K[Confirm and issue all tickets atomically]
    J -- No --> L[Keep Pending with 15 minute expiry]
    K --> M[Commit]
    L --> M
    M --> N[Display result and optional PDF]
    C -. Any database error .-> ROLLBACK
''',
"ticket_generation_flow": '''flowchart TD
    A[Confirmation transaction holds event lock] --> B{Free or full Paid and Confirmed?}
    B -- No --> X[Rollback confirmation]
    B -- Yes --> C[Read immutable registration details]
    C --> D[Find missing ordinal slots]
    D --> E{Any missing slot?}
    E -- No --> J[Commit with confirmation and history]
    E -- Yes --> F[Generate UUID code and random 32 byte token]
    F --> G[Hash raw token bytes with SHA-256]
    G --> H[Insert Active ticket with unique detail ordinal]
    H -- Success --> D
    H -- Unique code or hash collision --> F
    H -- Other error --> X
    J --> K[Return raw token once in memory]
    K --> L[Render QR and optional PDF outside transaction]
    L --> M{Export succeeds?}
    M -- No --> N[Retry export or rotate later with warning]
    M -- Yes --> O[Show ticket]
''',
"checkin_flow": '''flowchart TD
    A[Choose event and scan ETM1 token] --> B{Valid prefix and 64 hex?}
    B -- No --> REJ[Reject and audit without raw token]
    B -- Yes --> C[Hash raw bytes and lookup ticket context]
    C --> D[Begin transaction and lock event then registration then ticket]
    D --> E{Actor scope and event window valid?}
    E -- No --> R[Rollback]
    E -- Yes --> F{Hash current and correct event?}
    F -- No --> R
    F -- Yes --> G{Confirmed and free or fully Paid?}
    G -- No --> R
    G -- Yes --> H{Ticket Active and no CheckIns?}
    H -- No --> R
    H -- Yes --> I[Insert unique CheckIns and set Used]
    I --> J[Audit success and commit]
    J --> K[Show Accepted]
    I -- SQL error --> R
    R --> REJ
''',
"registration_sequence": '''sequenceDiagram
    actor P as Participant
    participant UI as PySide6
    participant S as RegistrationService
    participant DB as SQL Server
    P->>UI: Choose basket and submit
    UI->>S: Register command with RequestKey
    S->>DB: BEGIN TRAN and lock event UPDLOCK HOLDLOCK
    DB-->>S: Serialized event context
    S->>DB: Check RequestKey and expire old Pending
    alt Existing key with same payload
        DB-->>S: Existing registration
        S->>DB: COMMIT
    else New request
        S->>DB: Lock types and query commitments
        alt Not enough capacity or invalid window
            S->>DB: ROLLBACK
            S-->>UI: SOLD_OUT or validation code
        else Valid basket
            S->>DB: INSERT Pending header details history
            alt Free registration
                S->>DB: Confirm and INSERT unique ticket slots
            else Paid registration
                Note over S,DB: Hold until ExpiresAt and later payment confirmation
            end
            S->>DB: COMMIT
            S-->>UI: RegistrationResult
        end
    end
    UI-->>P: Result or actionable error
''',
"checkin_sequence": '''sequenceDiagram
    actor O as Organizer
    participant UI as CheckInPage
    participant S as CheckInService
    participant DB as SQL Server
    O->>UI: Select event and scan token
    UI->>S: CheckInCommand
    S->>S: Parse and hash raw token bytes
    S->>DB: Lookup context then BEGIN TRAN
    S->>DB: Lock event then registration then ticket
    S->>DB: Reread token scope status payment window
    alt Valid and unused
        S->>DB: INSERT CheckIns with unique TicketId
        S->>DB: UPDATE ticket Used and audit
        S->>DB: COMMIT
        S-->>UI: Accepted
    else Duplicate wrong event cancelled or unpaid
        S->>DB: ROLLBACK
        S->>DB: Separate audit transaction without raw token
        S-->>UI: Rejected with reason code
    end
    UI-->>O: Display result text and icon
'''
}
erd = ["erDiagram"]
relations = [
    ('Users','Events','owns'),('Users','EventOrganizers','assigned'),('Events','EventOrganizers','has'),
    ('Events','TicketTypes','offers'),('Users','Registrations','places'),('Events','Registrations','receives'),
    ('Registrations','RegistrationDetails','contains'),('TicketTypes','RegistrationDetails','selected_in'),
    ('RegistrationDetails','Tickets','issues'),('Registrations','Payments','has_attempts'),('Users','Payments','confirms'),
    ('Tickets','CheckIns','accepted_once'),('Users','CheckIns','operates'),('Events','CheckIns','scopes'),
    ('Registrations','RegistrationStatusHistory','tracks'),('Users','RegistrationStatusHistory','changes'),
    ('Users','AuditLogs','acts'),('Events','AuditLogs','context')]
for parent, child, label in relations:
    card = "o|" if child == 'CheckIns' and parent == 'Tickets' else "o{"
    erd.append(f'    {parent} ||--{card} {child} : {label}')
for name, t in tables.items():
    erd.append(f"    {name} {{")
    for i, (n, typ, nullable, default, note) in enumerate(t['columns']):
        if n in ('UpdatedAt','CreatedAt','RowVersion'):
            continue
        type_label = typ.split('(')[0].split()[0].lower()
        tag = ' PK' if i == 0 else (' FK' if n in ('EventId','UserId','OwnerId','RegistrationId','TicketTypeId','RegistrationDetailId','TicketId','CheckedInBy','ConfirmedBy','ChangedBy','ActorId') else '')
        erd.append(f'        {type_label} {n}{tag}')
    erd.append('    }')
diagrams['erd'] = '\n'.join(erd)
for name, code in diagrams.items():
    write(f"docs/diagrams/{name}.mmd", code)
write("docs/diagrams/README.md", """
# Danh mục sơ đồ
8 file Mermaid: erd, use_case, architecture, registration_flow, ticket_generation_flow, checkin_flow, registration_sequence, checkin_sequence.

`use_case.mmd` dùng flowchart actor → use case tương đương UML, không dùng cú pháp usecaseDiagram chưa phổ biến. ERD hiển thị cột nghiệp vụ; CreatedAt/UpdatedAt/RowVersion xem Dictionary. Quan hệ Users→Payments/History/Audit có đầu FK nullable; nét quan hệ tổng quan không thể hiện hết optional actor. Các FK ghép/unique xem DDL để tránh hiểu ERD là ràng buộc đầy đủ.

Xuất ảnh bằng Mermaid CLI khi đã cài Node và browser dependency:
```powershell
npx --yes --package @mermaid-js/mermaid-cli mmdc -i docs/diagrams/erd.mmd -o docs/diagrams/erd.svg
```
Có thể mở .mmd bằng Mermaid preview của editor. Không đưa dữ liệu cá nhân lên dịch vụ render công khai. Trạng thái parser validation được ghi tại docs/12_validation_report.md, không suy ra từ việc file tồn tại.
""")

test_cases = [
('TC-01','FR-01','Đăng nhập hợp lệ','User active có Argon2id hash; nhập đúng','Dashboard đúng role; không log password','Unit + integration'),
('TC-02','FR-01','Đăng nhập sai/locked','Sai password, email không tồn tại, seed locked; thử 6 lần','Không session; generic error; throttle 15 phút','Unit + integration'),
('TC-03','FR-01','Đăng xuất','Login rồi logout, gọi command bằng context cũ','Về Login; context cũ bị từ chối','Integration + GUI'),
('TC-04','FR-01, FR-02','Sai quyền','Organizer B gọi service sửa event A; participant gọi admin command','FORBIDDEN; DB không đổi; audit phù hợp','Integration'),
('TC-05','FR-02','Tạo event hợp lệ','Nhập dữ liệu Unicode và time/capacity hợp lệ','Draft persisted; ID ổn định; owner đúng','Integration'),
('TC-06','FR-02','Sai thời gian','EndsAt<=StartsAt hoặc close>start; thử DML riêng','CHECK 547 hoặc validation; không lưu','SQL negative + integration'),
('TC-07','FR-03, FR-04','Số lượng/giá âm','Quota -1, Price -1, Detail Quantity 0/-1/101','CHECK 547 hoặc reject; không commit','SQL negative'),
('TC-08','FR-04','Đăng ký miễn phí thành công','Event Published còn vé; giỏ 2 loại; submit','Confirmed, đủ details/tickets/history cùng commit; no Payment 0','Integration'),
('TC-09','FR-04','Đăng ký hết vé','Commitments=Quota hoặc Capacity; reserve','SOLD_OUT; không header/detail rác','Integration'),
('TC-10','FR-04','Cạnh tranh vé cuối','2 connection/barrier, còn 1 slot, hai RequestKey khác nhau','Đúng một commit; một SOLD_OUT; commitments<=cap/quota; lặp 100 vòng','SQL concurrency'),
('TC-11','FR-05','Mã vé và slot duy nhất','Ép trùng TicketCode/QRHash/slot; thử Ordinal>Quantity','UNIQUE 2601/2627 hoặc CHECK 547; không vượt Quantity','SQL negative + unit token'),
('TC-12','FR-06, FR-07','Chưa thanh toán','Đơn Pending; Payment Pending/Failed; yêu cầu issue hoặc check-in','NOT_PAID/NOT_CONFIRMED; không vé usable/CheckIns','Integration'),
('TC-13','FR-06','QR hợp lệ','Active ticket, Confirmed paid/free; đúng event/window/operator','1 CheckIns; Ticket Used; success audit atomically','Integration + camera'),
('TC-14','FR-06','QR trùng','Quét lại token đã Used; thêm 2 scan đồng thời','ALREADY_USED; đúng một CheckIns','SQL concurrency'),
('TC-15','FR-06','Sai sự kiện','Token event A quét tại B dù operator có cả 2 event','WRONG_EVENT; không CheckIns; FK ghép cũng chặn DML sai','Integration + SQL negative'),
('TC-16','FR-06','Vé bị hủy','Cancelled ticket; hoặc cancellation cạnh tranh scan','Bị từ chối nếu hủy commit trước; nếu Used trước thì hủy bị từ chối','SQL concurrency'),
('TC-17','FR-04','Rollback giỏ hàng','Inject lỗi sau header/detail hoặc giữa issuance','Không header/details/payment/tickets/history/audit success dư; quota không đổi','Integration fault injection'),
('TC-18','FR-09','Quan hệ và unique email','Insert owner/user/type không tồn tại, detail sai event; duplicate email khác hoa thường','FK 547/UNIQUE 2601/2627; NO ACTION không xóa cha đã dùng','SQL negative'),
('TC-19','FR-04','Expiry và race thanh toán','TTL qua hạn; cleanup và confirm ở hai connection','Theo khóa event; tại/qua expiry không Paid; Expired nhả đúng quantity; pending payment Failed','SQL concurrency'),
('TC-20','FR-04','Retry RequestKey','Gửi lại cùng key payload cũ; rồi cùng key giỏ khác','Cùng ID, không reserve thêm; giỏ khác IDEMPOTENCY_CONFLICT','Integration'),
('TC-21','FR-06','Commit check-in lỗi','Inject exception sau INSERT CheckIns trước UPDATE Used','Rollback cả hai; lần retry tiếp theo được Accepted','Integration fault injection'),
('TC-22','FR-05','Retry phát hành','Gọi confirm/issue lặp key hoặc mất response sau commit','Không thêm slot/đổi token âm thầm; số vé đúng Quantity','Integration'),
('TC-23','FR-05','QR privacy/rotate/PDF','Decode QR; rotate token; thử QR cũ và mới; cancel/Used rotate','Không PII; cũ invalid, mới valid; Used/Cancelled không rotate; PDF tiếng Việt đọc được','Unit + integration + visual'),
('TC-24','FR-07','Thanh toán đúng/sai số tiền','Amount khác total; đúng total; lặp AttemptKey; Paid lần hai','Sai từ chối; đúng Confirmed+issue; retry không trùng; một Paid duy nhất','Integration + SQL negative'),
('TC-25','FR-07','Refund và check-in','Refund full chưa Used; lặp refund; refund với Used; chạy race','Hủy atomically và nhả chỗ một lần; Used không refund; revenue đúng','Integration + concurrency'),
('TC-26','FR-08','Báo cáo và phân quyền','Fixture 2 event, nhiều details/payments; refund qua kỳ; mẫu số 0','Không nhân dòng; net theo mốc thu/refund; scope E; 0% khi denominator=0','Integration + report visual'),
('TC-27','FR-08','Lịch sử cá nhân','Hai participant có cả cancelled/used; xem history','Chỉ O; đủ status transition và tham dự; không mất record','Integration'),
('TC-28','FR-09','Admin cuối/role/RowVersion','2 admin cùng hạ quyền; organizer còn ownership; sửa version cũ','Luôn còn một active Admin; owner yêu cầu transfer; stale bị từ chối','SQL concurrency + integration'),
('TC-29','FR-02, FR-03','Giảm quota/capacity cạnh tranh','Cùng lúc reserve và giảm giới hạn; quota tổng>capacity','Serialize event; không dưới commitments; không có Available âm','SQL concurrency'),
('TC-30','FR-06','Mất DB/camera và QR độc hại','Disconnect DB, thiếu camera; QR URL/oversized/bad hex; ngoài window','Không accept offline; nhập tay khi thiếu camera; không tải URL; lỗi rõ','Integration + GUI')
]
write("docs/10_test_plan.md", """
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
""" + "\n".join('| ' + ' | '.join(t) + ' |' for t in test_cases) + """

## Kiểm tra có thể chạy ngay GD1
`python -m unittest discover -s tests -v` kiểm hợp đồng schema, FK/index, tập tài liệu, liên kết, nguồn Python và artifact bắt buộc. Các static checks không xác nhận parser/compiler SQL Server, semantics stored procedure hay concurrency. `python tools/validate_gd1.py` ghi báo cáo JSON và báo cáo Markdown thực tế. Mermaid parse nếu có parser local; nếu không, ghi Not Run và cung cấp CLI trong diagrams/README.

## Tiêu chí qua GD2
Tất cả TC bắt buộc passed trên SQL Server, không lỗi oversell/duplicate, report đối chiếu facts, security negative passed, NFR đo đạt mục tiêu, PyInstaller smoke trên máy sạch. Khi failed: lưu CorrelationId/fixture và observed vs expected; không sửa expected để bỏ qua lỗi.
""")

write("docs/11_roadmap.md", """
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
""")

write("README.md", """
# EventTicketManagement — GD1

**Phần mềm quản lý đăng ký sự kiện và vé tham dự** — DEVELOPMENT OF EVENT REGISTRATION AND TICKET MANAGEMENT SOFTWARE.

GD1 chỉ phân tích/thiết kế và chuẩn bị SQL Server schema. `src/` là khung Python, chưa có GUI hay runtime nghiệp vụ. Không cần cài toàn bộ dependencies để đọc tài liệu hoặc chạy kiểm tra tĩnh.

## Bắt đầu đọc
- [Tổng quan/phạm vi/giả định](docs/01_project_overview.md), [SRS](docs/02_srs.md).
- [9 module](docs/03_functional_requirements.md), [NFR](docs/04_nonfunctional_requirements.md).
- [15 use cases + Permission Matrix](docs/05_use_cases.md), [Business Rules/transaction contract](docs/06_business_rules.md).
- [Architecture](docs/07_system_architecture.md), [Data Dictionary 11 bảng](docs/08_database_dictionary.md), [ERD](docs/diagrams/erd.mmd).
- [11 màn hình và wireframes](docs/09_ui_design.md), [30 test cases](docs/10_test_plan.md), [Roadmap](docs/11_roadmap.md).
- [Kết quả kiểm tra và checklist GD1](docs/12_validation_report.md), [Danh sách file](docs/13_deliverables.md).

## Technology stack
Python 3.11+, PySide6 Qt Widgets, Microsoft SQL Server 2019+, SQLAlchemy 2, pyodbc/ODBC18, qrcode, OpenCV, ReportLab, Matplotlib, pytest, PyInstaller. Argon2id cho mật khẩu. Windows x64 là máy đích. GD1 không dựng website.

## Chạy khung và kiểm tra tĩnh
```powershell
python -m src.main
python -m unittest discover -s tests -v
python tools/validate_gd1.py
```
Các tests dùng stdlib unittest nên chạy được khi chưa cài pytest; pytest cũng có thể discover cùng test suite. Chúng kiểm artifact GD1, không chứng minh concurrency SQL Server.

## Chuẩn bị môi trường GD2
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```
Chỉnh cấu hình local; không commit .env. Dependency ranges chưa lock/resolve trong GD1. Cài ODBC Driver 18 và SQL Server riêng ngoài pip. Không có tài khoản đăng nhập hoạt động được seed; không có mật khẩu mặc định. Admin bootstrap GD2 phải yêu cầu password tại máy và băm Argon2id trước kích hoạt.

## SQL Server Management Studio
Kết nối instance bằng tài khoản DBA được phép CREATE DATABASE. Mở từng file và Execute toàn bộ theo thứ tự; `GO` là batch separator của SSMS/sqlcmd, không phải T-SQL để gửi qua SQLAlchemy nguyên khối.
1. `database/01_create_database.sql` — tạo DB nếu chưa có, không DROP.
2. `database/02_create_tables.sql` — 11 bảng, constraints trong CREATE; bỏ qua bảng đã tồn tại.
3. `database/03_constraints_indexes.sql` — indexes (gồm filtered UNIQUE one Paid).
4. `database/04_seed_data.sql` — 3 user locked, 1 event Draft, phân công, 2 loại vé; lookup khóa tự nhiên, không dùng ID cố định.
5. `database/06_verify_schema.sql` — kiểm catalog/constraints và invariants, xem mọi resultset. `05_transaction_examples.sql` là mẫu transaction tắt mặc định, KHÔNG phải migration, không phải stored procedure production.

Ví dụ khi `sqlcmd` đã có (Integrated Authentication, thay server nếu cần):
```powershell
sqlcmd -S 'localhost\SQLEXPRESS' -E -b -i database/01_create_database.sql
sqlcmd -S 'localhost\SQLEXPRESS' -E -b -i database/02_create_tables.sql
sqlcmd -S 'localhost\SQLEXPRESS' -E -b -i database/03_constraints_indexes.sql
sqlcmd -S 'localhost\SQLEXPRESS' -E -b -i database/04_seed_data.sql
sqlcmd -S 'localhost\SQLEXPRESS' -E -b -i database/06_verify_schema.sql
```
Không dùng tùy chọn bỏ qua certificate như giải pháp mặc định. Trong SSMS mở Object Explorer → Tables/Keys/Constraints/Indexes, đối chiếu 08; kiểm `sys.foreign_keys.is_not_trusted=0`. Chạy lại 01→04 và xác nhận seed counts giữ nguyên, dữ liệu sẵn có không bị xóa/sửa. Bootstrap không tự sửa schema cũ; nếu đã có bảng khác cấu trúc, dừng và lập migration được review thay vì coi rerun là nâng cấp.

## Lưu ý triển khai
QR là bearer credential, chỉ chứa random token và DB giữ hash. Xem lại QR cần rotate nên bản QR/PDF cũ hết hiệu lực. Reserve/confirm/refund/check-in phải khóa event trong cùng transaction, xem 06. Quyền ghi trực tiếp runtime không được cấp trước khi có server-side authorization ở GD2. Không tuyên bố SQL scripts/concurrency đã passed nếu chỉ kiểm tĩnh.

## Cấu trúc
```text
EventTicketManagement/
  README.md, requirements.txt, .env.example, .gitignore
  docs/                 01–13 tài liệu và diagrams/ (8 .mmd)
  database/             01–06 SQL và schema_manifest.json
  src/                  main.py + config/db/models/repositories/services/ui/utils
  tests/                static artifact checks tương thích unittest/pytest
  tools/                tác vụ kiểm tra và generator GD1 bảo vệ ghi đè
```
`tools/build_gd1.py` chỉ dùng khởi tạo bộ GD1 trên thư mục trống, fail nếu file đích tồn tại. Không chạy lại để sửa tài liệu; chỉnh file thực tế và đồng bộ manifest/DDL/dictionary khi thay schema.
""")

print(f"Đã tạo bộ GD1 tại {ROOT}; {len(tables)} bảng, {len(diagrams)} sơ đồ.")
