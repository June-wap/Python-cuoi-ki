from datetime import datetime,timedelta,timezone
from decimal import Decimal
from uuid import uuid4
from hashlib import sha256
from threading import Barrier
from concurrent.futures import ThreadPoolExecutor
import json,subprocess,sys,os
import pytest
from sqlalchemy import select,func
from src.models.entities import Registration,RegistrationDetail,Ticket,Payment,RegistrationStatusHistory,AuditLog
from src.services.tickets import parse_payload,TicketService
from src.services.registrations import RegistrationService
from src.utils.errors import AppError

pytestmark=pytest.mark.integration


def setup_event(s,price="0.00",quota=10,other_price=None):
    token=s.tokens["admin"]; now=datetime.now(timezone.utc).replace(microsecond=0)
    cat=s.categories.save(token,dict(name="GD4-"+uuid4().hex))
    venue=s.venues.save(token,dict(name="GD4 Venue "+uuid4().hex,address="TP. Hồ Chí Minh",capacity=100))
    event=s.events.save(token,dict(code="GD4-"+uuid4().hex,title="Hội thảo đăng ký "+uuid4().hex,description="Test",organizer_name="Test",owner_id=s.users["org"].UserId,
        category_id=cat["id"],venue_id=venue["id"],capacity=quota,registration_opens_at=now-timedelta(hours=1),registration_closes_at=now+timedelta(hours=2),starts_at=now+timedelta(days=1),ends_at=now+timedelta(days=1,hours=2)))
    types=[]
    prices=[price] if other_price is None else [price,other_price]
    for i,value in enumerate(prices):
        types.append(s.types.save(s.tokens["org"],event["id"],dict(name=f"Type{i}",price=value,quota=quota if len(prices)==1 else quota//2,
            sales_opens_at=event["registration_opens_at"],sales_closes_at=event["registration_closes_at"])))
    event=s.events.detail(token,event["id"]); event=s.events.transition(token,event["id"],"Published",event["version"])
    return event,types


def reserve(s,event,types,qty=1,key=None,who="p1"):
    return s.registrations.create(s.tokens[who],event["id"],[dict(ticket_type_id=t["id"],quantity=qty) for t in types],key or uuid4())


def test_free_multi_ticket_idempotent_history(s4):
    s=s4; event,types=setup_event(s); key=uuid4()
    row=reserve(s,event,types,3,key)
    assert row["status"]=="Confirmed" and row["total"]==0 and len(row["tickets"])==3 and not row["payments"]
    assert [h["to_status"] for h in row["history"]]==["Pending","Confirmed"]
    assert reserve(s,event,types,3,key)["id"]==row["id"]
    assert len(s.registrations.ensure_issued(s.tokens["p1"],row["id"])["tickets"])==3
    assert len({t["code"] for t in row["tickets"]})==3
    with pytest.raises(AppError) as error: reserve(s,event,types,2,key)
    assert error.value.code=="IDEMPOTENCY_CONFLICT"


def test_paid_and_mixed_basket_require_authorized_full_payment(s4):
    s=s4; event,types=setup_event(s,price="0.00",other_price="25.50")
    row=reserve(s,event,types,2); payment=row["payments"][0]
    assert row["status"]=="Pending" and row["total"]==Decimal("51.00") and not row["tickets"]
    for who in ["p1","p2","other"]:
        with pytest.raises(AppError): s.payments.decide(s.tokens[who],payment["id"],"Paid",row["total"])
    with pytest.raises(AppError): s.payments.decide(s.tokens["org"],payment["id"],"Paid","1.00")
    result=s.payments.decide(s.tokens["org"],payment["id"],"Paid","51.00","MANUAL-TEST")
    assert result["confirmed_by"]==s.users["org"].UserId and result["paid_at"]
    assert s.payments.decide(s.tokens["org"],payment["id"],"Paid","51.00")["id"]==payment["id"]
    row=s.registrations.detail(s.tokens["p1"],row["id"])
    assert row["status"]=="Confirmed" and len(row["tickets"])==4


def test_private_scope_cancel_and_duplicate_cancel(s4):
    s=s4; event,types=setup_event(s); row=reserve(s,event,types,2)
    with pytest.raises(AppError): s.registrations.detail(s.tokens["p2"],row["id"])
    with pytest.raises(AppError): s.registrations.cancel(s.tokens["other"],row["id"])
    assert s.registrations.list_registrations(s.tokens["p2"])["total"]==0
    first=s.registrations.cancel(s.tokens["p1"],row["id"])
    second=s.registrations.cancel(s.tokens["p1"],row["id"])
    assert first["status"]==second["status"]=="Cancelled" and len(first["history"])==len(second["history"])
    assert all(t["status"]=="Cancelled" for t in second["tickets"])
    assert s.registrations.inventory(s.tokens["p2"],event["id"])["available"]==10


def test_rejected_payment_retry_expiration_and_late_money(s4):
    s=s4; event,types=setup_event(s,"10.00"); row=reserve(s,event,types)
    p=s.payments.decide(s.tokens["admin"],row["payments"][0]["id"],"Failed",reference="REJECTED")
    assert p["status"]=="Failed"
    key=uuid4(); pending=s.payments.retry(s.tokens["p1"],row["id"],key)
    assert s.payments.retry(s.tokens["p1"],row["id"],key)["id"]==pending["id"]
    with s.uow() as db:
        r=db.get(Registration,row["id"]); r.CreatedAt=datetime.now(timezone.utc).replace(tzinfo=None)-timedelta(minutes=20); r.ExpiresAt=r.CreatedAt+timedelta(minutes=15)
    with pytest.raises(AppError) as e: s.payments.decide(s.tokens["admin"],pending["id"],"Paid","10.00")
    assert e.value.code=="HOLD_EXPIRED"
    row=s.registrations.detail(s.tokens["p1"],row["id"])
    assert row["status"]=="Expired" and not row["tickets"] and all(p["status"]=="Failed" for p in row["payments"])
    assert s.registrations.inventory(s.tokens["p1"],event["id"])["available"]==10


def test_paid_cancel_requires_admin_refund_and_invalidates_qr(s4):
    s=s4; event,types=setup_event(s,"20.00"); row=reserve(s,event,types)
    payment=s.payments.decide(s.tokens["org"],row["payments"][0]["id"],"Paid","20.00")
    row=s.registrations.detail(s.tokens["p1"],row["id"]); ticket=row["tickets"][0]
    assert s.tickets.preview(s.tokens["p1"],ticket["id"]).png
    with pytest.raises(AppError): s.registrations.cancel(s.tokens["p1"],row["id"])
    with pytest.raises(AppError): s.payments.decide(s.tokens["org"],payment["id"],"Refunded")
    assert s.payments.decide(s.tokens["admin"],payment["id"],"Refunded")["status"]=="Refunded"
    assert s.registrations.detail(s.tokens["p1"],row["id"])["status"]=="Cancelled"
    with pytest.raises(AppError): s.tickets.preview(s.tokens["p1"],ticket["id"])


def test_qr_determinism_rotation_permissions_and_pdf_png(s4,tmp_path):
    s=s4; event,types=setup_event(s); row=reserve(s,event,types); ident=row["tickets"][0]["id"]
    one=s.tickets.preview(s.tokens["p1"],ident); two=s.tickets.preview(s.tokens["p1"],ident)
    assert one.payload==two.payload and one.png==two.png and "ETM1:" not in repr(one)
    with pytest.raises(AppError): s.tickets.preview(s.tokens["p2"],ident)
    other_process=TicketService(RegistrationService(s.uow,s.access))
    with pytest.raises(AppError) as e: other_process.preview(s.tokens["p1"],ident)
    assert e.value.code=="QR_REISSUE_REQUIRED"
    rotated=other_process.preview(s.tokens["p1"],ident,rotate=True)
    with s.uow() as db:
        stored=bytes(db.get(Ticket,ident).QRTokenHash)
        assert stored==sha256(parse_payload(rotated.payload)).digest() and stored!=sha256(parse_payload(one.payload)).digest()
    with pytest.raises(AppError): s.tickets.preview(s.tokens["p1"],ident)
    pdf=tmp_path/"ticket.pdf"; png=tmp_path/"ticket.png"
    other_process.export(s.tokens["p1"],ident,pdf)
    other_process.export(s.tokens["p1"],ident,png,"png")
    assert pdf.read_bytes().startswith(b"%PDF-") and png.read_bytes().startswith(b"\x89PNG")
    with pytest.raises(AppError): other_process.export(s.tokens["p1"],ident,pdf)
    assert len(s.registrations.detail(s.tokens["p1"],row["id"])["tickets"])==1
    import cv2
    image=cv2.imread(str(png)); value,_,_=cv2.QRCodeDetector().detectAndDecode(image)
    assert value==rotated.payload


@pytest.mark.parametrize("case",["invalid_event","zero","negative","over100","wrong_type","sold_out","closed"])
def test_registration_validation(s4,case):
    s=s4; event,types=setup_event(s,quota=2)
    items=[dict(ticket_type_id=types[0]["id"],quantity=1)]; event_id=event["id"]
    if case=="invalid_event": event_id=999999999
    if case in {"zero","negative","over100"}: items[0]["quantity"]={"zero":0,"negative":-1,"over100":101}[case]
    if case=="wrong_type": items[0]["ticket_type_id"]=999999999
    if case=="sold_out": reserve(s,event,types,2)
    if case=="closed": s.events.transition(s.tokens["org"],event["id"],"Closed",event["version"])
    with pytest.raises(AppError): s.registrations.create(s.tokens["p1"],event_id,items,uuid4())


def test_paid_confirmation_rollback_after_ticket_failure(s4,monkeypatch):
    import src.services.registrations as module
    s=s4; event,types=setup_event(s,"10.00"); row=reserve(s,event,types,2)
    original=module.audit
    def injected(db,action,*args,**kwargs):
        if action=="TicketIssued": raise RuntimeError("simulated issuance failure after flush")
        return original(db,action,*args,**kwargs)
    monkeypatch.setattr(module,"audit",injected)
    with pytest.raises(RuntimeError): s.payments.decide(s.tokens["org"],row["payments"][0]["id"],"Paid","20.00")
    row=s.registrations.detail(s.tokens["p1"],row["id"])
    assert row["status"]=="Pending" and row["payments"][0]["status"]=="Pending" and not row["tickets"]


def test_closed_event_honors_existing_unexpired_paid_hold(s4):
    s=s4; event,types=setup_event(s,"10.00"); row=reserve(s,event,types)
    event=s.events.detail(s.tokens["org"],event["id"])
    s.events.transition(s.tokens["org"],event["id"],"Closed",event["version"])
    assert s.payments.decide(s.tokens["org"],row["payments"][0]["id"],"Paid","10.00")["status"]=="Paid"
    assert s.registrations.detail(s.tokens["p1"],row["id"])["status"]=="Confirmed"


def test_free_creation_failure_rolls_back_header_details_and_tickets(s4,monkeypatch):
    s=s4; event,types=setup_event(s); key=uuid4(); original=s.registrations.issue_locked
    def injected(*args,**kwargs): original(*args,**kwargs); raise RuntimeError("failure after ticket insert")
    monkeypatch.setattr(s.registrations,"issue_locked",injected)
    with pytest.raises(RuntimeError): reserve(s,event,types,2,key)
    with s.uow() as db:
        assert db.scalar(select(Registration.RegistrationId).where(Registration.RequestKey==key)) is None
        assert db.scalar(select(func.count()).select_from(Ticket).where(Ticket.EventId==event["id"]))==0
    assert s.registrations.inventory(s.tokens["p1"],event["id"])["available"]==10


@pytest.mark.concurrency
def test_two_users_final_ticket_and_concurrent_issue(race4):
    s=race4; event,types=setup_event(s,quota=1); barrier=Barrier(2)
    def worker(who):
        barrier.wait(timeout=10)
        try: return reserve(s,event,types,who=who)
        except AppError as error: return error.code
    with ThreadPoolExecutor(max_workers=2) as pool: outcomes=list(pool.map(worker,["p1","p2"]))
    winners=[o for o in outcomes if isinstance(o,dict)]
    assert len(winners)==1 and "SOLD_OUT" in outcomes
    row=winners[0]; token=s.tokens["p1"] if row["user_id"]==s.users["p1"].UserId else s.tokens["p2"]
    with ThreadPoolExecutor(max_workers=2) as pool: list(pool.map(lambda _:s.registrations.ensure_issued(token,row["id"]),range(2)))
    assert len(s.registrations.detail(token,row["id"])["tickets"])==1


@pytest.mark.concurrency
def test_cancel_reserve_race_and_expire_confirm_race(race4):
    s=race4; event,types=setup_event(s,"10.00",quota=1); row=reserve(s,event,types); barrier=Barrier(2)
    def cancel(): barrier.wait(); return s.registrations.cancel(s.tokens["p1"],row["id"])
    def create():
        barrier.wait()
        try: return reserve(s,event,types,who="p2")
        except AppError as error: return error.code
    with ThreadPoolExecutor(max_workers=2) as pool: a,b=pool.submit(cancel),pool.submit(create); a.result(); b.result()
    assert s.registrations.inventory(s.tokens["p2"],event["id"])["reserved"]<=1
    event,types=setup_event(s,"5.00",quota=1); row=reserve(s,event,types)
    with s.uow() as db:
        r=db.get(Registration,row["id"]); r.CreatedAt=datetime.now(timezone.utc).replace(tzinfo=None)-timedelta(minutes=20); r.ExpiresAt=r.CreatedAt+timedelta(minutes=15)
    barrier=Barrier(2)
    def expire(): barrier.wait(); return s.registrations.expire_all()
    def pay():
        barrier.wait()
        try: return s.payments.decide(s.tokens["org"],row["payments"][0]["id"],"Paid","5.00")
        except AppError as error: return error.code
    with ThreadPoolExecutor(max_workers=2) as pool: a,b=pool.submit(expire),pool.submit(pay); a.result(); assert b.result()=="HOLD_EXPIRED"
    assert s.registrations.detail(s.tokens["p1"],row["id"])["status"]=="Expired"


@pytest.mark.concurrency
def test_independent_processes_compete_for_final_slot(race4):
    s=race4; event,types=setup_event(s,quota=1)
    env=dict(os.environ,APP_ENV="test",DB_NAME=s.manager.settings.database)
    processes=[]
    for who in ["p1","p2"]:
        p=subprocess.Popen([sys.executable,"-m","tools.gd4_reserve_worker",str(s.users[who].UserId),str(event["id"]),str(types[0]["id"])],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,env=env)
        processes.append(p)
    try:
        for p in processes: assert p.stdout.readline().strip()=="READY"
        for p in processes: p.stdin.write("GO\n"); p.stdin.flush()
        results=[]
        for p in processes:
            stdout,stderr=p.communicate(timeout=40); assert p.returncode==0,stderr
            results.append(json.loads(stdout.strip())["result"])
        assert sorted(results)==["PASS","SOLD_OUT"]
        assert s.registrations.inventory(s.tokens["p1"],event["id"])["confirmed"]==1
    finally:
        for p in processes:
            if p.poll() is None: p.kill(); p.wait()
