USE EventTicketManagementDB;
GO
-- PK/FK/UNIQUE/CHECK/DEFAULT được tạo nguyên tử cùng bảng trong 02.
-- 03 chỉ bổ sung secondary indexes; không tạo lại constraint khi rerun.
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_Events_Status_Start' AND object_id = OBJECT_ID(N'dbo.Events'))
    CREATE INDEX IX_Events_Status_Start ON dbo.Events (Status, StartsAt) ;
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_Events_Owner' AND object_id = OBJECT_ID(N'dbo.Events'))
    CREATE INDEX IX_Events_Owner ON dbo.Events (OwnerId) ;
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_EventOrganizers_User' AND object_id = OBJECT_ID(N'dbo.EventOrganizers'))
    CREATE INDEX IX_EventOrganizers_User ON dbo.EventOrganizers (UserId, EventId) ;
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_Registrations_Inventory' AND object_id = OBJECT_ID(N'dbo.Registrations'))
    CREATE INDEX IX_Registrations_Inventory ON dbo.Registrations (EventId, Status, ExpiresAt) ;
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_Registrations_User' AND object_id = OBJECT_ID(N'dbo.Registrations'))
    CREATE INDEX IX_Registrations_User ON dbo.Registrations (UserId, CreatedAt) ;
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_RegistrationDetails_Type' AND object_id = OBJECT_ID(N'dbo.RegistrationDetails'))
    CREATE INDEX IX_RegistrationDetails_Type ON dbo.RegistrationDetails (TicketTypeId, RegistrationId) ;
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_Tickets_Event_Status' AND object_id = OBJECT_ID(N'dbo.Tickets'))
    CREATE INDEX IX_Tickets_Event_Status ON dbo.Tickets (EventId, Status) ;
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'UX_Payments_OnePaid' AND object_id = OBJECT_ID(N'dbo.Payments'))
    CREATE UNIQUE INDEX UX_Payments_OnePaid ON dbo.Payments (RegistrationId) WHERE Status = N'Paid';
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_Payments_Registration_Status' AND object_id = OBJECT_ID(N'dbo.Payments'))
    CREATE INDEX IX_Payments_Registration_Status ON dbo.Payments (RegistrationId, Status) ;
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_CheckIns_Event_Time' AND object_id = OBJECT_ID(N'dbo.CheckIns'))
    CREATE INDEX IX_CheckIns_Event_Time ON dbo.CheckIns (EventId, CheckedInAt) ;
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_History_Registration' AND object_id = OBJECT_ID(N'dbo.RegistrationStatusHistory'))
    CREATE INDEX IX_History_Registration ON dbo.RegistrationStatusHistory (RegistrationId, CreatedAt) ;
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_AuditLogs_Correlation' AND object_id = OBJECT_ID(N'dbo.AuditLogs'))
    CREATE INDEX IX_AuditLogs_Correlation ON dbo.AuditLogs (CorrelationId) ;
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_AuditLogs_Event_Time' AND object_id = OBJECT_ID(N'dbo.AuditLogs'))
    CREATE INDEX IX_AuditLogs_Event_Time ON dbo.AuditLogs (EventId, CreatedAt) ;
GO
