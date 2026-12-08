"""Thu thập metadata allowlist, không thu Config.Env hoặc credential/log SQL thô."""
import json
import subprocess
from datetime import datetime,timezone,timedelta
from urllib.parse import quote
from sqlalchemy import text
from src.config.settings import ROOT,Settings
from src.db.connection import ConnectionManager
from src.db.bootstrap import verify_schema


def docker(*args):
    return subprocess.run(["docker",*args],check=True,capture_output=True,text=True,timeout=20).stdout.strip()


def main():
    settings = Settings.load()
    manager = ConnectionManager(settings)
    try:
        verified = verify_schema(manager.engine)
        with manager.uow() as db:
            version,edition,dbname = db.execute(text("SELECT CONVERT(NVARCHAR(80),SERVERPROPERTY('ProductVersion')),CONVERT(NVARCHAR(150),SERVERPROPERTY('Edition')),DB_NAME()")).one()
            tables = [name for name, in db.execute(text("SELECT name FROM sys.tables WHERE schema_id=SCHEMA_ID('dbo') ORDER BY name"))]
            seed_count = db.scalar(text("SELECT COUNT(*) FROM dbo.Users WHERE Email IN (N'admin@example.invalid',N'organizer@example.invalid',N'participant@example.invalid')"))
        # Scan project deliverables and application logs without emitting matching secret values.
        checked = 0
        needles = {settings.password,quote(settings.password,safe="")}
        for folder in ["src","tests","docs","logs"]:
            for path in (ROOT/folder).rglob("*"):
                if path.is_file() and path.suffix in {".py",".md",".json",".jsonl",".xml",".txt"}:
                    content = path.read_text(encoding="utf-8",errors="replace")
                    if any(secret and secret in content for secret in needles):
                        raise RuntimeError("Secret detected; redact affected artifact before delivery (value not displayed)")
                    checked += 1
        info = json.loads(docker("info","--format",'{{json .}}'))
        fmt = '{"image_id":{{json .Image}},"image":{{json .Config.Image}},"state":{{json .State.Status}},"ports":{{json .HostConfig.PortBindings}},"mounts":{{json .Mounts}}}'
        container = json.loads(docker("inspect","--format",fmt,"eventticket_sqlserver"))
        data = dict(status="PASS",executed_at=datetime.now(timezone(timedelta(hours=7))).isoformat(timespec="seconds"),
            docker_version=docker("--version"),compose_version=docker("compose","version"),
            backend=dict(os=info["OSType"],architecture=info["Architecture"],cpus=info["NCPU"],memory_bytes=info["MemTotal"]),
            sql=dict(version=version,edition=edition,database=dbname,tables=tables,schema_verification=verified,seed_users=seed_count),
            container=container,credential_scan=dict(status="PASS",checked_files=checked,secrets_found=False),
            authentication_mode="SQL Auth - local development",odbc_driver=settings.driver,port="127.0.0.1:14333")
        (ROOT/"docs/gd2/docker_runtime_evidence.json").write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        print("PASS: Docker/SQL schema/runtime evidence collected; no credential found in checked source/docs/log artifacts.")
    finally:
        manager.close()


if __name__ == "__main__":
    main()
