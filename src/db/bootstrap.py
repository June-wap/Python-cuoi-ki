"""Chạy bootstrap được yêu cầu rõ ràng, kiểm catalog; không DDL khi mở GUI."""
import json
import re
from pathlib import Path
import pyodbc
from sqlalchemy import inspect, text
from sqlalchemy.exc import SQLAlchemyError
from src.config.settings import ROOT
from src.utils.errors import AppError
from src.db.schema_compare import same_check


def split_batches(sql: str):
    batches, current = [], []
    quoted = block_comment = False
    for line in sql.splitlines():
        if not quoted and not block_comment and re.fullmatch(r"\s*GO\s*(?:--.*)?", line, re.I):
            if "\n".join(current).strip():
                batches.append("\n".join(current))
            current = []
            continue
        current.append(line)
        i = 0
        while i < len(line):
            pair = line[i:i+2]
            if block_comment:
                if pair == "*/": block_comment, i = False, i+2
                else: i += 1
            elif quoted:
                if pair == "''": i += 2
                elif line[i] == "'": quoted, i = False, i+1
                else: i += 1
            elif pair == "--": break
            elif pair == "/*": block_comment, i = True, i+2
            elif line[i] == "'": quoted, i = True, i+1
            else: i += 1
    if quoted or block_comment:
        raise AppError("SQL_SCRIPT_INVALID", "Chuỗi/comment SQL chưa đóng")
    if "\n".join(current).strip(): batches.append("\n".join(current))
    return batches


def canonical(value):
    return re.sub(r"[\s\[\]()]", "", str(value or "")).lower()


def catalog_type(name, max_length, precision, scale):
    """Dùng sys.columns thay vì reflection DATETIME2 làm mất scale trong dialect."""
    name = name.upper()
    if name == "TIMESTAMP": return "ROWVERSION"
    if name == "NVARCHAR": return f"NVARCHAR({'MAX' if max_length == -1 else max_length//2})"
    if name in {"BINARY", "VARBINARY"}: return f"{name}({max_length})"
    if name == "DATETIME2": return f"DATETIME2({scale})"
    if name in {"DECIMAL", "NUMERIC"}: return f"DECIMAL({precision},{scale})"
    return name


def verify_schema(engine, manifest=None):
    try:
        return _verify_schema(engine, manifest)
    except SQLAlchemyError:
        raise AppError("DB_VERIFY_FAILED", "Không đọc được SQL Server catalog. Kiểm tra kết nối và quyền metadata.") from None


def _verify_schema(engine, manifest=None):
    if manifest is None:
        manifest = json.loads((ROOT / "database/schema_manifest.json").read_text(encoding="utf-8"))
    inspector, problems = inspect(engine), []
    with engine.connect() as conn:
        catalog_columns = {(r[0],r[1]):r[2:] for r in conn.execute(text("""
            SELECT t.name,c.name,ty.name,c.max_length,c.precision,c.scale,c.collation_name
            FROM sys.tables t JOIN sys.columns c ON c.object_id=t.object_id
            JOIN sys.types ty ON ty.user_type_id=c.user_type_id
            WHERE t.schema_id=SCHEMA_ID('dbo')
        """))}
    for table, spec in manifest.items():
        if not inspector.has_table(table, schema="dbo"):
            problems.append(f"{table}: missing table")
            continue
        actual = {c["name"]: c for c in inspector.get_columns(table, schema="dbo")}
        if set(actual) != {c[0] for c in spec["columns"]}: problems.append(f"{table}: column set")
        for name, sqltype, nullable, default, _ in spec["columns"]:
            if name not in actual: continue
            c = actual[name]
            expected_type = sqltype.replace(" IDENTITY(1,1)", "")
            raw_type = catalog_columns[(table,name)]
            actual_type = catalog_type(*raw_type[:4])
            if canonical(actual_type) != canonical(expected_type): problems.append(f"{table}.{name}: type")
            if sqltype.startswith("NVARCHAR") and raw_type[4] != "Vietnamese_100_CI_AS":
                problems.append(f"{table}.{name}: collation")
            if c["nullable"] != nullable: problems.append(f"{table}.{name}: nullability")
            if canonical(c.get("default")) != canonical(default): problems.append(f"{table}.{name}: default")
            if "IDENTITY" in sqltype and not c.get("identity"): problems.append(f"{table}.{name}: identity")
        pk = inspector.get_pk_constraint(table, schema="dbo")
        if pk.get("constrained_columns") != [spec["columns"][0][0]] or pk.get("name") != f"PK_{table}": problems.append(f"{table}: primary key")
        fks = {f["name"]: f for f in inspector.get_foreign_keys(table, schema="dbo")}
        # MSSQL dialect không triển khai Inspector.get_unique_constraints (SQLAlchemy 2.1).
        # Đọc UNIQUE constraints thật từ catalog, không nhầm filtered unique index với UQ.
        uniques = {}
        with engine.connect() as conn:
            for constraint_name, column_name in conn.execute(text("""
                SELECT kc.name,c.name FROM sys.key_constraints kc
                JOIN sys.tables t ON t.object_id=kc.parent_object_id
                JOIN sys.index_columns ic ON ic.object_id=t.object_id AND ic.index_id=kc.unique_index_id
                JOIN sys.columns c ON c.object_id=t.object_id AND c.column_id=ic.column_id
                WHERE kc.type='UQ' AND t.schema_id=SCHEMA_ID('dbo') AND t.name=:table
                ORDER BY kc.name,ic.key_ordinal
            """), {"table":table}):
                uniques.setdefault(constraint_name, {"column_names":[]})["column_names"].append(column_name)
        with engine.connect() as conn:
            checks = {name:{"sqltext":definition} for name,definition in conn.execute(text("""
                SELECT cc.name,cc.definition FROM sys.check_constraints cc
                JOIN sys.tables t ON t.object_id=cc.parent_object_id
                WHERE t.schema_id=SCHEMA_ID('dbo') AND t.name=:table
            """), {"table":table})}
        for constraint in spec["constraints"]:
            name = constraint.split()[1]
            if " FOREIGN KEY " in constraint:
                local, target, remote = re.search(r"FOREIGN KEY \((.*?)\) REFERENCES dbo\.(\w+)\((.*?)\)", constraint).groups()
                f = fks.get(name, {})
                if (f.get("constrained_columns") != local.split(", ") or f.get("referred_table") != target or
                    f.get("referred_schema") not in ("dbo", None) or f.get("referred_columns") != remote.split(", ") or
                    f.get("options", {}).get("ondelete") not in (None, "NO ACTION") or
                    f.get("options", {}).get("onupdate") not in (None, "NO ACTION")):
                    problems.append(f"{table}: {name}")
            elif " UNIQUE " in constraint:
                columns = re.search(r"UNIQUE \((.*?)\)", constraint).group(1).split(", ")
                if uniques.get(name, {}).get("column_names") != columns: problems.append(f"{table}: {name}")
            elif " CHECK " in constraint:
                if name not in checks or not same_check(checks[name]["sqltext"], constraint.split(" CHECK (", 1)[1][:-1]):
                    problems.append(f"{table}: {name}")
        indexes = {i["name"]: i for i in inspector.get_indexes(table, schema="dbo")}
        for name, columns, where in spec["indexes"]:
            idx = indexes.get(name, {})
            if idx.get("column_names") != columns.split(", ") or bool(idx.get("unique")) != name.startswith("UX_"):
                problems.append(f"{table}: index {name}")
            if where and canonical(idx.get("dialect_options", {}).get("mssql_where")) != canonical(where.removeprefix("WHERE ")):
                problems.append(f"{table}: index filter {name}")
    with engine.connect() as conn:
        defaults = set(conn.execute(text("SELECT t.name,c.name,dc.name FROM sys.default_constraints dc JOIN sys.tables t ON t.object_id=dc.parent_object_id JOIN sys.columns c ON c.object_id=t.object_id AND c.column_id=dc.parent_column_id WHERE t.schema_id=SCHEMA_ID('dbo')")))
    for table, spec in manifest.items():
        for column, _, _, default, _ in spec["columns"]:
            if default and (table, column, f"DF_{table}_{column}") not in defaults:
                problems.append(f"{table}.{column}: default constraint name")
    if problems:
        raise AppError("SCHEMA_MISMATCH", "Schema khác GD1: " + "; ".join(problems))
    return {"tables_verified": len(manifest), "status": "Passed"}


def execute_scripts(settings, names):
    if settings.driver not in pyodbc.drivers():
        raise AppError("DRIVER_MISSING", f"Chưa cài {settings.driver} x64")
    conn = None
    try:
        conn = pyodbc.connect(settings.odbc_string("master"), autocommit=True, timeout=settings.timeout)
        cursor = conn.cursor()
        for name in names:
            source = (ROOT / "database" / name).read_text(encoding="utf-8").replace("EventTicketManagementDB", settings.database)
            for batch in split_batches(source):
                cursor.execute(batch)
                while cursor.nextset(): pass
    except pyodbc.Error:
        if conn:
            try:
                conn.execute("IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;")
            except pyodbc.Error:
                pass
        raise AppError("DB_BOOTSTRAP_FAILED", "Không thực thi được SQL bootstrap/verify. Kiểm tra SQL Server, certificate, quyền DBA và chạy từng script bằng SSMS.") from None
    finally:
        if conn:
            conn.close()


def seed_fingerprint(manager):
    with manager.uow() as db:
        # Chỉ khóa tự nhiên/ID/giá/type; không password/hash/PII cá nhân.
        return [tuple(row) for row in db.execute(text("""
            SELECT e.EventId,e.EventCode,t.TicketTypeId,t.Name,t.Price,t.Quota
            FROM dbo.Events e JOIN dbo.TicketTypes t ON t.EventId=e.EventId
            WHERE e.EventCode=N'DEMO-GD1' ORDER BY t.TicketTypeId
        """))]


def initialize(manager, twice=False):
    scripts = ["01_create_database.sql", "02_create_tables.sql", "03_constraints_indexes.sql", "04_seed_data.sql"]
    execute_scripts(manager.settings, scripts)
    verify_schema(manager.engine)
    execute_scripts(manager.settings, ["06_verify_schema.sql"])
    first = seed_fingerprint(manager)
    if len(first) != 2: raise AppError("SEED_MISMATCH", "Seed event phải có 2 loại vé")
    with manager.uow() as db:
        count = db.scalar(text("SELECT COUNT(*) FROM dbo.Users WHERE Email IN (N'admin@example.invalid',N'organizer@example.invalid',N'participant@example.invalid')"))
        if count != 3: raise AppError("SEED_MISMATCH", "Thiếu user seed")
    if twice:
        execute_scripts(manager.settings, scripts)
        verify_schema(manager.engine)
        execute_scripts(manager.settings, ["06_verify_schema.sql"])
        if seed_fingerprint(manager) != first: raise AppError("SEED_CHANGED", "Seed thay đổi khi chạy lại")
    return {"status": "Passed", "runs": 2 if twice else 1, "tables_verified": 11}
