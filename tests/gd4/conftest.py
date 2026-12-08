from dataclasses import replace
from types import SimpleNamespace
from secrets import token_urlsafe
from uuid import uuid4
import os
import pytest
from sqlalchemy.orm import Session
from src.config.settings import Settings
from src.db.connection import ConnectionManager,UnitOfWork
from src.db.bootstrap import initialize
from src.db.gd3_migration import migrate_gd3
from src.models.entities import User
from src.services.security import SessionStore,hash_password
from src.services.auth import AccessControl
from src.services.events import EventService,CatalogService,TicketTypeService
from src.services.registrations import RegistrationService,PaymentService
from src.services.tickets import TicketService


@pytest.fixture(scope="module")
def gd4_manager():
    if os.environ.get("ETM_SQL_TESTS")!="1": pytest.skip("NOT RUN: enable real SQL Server integration")
    settings=Settings.load()
    if settings.app_env!="test" or not settings.database.startswith("ETM_Test_"): pytest.fail("Only ETM_Test_* / APP_ENV=test")
    manager=ConnectionManager(settings); initialize(manager); migrate_gd3(manager)
    yield manager
    manager.close()


def context(uow):
    store=SessionStore(); access=AccessControl(store)
    with uow() as db:
        users={}
        for key,role in [("admin","ADMINISTRATOR"),("org","ORGANIZER"),("other","ORGANIZER"),("p1","PARTICIPANT"),("p2","PARTICIPANT")]:
            row=User(Email=f"gd4-{uuid4()}@example.invalid",DisplayName=key,Role=role,IsActive=True,PasswordHash=hash_password("Etm1!"+token_urlsafe(24)))
            db.add(row); db.flush(); users[key]=row
    w=RegistrationService(uow,access)
    return SimpleNamespace(uow=uow,users=users,store=store,access=access,tokens={k:store.create(v).token for k,v in users.items()},
        categories=CatalogService(uow,access,"category"),venues=CatalogService(uow,access,"venue"),events=EventService(uow,access),types=TicketTypeService(uow,access),
        registrations=w,payments=PaymentService(w),tickets=TicketService(w))


@pytest.fixture
def s4(gd4_manager):
    with gd4_manager.engine.connect() as connection:
        outer=connection.begin()
        factory=lambda:Session(bind=connection,expire_on_commit=False,join_transaction_mode="create_savepoint")
        try: yield context(lambda:UnitOfWork(factory))
        finally: outer.rollback()


@pytest.fixture(scope="module")
def race4(gd4_manager):
    manager=ConnectionManager(replace(gd4_manager.settings,database="ETM_Test_GD4Race_"+uuid4().hex[:10]))
    initialize(manager); migrate_gd3(manager)
    c=context(manager.uow); c.manager=manager
    yield c
    manager.close()
