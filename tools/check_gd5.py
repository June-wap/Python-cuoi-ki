"""Read-only GD5 schema, credential, source/bundle and deliverable checks."""
from pathlib import Path
from hashlib import sha256
from urllib.parse import quote
import json
from datetime import datetime,timezone
from src.config.settings import ROOT,Settings
from src.db.connection import ConnectionManager
from src.db.gd3_migration import verify_gd3
from src.db.bootstrap import execute_scripts

def main():
    settings=Settings.load(); manager=ConnectionManager(settings)
    try:
        manager.ping(); schema=verify_gd3(manager); execute_scripts(settings,["06_verify_schema.sql"])
        secrets={settings.password,quote(settings.password,safe="")}; checked=0
        for directory in ["src","tools","tests","docs","logs"]:
            for path in (ROOT/directory).rglob('*'):
                if path.is_file() and 'node_modules' not in path.parts and path.suffix in {'.py','.md','.mjs','.json','.xml','.jsonl','.txt'}:
                    data=path.read_text(encoding='utf-8',errors='replace')
                    if any(secret and secret in data for secret in secrets): raise RuntimeError('Credential in artifacts; value not displayed')
                    checked+=1
        for n in range(1,15):
            paths=list((ROOT/'docs/gd5').glob(f'{n:02}_*.md'))
            if len(paths)!=1 or paths[0].stat().st_size<500: raise RuntimeError('Missing/empty required document')
        dist=ROOT/'dist/EventTicketManagement'; exe=dist/'EventTicketManagement.exe'
        if not exe.is_file() or (dist/'.env').exists(): raise RuntimeError('Missing EXE or bundled machine config')
        for file in dist.rglob('*'):
            if file.is_file():
                if file.name=='.env' or file.suffix in {'.mdf','.ldf'}: raise RuntimeError('Unsafe distribution file')
                data=file.read_bytes()
                if any(secret and secret.encode() in data for secret in secrets): raise RuntimeError('Credential in bundle; value not displayed')
        # Source hashes allow reviewers to relate final bundle/probe to delivered source.
        sources={str(p.relative_to(ROOT)).replace('\\','/'):sha256(p.read_bytes()).hexdigest() for p in (ROOT/'src').rglob('*.py')}
        runtime=json.loads((ROOT/'docs/gd5/runtime_results.json').read_text())
        if runtime['status']!='PASS' or not runtime['external_config_removed']: raise RuntimeError('Runtime verification incomplete')
        result=dict(status='PASS',executed_at=datetime.now(timezone.utc).isoformat(),schema=schema,documents=14,credential_scan=dict(status='PASS',files_checked=checked),
                    executable=dict(path=str(exe.relative_to(ROOT)),sha256=sha256(exe.read_bytes()).hexdigest(),bytes=exe.stat().st_size),source_sha256=sources)
        (ROOT/'docs/gd5/final_checks.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
        print('PASS: schema14/invariants; docs14; source/bundle credential scan; runtime; EXE/source hashes recorded.')
    finally: manager.close()

if __name__=='__main__': main()
