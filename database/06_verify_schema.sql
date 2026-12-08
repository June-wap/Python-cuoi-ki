USE EventTicketManagementDB;
GO
SET NOCOUNT ON;
-- Chỉ đọc; mỗi resultset có Violation phải trống. THROW giúp sqlcmd -b thất bại.
IF (SELECT COUNT(*) FROM sys.tables WHERE schema_id=SCHEMA_ID(N'dbo') AND name IN
    (N'Users',N'Events',N'EventOrganizers',N'TicketTypes',N'Registrations',N'RegistrationDetails',
     N'Tickets',N'Payments',N'CheckIns',N'RegistrationStatusHistory',N'AuditLogs'))<>11
    THROW 51200, 'EXPECTED_11_TABLES', 1;
IF EXISTS (SELECT 1 FROM sys.foreign_keys WHERE schema_id=SCHEMA_ID(N'dbo') AND (is_disabled=1 OR is_not_trusted=1))
    THROW 51201, 'FK_DISABLED_OR_UNTRUSTED', 1;
IF EXISTS (SELECT 1 FROM sys.check_constraints WHERE schema_id=SCHEMA_ID(N'dbo') AND (is_disabled=1 OR is_not_trusted=1))
    THROW 51202, 'CHECK_DISABLED_OR_UNTRUSTED', 1;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID(N'dbo.Payments')
    AND name=N'UX_Payments_OnePaid' AND is_unique=1 AND has_filter=1 AND is_disabled=0)
    THROW 51203, 'MISSING_PAID_FILTERED_UNIQUE_INDEX', 1;
-- Bao gồm FK/PK/UNIQUE/CHECK và DEFAULT cho đối chiếu dictionary bằng SSMS.
SELECT t.name AS TableName,c.name AS ColumnName,ty.name AS DataType,c.max_length,c.precision,c.scale,c.is_nullable,dc.definition AS DefaultDefinition
FROM sys.tables t JOIN sys.columns c ON c.object_id=t.object_id
JOIN sys.types ty ON ty.user_type_id=c.user_type_id
LEFT JOIN sys.default_constraints dc ON dc.object_id=c.default_object_id
WHERE t.schema_id=SCHEMA_ID(N'dbo') ORDER BY t.name,c.column_id;
SELECT OBJECT_NAME(parent_object_id) AS TableName,name,type_desc FROM sys.objects
WHERE type IN ('PK','F','UQ','C','D') AND schema_id=SCHEMA_ID(N'dbo') ORDER BY TableName,type_desc;

DECLARE @Violations TABLE (RuleCode NVARCHAR(50),EntityId BIGINT);
INSERT @Violations
SELECT N'EVENT_OVER_CAPACITY',e.EventId FROM dbo.Events e
JOIN dbo.Registrations r ON r.EventId=e.EventId AND r.Status IN (N'Pending',N'Confirmed')
JOIN dbo.RegistrationDetails d ON d.RegistrationId=r.RegistrationId
GROUP BY e.EventId,e.Capacity HAVING SUM(CONVERT(BIGINT,d.Quantity))>e.Capacity;
INSERT @Violations
SELECT N'TYPE_OVER_QUOTA',tt.TicketTypeId FROM dbo.TicketTypes tt
JOIN dbo.RegistrationDetails d ON d.TicketTypeId=tt.TicketTypeId
JOIN dbo.Registrations r ON r.RegistrationId=d.RegistrationId AND r.Status IN (N'Pending',N'Confirmed')
GROUP BY tt.TicketTypeId,tt.Quota HAVING SUM(CONVERT(BIGINT,d.Quantity))>tt.Quota;
INSERT @Violations
SELECT N'TOTAL_MISMATCH_OR_EMPTY',r.RegistrationId FROM dbo.Registrations r
LEFT JOIN dbo.RegistrationDetails d ON d.RegistrationId=r.RegistrationId
GROUP BY r.RegistrationId,r.TotalAmount HAVING COUNT(d.RegistrationDetailId)=0
 OR COALESCE(SUM(CONVERT(DECIMAL(28,2),d.Quantity*d.UnitPrice)),0)<>r.TotalAmount;
INSERT @Violations
SELECT N'CONFIRMED_NOT_PAID',r.RegistrationId FROM dbo.Registrations r
WHERE r.Status=N'Confirmed' AND r.TotalAmount>0 AND NOT EXISTS
 (SELECT 1 FROM dbo.Payments p WHERE p.RegistrationId=r.RegistrationId AND p.Status=N'Paid' AND p.Amount=r.TotalAmount);
INSERT @Violations
SELECT N'CONFIRMED_ISSUE_INCOMPLETE',d.RegistrationDetailId FROM dbo.RegistrationDetails d
JOIN dbo.Registrations r ON r.RegistrationId=d.RegistrationId AND r.Status=N'Confirmed'
LEFT JOIN dbo.Tickets t ON t.RegistrationDetailId=d.RegistrationDetailId
GROUP BY d.RegistrationDetailId,d.Quantity HAVING COUNT(t.TicketId)<>d.Quantity;
INSERT @Violations
SELECT N'LIVE_TICKET_NOT_CONFIRMED',t.TicketId FROM dbo.Tickets t
JOIN dbo.RegistrationDetails d ON d.RegistrationDetailId=t.RegistrationDetailId
JOIN dbo.Registrations r ON r.RegistrationId=d.RegistrationId
WHERE t.Status IN (N'Active',N'Used') AND r.Status<>N'Confirmed';
INSERT @Violations
SELECT N'CHECKIN_NOT_USED',ci.CheckInId FROM dbo.CheckIns ci JOIN dbo.Tickets t ON t.TicketId=ci.TicketId
WHERE t.Status<>N'Used';
INSERT @Violations
SELECT N'USED_NO_CHECKIN',t.TicketId FROM dbo.Tickets t
WHERE t.Status=N'Used' AND NOT EXISTS (SELECT 1 FROM dbo.CheckIns ci WHERE ci.TicketId=t.TicketId);
INSERT @Violations
SELECT N'QUOTA_SUM_EXCEEDS_CAPACITY',e.EventId FROM dbo.Events e JOIN dbo.TicketTypes tt ON tt.EventId=e.EventId
GROUP BY e.EventId,e.Capacity HAVING SUM(CONVERT(BIGINT,tt.Quota))>e.Capacity;
INSERT @Violations
SELECT N'TYPE_WINDOW_OUTSIDE_EVENT',tt.TicketTypeId FROM dbo.TicketTypes tt JOIN dbo.Events e ON e.EventId=tt.EventId
WHERE tt.SalesOpensAt<e.RegistrationOpensAt OR tt.SalesClosesAt>e.RegistrationClosesAt;
INSERT @Violations
SELECT N'PAID_NOT_CONFIRMED',p.PaymentId FROM dbo.Payments p JOIN dbo.Registrations r ON r.RegistrationId=p.RegistrationId
WHERE p.Status=N'Paid' AND (r.Status<>N'Confirmed' OR p.Amount<>r.TotalAmount);
INSERT @Violations
SELECT N'CONFIRMED_TICKET_CANCELLED',t.TicketId FROM dbo.Tickets t
JOIN dbo.RegistrationDetails d ON d.RegistrationDetailId=t.RegistrationDetailId
JOIN dbo.Registrations r ON r.RegistrationId=d.RegistrationId
WHERE r.Status=N'Confirmed' AND t.Status=N'Cancelled';
INSERT @Violations
SELECT N'TERMINAL_PAYMENT_PENDING',p.PaymentId FROM dbo.Payments p JOIN dbo.Registrations r ON r.RegistrationId=p.RegistrationId
WHERE r.Status IN (N'Expired',N'Cancelled') AND p.Status=N'Pending';
INSERT @Violations
SELECT N'REFUNDED_NOT_CANCELLED',p.PaymentId FROM dbo.Payments p JOIN dbo.Registrations r ON r.RegistrationId=p.RegistrationId
WHERE p.Status=N'Refunded' AND r.Status<>N'Cancelled';
SELECT RuleCode AS Violation,EntityId FROM @Violations ORDER BY RuleCode,EntityId;
IF EXISTS (SELECT 1 FROM @Violations) THROW 51204, 'BUSINESS_INVARIANTS_FAILED', 1;

SELECT N'Bootstrap demo counts (expected 3 locked users, 1 Draft event, 2 types on fresh DB)' AS Note;
SELECT Email,Role,IsActive FROM dbo.Users WHERE Email IN
 (N'admin@example.invalid',N'organizer@example.invalid',N'participant@example.invalid');
SELECT e.EventCode,e.Status,COUNT(tt.TicketTypeId) AS TypeCount FROM dbo.Events e
LEFT JOIN dbo.TicketTypes tt ON tt.EventId=e.EventId WHERE e.EventCode=N'DEMO-GD1' GROUP BY e.EventCode,e.Status;
SELECT N'Catalog and business invariant checks completed. Review all resultsets; not a concurrency test.' AS Result;
GO
