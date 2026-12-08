"""Authenticated native Python/EXE acceptance against disposable real SQL Server."""
import os,sys,json,subprocess,tempfile,shutil
from dataclasses import replace
from pathlib import Path
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from uuid import uuid4
from secrets import token_urlsafe
from sqlalchemy import select,func
from src.config.settings import Settings,ROOT
from src.db.connection import ConnectionManager
from src.db.bootstrap import initialize,execute_scripts
from src.db.gd3_migration import migrate_gd3,verify_gd3
from src.db.diagnostics import wait_for_server
from src.models.entities import Registration,Ticket,CheckIn
from src.services.bootstrap_admin import setup_initial_admin
from src.services.auth import AuthService,AccessControl
from src.services.security import SessionStore
from src.services.users import UserService
from src.services.events import CatalogService,EventService,TicketTypeService
from src.services.registrations import RegistrationService,PaymentService
from src.services.tickets import TicketService


def main():
    base=Settings.load()
    if base.app_env=="production" or base.server!="127.0.0.1,14333": raise RuntimeError("Local project Docker only")
    settings=replace(base,app_env="test",database="ETM_Test_GD5GUI_"+uuid4().hex[:10]); manager=ConnectionManager(settings)
    initialize(manager); migrate_gd3(manager)
    password="Etm1!"+token_urlsafe(32); email="gd5-admin-"+uuid4().hex+"@example.invalid"
    setup_initial_admin(manager,email,"GD5 Test Admin",password)
    store=SessionStore(); access=AccessControl(store); auth=AuthService(manager.uow,store); admin=auth.login(email,password)
    users=UserService(manager.uow,access)
    org=users.create(admin.token,"gd5-org-"+uuid4().hex+"@example.invalid","GD5 Test Operator","ORGANIZER",True,password)
    participant=users.create(admin.token,"gd5-p-"+uuid4().hex+"@example.invalid","GD5 Test Participant","PARTICIPANT",True,password)
    p=auth.login(participant["email"],password)
    cat=CatalogService(manager.uow,access,"category").save(admin.token,dict(name="GD5 Test "+uuid4().hex))
    venue=CatalogService(manager.uow,access,"venue").save(admin.token,dict(name="Hội trường thử nghiệm GD5",address="TP. Hồ Chí Minh",capacity=50))
    events=EventService(manager.uow,access); types=TicketTypeService(manager.uow,access); now=datetime.now(timezone.utc).replace(microsecond=0)
    event=events.save(admin.token,dict(code="GD5-"+uuid4().hex,title="MẪU THỬ NGHIỆM — Hội thảo Python GD5",organizer_name="GD5 Test",owner_id=org["id"],category_id=cat["id"],venue_id=venue["id"],capacity=20,
        registration_opens_at=now-timedelta(hours=1),registration_closes_at=now+timedelta(minutes=10),starts_at=now+timedelta(minutes=30),ends_at=now+timedelta(hours=2)))
    kind=types.save(admin.token,event["id"],dict(name="Tiêu chuẩn trả phí",price="50.00",quota=10,sales_opens_at=event["registration_opens_at"],sales_closes_at=event["registration_closes_at"]))
    free=types.save(admin.token,event["id"],dict(name="Miễn phí",price="0.00",quota=10,sales_opens_at=event["registration_opens_at"],sales_closes_at=event["registration_closes_at"]))
    event=events.detail(admin.token,event["id"]); events.transition(admin.token,event["id"],"Published",event["version"])
    workflow=RegistrationService(manager.uow,access); payment=PaymentService(workflow); tickets=TicketService(workflow)
    paid=workflow.create(p.token,event["id"],[dict(ticket_type_id=kind["id"],quantity=2)],uuid4())
    workflow.create(p.token,event["id"],[dict(ticket_type_id=free["id"],quantity=1)],uuid4())
    payment.decide(admin.token,paid["payments"][0]["id"],"Paid","100.00","GD5-MANUAL-TEST")
    paid=workflow.detail(p.token,paid["id"]); previews=[tickets.preview(p.token,t["id"]) for t in paid["tickets"]]
    ticket_path=ROOT/"output/pdf/gd5_ticket_sample.pdf"; ticket_path.parent.mkdir(parents=True,exist_ok=True)
    tickets.export(p.token,paid["tickets"][0]["id"],ticket_path,"pdf",True)
    native=ROOT/"docs/gd5/native"; native.mkdir(parents=True,exist_ok=True)
    env=dict(os.environ,APP_ENV="test",DB_NAME=settings.database); env.pop("QT_QPA_PLATFORM",None)
    request=dict(email=email,password=password,event_id=event["id"],qr=previews[0].payload,expected_checked_in=1,expected_revenue=100,output=str(native))
    def execute(command,cwd,environment,request):
        result=subprocess.run(command,cwd=cwd,env=environment,input=json.dumps(request)+"\n",text=True,capture_output=True,timeout=120)
        if result.returncode:
            print(result.stderr[-2000:]); raise RuntimeError("Runtime probe failed (no success inferred)")
        return json.loads(result.stdout.strip().splitlines()[-1])
    python_result=execute([sys.executable,"-m","src.main","--runtime-check"],ROOT,env,request)
    distribution=ROOT/"dist/EventTicketManagement"
    if (distribution/".env").exists(): raise RuntimeError("Distribution contains .env")
    external=Path(tempfile.mkdtemp(prefix="ETM_GD5_EXE_")); packaged=external/"EventTicketManagement"; shutil.copytree(distribution,packaged)
    config=packaged/".env"
    # This temporary machine config is not a shipped artifact and is always removed.
    config.write_text("\n".join(["APP_ENV=test",f"DB_SERVER={settings.server}",f"DB_NAME={settings.database}",f"DB_DRIVER={settings.driver}","DB_TRUSTED_CONNECTION=no",f"DB_USER={settings.username}",f"DB_PASSWORD={settings.password}","DB_ENCRYPT=yes","DB_TRUST_SERVER_CERTIFICATE=yes"])+"\n",encoding="utf-8")
    try:
        clean={k:v for k,v in os.environ.items() if not k.startswith(("DB_","APP_ENV","MSSQL_"))}; clean.pop("QT_QPA_PLATFORM",None)
        diagnose=subprocess.run([str(packaged/"EventTicketManagement.exe"),"--diagnose"],cwd=external,env=clean,text=True,capture_output=True,timeout=60)
        assert diagnose.returncode==0 and "Passed" in diagnose.stdout
        request.update(qr=previews[1].payload,expected_checked_in=2,output=str(ROOT/"docs/gd5/packaged"))
        exe_result=execute([str(packaged/"EventTicketManagement.exe"),"--runtime-check"],external,clean,request)
        assert exe_result["frozen"]
        # Verify clear driver-missing diagnostics in the actual EXE.
        missing=dict(clean,DB_DRIVER="ETM Missing Driver")
        error=subprocess.run([str(packaged/"EventTicketManagement.exe"),"--diagnose"],cwd=external,env=missing,text=True,capture_output=True,timeout=60)
        assert error.returncode==2 and "DRIVER_MISSING" in error.stderr
    finally: config.unlink(missing_ok=True)
    def snapshot():
        with manager.uow() as db: return [db.scalar(select(func.count()).select_from(model)) for model in [Registration,Ticket,CheckIn]]
    before=snapshot(); manager.close()
    state=json.loads(subprocess.check_output(["docker","inspect","eventticket_sqlserver"],text=True))[0]
    if state["Name"]!="/eventticket_sqlserver" or not any(m.get("Name")=="eventticketmanagement_sqlserver_data" for m in state["Mounts"]): raise RuntimeError("Unexpected container/volume")
    subprocess.run(["docker","restart","eventticket_sqlserver"],check=True,capture_output=True)
    wait_for_server(settings,120); wait_for_server(settings,120,database=settings.database)
    assert before==snapshot(); execute_scripts(settings,["06_verify_schema.sql"]); schema=verify_gd3(manager)
    output=ROOT/"output/reports"; output.mkdir(parents=True,exist_ok=True)
    shutil.copy2(ROOT/"docs/gd5/packaged/gd5_event_report.xlsx",output/"gd5_event_report.xlsx")
    shutil.copy2(ROOT/"docs/gd5/packaged/gd5_event_report.pdf",ROOT/"output/pdf/gd5_event_report.pdf")
    import cv2
    capture=cv2.VideoCapture(0)
    try:
        available=capture.isOpened(); read_ok=bool(capture.read()[0]) if available else False
    finally: capture.release()
    result=dict(status="PASS",database=settings.database,python=python_result,exe=exe_result,exe_diagnostics="PASS",exe_missing_driver="PASS",external_test_directory=str(external),
        external_config_removed=not config.exists(),distribution_contains_credentials=False,persistence_after_restart=True,counts=before,schema=schema,
        physical_camera=dict(device_index=0,opened=available,frame_read=read_ok,real_qr_scan="NOT RUN",reason="No physical operator-held QR acceptance performed; image and synthetic-frame decode tested separately"))
    (ROOT/"docs/gd5/runtime_results.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    manager.close(); print("PASS: native Python + external EXE login/verify/check-in/duplicate/history/reports/export; Docker persistence; no shipped credentials.")

if __name__=="__main__": main()
