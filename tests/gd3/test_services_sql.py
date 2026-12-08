from datetime import datetime,timedelta,timezone
from decimal import Decimal
from uuid import uuid4
from threading import Barrier
from concurrent.futures import ThreadPoolExecutor
import pytest
from sqlalchemy import select,func
from src.models.entities import Event,TicketType,Registration,RegistrationDetail,EventOrganizer
from src.models.catalogs import Category,Venue,EventCatalogLink
from src.utils.errors import AppError
from src.db.gd3_migration import verify_gd3,migrate_gd3

pytestmark=pytest.mark.integration


def event_data(s,capacity=10):
    category=s.categories.save(s.tokens["admin"],dict(name="Danh mục "+uuid4().hex,description="Thử nghiệm"))
    venue=s.venues.save(s.tokens["admin"],dict(name="Hội trường "+uuid4().hex,address="TP. Hồ Chí Minh",capacity=100))
    now=datetime.now(timezone.utc).replace(microsecond=0)
    return dict(code="EV-"+uuid4().hex,title="Sự kiện "+uuid4().hex,description="Nội dung",organizer_name="Ban tổ chức",category_id=category["id"],venue_id=venue["id"],
        owner_id=s.users["org"].UserId,capacity=capacity,registration_opens_at=now-timedelta(hours=1),registration_closes_at=now+timedelta(days=1),starts_at=now+timedelta(days=2),ends_at=now+timedelta(days=2,hours=3))


def type_data(event,quota=5,name="Standard",price="10.00"):
    return dict(name=name,quota=quota,price=price,sales_opens_at=event["registration_opens_at"],sales_closes_at=event["registration_closes_at"],is_active=True)


def create_event(s,capacity=10):
    data=event_data(s,capacity)
    return data,s.events.save(s.tokens["admin"],data)


def test_migration_repeatability_and_legacy_compatibility(gd3_manager):
    assert migrate_gd3(gd3_manager)==verify_gd3(gd3_manager)
    assert verify_gd3(gd3_manager)["core_tables"]==11
    assert verify_gd3(gd3_manager)["extension_tables"]==3


def test_category_crud_unicode_unique_and_soft_deactivation(s):
    token=s.tokens["admin"]; unique=uuid4().hex
    row=s.categories.save(token,dict(name="  Hội   thảo "+unique,description="Tiếng Việt"))
    assert row["name"]=="Hội thảo "+unique
    with pytest.raises(AppError) as e: s.categories.save(token,dict(name="hội thảo "+unique))
    assert e.value.code=="DUPLICATE_NAME"
    row=s.categories.save(token,dict(name=row["name"],description="Đã sửa"),row["id"],row["version"])
    assert row["description"]=="Đã sửa"
    row=s.categories.deactivate(token,row["id"],row["version"])
    assert not row["is_active"]
    assert not s.categories.list_items(token,unique)
    assert s.categories.list_items(token,unique,True)[0]["id"]==row["id"]


def test_catalog_write_permissions_and_missing_session(s):
    for key in ["org","other","participant"]:
        with pytest.raises(AppError) as e: s.categories.save(s.tokens[key],dict(name="Unauthorized"))
        assert e.value.code=="FORBIDDEN"
        with pytest.raises(AppError): s.venues.save(s.tokens[key],dict(name="Unauthorized",address="Test",capacity=10))
    with pytest.raises(AppError): s.categories.list_items("forged-token")


def test_venue_validation_references_and_capacity(s):
    data,event=create_event(s)
    venue=s.venues.list_items(s.tokens["admin"],include_inactive=True)[0]
    venue=s.venues.save(s.tokens["admin"],dict(name=venue["name"],address="Địa chỉ đã cập nhật",capacity=120,description="Đã sửa"),venue["id"],venue["version"])
    assert venue["address"]=="Địa chỉ đã cập nhật" and venue["capacity"]==120
    with pytest.raises(AppError) as e: s.venues.save(s.tokens["admin"],dict(name=venue["name"],address="New",capacity=9),venue["id"],venue["version"])
    assert e.value.code=="CAPACITY_CONFLICT"
    with pytest.raises(AppError) as e: s.venues.deactivate(s.tokens["admin"],venue["id"],venue["version"])
    assert e.value.code=="IN_USE"
    category=s.categories.list_items(s.tokens["admin"],include_inactive=True)[0]
    with pytest.raises(AppError): s.categories.deactivate(s.tokens["admin"],category["id"],category["version"])
    s.events.transition(s.tokens["admin"],event["id"],"Cancelled",event["version"])
    assert not s.venues.deactivate(s.tokens["admin"],venue["id"],venue["version"])["is_active"]


def test_event_create_edit_detail_filters_and_stale_version(s):
    data,event=create_event(s)
    assert event["status"]=="Draft" and event["category_id"]==data["category_id"]
    result=s.events.list_events(s.tokens["org"],query=data["title"],category_id=data["category_id"],venue_id=data["venue_id"],status="Draft",sort="title")
    assert result["total"]==1 and result["items"][0]["can_manage"]
    changed=s.events.save(s.tokens["org"],dict(data,title="Đã sửa"),event["id"],event["version"])
    assert changed["title"]=="Đã sửa"
    with pytest.raises(AppError) as e: s.events.save(s.tokens["org"],data,event["id"],event["version"])
    assert e.value.code=="STALE_DATA"
    with pytest.raises(AppError): s.events.list_events(s.tokens["admin"],sort="starts_at;DROP")


def test_event_owner_assigned_scope_and_participant_restrictions(s):
    data,event=create_event(s)
    for key in ["other","participant"]:
        with pytest.raises(AppError): s.events.detail(s.tokens[key],event["id"])
        with pytest.raises(AppError): s.events.save(s.tokens[key],data,event["id"],event["version"])
    with pytest.raises(AppError): s.events.save(s.tokens["participant"],data)
    with s.uow() as db: db.add(EventOrganizer(EventId=event["id"],UserId=s.users["other"].UserId))
    assert s.events.detail(s.tokens["other"],event["id"])["can_manage"]
    changed=s.events.save(s.tokens["other"],dict(data,title="Assigned organizer edit"),event["id"],event["version"])
    assert changed["title"].startswith("Assigned")


def test_event_status_workflow_publish_requires_type(s):
    data,event=create_event(s)
    with pytest.raises(AppError): s.events.transition(s.tokens["org"],event["id"],"Published",event["version"])
    s.types.save(s.tokens["org"],event["id"],type_data(event,price="0.00"))
    event=s.events.detail(s.tokens["org"],event["id"])
    event=s.events.transition(s.tokens["org"],event["id"],"Published",event["version"])
    assert s.events.detail(s.tokens["participant"],event["id"])["status"]=="Published"
    with pytest.raises(AppError): s.events.transition(s.tokens["participant"],event["id"],"Closed",event["version"])
    with pytest.raises(AppError): s.events.transition(s.tokens["org"],event["id"],"Draft",event["version"])
    event=s.events.transition(s.tokens["org"],event["id"],"Closed",event["version"])
    with pytest.raises(AppError): s.events.transition(s.tokens["org"],event["id"],"Completed",event["version"])
    event=s.events.transition(s.tokens["org"],event["id"],"Cancelled",event["version"])
    assert event["status"]=="Cancelled"
    with pytest.raises(AppError): s.events.save(s.tokens["admin"],data,event["id"],event["version"])


@pytest.mark.parametrize("change",[dict(capacity=0),dict(capacity=101),dict(category_id=99999999),dict(venue_id=99999999),dict(title=" ")])
def test_invalid_event_data_rejected_without_partial_insert(s,change):
    data=event_data(s)
    with s.uow() as db: before=db.scalar(select(func.count()).select_from(Event))
    with pytest.raises(AppError): s.events.save(s.tokens["admin"],dict(data,**change))
    with s.uow() as db: assert db.scalar(select(func.count()).select_from(Event))==before


def test_event_time_and_venue_validation_and_duplicate_code(s):
    data,event=create_event(s)
    with pytest.raises(AppError): s.events.save(s.tokens["admin"],dict(data,ends_at=data["starts_at"]),event["id"],event["version"])
    with pytest.raises(AppError): s.events.save(s.tokens["admin"],data)


def test_ticket_type_decimal_unique_scope_quota_and_deactivate(s):
    data,event=create_event(s)
    row=s.types.save(s.tokens["org"],event["id"],type_data(event,quota=4,price="0.00"))
    assert row["price"]==Decimal("0.00")
    with pytest.raises(AppError): s.types.save(s.tokens["org"],event["id"],type_data(event,name="standard"))
    with pytest.raises(AppError): s.types.save(s.tokens["org"],event["id"],type_data(event,name="VIP",quota=7))
    with pytest.raises(AppError): s.types.save(s.tokens["org"],event["id"],type_data(event,name="Zero",quota=0))
    updated=s.types.save(s.tokens["org"],event["id"],type_data(event,quota=4,price="25.50"),row["id"],row["version"])
    assert updated["price"]==Decimal("25.50")
    assert not s.types.deactivate(s.tokens["org"],event["id"],row["id"],updated["version"])["is_active"]
    other_data,other=create_event(s)
    assert s.types.save(s.tokens["org"],other["id"],type_data(other))["name"]=="Standard"
    with pytest.raises(AppError): s.types.save(s.tokens["org"],other["id"],type_data(other,name="Wrong event"),row["id"],updated["version"])
    with pytest.raises(AppError): s.types.save(s.tokens["participant"],other["id"],type_data(other,name="Nope"))


def test_committed_registration_blocks_unsafe_changes_and_price_is_snapshot(s):
    data,event=create_event(s)
    row=s.types.save(s.tokens["org"],event["id"],type_data(event,quota=5))
    with s.uow() as db:
        registration=Registration(UserId=s.users["participant"].UserId,EventId=event["id"],RequestKey=uuid4(),TotalAmount=Decimal("40.00"),ExpiresAt=datetime.now(timezone.utc).replace(tzinfo=None)+timedelta(minutes=15))
        db.add(registration); db.flush()
        detail=RegistrationDetail(RegistrationId=registration.RegistrationId,EventId=event["id"],TicketTypeId=row["id"],Quantity=4,UnitPrice=Decimal("10.00"))
        db.add(detail); db.flush(); detail_id=detail.RegistrationDetailId
    with pytest.raises(AppError) as e: s.types.save(s.tokens["org"],event["id"],type_data(event,quota=3),row["id"],row["version"])
    assert e.value.code=="COMMITMENT_CONFLICT"
    s.types.save(s.tokens["org"],event["id"],type_data(event,price="20.00"),row["id"],row["version"])
    with s.uow() as db: assert db.get(RegistrationDetail,detail_id).UnitPrice==Decimal("10.00")
    current=s.events.detail(s.tokens["org"],event["id"])
    with pytest.raises(AppError): s.events.transition(s.tokens["org"],event["id"],"Cancelled",current["version"])
    with pytest.raises(AppError): s.events.save(s.tokens["org"],dict(data,starts_at=data["starts_at"]+timedelta(hours=1)),event["id"],current["version"])
    with pytest.raises(AppError): s.events.save(s.tokens["org"],dict(data,capacity=4),event["id"],current["version"])


def test_extension_fk_unique_and_referenced_delete_are_enforced_by_sql(s):
    data,event=create_event(s)
    with pytest.raises(AppError) as e:
        with s.uow() as db:
            db.add(Category(Name=s.categories.list_items(s.tokens["admin"])[0]["name"],IsActive=True)); db.flush()
    assert e.value.code=="DATA_CONFLICT"
    with pytest.raises(AppError):
        with s.uow() as db:
            # Disposable fixture only: real FK rejects DELETE, outer fixture always rollback.
            db.delete(db.get(Venue,data["venue_id"])); db.flush()
    with pytest.raises(AppError):
        with s.uow() as db:
            db.add(EventCatalogLink(EventId=99999999,CategoryId=data["category_id"],VenueId=data["venue_id"])); db.flush()
    assert s.events.detail(s.tokens["admin"],event["id"])["venue_id"]==data["venue_id"]


def test_real_transaction_rollback_if_audit_fails(s,monkeypatch):
    import src.services.events as module
    data=event_data(s)
    def failure(*args,**kwargs): raise RuntimeError("injected after flush")
    monkeypatch.setattr(module,"audit",failure)
    with pytest.raises(RuntimeError): s.events.save(s.tokens["admin"],data)
    with s.uow() as db: assert db.scalar(select(Event.EventId).where(Event.EventCode==data["code"])) is None


def test_real_event_pagination_and_private_visibility(s):
    data=event_data(s); prefix="Page-"+uuid4().hex
    with s.uow() as db:
        for i in range(51):
            db.add(Event(EventCode="P-"+uuid4().hex,Title=f"{prefix}-{i:02}",Venue="Legacy fixture",OrganizerName="Test",OwnerId=s.users["org"].UserId,
                StartsAt=data["starts_at"].replace(tzinfo=None),EndsAt=data["ends_at"].replace(tzinfo=None),RegistrationOpensAt=data["registration_opens_at"].replace(tzinfo=None),
                RegistrationClosesAt=data["registration_closes_at"].replace(tzinfo=None),Capacity=10,Status="Draft"))
    first=s.events.list_events(s.tokens["org"],query=prefix,sort="title")
    second=s.events.list_events(s.tokens["org"],query=prefix,sort="title",offset=50)
    assert first["total"]==51 and len(first["items"])==50 and len(second["items"])==1
    assert first["items"][0]["title"].endswith("-00") and second["items"][0]["title"].endswith("-50")
    assert s.events.list_events(s.tokens["participant"],query=prefix)["total"]==0


@pytest.mark.concurrency
@pytest.mark.parametrize("iteration",range(3))
def test_concurrent_ticket_type_increases_cannot_exceed_capacity(race_context,iteration):
    s=race_context; _,event=create_event(s,10)
    types=[s.types.save(s.tokens["org"],event["id"],type_data(event,4,name=f"Type{i}")) for i in range(2)]
    barrier=Barrier(2)
    def increase(row):
        barrier.wait(timeout=10)
        try:
            s.types.save(s.tokens["org"],event["id"],type_data(event,6,name=row["name"]),row["id"],row["version"])
            return "PASS"
        except AppError as error: return error.code
    with ThreadPoolExecutor(max_workers=2) as pool: results=list(pool.map(increase,types))
    assert sorted(results)==["CAPACITY_CONFLICT","PASS"]
    with s.uow() as db: assert db.scalar(select(func.sum(TicketType.Quota)).where(TicketType.EventId==event["id"]))==10
