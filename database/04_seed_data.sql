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
