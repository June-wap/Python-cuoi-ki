from contextlib import contextmanager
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
from src.services.events import CatalogService,EventService,TicketTypeService


@pytest.fixture(scope="module")
def gd3_manager():
    if os.environ.get("ETM_SQL_TESTS")!="1": pytest.skip("NOT RUN: enable SQL Server tests with ETM_SQL_TESTS=1")
    settings=Settings.load()
    if settings.app_env!="test" or not settings.database.startswith("ETM_Test_"): pytest.fail("Refuse writes outside ETM_Test_* / APP_ENV=test")
    manager=ConnectionManager(settings)
    initialize(manager,twice=True); migrate_gd3(manager); migrate_gd3(manager)
    yield manager
    manager.close()


def service_context(uow):
    store=SessionStore(); access=AccessControl(store)
    with uow() as db:
        users={}
        for key,role in [("admin","ADMINISTRATOR"),("org","ORGANIZER"),("other","ORGANIZER"),("participant","PARTICIPANT")]:
            row=User(Email=f"gd3-{uuid4()}@example.invalid",DisplayName=key,Role=role,IsActive=True,PasswordHash=hash_password("Etm1!"+token_urlsafe(24)))
            db.add(row); db.flush(); users[key]=row
    return SimpleNamespace(uow=uow,store=store,access=access,users=users,tokens={k:store.create(v).token for k,v in users.items()},
        categories=CatalogService(uow,access,"category"),venues=CatalogService(uow,access,"venue"),events=EventService(uow,access),types=TicketTypeService(uow,access))


@pytest.fixture
def s(gd3_manager):
    with gd3_manager.engine.connect() as conn:
        outer=conn.begin()
        factory=lambda:Session(bind=conn,expire_on_commit=False,join_transaction_mode="create_savepoint")
        try: yield service_context(lambda:UnitOfWork(factory))
        finally: outer.rollback()


@pytest.fixture(scope="module")
def race_context(gd3_manager):
    # Separate persistent test DB prevents disposable committed admins from affecting GD2 tests.
    manager=ConnectionManager(replace(gd3_manager.settings,database="ETM_Test_GD3Race_"+uuid4().hex[:10]))
    initialize(manager); migrate_gd3(manager)
    yield service_context(manager.uow)
    manager.close()
