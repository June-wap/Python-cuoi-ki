"""Chỉ sinh extension manifest/DDL, không chạm core SQL GD1 hay database."""
import json
from pathlib import Path
from src.models.catalogs import CatalogBase
from sqlalchemy.dialects import mssql
from sqlalchemy import CheckConstraint,ForeignKeyConstraint,UniqueConstraint

root = Path(__file__).resolve().parents[1]
manifest = {}
for table in CatalogBase.metadata.tables.values():
    pk = list(table.primary_key.columns)[0].name
    # PK trước và stamps sau cùng cũng khớp ORM thứ tự cột.
    columns = []
    for column in table.columns:
        typ = str(column.type.compile(dialect=mssql.dialect()))
        if typ=="INTEGER": typ="INT"
        if column.identity is not None: typ += " IDENTITY(1,1)"
        default = str(column.server_default.arg) if column.server_default is not None and hasattr(column.server_default,"arg") else None
        columns.append([column.name,typ,column.nullable,default,"GD3 extension"])
    constraints = []
    for c in sorted(table.constraints,key=lambda c:str(c.name)):
        if isinstance(c,UniqueConstraint): constraints.append(f"CONSTRAINT {c.name} UNIQUE ({', '.join(col.name for col in c.columns)})")
        elif isinstance(c,CheckConstraint): constraints.append(f"CONSTRAINT {c.name} CHECK ({c.sqltext})")
        elif isinstance(c,ForeignKeyConstraint):
            refs = list(c.elements)
            constraints.append(f"CONSTRAINT {c.name} FOREIGN KEY ({', '.join(e.parent.name for e in refs)}) REFERENCES dbo.{refs[0].column.table.name}({', '.join(e.column.name for e in refs)})")
    indexes = [(i.name,", ".join(c.name for c in i.columns),"") for i in sorted(table.indexes,key=lambda i:i.name)]
    manifest[table.name] = dict(columns=columns,constraints=constraints,indexes=indexes)
sql = ["USE EventTicketManagementDB;", "GO", "SET XACT_ABORT ON;", "BEGIN TRY", "BEGIN TRANSACTION;",
    "DECLARE @lock INT; EXEC @lock=sys.sp_getapplock @Resource=N'ETM_GD3_SCHEMA_001', @LockMode='Exclusive', @LockOwner='Transaction', @LockTimeout=10000;",
    "IF @lock < 0 THROW 51300, 'GD3_MIGRATION_BUSY', 1;"]
for name,t in manifest.items():
    definitions = []
    for n,typ,null,default,_ in t["columns"]:
        definition = f"{n} {typ} {'NULL' if null else 'NOT NULL'}"
        if default: definition += f" CONSTRAINT DF_{name}_{n} DEFAULT ({default})"
        definitions.append(definition)
    pk = next(c[0] for c in t["columns"] if "IDENTITY" in c[1])
    definitions.append(f"CONSTRAINT PK_{name} PRIMARY KEY ({pk})")
    definitions += t["constraints"]
    sql.append(f"IF OBJECT_ID(N'dbo.{name}',N'U') IS NULL\nBEGIN\nCREATE TABLE dbo.{name} (\n    " + ",\n    ".join(definitions)+"\n);\nEND;")
    for idx,cols,_ in t["indexes"]:
        sql.append(f"IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID(N'dbo.{name}') AND name=N'{idx}') CREATE INDEX {idx} ON dbo.{name} ({cols});")
sql += ["COMMIT TRANSACTION;", "END TRY", "BEGIN CATCH", "IF @@TRANCOUNT>0 ROLLBACK TRANSACTION;", "THROW;", "END CATCH;", "GO"]
path = root/"database/migrations/001_event_catalogs.sql"
path.parent.mkdir(exist_ok=True)
path.write_text("\n".join(sql)+"\n",encoding="utf-8")
(root/"database/gd3_schema_manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print("Generated additive GD3 DDL/manifest: 3 extension tables; core unchanged.")
