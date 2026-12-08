"""Probe commit + restart duy nhất container của project, không xóa dữ liệu."""
import argparse
import json
import subprocess
from uuid import uuid4
from sqlalchemy import select
from src.config.settings import Settings, ROOT
from src.db.connection import ConnectionManager
from src.db.diagnostics import wait_for_server
from src.models.entities import AuditLog


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--restart",action="store_true",required=True,help="Cho phép restart chỉ container eventticket_sqlserver")
    parser.parse_args()
    settings = Settings.load()
    if settings.app_env == "production" or settings.server != "127.0.0.1,14333":
        raise RuntimeError("Probe chỉ dành Docker local development/test")
    fmt = '{{index .Config.Labels "com.docker.compose.project"}}|{{index .Config.Labels "com.docker.compose.service"}}|{{.Image}}'
    inspected = subprocess.run(["docker","inspect","--format",fmt,"eventticket_sqlserver"],check=True,capture_output=True,text=True).stdout.strip().split("|")
    if inspected[:2] != ["eventticketmanagement","sqlserver"]:
        raise RuntimeError("Refuse restart of unrelated container")
    manager = ConnectionManager(settings)
    correlation = uuid4()
    try:
        with manager.uow() as db:
            probe = AuditLog(Action="DockerPersistenceProbeCreated",Outcome="Success",ReasonCode="COMMIT_BEFORE_RESTART",CorrelationId=correlation)
            db.add(probe); db.flush(); record_id = probe.AuditLogId
        # UoW commit đã hoàn tất; đọc qua session/connection khác trước restart.
        with manager.uow() as db:
            assert db.scalar(select(AuditLog.AuditLogId).where(AuditLog.CorrelationId==correlation)) == record_id
        manager.engine.dispose()
        subprocess.run(["docker","restart","--timeout","30","eventticket_sqlserver"],check=True,capture_output=True,text=True,timeout=90)
        wait_for_server(settings,120)
        with manager.uow() as db:
            assert db.scalar(select(AuditLog.AuditLogId).where(AuditLog.CorrelationId==correlation)) == record_id
        result = dict(status="PASS",database=settings.database,container="eventticket_sqlserver",image_id=inspected[2],audit_record_id=record_id,
            committed_before_restart=True,visible_after_restart=True,volume="eventticketmanagement_sqlserver_data",destructive_actions=False)
        (ROOT/"docs/gd2/docker_persistence_results.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
        print("PASS: committed audit record persisted after SQL Server container restart; named volume preserved.")
    finally:
        manager.close()


if __name__ == "__main__":
    main()
