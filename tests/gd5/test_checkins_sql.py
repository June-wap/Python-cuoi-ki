from datetime import datetime,timedelta,timezone
from uuid import uuid4
from hashlib import sha256
from decimal import Decimal
import os,sys,subprocess,json
import pytest
from sqlalchemy import select,func
from src.models.entities import Event,Ticket,CheckIn,AuditLog,Payment,Registration
from src.services.checkins import CheckInService
from src.services.reports import ReportingService
from tests.gd4.test_workflows_sql import setup_event,reserve

pytestmark=pytest.mark.integration


def usable(s,price="0.00",quantity=1):
    event,types=setup_event(s,price,other_price=None)
    row=reserve(s,event,types,quantity)
    if Decimal(price)>0: s.payments.decide(s.tokens["org"],row["payments"][0]["id"],"Paid",row["total"]); row=s.registrations.detail(s.tokens["p1"],row["id"])
    preview=s.tickets.preview(s.tokens["p1"],row["tickets"][0]["id"])
    with s.uow() as db:
        e=db.get(Event,event["id"]); now=datetime.now(timezone.utc).replace(tzinfo=None)
        e.RegistrationOpensAt=now-timedelta(days=2); e.RegistrationClosesAt=now-timedelta(hours=2); e.StartsAt=now-timedelta(minutes=5); e.EndsAt=now+timedelta(hours=1)
    return event,row,preview.payload


def test_verify_commit_duplicate_history_audit_and_no_reexport_used(s4):
    s=s4; event,row,qr=usable(s); svc=CheckInService(s.registrations)
    assert svc.verify(s.tokens["org"],event["id"],qr)["code"]=="VALID"
    with s.uow() as db: assert db.scalar(select(func.count()).select_from(CheckIn))==0
    first=svc.check_in(s.tokens["org"],event["id"],qr)
    assert first["code"]=="CHECKED_IN"
    assert svc.check_in(s.tokens["admin"],event["id"],qr)["checkin_id"]==first["checkin_id"]
    assert svc.verify(s.tokens["org"],event["id"],qr)["code"]=="ALREADY_CHECKED_IN"
    with s.uow() as db:
        assert db.get(Ticket,row["tickets"][0]["id"]).Status=="Used"
        assert db.scalar(select(func.count()).select_from(AuditLog).where(AuditLog.Action=="CheckIn"))==1
    history=svc.history(s.tokens["p1"],event["id"])
    assert history["total"]==1 and history["items"][0]["operator_id"]==s.users["org"].UserId
    assert svc.history(s.tokens["p2"])["total"]==0
    from src.utils.errors import AppError
    with pytest.raises(AppError): s.registrations.cancel(s.tokens["admin"],row["id"])
    with pytest.raises(AppError): s.tickets.preview(s.tokens["p1"],row["tickets"][0]["id"])


@pytest.mark.parametrize("who",["p1","p2","other"])
def test_staff_rbac(s4,who):
    e,r,q=usable(s4); svc=CheckInService(s4.registrations)
    assert svc.verify(s4.tokens[who],e["id"],q)["code"]=="UNAUTHORIZED"
    assert svc.check_in(s4.tokens[who],e["id"],q)["code"]=="UNAUTHORIZED"


def test_corrupt_unknown_rotated_wrong_event_cancelled(s4):
    s=s4; e,r,q=usable(s); svc=CheckInService(s.registrations); token=s.tokens["admin"]
    assert svc.verify(token,e["id"],"garbage")["code"]=="INVALID_QR"
    assert svc.verify(token,e["id"],"ETM1:"+"0"*64)["code"]=="UNKNOWN_TICKET"
    e2,_=setup_event(s)
    assert svc.verify(token,e2["id"],q)["code"]=="WRONG_EVENT"
    q2=s.tickets.preview(s.tokens["p1"],r["tickets"][0]["id"],rotate=True).payload
    assert svc.check_in(token,e["id"],q)["code"]=="UNKNOWN_TICKET"
    s.registrations.cancel(token,r["id"])
    assert svc.check_in(token,e["id"],q2)["code"]=="CANCELLED_TICKET"


@pytest.mark.parametrize("condition,expected",[("early","EVENT_NOT_OPEN"),("ended","EXPIRED_TICKET"),("completed","EVENT_NOT_OPEN"),("closed","VALID"),("payment","PAYMENT_NOT_CONFIRMED")])
def test_authoritative_windows_and_payment(s4,condition,expected):
    s=s4; e,r,q=usable(s,"10.00"); svc=CheckInService(s.registrations)
    with s.uow() as db:
        event=db.get(Event,e["id"]); now=datetime.now(timezone.utc).replace(tzinfo=None)
        if condition=="early": event.StartsAt=now+timedelta(hours=2); event.EndsAt=now+timedelta(hours=3)
        if condition=="ended": event.StartsAt=now-timedelta(hours=2); event.EndsAt=now-timedelta(hours=1)
        if condition in {"completed","closed"}: event.Status=condition.capitalize()
        if condition=="payment": db.get(Payment,r["payments"][0]["id"]).Status="Failed"
    assert svc.verify(s.tokens["org"],e["id"],q)["code"]==expected


def test_insert_failure_rolls_back_used_checkin_audit(s4,monkeypatch):
    import src.services.checkins as module
    e,r,q=usable(s4); svc=CheckInService(s4.registrations)
    def fail(*a,**kw): raise RuntimeError("injected after flush")
    monkeypatch.setattr(module,"audit",fail)
    with pytest.raises(RuntimeError): svc.check_in(s4.tokens["admin"],e["id"],q)
    with s4.uow() as db:
        assert db.get(Ticket,r["tickets"][0]["id"]).Status=="Active"
        assert db.scalar(select(func.count()).select_from(CheckIn))==0


def test_reports_multitype_payment_refund_and_privacy(s4,tmp_path):
    s=s4; event,types=setup_event(s,"10.00",other_price="25.00")
    row=reserve(s,event,types,2); p=row["payments"][0]
    svc=ReportingService(s.registrations)
    assert svc.load(s.tokens["org"],event["id"])["metrics"]["net"]==0
    s.payments.decide(s.tokens["org"],p["id"],"Paid","70.00")
    report=svc.load(s.tokens["org"],event["id"])
    assert report["metrics"]["registrations"]==1 and report["metrics"]["issued"]==4
    assert report["metrics"]["net"]==70 and sum(t["revenue"] for t in report["types"])==70
    own=svc.load(s.tokens["p2"],event["id"])
    assert own["metrics"]["events"]==0 and own["metrics"]["net"]==0
    assert svc.load(s.tokens["p1"],event["id"])["events"][0]["capacity"] is None
    s.payments.decide(s.tokens["admin"],p["id"],"Refunded")
    report=svc.load(s.tokens["admin"],event["id"])
    assert report["metrics"]["gross"]==70 and report["metrics"]["refunded"]==70 and report["metrics"]["net"]==0
    assert report["metrics"]["eligible"]==0 and report["metrics"]["attendance"]==0
    from src.utils.errors import AppError
    with pytest.raises(AppError): svc.export(s.tokens["other"],tmp_path/"denied.xlsx",event_id=event["id"])
    assert not (tmp_path/"denied.xlsx").exists()


def test_attendance_denominator_and_history_filters(s4):
    e,r,q=usable(s4,quantity=2); svc=CheckInService(s4.registrations)
    svc.check_in(s4.tokens["org"],e["id"],q)
    report=ReportingService(s4.registrations).load(s4.tokens["org"],e["id"])
    assert report["metrics"]["attendance"]==50 and report["metrics"]["eligible"]==2
    assert len(report["timeline"])==1
    assert svc.history(s4.tokens["org"],query=r["code"],operator_id=s4.users["org"].UserId)["total"]==1
    assert svc.history(s4.tokens["org"],operator_id=s4.users["admin"].UserId)["total"]==0


def test_revoked_session_and_refund_cashflow_period(s4):
    s=s4; e,r,q=usable(s,"10.00"); service=CheckInService(s.registrations)
    s.store.revoke(s.tokens["org"])
    assert service.check_in(s.tokens["org"],e["id"],q)["code"]=="UNAUTHORIZED"
    s.payments.decide(s.tokens["admin"],r["payments"][0]["id"],"Refunded")
    now=datetime.now(timezone.utc).replace(tzinfo=None)
    with s.uow() as db: db.get(Payment,r["payments"][0]["id"]).PaidAt=now-timedelta(days=2)
    report=ReportingService(s.registrations).load(s.tokens["admin"],e["id"],start=now-timedelta(days=1),end=now+timedelta(days=1))
    assert report["metrics"]["gross"]==0 and report["metrics"]["refunded"]==10 and report["metrics"]["net"]==-10
    assert sum(t["revenue"] for t in report["types"])==-10


def test_empty_report_outside_event_date_and_private_admissions(s4):
    e,r,q=usable(s4,quantity=2); service=ReportingService(s4.registrations)
    own=service.load(s4.tokens["p1"],e["id"])
    assert len(own["admissions"])==2 and all(a["status"]=="Not checked in" for a in own["admissions"])
    assert not service.load(s4.tokens["p2"],e["id"])["admissions"]
    empty=service.load(s4.tokens["admin"],e["id"],start=datetime(2090,1,1),end=datetime(2091,1,1))
    assert empty["metrics"]["attendance"]==0 and not empty["events"]


@pytest.mark.concurrency
def test_refund_and_checkin_share_event_mutex(race4):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from src.utils.errors import AppError
    s=race4; e,r,q=usable(s,"10.00"); barrier=Barrier(2); service=CheckInService(s.registrations)
    def check(): barrier.wait(); return service.check_in(s.tokens["org"],e["id"],q)["code"]
    def refund():
        barrier.wait()
        try: return s.payments.decide(s.tokens["admin"],r["payments"][0]["id"],"Refunded")["status"]
        except AppError as error: return error.code
    with ThreadPoolExecutor(max_workers=2) as pool:
        a,b=pool.submit(check),pool.submit(refund); outcomes=(a.result(),b.result())
    assert outcomes in {("CHECKED_IN","ALREADY_USED"),("CANCELLED_TICKET","Refunded")}
    with s.uow() as db:
        checks=db.scalar(select(func.count()).select_from(CheckIn).where(CheckIn.EventId==e["id"]))
        payment=db.get(Payment,r["payments"][0]["id"])
        assert (checks,payment.Status) in {(1,"Paid"),(0,"Refunded")}


@pytest.mark.concurrency
def test_rotation_and_checkin_cannot_use_invalidated_hash(race4):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from src.utils.errors import AppError
    s=race4; e,r,q=usable(s); barrier=Barrier(2); service=CheckInService(s.registrations)
    def check(): barrier.wait(); return service.check_in(s.tokens["org"],e["id"],q)["code"]
    def rotate():
        barrier.wait()
        try: s.tickets.preview(s.tokens["p1"],r["tickets"][0]["id"],True); return "ROTATED"
        except AppError as error: return error.code
    with ThreadPoolExecutor(max_workers=2) as pool:
        a,b=pool.submit(check),pool.submit(rotate); outcomes=(a.result(),b.result())
    assert outcomes in {("CHECKED_IN","TICKET_UNAVAILABLE"),("UNKNOWN_TICKET","ROTATED")}


@pytest.mark.concurrency
def test_two_independent_processes_check_in_once(race4):
    s=race4; e,r,q=usable(s); env=dict(os.environ,APP_ENV="test",DB_NAME=s.manager.settings.database)
    processes=[subprocess.Popen([sys.executable,"-m","tools.gd5_checkin_worker",str(s.users["org"].UserId),str(e["id"])],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,env=env) for _ in range(2)]
    try:
        for p in processes: assert p.stdout.readline().strip()=="READY"
        for p in processes: p.stdin.write(q+"\n"); p.stdin.flush()
        results=[]
        for p in processes:
            out,err=p.communicate(timeout=40); assert p.returncode==0,err; results.append(json.loads(out)["code"])
        assert sorted(results)==["ALREADY_CHECKED_IN","CHECKED_IN"]
        with s.uow() as db:
            assert db.scalar(select(func.count()).select_from(CheckIn).where(CheckIn.EventId==e["id"]))==1
            assert db.get(Ticket,r["tickets"][0]["id"]).Status=="Used"
    finally:
        for p in processes:
            if p.poll() is None: p.kill(); p.wait()
