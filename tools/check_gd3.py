"""Kiểm tra schema và secret trong artifacts GD3, chỉ xuất thông tin allowlist."""
import json
from datetime import datetime,timezone,timedelta
from urllib.parse import quote
from src.config.settings import ROOT,Settings
from src.db.connection import ConnectionManager
from src.db.gd3_migration import verify_gd3


def main():
    settings=Settings.load(); manager=ConnectionManager(settings)
    try:
        manager.ping(); schema=verify_gd3(manager)
        needles={settings.password,quote(settings.password,safe="")}; checked=0
        for folder in ["src","tests","tools","docs","logs"]:
            for file in (ROOT/folder).rglob("*"):
                if file.is_file() and "node_modules" not in file.parts and file.suffix in {".py",".md",".json",".jsonl",".xml",".txt"}:
                    content=file.read_text(encoding="utf-8",errors="replace")
                    if any(secret and secret in content for secret in needles): raise RuntimeError("Secret found in deliverables; value not displayed")
                    checked+=1
        assert all((ROOT/f"docs/gd3/{i:02}_" ).parent.exists() for i in range(1,9))
        for i in range(1,9):
            matches=list((ROOT/"docs/gd3").glob(f"{i:02}_*.md"))
            if len(matches)!=1 or matches[0].stat().st_size<500: raise RuntimeError("Required GD3 document missing/empty")
        result=dict(status="PASS",executed_at=datetime.now(timezone(timedelta(hours=7))).isoformat(timespec="seconds"),schema=schema,
            required_documents=8,secret_scan=dict(status="PASS",files_checked=checked,secrets_found=False),driver=settings.driver,database=settings.database)
        (ROOT/"docs/gd3/final_checks.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        print("PASS: core 11 + GD3 extensions verified; 8 documents present; credential scan clean.")
    finally: manager.close()


if __name__=="__main__": main()
