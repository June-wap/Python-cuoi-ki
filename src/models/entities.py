"""ORM GD2 — map đúng manifest/DDL GD1; không dùng create_all trong ứng dụng."""
from sqlalchemy import Column, BigInteger, Integer, Identity, FetchedValue, UniqueConstraint, ForeignKeyConstraint, CheckConstraint, Index, MetaData, text
from sqlalchemy.dialects.mssql import NVARCHAR, DATETIME2, DECIMAL, BIT, ROWVERSION, BINARY, UNIQUEIDENTIFIER
from sqlalchemy.orm import DeclarativeBase, relationship

class Base(DeclarativeBase):
    metadata = MetaData(naming_convention={"pk": "PK_%(table_name)s"})

class User(Base):
    __tablename__ = "Users"
    UserId = Column(BigInteger, Identity(start=1, increment=1), primary_key=True, nullable=False)
    CreatedAt = Column(DATETIME2(precision=3), nullable=False, server_default=text('SYSUTCDATETIME()'))
    UpdatedAt = Column(DATETIME2(precision=3), nullable=False, server_default=text('SYSUTCDATETIME()'))
    RowVersion = Column(ROWVERSION, nullable=False, server_default=FetchedValue(), server_onupdate=FetchedValue())
    Email = Column(NVARCHAR(254), nullable=False)
    DisplayName = Column(NVARCHAR(150), nullable=False)
    PasswordHash = Column(NVARCHAR(512), nullable=True)
    Role = Column(NVARCHAR(20), nullable=False, server_default=text("N'PARTICIPANT'"))
    IsActive = Column(BIT, nullable=False, server_default=text('0'))
    __table_args__ = (
        UniqueConstraint('Email', name='UQ_Users_Email'),
        CheckConstraint("Role IN (N'ADMINISTRATOR', N'ORGANIZER', N'PARTICIPANT')", name='CK_Users_Role'),
        CheckConstraint('IsActive = 0 OR PasswordHash IS NOT NULL', name='CK_Users_ActivePassword'),
        CheckConstraint('LEN(LTRIM(RTRIM(DisplayName))) > 0', name='CK_Users_Name'),
        {"schema": "dbo"},
    )
    __mapper_args__ = {"version_id_col": RowVersion, "version_id_generator": False}

class Event(Base):
    __tablename__ = "Events"
    EventId = Column(BigInteger, Identity(start=1, increment=1), primary_key=True, nullable=False)
    CreatedAt = Column(DATETIME2(precision=3), nullable=False, server_default=text('SYSUTCDATETIME()'))
    UpdatedAt = Column(DATETIME2(precision=3), nullable=False, server_default=text('SYSUTCDATETIME()'))
    RowVersion = Column(ROWVERSION, nullable=False, server_default=FetchedValue(), server_onupdate=FetchedValue())
    EventCode = Column(NVARCHAR(40), nullable=False)
    Title = Column(NVARCHAR(200), nullable=False)
    Description = Column(NVARCHAR(None), nullable=True)
    Venue = Column(NVARCHAR(300), nullable=False)
    OrganizerName = Column(NVARCHAR(200), nullable=False)
    OwnerId = Column(BigInteger, nullable=False)
    StartsAt = Column(DATETIME2(precision=3), nullable=False)
    EndsAt = Column(DATETIME2(precision=3), nullable=False)
    RegistrationOpensAt = Column(DATETIME2(precision=3), nullable=False)
    RegistrationClosesAt = Column(DATETIME2(precision=3), nullable=False)
    Capacity = Column(Integer, nullable=False)
    Status = Column(NVARCHAR(20), nullable=False, server_default=text("N'Draft'"))
    __table_args__ = (
        UniqueConstraint('EventCode', name='UQ_Events_Code'),
        ForeignKeyConstraint(['OwnerId'], ['dbo.Users.UserId'], name='FK_Events_Owner'),
        CheckConstraint('Capacity > 0', name='CK_Events_Capacity'),
        CheckConstraint('EndsAt > StartsAt AND RegistrationOpensAt < RegistrationClosesAt AND RegistrationClosesAt <= StartsAt', name='CK_Events_Time'),
        CheckConstraint("Status IN (N'Draft',N'Published',N'Closed',N'Completed',N'Cancelled')", name='CK_Events_Status'),
        Index('IX_Events_Status_Start', 'Status', 'StartsAt'),
        Index('IX_Events_Owner', 'OwnerId'),
        {"schema": "dbo"},
    )
    __mapper_args__ = {"version_id_col": RowVersion, "version_id_generator": False}

class EventOrganizer(Base):
    __tablename__ = "EventOrganizers"
    EventOrganizerId = Column(BigInteger, Identity(start=1, increment=1), primary_key=True, nullable=False)
    CreatedAt = Column(DATETIME2(precision=3), nullable=False, server_default=text('SYSUTCDATETIME()'))
    UpdatedAt = Column(DATETIME2(precision=3), nullable=False, server_default=text('SYSUTCDATETIME()'))
    RowVersion = Column(ROWVERSION, nullable=False, server_default=FetchedValue(), server_onupdate=FetchedValue())
    EventId = Column(BigInteger, nullable=False)
    UserId = Column(BigInteger, nullable=False)
    __table_args__ = (
        UniqueConstraint('EventId', 'UserId', name='UQ_EventOrganizers_Pair'),
        ForeignKeyConstraint(['EventId'], ['dbo.Events.EventId'], name='FK_EventOrganizers_Event'),
        ForeignKeyConstraint(['UserId'], ['dbo.Users.UserId'], name='FK_EventOrganizers_User'),
        Index('IX_EventOrganizers_User', 'UserId', 'EventId'),
        {"schema": "dbo"},
    )
    __mapper_args__ = {"version_id_col": RowVersion, "version_id_generator": False}

class TicketType(Base):
    __tablename__ = "TicketTypes"
    TicketTypeId = Column(BigInteger, Identity(start=1, increment=1), primary_key=True, nullable=False)
    CreatedAt = Column(DATETIME2(precision=3), nullable=False, server_default=text('SYSUTCDATETIME()'))
    UpdatedAt = Column(DATETIME2(precision=3), nullable=False, server_default=text('SYSUTCDATETIME()'))
    RowVersion = Column(ROWVERSION, nullable=False, server_default=FetchedValue(), server_onupdate=FetchedValue())
    EventId = Column(BigInteger, nullable=False)
    Name = Column(NVARCHAR(100), nullable=False)
    Price = Column(DECIMAL(18,2), nullable=False, server_default=text('0'))
    Quota = Column(Integer, nullable=False)
    SalesOpensAt = Column(DATETIME2(precision=3), nullable=False)
    SalesClosesAt = Column(DATETIME2(precision=3), nullable=False)
    IsActive = Column(BIT, nullable=False, server_default=text('1'))
    __table_args__ = (
        ForeignKeyConstraint(['EventId'], ['dbo.Events.EventId'], name='FK_TicketTypes_Event'),
        UniqueConstraint('TicketTypeId', 'EventId', name='UQ_TicketTypes_EventId'),
        UniqueConstraint('EventId', 'Name', name='UQ_TicketTypes_Name'),
        CheckConstraint('Quota > 0', name='CK_TicketTypes_Quota'),
        CheckConstraint('Price >= 0', name='CK_TicketTypes_Price'),
        CheckConstraint('SalesOpensAt < SalesClosesAt', name='CK_TicketTypes_Sales'),
        {"schema": "dbo"},
    )
    __mapper_args__ = {"version_id_col": RowVersion, "version_id_generator": False}

class Registration(Base):
    __tablename__ = "Registrations"
    RegistrationId = Column(BigInteger, Identity(start=1, increment=1), primary_key=True, nullable=False)
    CreatedAt = Column(DATETIME2(precision=3), nullable=False, server_default=text('SYSUTCDATETIME()'))
    UpdatedAt = Column(DATETIME2(precision=3), nullable=False, server_default=text('SYSUTCDATETIME()'))
    RowVersion = Column(ROWVERSION, nullable=False, server_default=FetchedValue(), server_onupdate=FetchedValue())
    RegistrationCode = Column(UNIQUEIDENTIFIER(as_uuid=True), nullable=False, server_default=text('NEWID()'))
    RequestKey = Column(UNIQUEIDENTIFIER(as_uuid=True), nullable=False)
    UserId = Column(BigInteger, nullable=False)
    EventId = Column(BigInteger, nullable=False)
    Status = Column(NVARCHAR(20), nullable=False, server_default=text("N'Pending'"))
    TotalAmount = Column(DECIMAL(18,2), nullable=False)
    ExpiresAt = Column(DATETIME2(precision=3), nullable=False)
    ConfirmedAt = Column(DATETIME2(precision=3), nullable=True)
    __table_args__ = (
        UniqueConstraint('RegistrationCode', name='UQ_Registrations_Code'),
        UniqueConstraint('UserId', 'RequestKey', name='UQ_Registrations_Request'),
        UniqueConstraint('RegistrationId', 'EventId', name='UQ_Registrations_Event'),
        ForeignKeyConstraint(['UserId'], ['dbo.Users.UserId'], name='FK_Registrations_User'),
        ForeignKeyConstraint(['EventId'], ['dbo.Events.EventId'], name='FK_Registrations_Event'),
        CheckConstraint("Status IN (N'Pending',N'Confirmed',N'Cancelled',N'Expired')", name='CK_Registrations_Status'),
        CheckConstraint('TotalAmount >= 0', name='CK_Registrations_Total'),
        CheckConstraint('ExpiresAt > CreatedAt', name='CK_Registrations_Expiry'),
        CheckConstraint("Status <> N'Confirmed' OR ConfirmedAt IS NOT NULL", name='CK_Registrations_Confirmation'),
        Index('IX_Registrations_Inventory', 'EventId', 'Status', 'ExpiresAt'),
        Index('IX_Registrations_User', 'UserId', 'CreatedAt'),
        {"schema": "dbo"},
    )
    __mapper_args__ = {"version_id_col": RowVersion, "version_id_generator": False}

class RegistrationDetail(Base):
    __tablename__ = "RegistrationDetails"
    RegistrationDetailId = Column(BigInteger, Identity(start=1, increment=1), primary_key=True, nullable=False)
    CreatedAt = Column(DATETIME2(precision=3), nullable=False, server_default=text('SYSUTCDATETIME()'))
    UpdatedAt = Column(DATETIME2(precision=3), nullable=False, server_default=text('SYSUTCDATETIME()'))
    RowVersion = Column(ROWVERSION, nullable=False, server_default=FetchedValue(), server_onupdate=FetchedValue())
    RegistrationId = Column(BigInteger, nullable=False)
    EventId = Column(BigInteger, nullable=False)
    TicketTypeId = Column(BigInteger, nullable=False)
    Quantity = Column(Integer, nullable=False)
    UnitPrice = Column(DECIMAL(18,2), nullable=False)
    __table_args__ = (
        ForeignKeyConstraint(['RegistrationId', 'EventId'], ['dbo.Registrations.RegistrationId', 'dbo.Registrations.EventId'], name='FK_RegistrationDetails_Registration'),
        ForeignKeyConstraint(['TicketTypeId', 'EventId'], ['dbo.TicketTypes.TicketTypeId', 'dbo.TicketTypes.EventId'], name='FK_RegistrationDetails_Type'),
        UniqueConstraint('RegistrationId', 'TicketTypeId', name='UQ_RegistrationDetails_Type'),
        UniqueConstraint('RegistrationDetailId', 'EventId', 'TicketTypeId', 'Quantity', name='UQ_RegistrationDetails_IssueBound'),
        CheckConstraint('Quantity BETWEEN 1 AND 100', name='CK_RegistrationDetails_Quantity'),
        CheckConstraint('UnitPrice >= 0', name='CK_RegistrationDetails_Price'),
        Index('IX_RegistrationDetails_Type', 'TicketTypeId', 'RegistrationId'),
        {"schema": "dbo"},
    )
    __mapper_args__ = {"version_id_col": RowVersion, "version_id_generator": False}

class Ticket(Base):
    __tablename__ = "Tickets"
    TicketId = Column(BigInteger, Identity(start=1, increment=1), primary_key=True, nullable=False)
    CreatedAt = Column(DATETIME2(precision=3), nullable=False, server_default=text('SYSUTCDATETIME()'))
    UpdatedAt = Column(DATETIME2(precision=3), nullable=False, server_default=text('SYSUTCDATETIME()'))
    RowVersion = Column(ROWVERSION, nullable=False, server_default=FetchedValue(), server_onupdate=FetchedValue())
    RegistrationDetailId = Column(BigInteger, nullable=False)
    EventId = Column(BigInteger, nullable=False)
    TicketTypeId = Column(BigInteger, nullable=False)
    DetailQuantity = Column(Integer, nullable=False)
    Ordinal = Column(Integer, nullable=False)
    TicketCode = Column(UNIQUEIDENTIFIER(as_uuid=True), nullable=False, server_default=text('NEWID()'))
    QRTokenHash = Column(BINARY(32), nullable=False)
    Status = Column(NVARCHAR(20), nullable=False, server_default=text("N'Active'"))
    IssuedAt = Column(DATETIME2(precision=3), nullable=False, server_default=text('SYSUTCDATETIME()'))
    __table_args__ = (
        ForeignKeyConstraint(['RegistrationDetailId', 'EventId', 'TicketTypeId', 'DetailQuantity'], ['dbo.RegistrationDetails.RegistrationDetailId', 'dbo.RegistrationDetails.EventId', 'dbo.RegistrationDetails.TicketTypeId', 'dbo.RegistrationDetails.Quantity'], name='FK_Tickets_Detail'),
        UniqueConstraint('TicketCode', name='UQ_Tickets_Code'),
        UniqueConstraint('QRTokenHash', name='UQ_Tickets_QRHash'),
        UniqueConstraint('RegistrationDetailId', 'Ordinal', name='UQ_Tickets_Slot'),
        UniqueConstraint('TicketId', 'EventId', name='UQ_Tickets_Event'),
        CheckConstraint('Ordinal >= 1 AND Ordinal <= DetailQuantity', name='CK_Tickets_Ordinal'),
        CheckConstraint("Status IN (N'Active',N'Used',N'Cancelled')", name='CK_Tickets_Status'),
        Index('IX_Tickets_Event_Status', 'EventId', 'Status'),
        {"schema": "dbo"},
    )
    __mapper_args__ = {"version_id_col": RowVersion, "version_id_generator": False}

class Payment(Base):
    __tablename__ = "Payments"
    PaymentId = Column(BigInteger, Identity(start=1, increment=1), primary_key=True, nullable=False)
    CreatedAt = Column(DATETIME2(precision=3), nullable=False, server_default=text('SYSUTCDATETIME()'))
    UpdatedAt = Column(DATETIME2(precision=3), nullable=False, server_default=text('SYSUTCDATETIME()'))
    RowVersion = Column(ROWVERSION, nullable=False, server_default=FetchedValue(), server_onupdate=FetchedValue())
    RegistrationId = Column(BigInteger, nullable=False)
    AttemptKey = Column(UNIQUEIDENTIFIER(as_uuid=True), nullable=False)
    Amount = Column(DECIMAL(18,2), nullable=False)
    Currency = Column(NVARCHAR(3), nullable=False, server_default=text("N'VND'"))
    Status = Column(NVARCHAR(20), nullable=False, server_default=text("N'Pending'"))
    Method = Column(NVARCHAR(20), nullable=False, server_default=text("N'Manual'"))
    Reference = Column(NVARCHAR(100), nullable=True)
    ConfirmedBy = Column(BigInteger, nullable=True)
    PaidAt = Column(DATETIME2(precision=3), nullable=True)
    RefundedAt = Column(DATETIME2(precision=3), nullable=True)
    __table_args__ = (
        ForeignKeyConstraint(['RegistrationId'], ['dbo.Registrations.RegistrationId'], name='FK_Payments_Registration'),
        ForeignKeyConstraint(['ConfirmedBy'], ['dbo.Users.UserId'], name='FK_Payments_Confirmer'),
        UniqueConstraint('AttemptKey', name='UQ_Payments_Attempt'),
        CheckConstraint('Amount > 0', name='CK_Payments_Amount'),
        CheckConstraint("Currency = N'VND'", name='CK_Payments_Currency'),
        CheckConstraint("Method IN (N'Manual', N'BankTransfer')", name='CK_Payments_Method'),
        CheckConstraint("Status IN (N'Pending',N'Paid',N'Failed',N'Refunded')", name='CK_Payments_Status'),
        CheckConstraint("Status NOT IN (N'Paid',N'Refunded') OR (PaidAt IS NOT NULL AND ConfirmedBy IS NOT NULL)", name='CK_Payments_Paid'),
        CheckConstraint("(Status = N'Refunded' AND RefundedAt IS NOT NULL AND RefundedAt >= PaidAt) OR (Status <> N'Refunded' AND RefundedAt IS NULL)", name='CK_Payments_Refund'),
        Index('UX_Payments_OnePaid', 'RegistrationId', unique=True, mssql_where=text("Status = N'Paid'")),
        Index('IX_Payments_Registration_Status', 'RegistrationId', 'Status'),
        {"schema": "dbo"},
    )
    __mapper_args__ = {"version_id_col": RowVersion, "version_id_generator": False}

class CheckIn(Base):
    __tablename__ = "CheckIns"
    CheckInId = Column(BigInteger, Identity(start=1, increment=1), primary_key=True, nullable=False)
    CreatedAt = Column(DATETIME2(precision=3), nullable=False, server_default=text('SYSUTCDATETIME()'))
    UpdatedAt = Column(DATETIME2(precision=3), nullable=False, server_default=text('SYSUTCDATETIME()'))
    RowVersion = Column(ROWVERSION, nullable=False, server_default=FetchedValue(), server_onupdate=FetchedValue())
    TicketId = Column(BigInteger, nullable=False)
    EventId = Column(BigInteger, nullable=False)
    CheckedInBy = Column(BigInteger, nullable=False)
    CheckedInAt = Column(DATETIME2(precision=3), nullable=False, server_default=text('SYSUTCDATETIME()'))
    DeviceName = Column(NVARCHAR(100), nullable=True)
    __table_args__ = (
        UniqueConstraint('TicketId', name='UQ_CheckIns_Ticket'),
        ForeignKeyConstraint(['TicketId', 'EventId'], ['dbo.Tickets.TicketId', 'dbo.Tickets.EventId'], name='FK_CheckIns_TicketEvent'),
        ForeignKeyConstraint(['CheckedInBy'], ['dbo.Users.UserId'], name='FK_CheckIns_User'),
        Index('IX_CheckIns_Event_Time', 'EventId', 'CheckedInAt'),
        {"schema": "dbo"},
    )
    __mapper_args__ = {"version_id_col": RowVersion, "version_id_generator": False}

class RegistrationStatusHistory(Base):
    __tablename__ = "RegistrationStatusHistory"
    HistoryId = Column(BigInteger, Identity(start=1, increment=1), primary_key=True, nullable=False)
    CreatedAt = Column(DATETIME2(precision=3), nullable=False, server_default=text('SYSUTCDATETIME()'))
    UpdatedAt = Column(DATETIME2(precision=3), nullable=False, server_default=text('SYSUTCDATETIME()'))
    RowVersion = Column(ROWVERSION, nullable=False, server_default=FetchedValue(), server_onupdate=FetchedValue())
    RegistrationId = Column(BigInteger, nullable=False)
    FromStatus = Column(NVARCHAR(20), nullable=True)
    ToStatus = Column(NVARCHAR(20), nullable=False)
    ChangedBy = Column(BigInteger, nullable=True)
    Reason = Column(NVARCHAR(300), nullable=False)
    __table_args__ = (
        ForeignKeyConstraint(['RegistrationId'], ['dbo.Registrations.RegistrationId'], name='FK_History_Registration'),
        ForeignKeyConstraint(['ChangedBy'], ['dbo.Users.UserId'], name='FK_History_User'),
        CheckConstraint("FromStatus IS NULL OR FromStatus IN (N'Pending',N'Confirmed',N'Cancelled',N'Expired')", name='CK_History_From'),
        CheckConstraint("ToStatus IN (N'Pending',N'Confirmed',N'Cancelled',N'Expired')", name='CK_History_To'),
        Index('IX_History_Registration', 'RegistrationId', 'CreatedAt'),
        {"schema": "dbo"},
    )
    __mapper_args__ = {"version_id_col": RowVersion, "version_id_generator": False}

class AuditLog(Base):
    __tablename__ = "AuditLogs"
    AuditLogId = Column(BigInteger, Identity(start=1, increment=1), primary_key=True, nullable=False)
    CreatedAt = Column(DATETIME2(precision=3), nullable=False, server_default=text('SYSUTCDATETIME()'))
    UpdatedAt = Column(DATETIME2(precision=3), nullable=False, server_default=text('SYSUTCDATETIME()'))
    RowVersion = Column(ROWVERSION, nullable=False, server_default=FetchedValue(), server_onupdate=FetchedValue())
    ActorId = Column(BigInteger, nullable=True)
    EventId = Column(BigInteger, nullable=True)
    Action = Column(NVARCHAR(80), nullable=False)
    Outcome = Column(NVARCHAR(20), nullable=False)
    CorrelationId = Column(UNIQUEIDENTIFIER(as_uuid=True), nullable=False, server_default=text('NEWID()'))
    EntityId = Column(BigInteger, nullable=True)
    ReasonCode = Column(NVARCHAR(60), nullable=False)
    __table_args__ = (
        ForeignKeyConstraint(['ActorId'], ['dbo.Users.UserId'], name='FK_AuditLogs_Actor'),
        ForeignKeyConstraint(['EventId'], ['dbo.Events.EventId'], name='FK_AuditLogs_Event'),
        CheckConstraint("Outcome IN (N'Success',N'Rejected',N'Failure')", name='CK_AuditLogs_Outcome'),
        Index('IX_AuditLogs_Correlation', 'CorrelationId'),
        Index('IX_AuditLogs_Event_Time', 'EventId', 'CreatedAt'),
        {"schema": "dbo"},
    )
    __mapper_args__ = {"version_id_col": RowVersion, "version_id_generator": False}

User.registrations = relationship(Registration, viewonly=True)
Event.ticket_types = relationship(TicketType, viewonly=True)
Event.organizers = relationship(EventOrganizer, viewonly=True)
Registration.details = relationship(RegistrationDetail, viewonly=True)
Registration.payments = relationship(Payment, viewonly=True)
Registration.history = relationship(RegistrationStatusHistory, viewonly=True)
RegistrationDetail.tickets = relationship(Ticket, viewonly=True)
Ticket.check_in = relationship(CheckIn, uselist=False, viewonly=True)
