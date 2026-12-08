"""Read-only schema, deliverable and credential checks for GD4."""
import json
from datetime import datetime, timezone
from urllib.parse import quote
from src.config.settings import ROOT, Settings
from src.db.connection import ConnectionManager
from src.db.gd3_migration import verify_gd3
from src.db.bootstrap import execute_scripts


def main():
    settings = Settings.load()
    manager = ConnectionManager(settings)
    try:
        manager.ping()
        schema = verify_gd3(manager)
        execute_scripts(settings, ["06_verify_schema.sql"])
        needles = {settings.password, quote(settings.password, safe="")}
        checked = 0
        for folder in ["src", "tests", "tools", "docs", "logs"]:
            for file in (ROOT / folder).rglob("*"):
                if file.is_file() and "node_modules" not in file.parts and file.suffix in {".py", ".mjs", ".md", ".json", ".jsonl", ".xml", ".txt"}:
                    content = file.read_text(encoding="utf-8", errors="replace")
                    if any(secret and secret in content for secret in needles):
                        raise RuntimeError("Credential found in deliverables; value not displayed")
                    checked += 1
        for index in range(1, 13):
            matches = list((ROOT / "docs/gd4").glob(f"{index:02}_*.md"))
            if len(matches) != 1 or matches[0].stat().st_size < 500:
                raise RuntimeError("Required GD4 document missing/empty")
        for name in ["assets/fonts/DejaVuSans.ttf", "assets/fonts/LICENSE_DEJAVU.txt", "output/pdf/gd4_ticket_sample.pdf"]:
            if not (ROOT / name).is_file():
                raise RuntimeError("Required font/license/sample missing")
        result = dict(status="PASS", executed_at=datetime.now(timezone.utc).isoformat(), schema=schema,
                      required_documents=12, secret_scan=dict(status="PASS", files_checked=checked, secrets_found=False))
        (ROOT / "docs/gd4/final_checks.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print("PASS: 14 tables/invariants; 12 documents; bundled font/license/PDF; credential scan clean.")
    finally:
        manager.close()


if __name__ == "__main__":
    main()
