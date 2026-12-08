USE EventTicketManagementDB;
GO
SET XACT_ABORT ON;
BEGIN TRY
BEGIN TRANSACTION;
DECLARE @lock INT; EXEC @lock=sys.sp_getapplock @Resource=N'ETM_GD3_SCHEMA_001', @LockMode='Exclusive', @LockOwner='Transaction', @LockTimeout=10000;
IF @lock < 0 THROW 51300, 'GD3_MIGRATION_BUSY', 1;
IF OBJECT_ID(N'dbo.Categories',N'U') IS NULL
BEGIN
CREATE TABLE dbo.Categories (
    CategoryId BIGINT IDENTITY(1,1) NOT NULL,
    Name NVARCHAR(100) NOT NULL,
    Description NVARCHAR(1000) NULL,
    IsActive BIT NOT NULL CONSTRAINT DF_Categories_IsActive DEFAULT (1),
    CreatedAt DATETIME2(3) NOT NULL CONSTRAINT DF_Categories_CreatedAt DEFAULT (SYSUTCDATETIME()),
    UpdatedAt DATETIME2(3) NOT NULL CONSTRAINT DF_Categories_UpdatedAt DEFAULT (SYSUTCDATETIME()),
    RowVersion ROWVERSION NOT NULL,
    CONSTRAINT PK_Categories PRIMARY KEY (CategoryId),
    CONSTRAINT CK_Categories_Name CHECK (LEN(LTRIM(RTRIM(Name))) > 0),
    CONSTRAINT UQ_Categories_Name UNIQUE (Name)
);
END;
IF OBJECT_ID(N'dbo.Venues',N'U') IS NULL
BEGIN
CREATE TABLE dbo.Venues (
    VenueId BIGINT IDENTITY(1,1) NOT NULL,
    Name NVARCHAR(150) NOT NULL,
    Address NVARCHAR(300) NOT NULL,
    Capacity INT NOT NULL,
    Description NVARCHAR(1000) NULL,
    IsActive BIT NOT NULL CONSTRAINT DF_Venues_IsActive DEFAULT (1),
    CreatedAt DATETIME2(3) NOT NULL CONSTRAINT DF_Venues_CreatedAt DEFAULT (SYSUTCDATETIME()),
    UpdatedAt DATETIME2(3) NOT NULL CONSTRAINT DF_Venues_UpdatedAt DEFAULT (SYSUTCDATETIME()),
    RowVersion ROWVERSION NOT NULL,
    CONSTRAINT PK_Venues PRIMARY KEY (VenueId),
    CONSTRAINT CK_Venues_Address CHECK (LEN(LTRIM(RTRIM(Address))) > 0),
    CONSTRAINT CK_Venues_Capacity CHECK (Capacity > 0),
    CONSTRAINT CK_Venues_Name CHECK (LEN(LTRIM(RTRIM(Name))) > 0),
    CONSTRAINT UQ_Venues_Name UNIQUE (Name)
);
END;
IF OBJECT_ID(N'dbo.EventCatalogLinks',N'U') IS NULL
BEGIN
CREATE TABLE dbo.EventCatalogLinks (
    EventCatalogLinkId BIGINT IDENTITY(1,1) NOT NULL,
    EventId BIGINT NOT NULL,
    CategoryId BIGINT NOT NULL,
    VenueId BIGINT NOT NULL,
    CreatedAt DATETIME2(3) NOT NULL CONSTRAINT DF_EventCatalogLinks_CreatedAt DEFAULT (SYSUTCDATETIME()),
    UpdatedAt DATETIME2(3) NOT NULL CONSTRAINT DF_EventCatalogLinks_UpdatedAt DEFAULT (SYSUTCDATETIME()),
    RowVersion ROWVERSION NOT NULL,
    CONSTRAINT PK_EventCatalogLinks PRIMARY KEY (EventCatalogLinkId),
    CONSTRAINT FK_EventCatalogLinks_Category FOREIGN KEY (CategoryId) REFERENCES dbo.Categories(CategoryId),
    CONSTRAINT FK_EventCatalogLinks_Event FOREIGN KEY (EventId) REFERENCES dbo.Events(EventId),
    CONSTRAINT FK_EventCatalogLinks_Venue FOREIGN KEY (VenueId) REFERENCES dbo.Venues(VenueId),
    CONSTRAINT UQ_EventCatalogLinks_Event UNIQUE (EventId)
);
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID(N'dbo.EventCatalogLinks') AND name=N'IX_EventCatalogLinks_Category') CREATE INDEX IX_EventCatalogLinks_Category ON dbo.EventCatalogLinks (CategoryId, EventId);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID(N'dbo.EventCatalogLinks') AND name=N'IX_EventCatalogLinks_Venue') CREATE INDEX IX_EventCatalogLinks_Venue ON dbo.EventCatalogLinks (VenueId, EventId);
COMMIT TRANSACTION;
END TRY
BEGIN CATCH
IF @@TRANCOUNT>0 ROLLBACK TRANSACTION;
THROW;
END CATCH;
GO
