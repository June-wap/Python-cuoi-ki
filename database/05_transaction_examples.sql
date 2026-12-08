USE EventTicketManagementDB;
GO
/* TÀI LIỆU THIẾT KẾ CÓ THỂ CHẠY CÓ CHỦ ĐÍCH TRÊN DB TEST.
   Mặc định không ghi dữ liệu. Không phải stored procedure/runtime GD2.
   Mẫu reserve chỉ MỘT loại vé TRẢ PHÍ; basket/free/confirm/refund theo docs/06.
   @ActorId là tham số của test harness tin cậy, KHÔNG là authorization boundary.
   GD2 phải ánh xạ SQL principal và kiểm RBAC server-side trước grant EXECUTE.
   Mọi writer ảnh hưởng tồn kho/status đều phải theo cùng event-lock protocol.
*/
SET NOCOUNT ON;
SET XACT_ABORT ON;
DECLARE @RunReserveExample BIT = 0;
IF @RunReserveExample = 1
BEGIN
    DECLARE @ActorId BIGINT = NULL, @EventId BIGINT = NULL,
            @TicketTypeId BIGINT = NULL, @Quantity INT = 1,
            @RequestKey UNIQUEIDENTIFIER = NEWID(); -- giữ key này khi retry
    DECLARE @Now DATETIME2(3), @RegistrationId BIGINT,
            @Capacity INT, @Quota INT, @Price DECIMAL(18,2),
            @HeldAndAllocatedEvent BIGINT, @HeldAndAllocatedType BIGINT;
    DECLARE @Expired TABLE (RegistrationId BIGINT PRIMARY KEY);
    BEGIN TRY
        BEGIN TRANSACTION;
        -- Event là mutex chung; lookup không khóa rồi check ở transaction khác là sai.
        SELECT @Capacity=Capacity FROM dbo.Events WITH (UPDLOCK,HOLDLOCK)
        WHERE EventId=@EventId;
        SET @Now=SYSUTCDATETIME();
        IF @Capacity IS NULL THROW 51000, 'EVENT_NOT_FOUND', 1;
        IF NOT EXISTS (SELECT 1 FROM dbo.Users WHERE UserId=@ActorId AND IsActive=1 AND Role=N'PARTICIPANT')
            THROW 51001, 'FORBIDDEN', 1;

        SELECT @RegistrationId=RegistrationId FROM dbo.Registrations
        WHERE UserId=@ActorId AND RequestKey=@RequestKey;
        IF @RegistrationId IS NOT NULL
        BEGIN
            -- Single-line example: verify payload, do not silently accept a different basket.
            IF NOT EXISTS (SELECT 1 FROM dbo.Registrations r
                JOIN dbo.RegistrationDetails d ON d.RegistrationId=r.RegistrationId
                WHERE r.RegistrationId=@RegistrationId AND r.EventId=@EventId
                  AND d.TicketTypeId=@TicketTypeId AND d.Quantity=@Quantity)
                OR (SELECT COUNT(*) FROM dbo.RegistrationDetails WHERE RegistrationId=@RegistrationId) <> 1
                THROW 51002, 'IDEMPOTENCY_CONFLICT', 1;
            COMMIT TRANSACTION;
            SELECT RegistrationId,RegistrationCode,Status,TotalAmount,ExpiresAt
            FROM dbo.Registrations WHERE RegistrationId=@RegistrationId;
        END
        ELSE
        BEGIN
            IF @Quantity IS NULL OR @Quantity NOT BETWEEN 1 AND 100 THROW 51003, 'INVALID_QUANTITY', 1;
            IF NOT EXISTS (SELECT 1 FROM dbo.Events WHERE EventId=@EventId AND Status=N'Published'
                AND RegistrationOpensAt<=@Now AND @Now<RegistrationClosesAt)
                THROW 51004, 'REGISTRATION_CLOSED', 1;

            UPDATE dbo.Registrations SET Status=N'Expired',UpdatedAt=@Now
            OUTPUT inserted.RegistrationId INTO @Expired
            WHERE EventId=@EventId AND Status=N'Pending' AND ExpiresAt<=@Now;
            INSERT dbo.RegistrationStatusHistory(RegistrationId,FromStatus,ToStatus,Reason)
            SELECT RegistrationId,N'Pending',N'Expired',N'HOLD_EXPIRED' FROM @Expired;
            UPDATE p SET Status=N'Failed',UpdatedAt=@Now
            FROM dbo.Payments p JOIN @Expired x ON x.RegistrationId=p.RegistrationId
            WHERE p.Status=N'Pending';

            SELECT @Quota=Quota,@Price=Price FROM dbo.TicketTypes WITH (UPDLOCK,HOLDLOCK)
            WHERE TicketTypeId=@TicketTypeId AND EventId=@EventId AND IsActive=1
              AND SalesOpensAt<=@Now AND @Now<SalesClosesAt;
            IF @Quota IS NULL THROW 51005, 'TYPE_UNAVAILABLE', 1;
            IF @Price=0 THROW 51006, 'THIS_EXAMPLE_REQUIRES_PAID_TYPE', 1;
            SELECT @HeldAndAllocatedEvent=COALESCE(SUM(CONVERT(BIGINT,d.Quantity)),0),
                   @HeldAndAllocatedType=COALESCE(SUM(CASE WHEN d.TicketTypeId=@TicketTypeId
                       THEN CONVERT(BIGINT,d.Quantity) ELSE CONVERT(BIGINT,0) END),0)
            FROM dbo.Registrations r JOIN dbo.RegistrationDetails d ON d.RegistrationId=r.RegistrationId
            WHERE r.EventId=@EventId AND r.Status IN (N'Pending',N'Confirmed');
            IF @HeldAndAllocatedEvent+@Quantity>@Capacity OR @HeldAndAllocatedType+@Quantity>@Quota
                THROW 51007, 'SOLD_OUT', 1;

            -- Giới hạn expiry bởi thời điểm đóng bán để không giữ vượt cửa sổ.
            DECLARE @ExpiresAt DATETIME2(3)=DATEADD(minute,15,@Now);
            SELECT @ExpiresAt=CASE WHEN SalesClosesAt<@ExpiresAt THEN SalesClosesAt ELSE @ExpiresAt END
            FROM dbo.TicketTypes WHERE TicketTypeId=@TicketTypeId;
            SELECT @ExpiresAt=CASE WHEN RegistrationClosesAt<@ExpiresAt THEN RegistrationClosesAt ELSE @ExpiresAt END
            FROM dbo.Events WHERE EventId=@EventId;
            INSERT dbo.Registrations(UserId,EventId,RequestKey,TotalAmount,ExpiresAt,CreatedAt,UpdatedAt)
            VALUES(@ActorId,@EventId,@RequestKey,@Price*@Quantity,@ExpiresAt,@Now,@Now);
            SET @RegistrationId=CONVERT(BIGINT,SCOPE_IDENTITY());
            INSERT dbo.RegistrationDetails(RegistrationId,EventId,TicketTypeId,Quantity,UnitPrice)
            VALUES(@RegistrationId,@EventId,@TicketTypeId,@Quantity,@Price);
            INSERT dbo.RegistrationStatusHistory(RegistrationId,FromStatus,ToStatus,ChangedBy,Reason)
            VALUES(@RegistrationId,NULL,N'Pending',@ActorId,N'REGISTERED');
            INSERT dbo.AuditLogs(ActorId,EventId,Action,Outcome,EntityId,ReasonCode)
            VALUES(@ActorId,@EventId,N'RegistrationCreated',N'Success',@RegistrationId,N'HELD');
            COMMIT TRANSACTION;
            SELECT RegistrationId,RegistrationCode,Status,TotalAmount,ExpiresAt
            FROM dbo.Registrations WHERE RegistrationId=@RegistrationId;
        END;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT>0 ROLLBACK TRANSACTION;
        THROW;
    END CATCH;
END;
GO

-- Mẫu check-in nguyên tử, không chạy khi chưa bật và điền fixture test.
DECLARE @RunCheckInExample BIT=0;
IF @RunCheckInExample=1
BEGIN
    DECLARE @OperatorId BIGINT=NULL, @ScanEventId BIGINT=NULL,
            @QR NVARCHAR(100)=NULL, @TicketId BIGINT, @RegistrationId BIGINT,
            @StoredEventId BIGINT, @Hash BINARY(32), @Now DATETIME2(3),
            @LockEventId BIGINT;
    BEGIN TRY
        IF @QR IS NULL OR DATALENGTH(@QR)<>138 OR LEFT(@QR,5) COLLATE Latin1_General_100_BIN2<>N'ETM1:'
            OR SUBSTRING(@QR,6,64) COLLATE Latin1_General_100_BIN2 LIKE N'%[^0-9a-f]%'
            THROW 51100, 'QR_INVALID', 1;
        SET @Hash=HASHBYTES('SHA2_256',CONVERT(VARBINARY(32),SUBSTRING(@QR,6,64),2));
        SELECT @TicketId=t.TicketId,@StoredEventId=t.EventId,@RegistrationId=d.RegistrationId
        FROM dbo.Tickets t JOIN dbo.RegistrationDetails d ON d.RegistrationDetailId=t.RegistrationDetailId
        WHERE t.QRTokenHash=@Hash;
        IF @TicketId IS NULL THROW 51101, 'QR_INVALID', 1;
        IF @StoredEventId<>@ScanEventId THROW 51102, 'WRONG_EVENT', 1;

        BEGIN TRANSACTION;
        SELECT @LockEventId=EventId FROM dbo.Events WITH (UPDLOCK,HOLDLOCK) WHERE EventId=@ScanEventId;
        SET @Now=SYSUTCDATETIME();
        IF NOT EXISTS (SELECT 1 FROM dbo.Users u WHERE u.UserId=@OperatorId AND u.IsActive=1
            AND (u.Role=N'ADMINISTRATOR' OR (u.Role=N'ORGANIZER' AND (
                EXISTS (SELECT 1 FROM dbo.Events WHERE EventId=@ScanEventId AND OwnerId=u.UserId)
                OR EXISTS (SELECT 1 FROM dbo.EventOrganizers WHERE EventId=@ScanEventId AND UserId=u.UserId)))))
            THROW 51103, 'FORBIDDEN', 1;
        IF NOT EXISTS (SELECT 1 FROM dbo.Events WHERE EventId=@ScanEventId AND Status IN (N'Published',N'Closed')
            AND DATEADD(minute,-60,StartsAt)<=@Now AND @Now<EndsAt)
            THROW 51104, 'OUTSIDE_WINDOW', 1;
        IF NOT EXISTS (SELECT 1 FROM dbo.Registrations WITH (UPDLOCK,HOLDLOCK)
            WHERE RegistrationId=@RegistrationId AND EventId=@ScanEventId AND Status=N'Confirmed')
            THROW 51105, 'NOT_CONFIRMED', 1;
        IF EXISTS (SELECT 1 FROM dbo.Registrations r WHERE r.RegistrationId=@RegistrationId AND r.TotalAmount>0
            AND NOT EXISTS (SELECT 1 FROM dbo.Payments p WHERE p.RegistrationId=r.RegistrationId
                AND p.Status=N'Paid' AND p.Amount=r.TotalAmount)) THROW 51106, 'NOT_PAID', 1;
        -- Re-read hash sau event lock để chống rotate đã commit giữa lookup và lock.
        IF NOT EXISTS (SELECT 1 FROM dbo.Tickets WITH (UPDLOCK,HOLDLOCK)
            WHERE TicketId=@TicketId AND EventId=@ScanEventId AND QRTokenHash=@Hash AND Status=N'Active')
            THROW 51107, 'TICKET_UNAVAILABLE_OR_ALREADY_USED', 1;
        IF EXISTS (SELECT 1 FROM dbo.CheckIns WHERE TicketId=@TicketId)
            THROW 51108, 'ALREADY_USED', 1;
        INSERT dbo.CheckIns(TicketId,EventId,CheckedInBy,CheckedInAt,DeviceName)
        VALUES(@TicketId,@ScanEventId,@OperatorId,@Now,N'TEST-HARNESS');
        UPDATE dbo.Tickets SET Status=N'Used',UpdatedAt=@Now WHERE TicketId=@TicketId;
        INSERT dbo.AuditLogs(ActorId,EventId,Action,Outcome,EntityId,ReasonCode)
        VALUES(@OperatorId,@ScanEventId,N'CheckInAccepted',N'Success',@TicketId,N'ACCEPTED');
        COMMIT TRANSACTION;
        SELECT N'Accepted' AS Result,@TicketId AS TicketId;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT>0 ROLLBACK TRANSACTION;
        -- Runtime GD2 ghi AuditLogs bằng transaction riêng, không log @QR hoặc @Hash.
        THROW;
    END CATCH;
END;
GO
