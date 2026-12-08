"""Chỉ chạy thật trên DB test riêng; không mock SQL Server/không fallback SQLite."""
import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
import pytest
from sqlalchemy import text, select, func
from sqlalchemy.orm import Session
from src.config.settings import Settings
from src.db.connection import ConnectionManager, UnitOfWork
from src.db.bootstrap import initialize, verify_schema
from src.db.transactions import admin_mutex, lock_event
from src.models.entities import User, Event
from src.services.security import hash_password

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def manager():
    if os.environ.get("ETM_SQL_TESTS") != "1":
        pytest.skip("Not Run: set ETM_SQL_TESTS=1 with APP_ENV=test and DB_NAME=ETM_Test_*; requires SQL Server/ODBC18")
    settings = Settings.load()
    if settings.app_env != "test" or not settings.database.startswith("ETM_Test_"):
        pytest.fail("Refuse integration writes outside APP_ENV=test / ETM_Test_* database")
    manager = ConnectionManager(settings)
    initialize(manager, twice=True)
    yield manager
    manager.close()


def test_connectivity_and_catalog(manager):
    assert manager.ping()
    assert verify_schema(manager.engine)["tables_verified"] == 11


def test_bootstrap_twice(manager):
    assert initialize(manager, twice=True)["runs"] == 2


def test_real_transaction_rollback(manager):
    email = f"rollback-{uuid4()}@example.invalid"
    with pytest.raises(RuntimeError):
        with manager.uow() as db:
            db.add(User(Email=email, DisplayName="Rollback test", Role="PARTICIPANT", IsActive=False))
            db.flush()
            raise RuntimeError("intentional rollback")
    with manager.uow() as db:
        assert db.scalar(select(func.count()).select_from(User).where(User.Email == email)) == 0


def test_auth_and_dashboard_real_queries(manager):
    from src.services.auth import AuthService, AccessControl
    from src.services.security import SessionStore
    from src.services.dashboard import DashboardService
    from src.utils.errors import AppError
    # Service commits vào savepoints, outer rollback luôn xóa fixture/audit sau test.
    with manager.engine.connect() as connection:
        outer = connection.begin()
        factory = lambda: Session(bind=connection, expire_on_commit=False, join_transaction_mode="create_savepoint")
        try:
            with UnitOfWork(factory) as db:
                email = f"auth-{uuid4()}@example.invalid"
                db.add(User(Email=email, DisplayName="Test Auth", Role="PARTICIPANT", IsActive=True, PasswordHash=hash_password("integration-password-only")))
            uow = lambda: UnitOfWork(factory)
            sessions = SessionStore()
            auth = AuthService(uow, sessions)
            login = auth.login(email, "integration-password-only")
            assert DashboardService(uow, AccessControl(sessions)).load(login.token)["registrations"] == 0
            with pytest.raises(AppError): auth.login(email, "wrong")
            auth.logout(login.token)
            with pytest.raises(AppError): sessions.resolve(login.token)
        finally:
            outer.rollback()


@pytest.mark.concurrency
def test_event_lock_serializes_two_connections(manager):
    # Lock-only foundation; không tuyên bố test reserve vé cuối trước khi workflow tồn tại.
    with manager.uow() as db:
        event_id = db.scalar(select(Event.EventId).where(Event.EventCode == "DEMO-GD1"))
    with manager.engine.connect() as connection:
        tx = connection.begin()
        session = Session(bind=connection)
        lock_event(session, event_id)
        def contender():
            with manager.engine.connect() as second:
                second.execute(text("SET LOCK_TIMEOUT 300"))
                try:
                    second.execute(select(Event).with_hint(Event, "WITH (UPDLOCK,HOLDLOCK)", dialect_name="mssql").where(Event.EventId == event_id))
                except Exception as error:
                    return "1222" in str(error)
                return False
        try:
            with ThreadPoolExecutor(max_workers=1) as pool: assert pool.submit(contender).result(timeout=10)
        finally:
            session.close()
            tx.rollback()
    with manager.uow() as db: assert lock_event(db, event_id).EventId == event_id


@pytest.mark.concurrency
def test_admin_mutex_is_transaction_scoped(manager):
    with manager.uow() as db:
        admin_mutex(db)
        def contender():
            with manager.uow() as other:
                return other.scalar(text("DECLARE @r INT; EXEC @r=sys.sp_getapplock @Resource=N'ETM_ADMIN_MUTATION', @LockMode='Exclusive', @LockOwner='Transaction', @LockTimeout=100; SELECT @r;"))
        with ThreadPoolExecutor(max_workers=1) as pool: assert pool.submit(contender).result(timeout=10) < 0
    with manager.uow() as db: admin_mutex(db)
