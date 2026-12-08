USE EventTicketManagementDB;
GO
SET XACT_ABORT ON;
GO
-- Mỗi CREATE là một batch; rerun chỉ bỏ qua bảng tồn tại, KHÔNG tự migrate schema.
IF OBJECT_ID(N'dbo.Users', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Users (
    UserId BIGINT IDENTITY(1,1) NOT NULL,
    CreatedAt DATETIME2(3) NOT NULL CONSTRAINT DF_Users_CreatedAt DEFAULT (SYSUTCDATETIME()),
    UpdatedAt DATETIME2(3) NOT NULL CONSTRAINT DF_Users_UpdatedAt DEFAULT (SYSUTCDATETIME()),
    RowVersion ROWVERSION NOT NULL,
    Email NVARCHAR(254) NOT NULL,
    DisplayName NVARCHAR(150) NOT NULL,
    PasswordHash NVARCHAR(512) NULL,
    Role NVARCHAR(20) NOT NULL CONSTRAINT DF_Users_Role DEFAULT (N'PARTICIPANT'),
    IsActive BIT NOT NULL CONSTRAINT DF_Users_IsActive DEFAULT (0),
    CONSTRAINT PK_Users PRIMARY KEY (UserId),
    CONSTRAINT UQ_Users_Email UNIQUE (Email),
    CONSTRAINT CK_Users_Role CHECK (Role IN (N'ADMINISTRATOR', N'ORGANIZER', N'PARTICIPANT')),
    CONSTRAINT CK_Users_ActivePassword CHECK (IsActive = 0 OR PasswordHash IS NOT NULL),
    CONSTRAINT CK_Users_Name CHECK (LEN(LTRIM(RTRIM(DisplayName))) > 0)
    );
END;
GO
IF OBJECT_ID(N'dbo.Events', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Events (
    EventId BIGINT IDENTITY(1,1) NOT NULL,
    CreatedAt DATETIME2(3) NOT NULL CONSTRAINT DF_Events_CreatedAt DEFAULT (SYSUTCDATETIME()),
    UpdatedAt DATETIME2(3) NOT NULL CONSTRAINT DF_Events_UpdatedAt DEFAULT (SYSUTCDATETIME()),
    RowVersion ROWVERSION NOT NULL,
    EventCode NVARCHAR(40) NOT NULL,
    Title NVARCHAR(200) NOT NULL,
    Description NVARCHAR(MAX) NULL,
    Venue NVARCHAR(300) NOT NULL,
    OrganizerName NVARCHAR(200) NOT NULL,
    OwnerId BIGINT NOT NULL,
    StartsAt DATETIME2(3) NOT NULL,
    EndsAt DATETIME2(3) NOT NULL,
    RegistrationOpensAt DATETIME2(3) NOT NULL,
    RegistrationClosesAt DATETIME2(3) NOT NULL,
    Capacity INT NOT NULL,
    Status NVARCHAR(20) NOT NULL CONSTRAINT DF_Events_Status DEFAULT (N'Draft'),
    CONSTRAINT PK_Events PRIMARY KEY (EventId),
    CONSTRAINT UQ_Events_Code UNIQUE (EventCode),
    CONSTRAINT FK_Events_Owner FOREIGN KEY (OwnerId) REFERENCES dbo.Users(UserId),
    CONSTRAINT CK_Events_Capacity CHECK (Capacity > 0),
    CONSTRAINT CK_Events_Time CHECK (EndsAt > StartsAt AND RegistrationOpensAt < RegistrationClosesAt AND RegistrationClosesAt <= StartsAt),
    CONSTRAINT CK_Events_Status CHECK (Status IN (N'Draft',N'Published',N'Closed',N'Completed',N'Cancelled'))
    );
END;
GO
IF OBJECT_ID(N'dbo.EventOrganizers', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.EventOrganizers (
    EventOrganizerId BIGINT IDENTITY(1,1) NOT NULL,
    CreatedAt DATETIME2(3) NOT NULL CONSTRAINT DF_EventOrganizers_CreatedAt DEFAULT (SYSUTCDATETIME()),
    UpdatedAt DATETIME2(3) NOT NULL CONSTRAINT DF_EventOrganizers_UpdatedAt DEFAULT (SYSUTCDATETIME()),
    RowVersion ROWVERSION NOT NULL,
    EventId BIGINT NOT NULL,
    UserId BIGINT NOT NULL,
    CONSTRAINT PK_EventOrganizers PRIMARY KEY (EventOrganizerId),
    CONSTRAINT UQ_EventOrganizers_Pair UNIQUE (EventId, UserId),
    CONSTRAINT FK_EventOrganizers_Event FOREIGN KEY (EventId) REFERENCES dbo.Events(EventId),
    CONSTRAINT FK_EventOrganizers_User FOREIGN KEY (UserId) REFERENCES dbo.Users(UserId)
    );
END;
GO
IF OBJECT_ID(N'dbo.TicketTypes', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.TicketTypes (
    TicketTypeId BIGINT IDENTITY(1,1) NOT NULL,
    CreatedAt DATETIME2(3) NOT NULL CONSTRAINT DF_TicketTypes_CreatedAt DEFAULT (SYSUTCDATETIME()),
    UpdatedAt DATETIME2(3) NOT NULL CONSTRAINT DF_TicketTypes_UpdatedAt DEFAULT (SYSUTCDATETIME()),
    RowVersion ROWVERSION NOT NULL,
    EventId BIGINT NOT NULL,
    Name NVARCHAR(100) NOT NULL,
    Price DECIMAL(18,2) NOT NULL CONSTRAINT DF_TicketTypes_Price DEFAULT (0),
    Quota INT NOT NULL,
    SalesOpensAt DATETIME2(3) NOT NULL,
    SalesClosesAt DATETIME2(3) NOT NULL,
    IsActive BIT NOT NULL CONSTRAINT DF_TicketTypes_IsActive DEFAULT (1),
    CONSTRAINT PK_TicketTypes PRIMARY KEY (TicketTypeId),
    CONSTRAINT FK_TicketTypes_Event FOREIGN KEY (EventId) REFERENCES dbo.Events(EventId),
    CONSTRAINT UQ_TicketTypes_EventId UNIQUE (TicketTypeId, EventId),
    CONSTRAINT UQ_TicketTypes_Name UNIQUE (EventId, Name),
    CONSTRAINT CK_TicketTypes_Quota CHECK (Quota > 0),
    CONSTRAINT CK_TicketTypes_Price CHECK (Price >= 0),
    CONSTRAINT CK_TicketTypes_Sales CHECK (SalesOpensAt < SalesClosesAt)
    );
END;
GO
IF OBJECT_ID(N'dbo.Registrations', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Registrations (
    RegistrationId BIGINT IDENTITY(1,1) NOT NULL,
    CreatedAt DATETIME2(3) NOT NULL CONSTRAINT DF_Registrations_CreatedAt DEFAULT (SYSUTCDATETIME()),
    UpdatedAt DATETIME2(3) NOT NULL CONSTRAINT DF_Registrations_UpdatedAt DEFAULT (SYSUTCDATETIME()),
    RowVersion ROWVERSION NOT NULL,
    RegistrationCode UNIQUEIDENTIFIER NOT NULL CONSTRAINT DF_Registrations_RegistrationCode DEFAULT (NEWID()),
    RequestKey UNIQUEIDENTIFIER NOT NULL,
    UserId BIGINT NOT NULL,
    EventId BIGINT NOT NULL,
    Status NVARCHAR(20) NOT NULL CONSTRAINT DF_Registrations_Status DEFAULT (N'Pending'),
    TotalAmount DECIMAL(18,2) NOT NULL,
    ExpiresAt DATETIME2(3) NOT NULL,
    ConfirmedAt DATETIME2(3) NULL,
    CONSTRAINT PK_Registrations PRIMARY KEY (RegistrationId),
    CONSTRAINT UQ_Registrations_Code UNIQUE (RegistrationCode),
    CONSTRAINT UQ_Registrations_Request UNIQUE (UserId, RequestKey),
    CONSTRAINT UQ_Registrations_Event UNIQUE (RegistrationId, EventId),
    CONSTRAINT FK_Registrations_User FOREIGN KEY (UserId) REFERENCES dbo.Users(UserId),
    CONSTRAINT FK_Registrations_Event FOREIGN KEY (EventId) REFERENCES dbo.Events(EventId),
    CONSTRAINT CK_Registrations_Status CHECK (Status IN (N'Pending',N'Confirmed',N'Cancelled',N'Expired')),
    CONSTRAINT CK_Registrations_Total CHECK (TotalAmount >= 0),
    CONSTRAINT CK_Registrations_Expiry CHECK (ExpiresAt > CreatedAt),
    CONSTRAINT CK_Registrations_Confirmation CHECK (Status <> N'Confirmed' OR ConfirmedAt IS NOT NULL)
    );
END;
GO
IF OBJECT_ID(N'dbo.RegistrationDetails', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.RegistrationDetails (
    RegistrationDetailId BIGINT IDENTITY(1,1) NOT NULL,
    CreatedAt DATETIME2(3) NOT NULL CONSTRAINT DF_RegistrationDetails_CreatedAt DEFAULT (SYSUTCDATETIME()),
    UpdatedAt DATETIME2(3) NOT NULL CONSTRAINT DF_RegistrationDetails_UpdatedAt DEFAULT (SYSUTCDATETIME()),
    RowVersion ROWVERSION NOT NULL,
    RegistrationId BIGINT NOT NULL,
    EventId BIGINT NOT NULL,
    TicketTypeId BIGINT NOT NULL,
    Quantity INT NOT NULL,
    UnitPrice DECIMAL(18,2) NOT NULL,
    CONSTRAINT PK_RegistrationDetails PRIMARY KEY (RegistrationDetailId),
    CONSTRAINT FK_RegistrationDetails_Registration FOREIGN KEY (RegistrationId, EventId) REFERENCES dbo.Registrations(RegistrationId, EventId),
    CONSTRAINT FK_RegistrationDetails_Type FOREIGN KEY (TicketTypeId, EventId) REFERENCES dbo.TicketTypes(TicketTypeId, EventId),
    CONSTRAINT UQ_RegistrationDetails_Type UNIQUE (RegistrationId, TicketTypeId),
    CONSTRAINT UQ_RegistrationDetails_IssueBound UNIQUE (RegistrationDetailId, EventId, TicketTypeId, Quantity),
    CONSTRAINT CK_RegistrationDetails_Quantity CHECK (Quantity BETWEEN 1 AND 100),
    CONSTRAINT CK_RegistrationDetails_Price CHECK (UnitPrice >= 0)
    );
END;
GO
IF OBJECT_ID(N'dbo.Tickets', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Tickets (
    TicketId BIGINT IDENTITY(1,1) NOT NULL,
    CreatedAt DATETIME2(3) NOT NULL CONSTRAINT DF_Tickets_CreatedAt DEFAULT (SYSUTCDATETIME()),
    UpdatedAt DATETIME2(3) NOT NULL CONSTRAINT DF_Tickets_UpdatedAt DEFAULT (SYSUTCDATETIME()),
    RowVersion ROWVERSION NOT NULL,
    RegistrationDetailId BIGINT NOT NULL,
    EventId BIGINT NOT NULL,
    TicketTypeId BIGINT NOT NULL,
    DetailQuantity INT NOT NULL,
    Ordinal INT NOT NULL,
    TicketCode UNIQUEIDENTIFIER NOT NULL CONSTRAINT DF_Tickets_TicketCode DEFAULT (NEWID()),
    QRTokenHash BINARY(32) NOT NULL,
    Status NVARCHAR(20) NOT NULL CONSTRAINT DF_Tickets_Status DEFAULT (N'Active'),
    IssuedAt DATETIME2(3) NOT NULL CONSTRAINT DF_Tickets_IssuedAt DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT PK_Tickets PRIMARY KEY (TicketId),
    CONSTRAINT FK_Tickets_Detail FOREIGN KEY (RegistrationDetailId, EventId, TicketTypeId, DetailQuantity) REFERENCES dbo.RegistrationDetails(RegistrationDetailId, EventId, TicketTypeId, Quantity),
    CONSTRAINT UQ_Tickets_Code UNIQUE (TicketCode),
    CONSTRAINT UQ_Tickets_QRHash UNIQUE (QRTokenHash),
    CONSTRAINT UQ_Tickets_Slot UNIQUE (RegistrationDetailId, Ordinal),
    CONSTRAINT UQ_Tickets_Event UNIQUE (TicketId, EventId),
    CONSTRAINT CK_Tickets_Ordinal CHECK (Ordinal >= 1 AND Ordinal <= DetailQuantity),
    CONSTRAINT CK_Tickets_Status CHECK (Status IN (N'Active',N'Used',N'Cancelled'))
    );
END;
GO
IF OBJECT_ID(N'dbo.Payments', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Payments (
    PaymentId BIGINT IDENTITY(1,1) NOT NULL,
    CreatedAt DATETIME2(3) NOT NULL CONSTRAINT DF_Payments_CreatedAt DEFAULT (SYSUTCDATETIME()),
    UpdatedAt DATETIME2(3) NOT NULL CONSTRAINT DF_Payments_UpdatedAt DEFAULT (SYSUTCDATETIME()),
    RowVersion ROWVERSION NOT NULL,
    RegistrationId BIGINT NOT NULL,
    AttemptKey UNIQUEIDENTIFIER NOT NULL,
    Amount DECIMAL(18,2) NOT NULL,
    Currency NVARCHAR(3) NOT NULL CONSTRAINT DF_Payments_Currency DEFAULT (N'VND'),
    Status NVARCHAR(20) NOT NULL CONSTRAINT DF_Payments_Status DEFAULT (N'Pending'),
    Method NVARCHAR(20) NOT NULL CONSTRAINT DF_Payments_Method DEFAULT (N'Manual'),
    Reference NVARCHAR(100) NULL,
    ConfirmedBy BIGINT NULL,
    PaidAt DATETIME2(3) NULL,
    RefundedAt DATETIME2(3) NULL,
    CONSTRAINT PK_Payments PRIMARY KEY (PaymentId),
    CONSTRAINT FK_Payments_Registration FOREIGN KEY (RegistrationId) REFERENCES dbo.Registrations(RegistrationId),
    CONSTRAINT FK_Payments_Confirmer FOREIGN KEY (ConfirmedBy) REFERENCES dbo.Users(UserId),
    CONSTRAINT UQ_Payments_Attempt UNIQUE (AttemptKey),
    CONSTRAINT CK_Payments_Amount CHECK (Amount > 0),
    CONSTRAINT CK_Payments_Currency CHECK (Currency = N'VND'),
    CONSTRAINT CK_Payments_Method CHECK (Method IN (N'Manual', N'BankTransfer')),
    CONSTRAINT CK_Payments_Status CHECK (Status IN (N'Pending',N'Paid',N'Failed',N'Refunded')),
    CONSTRAINT CK_Payments_Paid CHECK (Status NOT IN (N'Paid',N'Refunded') OR (PaidAt IS NOT NULL AND ConfirmedBy IS NOT NULL)),
    CONSTRAINT CK_Payments_Refund CHECK ((Status = N'Refunded' AND RefundedAt IS NOT NULL AND RefundedAt >= PaidAt) OR (Status <> N'Refunded' AND RefundedAt IS NULL))
    );
END;
GO
IF OBJECT_ID(N'dbo.CheckIns', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.CheckIns (
    CheckInId BIGINT IDENTITY(1,1) NOT NULL,
    CreatedAt DATETIME2(3) NOT NULL CONSTRAINT DF_CheckIns_CreatedAt DEFAULT (SYSUTCDATETIME()),
    UpdatedAt DATETIME2(3) NOT NULL CONSTRAINT DF_CheckIns_UpdatedAt DEFAULT (SYSUTCDATETIME()),
    RowVersion ROWVERSION NOT NULL,
    TicketId BIGINT NOT NULL,
    EventId BIGINT NOT NULL,
    CheckedInBy BIGINT NOT NULL,
    CheckedInAt DATETIME2(3) NOT NULL CONSTRAINT DF_CheckIns_CheckedInAt DEFAULT (SYSUTCDATETIME()),
    DeviceName NVARCHAR(100) NULL,
    CONSTRAINT PK_CheckIns PRIMARY KEY (CheckInId),
    CONSTRAINT UQ_CheckIns_Ticket UNIQUE (TicketId),
    CONSTRAINT FK_CheckIns_TicketEvent FOREIGN KEY (TicketId, EventId) REFERENCES dbo.Tickets(TicketId, EventId),
    CONSTRAINT FK_CheckIns_User FOREIGN KEY (CheckedInBy) REFERENCES dbo.Users(UserId)
    );
END;
GO
IF OBJECT_ID(N'dbo.RegistrationStatusHistory', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.RegistrationStatusHistory (
    HistoryId BIGINT IDENTITY(1,1) NOT NULL,
    CreatedAt DATETIME2(3) NOT NULL CONSTRAINT DF_RegistrationStatusHistory_CreatedAt DEFAULT (SYSUTCDATETIME()),
    UpdatedAt DATETIME2(3) NOT NULL CONSTRAINT DF_RegistrationStatusHistory_UpdatedAt DEFAULT (SYSUTCDATETIME()),
    RowVersion ROWVERSION NOT NULL,
    RegistrationId BIGINT NOT NULL,
    FromStatus NVARCHAR(20) NULL,
    ToStatus NVARCHAR(20) NOT NULL,
    ChangedBy BIGINT NULL,
    Reason NVARCHAR(300) NOT NULL,
    CONSTRAINT PK_RegistrationStatusHistory PRIMARY KEY (HistoryId),
    CONSTRAINT FK_History_Registration FOREIGN KEY (RegistrationId) REFERENCES dbo.Registrations(RegistrationId),
    CONSTRAINT FK_History_User FOREIGN KEY (ChangedBy) REFERENCES dbo.Users(UserId),
    CONSTRAINT CK_History_From CHECK (FromStatus IS NULL OR FromStatus IN (N'Pending',N'Confirmed',N'Cancelled',N'Expired')),
    CONSTRAINT CK_History_To CHECK (ToStatus IN (N'Pending',N'Confirmed',N'Cancelled',N'Expired'))
    );
END;
GO
IF OBJECT_ID(N'dbo.AuditLogs', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.AuditLogs (
    AuditLogId BIGINT IDENTITY(1,1) NOT NULL,
    CreatedAt DATETIME2(3) NOT NULL CONSTRAINT DF_AuditLogs_CreatedAt DEFAULT (SYSUTCDATETIME()),
    UpdatedAt DATETIME2(3) NOT NULL CONSTRAINT DF_AuditLogs_UpdatedAt DEFAULT (SYSUTCDATETIME()),
    RowVersion ROWVERSION NOT NULL,
    ActorId BIGINT NULL,
    EventId BIGINT NULL,
    Action NVARCHAR(80) NOT NULL,
    Outcome NVARCHAR(20) NOT NULL,
    CorrelationId UNIQUEIDENTIFIER NOT NULL CONSTRAINT DF_AuditLogs_CorrelationId DEFAULT (NEWID()),
    EntityId BIGINT NULL,
    ReasonCode NVARCHAR(60) NOT NULL,
    CONSTRAINT PK_AuditLogs PRIMARY KEY (AuditLogId),
    CONSTRAINT FK_AuditLogs_Actor FOREIGN KEY (ActorId) REFERENCES dbo.Users(UserId),
    CONSTRAINT FK_AuditLogs_Event FOREIGN KEY (EventId) REFERENCES dbo.Events(EventId),
    CONSTRAINT CK_AuditLogs_Outcome CHECK (Outcome IN (N'Success',N'Rejected',N'Failure'))
    );
END;
GO
