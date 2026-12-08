"""Kiểm chứng SQL thật mở rộng; fixtures rollback trong DB test, không mock."""
from contextlib import contextmanager
from types import SimpleNamespace
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from secrets import token_urlsafe, token_bytes
import hashlib
import pytest
from sqlalchemy.orm import Session
from src.db.connection import UnitOfWork
from src.models.entities import User, Event, EventOrganizer, TicketType, Registration, RegistrationDetail, Ticket, CheckIn
from src.services.bootstrap_admin import setup_initial_admin
from src.services.auth import AuthService, AccessControl
from src.services.security import SessionStore
from src.services.users import UserService
from src.services.dashboard import DashboardService
from src.utils.errors import AppError
from test_sql_server import manager

pytestmark = pytest.mark.integration


@pytest.fixture
def sandbox(manager):
    with manager.engine.connect() as connection:
        outer = connection.begin()
        factory = lambda: Session(bind=connection,expire_on_commit=False,join_transaction_mode="create_savepoint")
        try:
            yield SimpleNamespace(uow=lambda: UnitOfWork(factory))
        finally:
            outer.rollback()


def test_real_admin_bootstrap_user_management_auth_and_rbac(sandbox):
    secret = "Etm1!" + token_urlsafe(24)
    email = f"admin-{uuid4()}@example.invalid"
    assert setup_initial_admin(sandbox,email,"Disposable Admin",secret)
    with pytest.raises(AppError) as error: setup_initial_admin(sandbox,email,"Admin",secret)
    assert error.value.code == "ADMIN_EXISTS"
    store = SessionStore()
    auth, access = AuthService(sandbox.uow,store), AccessControl(store)
    admin = auth.login(email,secret)
    assert admin.role == "ADMINISTRATOR"
    service = UserService(sandbox.uow,access)
    participant = service.create(admin.token,f"participant-{uuid4()}@example.invalid","Participant","PARTICIPANT",True,secret)
    organizer = service.create(admin.token,f"organizer-{uuid4()}@example.invalid","Organizer","ORGANIZER",True,secret)
    p_login, o_login = auth.login(participant["email"],secret), auth.login(organizer["email"],secret)
    for token in (p_login.token,o_login.token):
        with pytest.raises(AppError) as error: service.list_users(token)
        assert error.value.code == "FORBIDDEN"
    assert service.list_users(admin.token,participant["email"])[0]["id"] == participant["id"]
    with pytest.raises(AppError): auth.login(email,"incorrect")
    updated = service.update(admin.token,participant["id"],participant["email"],"Đã khóa","PARTICIPANT",False,participant["version"])
    with pytest.raises(AppError): auth.login(participant["email"],secret)
    with pytest.raises(AppError): store.resolve(p_login.token)
    updated = service.update(admin.token,participant["id"],participant["email"],"Mở lại","ORGANIZER",True,updated["version"])
    assert auth.login(updated["email"],secret).role == "ORGANIZER"
    with sandbox.uow() as db:
        account = db.get(User,participant["id"])
        assert account.PasswordHash.startswith("$argon2id$") and account.PasswordHash != secret
    with pytest.raises(AppError) as error:
        row = service.list_users(admin.token,email)[0]
        service.update(admin.token,row["id"],email,row["name"],"PARTICIPANT",False,row["version"])
    assert error.value.code == "LAST_ADMIN"
    auth.logout(admin.token)
    with pytest.raises(AppError): service.list_users(admin.token)


def test_real_event_assignments_and_participant_dashboard_isolation(sandbox):
    secret = "Etm1!"+token_urlsafe(24)
    email = f"dashboard-admin-{uuid4()}@example.invalid"
    setup_initial_admin(sandbox,email,"Dashboard Admin",secret)
    store = SessionStore()
    auth, access = AuthService(sandbox.uow,store), AccessControl(store)
    admin = auth.login(email,secret)
    users = UserService(sandbox.uow,access)
    organizer = users.create(admin.token,f"org-{uuid4()}@example.invalid","Org","ORGANIZER",True,secret)
    outsider = users.create(admin.token,f"other-org-{uuid4()}@example.invalid","Other","ORGANIZER",True,secret)
    people = [users.create(admin.token,f"p-{uuid4()}@example.invalid",f"P{i}","PARTICIPANT",True,secret) for i in range(2)]
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    event_ids = []
    with sandbox.uow() as db:
        for i, person in enumerate(people):
            event = Event(EventCode=f"TEST-{uuid4().hex}",Title=f"Event {i}",Venue="Fixture",OrganizerName="Test",OwnerId=organizer["id"] if i==0 else admin.user_id,
                StartsAt=now+timedelta(hours=1),EndsAt=now+timedelta(hours=3),RegistrationOpensAt=now-timedelta(hours=1),RegistrationClosesAt=now+timedelta(minutes=30),Capacity=10,Status="Published")
            db.add(event); db.flush(); event_ids.append(event.EventId)
            if i==1: db.add(EventOrganizer(EventId=event.EventId,UserId=organizer["id"]))
            kind = TicketType(EventId=event.EventId,Name="Free",Price=0,Quota=10,SalesOpensAt=event.RegistrationOpensAt,SalesClosesAt=event.RegistrationClosesAt,IsActive=True)
            db.add(kind); db.flush()
            registration = Registration(UserId=person["id"],EventId=event.EventId,RequestKey=uuid4(),Status="Confirmed",TotalAmount=0,ExpiresAt=now+timedelta(minutes=15),ConfirmedAt=now)
            db.add(registration); db.flush()
            detail = RegistrationDetail(RegistrationId=registration.RegistrationId,EventId=event.EventId,TicketTypeId=kind.TicketTypeId,Quantity=1,UnitPrice=0)
            db.add(detail); db.flush()
            ticket = Ticket(RegistrationDetailId=detail.RegistrationDetailId,EventId=event.EventId,TicketTypeId=kind.TicketTypeId,DetailQuantity=1,Ordinal=1,QRTokenHash=hashlib.sha256(token_bytes(32)).digest(),Status="Used" if i==0 else "Active")
            db.add(ticket); db.flush()
            if i==0: db.add(CheckIn(TicketId=ticket.TicketId,EventId=event.EventId,CheckedInBy=admin.user_id))
    dashboard = DashboardService(sandbox.uow,access)
    for i,person in enumerate(people):
        login = auth.login(person["email"],secret)
        metrics = dashboard.load(login.token)
        assert (metrics["events"],metrics["registrations"],metrics["tickets"],metrics["checkins"]) == (1,1,1,1 if i==0 else 0)
        assert metrics["recent"][0]["title"] == f"Event {i}"
    org_login = auth.login(organizer["email"],secret)
    with sandbox.uow() as db:
        for ident in event_ids: assert access.require_event(db,org_login.token,ident).EventId == ident
    with pytest.raises(AppError) as error:
        users.update(admin.token,organizer["id"],organizer["email"],"Org","PARTICIPANT",True,organizer["version"])
    assert error.value.code == "OWNER_TRANSFER_REQUIRED"
    assert dashboard.load(org_login.token)["registrations"] == 2
    outsider_login = auth.login(outsider["email"],secret)
    assert dashboard.load(outsider_login.token)["events"] == 0
    with sandbox.uow() as db:
        with pytest.raises(AppError): access.require_event(db,outsider_login.token,event_ids[0])
