import json
from src.config.settings import ROOT
from src.db.bootstrap import verify_schema, execute_scripts
from sqlalchemy import inspect


def verify_gd3(manager):
    core = verify_schema(manager.engine)
    manifest = json.loads((ROOT/"database/gd3_schema_manifest.json").read_text(encoding="utf-8"))
    extension = verify_schema(manager.engine,manifest)
    return dict(status="PASS",core_tables=core["tables_verified"],extension_tables=extension["tables_verified"],migration="001_event_catalogs")


def migrate_gd3(manager):
    verify_schema(manager.engine)
    manifest=json.loads((ROOT/"database/gd3_schema_manifest.json").read_text(encoding="utf-8"))
    inspector=inspect(manager.engine)
    existing={name:spec for name,spec in manifest.items() if inspector.has_table(name,schema="dbo")}
    if existing: verify_schema(manager.engine,existing)
    execute_scripts(manager.settings,["migrations/001_event_catalogs.sql"])
    return verify_gd3(manager)
