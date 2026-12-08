# GD3 — Database changes / migration 001

## Quyết định migration

11 bảng GD1 không có danh mục/địa điểm chuẩn hóa. Để đáp ứng GD3 mà không phá schema/ORM/tests đã nghiệm thu, bổ sung 3 bảng và metadata riêng: Categories, Venues, EventCatalogLinks. Không thêm/sửa/xóa cột core, không xóa hoặc tự phân loại dữ liệu cũ. Database tổng cộng 14 bảng, core vẫn 11.

Migration SQL: `database/migrations/001_event_catalogs.sql`; contract: `database/gd3_schema_manifest.json`; ORM: `src/models/catalogs.py`. `--migrate-gd3` kiểm core và phần extension đã tồn tại trước DDL, transaction + schema applock + IF NOT EXISTS, rồi verify đầy đủ. Chạy lại không reset data. Mismatch dừng để review, không tự ALTER/drop. Không chạy migration khi mở GUI.

Không có migration framework/ledger chính thức trước đó. GD3 dùng file/version 001 + manifest verifier, không thay toàn bộ bootstrap sang framework khác. Trước các migration nhiều phiên bản ở GD4, đề xuất Alembic baseline theo core+extension và bảng revision riêng, cần review/backup trước chuyển. Không có down script phá dữ liệu tự động; rollback lỗi khi DDL còn trong transaction, còn rollback phiên bản sau vận hành cần migration được duyệt.

## Quan hệ

```mermaid
erDiagram
    Events ||--o| EventCatalogLinks : classifies
    Categories ||--o{ EventCatalogLinks : groups
    Venues ||--o{ EventCatalogLinks : hosts
```

FK đều NO ACTION; EventId UNIQUE bảo đảm một link/event. EventCatalogLinks có ID ổn định riêng, timestamp và rowversion. Events.Venue giữ snapshot tên, còn venue/address/capacity/category hiện tại đọc qua link. Legacy event không có link vẫn giữ nguyên dữ liệu, không insert placeholder giả.

## Categories

| Cột | SQL Server type | NULL | DEFAULT |
|---|---|---|---|
| CategoryId | BIGINT IDENTITY(1,1) | Không | — |
| Name | NVARCHAR(100) | Không | — |
| Description | NVARCHAR(1000) | Có | — |
| IsActive | BIT | Không | 1 |
| CreatedAt | DATETIME2(3) | Không | SYSUTCDATETIME() |
| UpdatedAt | DATETIME2(3) | Không | SYSUTCDATETIME() |
| RowVersion | ROWVERSION | Không | — |

PK là cột IDENTITY. UpdatedAt do service cập nhật, RowVersion do SQL Server cấp; mọi FK/UNIQUE/CHECK:

- `CONSTRAINT CK_Categories_Name CHECK (LEN(LTRIM(RTRIM(Name))) > 0)`
- `CONSTRAINT UQ_Categories_Name UNIQUE (Name)`

Indexes: PK và UNIQUE indexes.

## Venues

| Cột | SQL Server type | NULL | DEFAULT |
|---|---|---|---|
| VenueId | BIGINT IDENTITY(1,1) | Không | — |
| Name | NVARCHAR(150) | Không | — |
| Address | NVARCHAR(300) | Không | — |
| Capacity | INT | Không | — |
| Description | NVARCHAR(1000) | Có | — |
| IsActive | BIT | Không | 1 |
| CreatedAt | DATETIME2(3) | Không | SYSUTCDATETIME() |
| UpdatedAt | DATETIME2(3) | Không | SYSUTCDATETIME() |
| RowVersion | ROWVERSION | Không | — |

PK là cột IDENTITY. UpdatedAt do service cập nhật, RowVersion do SQL Server cấp; mọi FK/UNIQUE/CHECK:

- `CONSTRAINT CK_Venues_Address CHECK (LEN(LTRIM(RTRIM(Address))) > 0)`
- `CONSTRAINT CK_Venues_Capacity CHECK (Capacity > 0)`
- `CONSTRAINT CK_Venues_Name CHECK (LEN(LTRIM(RTRIM(Name))) > 0)`
- `CONSTRAINT UQ_Venues_Name UNIQUE (Name)`

Indexes: PK và UNIQUE indexes.

## EventCatalogLinks

| Cột | SQL Server type | NULL | DEFAULT |
|---|---|---|---|
| EventCatalogLinkId | BIGINT IDENTITY(1,1) | Không | — |
| EventId | BIGINT | Không | — |
| CategoryId | BIGINT | Không | — |
| VenueId | BIGINT | Không | — |
| CreatedAt | DATETIME2(3) | Không | SYSUTCDATETIME() |
| UpdatedAt | DATETIME2(3) | Không | SYSUTCDATETIME() |
| RowVersion | ROWVERSION | Không | — |

PK là cột IDENTITY. UpdatedAt do service cập nhật, RowVersion do SQL Server cấp; mọi FK/UNIQUE/CHECK:

- `CONSTRAINT FK_EventCatalogLinks_Category FOREIGN KEY (CategoryId) REFERENCES dbo.Categories(CategoryId)`
- `CONSTRAINT FK_EventCatalogLinks_Event FOREIGN KEY (EventId) REFERENCES dbo.Events(EventId)`
- `CONSTRAINT FK_EventCatalogLinks_Venue FOREIGN KEY (VenueId) REFERENCES dbo.Venues(VenueId)`
- `CONSTRAINT UQ_EventCatalogLinks_Event UNIQUE (EventId)`

Indexes: IX_EventCatalogLinks_Category (CategoryId, EventId); IX_EventCatalogLinks_Venue (VenueId, EventId).

## Kiểm chứng

Đã chạy migration lặp lại và verify core11+extension3 trên SQL Server 2022 Docker. SQL tests kiểm unique/FK/referenced DELETE (chỉ fixture disposable và rollback), service soft-deactivate, rollback khi lỗi, quota và concurrency. Không DROP database/volume/user data. Backup/restore production và revision-framework adoption chưa chạy trong GD3.
