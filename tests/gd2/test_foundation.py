from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import json
import pytest
from sqlalchemy import select
from sqlalchemy.dialects import mssql
from sqlalchemy.orm import configure_mappers
from sqlalchemy.exc import OperationalError, IntegrityError
from src.config.settings import Settings, ROOT
from src.models.entities import Base, User, Event
from src.db.connection import UnitOfWork, ConnectionManager
from src.db.bootstrap import split_batches
from src.db.transactions import validate_transition, PAYMENT_TRANSITIONS
from src.repositories.foundation import event_scope, DashboardRepository
from src.services.security import hash_password, verify_password, SessionStore, LoginThrottle
from src.services.auth import AuthService, AccessControl
from src.services.users import UserService, validate_user
from src.services.dashboard import DashboardService
from src.utils.errors import AppError

pytestmark = pytest.mark.unit


def user(role="PARTICIPANT", active=True, ident=7):
    return SimpleNamespace(UserId=ident, Email="unit@example.invalid", DisplayName="Nguyễn Văn An", Role=role,
        IsActive=active, PasswordHash=hash_password("unit-test-password-only"), RowVersion=b"12345678")


@contextmanager
def fake_uow():
    yield MagicMock()


def test_config_defaults_and_environment_precedence(tmp_path):
    file = tmp_path / "env"
    file.write_text("DB_SERVER=from-file\nDB_CONNECT_TIMEOUT=8\n", encoding="utf-8")
    settings = Settings.load({"DB_SERVER": "from-env"}, file)
    assert settings.server == "from-env" and settings.timeout == 8
    assert settings.encrypt and not settings.trust_certificate


@pytest.mark.parametrize("values", [{"app_env":"production", "trust_certificate":True}, {"app_env":"production", "encrypt":False}, {"database":"x;DROP"}, {"timeout":0}, {"trusted_connection":False}])
def test_reject_unsafe_config(values):
    with pytest.raises(ValueError): Settings(**values)


def test_odbc_escapes_and_settings_repr_hides_secrets():
    settings = Settings(trusted_connection=False, username="u;id", password="test}secret;")
    assert "PWD={test}}secret;}" in settings.odbc_string()
    assert "secret" not in repr(settings) and "u;id" not in repr(settings)


def test_invalid_boolean_rejected(tmp_path):
    with pytest.raises(ValueError): Settings.load({"DB_ENCRYPT":"perhaps"}, tmp_path/"missing")


def test_orm_matches_manifest_and_fk_constraints():
    configure_mappers()
    manifest = json.loads((ROOT / "database/schema_manifest.json").read_text(encoding="utf-8"))
    assert len(Base.metadata.tables) == 11
    for name, spec in manifest.items():
        table = Base.metadata.tables[f"dbo.{name}"]
        assert list(table.columns.keys()) == [c[0] for c in spec["columns"]]
        for name, sqltype, nullable, default, _ in spec["columns"]:
            column = table.c[name]
            assert column.nullable == nullable
            assert (str(column.server_default.arg) if column.server_default and hasattr(column.server_default, "arg") else None) == default
        for constraint in spec["constraints"]:
            assert constraint.split()[1] in {c.name for c in table.constraints}
        assert len(table.foreign_key_constraints) == sum("FOREIGN KEY" in c for c in spec["constraints"])
    assert User.__mapper__.version_id_col is User.__table__.c.RowVersion


def test_every_model_compiles_for_sql_server():
    from sqlalchemy.schema import CreateTable
    for table in Base.metadata.sorted_tables:
        sql = str(CreateTable(table).compile(dialect=mssql.dialect()))
        assert "ROWVERSION" in sql and "IDENTITY" in sql


def test_go_split_handles_strings_comments_and_unicode():
    source = "SELECT N'Việt\nGO\nNam';\nGO -- actual\n/*\nGO\n*/\nSELECT 2;\nGO\n"
    batches = split_batches(source)
    assert len(batches) == 2 and "Việt\nGO" in batches[0] and "SELECT 2" in batches[1]
    with pytest.raises(AppError): split_batches("SELECT 'unfinished")


def test_existing_sql_all_batches_are_readable():
    for file in (ROOT / "database").glob("*.sql"):
        assert split_batches(file.read_text(encoding="utf-8"))


def test_uow_success_owns_begin_and_close():
    session = MagicMock()
    with UnitOfWork(lambda: session) as db:
        assert db is session
    session.begin.assert_called_once()
    session.close.assert_called_once()
    assert session.begin.return_value.__exit__.call_args.args[0] is None


@pytest.mark.parametrize("error,code", [(RuntimeError("injected"),None), (OperationalError("secret sql", {}, Exception("secret password")), "DB_UNAVAILABLE"), (IntegrityError("secret",{},Exception()),"DATA_CONFLICT")])
def test_uow_failure_rolls_back_via_transaction_context(error, code):
    session = MagicMock()
    with pytest.raises(AppError if code else RuntimeError) as caught:
        with UnitOfWork(lambda: session): raise error
    assert session.begin.return_value.__exit__.call_args.args[0] is type(error)
    session.close.assert_called_once()
    if code:
        assert caught.value.code == code
        assert "secret" not in str(caught.value)


def test_connection_driver_missing_is_safe():
    manager = ConnectionManager(Settings(driver="missing-driver-test"))
    try:
        with pytest.raises(AppError, match="Chưa cài"): manager.ping()
    finally: manager.close()


def test_password_hash_and_invalid_hash():
    encoded = hash_password("test-password-123")
    assert encoded.startswith("$argon2id$") and "test-password" not in encoded
    assert verify_password(encoded, "test-password-123")
    assert not verify_password(encoded, "wrong")
    assert not verify_password("invalid", "wrong")
    with pytest.raises(AppError): hash_password("short")


def test_login_success_after_audit_commit():
    account, sessions = user(), SessionStore()
    with patch("src.services.auth.UserRepository") as repo, patch("src.services.auth.audit") as audit:
        repo.return_value.by_email.return_value = account
        result = AuthService(fake_uow, sessions).login(" UNIT@example.invalid ", "unit-test-password-only")
    assert sessions.resolve(result.token) == account.UserId
    assert "token=" not in repr(result)
    assert audit.call_args.args[2] == "Success"


@pytest.mark.parametrize("exists,active,password", [(True,True,"wrong"),(True,False,"unit-test-password-only"),(False,False,"wrong")])
def test_invalid_login_never_creates_session(exists, active, password):
    sessions = SessionStore()
    with patch("src.services.auth.UserRepository") as repo:
        repo.return_value.by_email.return_value = user(active=active) if exists else None
        with pytest.raises(AppError) as error: AuthService(fake_uow, sessions).login("unit@example.invalid", password)
    assert error.value.code == "AUTH_INVALID" and not sessions._sessions


def test_logout_and_expiry():
    sessions = SessionStore()
    login = sessions.create(user())
    AuthService(fake_uow, sessions).logout(login.token)
    with pytest.raises(AppError): sessions.resolve(login.token)
    login = sessions.create(user())
    sessions._sessions[login.token] = (login.user_id, 0)
    with pytest.raises(AppError): sessions.resolve(login.token)


def test_logout_revoked_even_if_audit_database_fails():
    sessions = SessionStore()
    login = sessions.create(user())
    @contextmanager
    def unavailable(): raise AppError("DB_UNAVAILABLE", "Offline"); yield
    with pytest.raises(AppError): AuthService(unavailable, sessions).logout(login.token)
    with pytest.raises(AppError): sessions.resolve(login.token)


def test_throttle_five_attempts():
    limiter = LoginThrottle()
    for _ in range(5): limiter.failed(b"hashed-email")
    assert limiter.blocked(b"hashed-email")
    limiter.clear(b"hashed-email")
    assert not limiter.blocked(b"hashed-email")


@pytest.mark.parametrize("role,allowed", [("ADMINISTRATOR",True),("ORGANIZER",False),("PARTICIPANT",False)])
def test_admin_permission_rechecked_from_database(role, allowed):
    account = user(role=role)
    sessions = SessionStore()
    token = sessions.create(account).token
    with patch("src.services.auth.UserRepository") as repo:
        repo.return_value.get.return_value = account
        access = AccessControl(sessions)
        if allowed: assert access.current(MagicMock(), token, admin=True) is account
        else:
            with pytest.raises(AppError) as e: access.current(MagicMock(), token, admin=True)
            assert e.value.code == "FORBIDDEN"


def test_disabled_user_revokes_existing_session():
    account, sessions = user(), SessionStore()
    token = sessions.create(account).token
    account.IsActive = False
    with patch("src.services.auth.UserRepository") as repo:
        repo.return_value.get.return_value = account
        with pytest.raises(AppError): AccessControl(sessions).current(MagicMock(), token)
    with pytest.raises(AppError): sessions.resolve(token)


@pytest.mark.parametrize("role,owner,assigned,allowed", [("ADMINISTRATOR",False,False,True),("ORGANIZER",True,False,True),("ORGANIZER",False,True,True),("ORGANIZER",False,False,False),("PARTICIPANT",True,True,False)])
def test_event_organizers_scope(role, owner, assigned, allowed):
    account = user(role=role)
    sessions = SessionStore()
    token = sessions.create(account).token
    db = MagicMock()
    db.get.return_value = SimpleNamespace(OwnerId=account.UserId if owner else 999)
    db.scalar.return_value = 1 if assigned else None
    with patch("src.services.auth.UserRepository") as repo:
        repo.return_value.get.return_value = account
        if allowed: assert AccessControl(sessions).require_event(db, token, 1) is db.get.return_value
        else:
            with pytest.raises(AppError): AccessControl(sessions).require_event(db, token, 1)


def test_user_validation_and_forbidden_service_call():
    assert validate_user(" A@EXAMPLE.INVALID ", " An ", "PARTICIPANT") == ("a@example.invalid", "An")
    with pytest.raises(AppError): validate_user("bad", "An", "PARTICIPANT")
    access = MagicMock()
    access.current.side_effect = AppError("FORBIDDEN", "Denied")
    service = UserService(fake_uow, access)
    with pytest.raises(AppError): service.list_users("forged-token")
    with pytest.raises(AppError): service.create("forged-token", "a@b.invalid", "A", "ADMINISTRATOR", True, "test-password-123")


def test_user_create_hash_and_dto_redaction():
    account = user(role="ADMINISTRATOR")
    access = MagicMock()
    access.current.return_value = account
    with patch("src.services.users.UserRepository") as repo, patch("src.services.users.admin_mutex"):
        repo.return_value.by_email.return_value = None
        repo.return_value.add.return_value = account
        result = UserService(fake_uow, access).create("token", "new@example.invalid", "New", "PARTICIPANT", True, "test-password-123")
        assert repo.return_value.add.call_args.kwargs["PasswordHash"].startswith("$argon2id$")
        assert "PasswordHash" not in result and "password" not in str(result)


@pytest.mark.parametrize("case,code", [("last_admin","LAST_ADMIN"),("stale","STALE_DATA"),("owner","OWNER_TRANSFER_REQUIRED")])
def test_user_update_guards(case, code):
    account = user(role="ORGANIZER" if case == "owner" else "ADMINISTRATOR")
    access = MagicMock()
    access.current.return_value = account
    with patch("src.services.users.UserRepository") as repo, patch("src.services.users.admin_mutex"):
        repo.return_value.get.return_value = account
        repo.return_value.by_email.return_value = account
        repo.return_value.active_admin_count.return_value = 1
        repo.return_value.has_event_assignment.return_value = True
        with pytest.raises(AppError) as error:
            UserService(fake_uow, access).update("token", 7, account.Email, account.DisplayName, "PARTICIPANT", False,
                "badversion" if case == "stale" else account.RowVersion.hex())
    assert error.value.code == code


@pytest.mark.parametrize("role,sql_fragment", [("ADMINISTRATOR","IS NOT NULL"),("ORGANIZER","EventOrganizers"),("PARTICIPANT","Registrations")])
def test_dashboard_scope_query_is_role_specific(role, sql_fragment):
    sql = str(select(Event.EventId).where(event_scope(user(role=role))).compile(dialect=mssql.dialect()))
    assert sql_fragment in sql
    if role != "ADMINISTRATOR": assert "UserId" in sql or "OwnerId" in sql


def test_dashboard_uses_fact_queries_and_no_example_metrics():
    db = MagicMock()
    db.scalar.side_effect = [2, 3, 5, 1]
    db.scalars.return_value.all.return_value = []
    result = DashboardRepository(db).metrics(user())
    assert result == dict(events=2, registrations=3, tickets=5, checkins=1, recent=[])
    assert db.scalar.call_count == 4
    for call in db.scalar.call_args_list:
        sql = str(call.args[0].compile(dialect=mssql.dialect()))
        assert "UserId" in sql


def test_dashboard_denies_missing_session_before_query():
    access = MagicMock()
    access.current.side_effect = AppError("SESSION_EXPIRED", "Denied")
    with patch("src.services.dashboard.DashboardRepository") as repo:
        with pytest.raises(AppError): DashboardService(fake_uow, access).load("forged")
        repo.assert_not_called()


def test_payment_foundation_disallows_terminal_state_reactivation():
    validate_transition("Pending", "Paid", PAYMENT_TRANSITIONS)
    with pytest.raises(AppError): validate_transition("Refunded", "Paid", PAYMENT_TRANSITIONS)


def test_successful_user_edit_enable_disable_and_revoke():
    account, access = user(), MagicMock()
    access.current.return_value = user(role="ADMINISTRATOR", ident=1)
    with patch("src.services.users.UserRepository") as repo, patch("src.services.users.admin_mutex"):
        repo.return_value.get.return_value = account
        repo.return_value.by_email.return_value = account
        service = UserService(fake_uow, access)
        result = service.update("token", 7, account.Email, "Tên mới", "ORGANIZER", False, account.RowVersion.hex())
        assert result["name"] == "Tên mới" and not result["active"] and result["role"] == "ORGANIZER"
        access.sessions.revoke_user.assert_called_with(7)
        service.update("token", 7, account.Email, "Tên mới", "ORGANIZER", True, account.RowVersion.hex())
        assert account.IsActive


def test_bootstrap_admin_hashes_and_rejects_existing_admin():
    from src.services.bootstrap_admin import setup_initial_admin
    manager, account = MagicMock(), user(role="ADMINISTRATOR", active=False)
    manager.uow = fake_uow
    with patch("src.services.bootstrap_admin.UserRepository") as repo, patch("src.services.bootstrap_admin.admin_mutex"):
        repo.return_value.active_admin_count.return_value = 1
        with pytest.raises(AppError) as e: setup_initial_admin(manager, account.Email, "Admin", "unit-password-123")
        assert e.value.code == "ADMIN_EXISTS"
        repo.return_value.active_admin_count.return_value = 0
        repo.return_value.by_email.return_value = account
        assert setup_initial_admin(manager, account.Email, "Admin", "unit-password-123")
        assert account.IsActive and verify_password(account.PasswordHash, "unit-password-123")


def test_cli_help_and_production_config_failure(capsys, monkeypatch):
    from src.main import main
    with pytest.raises(SystemExit) as result: main(["--help"])
    assert result.value.code == 0
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("DB_TRUST_SERVER_CERTIFICATE", "yes")
    assert main(["--diagnose"]) == 2
    assert "CONFIG_INVALID" in capsys.readouterr().err


def test_sql_server_normalized_checks_match_original_contract():
    from src.db.schema_compare import same_check, normal_form
    assert same_check("([Status]=N'Paid' OR [Status]=N'Pending')", "Status IN (N'Pending', N'Paid')")
    assert same_check("([Quantity]>=(1) AND [Quantity]<=(100))", "Quantity BETWEEN 1 AND 100")
    assert same_check("[Status]<>N'Paid' AND [Status]<>N'Refunded'", "Status NOT IN (N'Refunded',N'Paid')")
    assert not same_check("Quantity > 0", "Quantity >= 0")
    manifest = json.loads((ROOT / "database/schema_manifest.json").read_text(encoding="utf-8"))
    for spec in manifest.values():
        for con in spec["constraints"]:
            if " CHECK (" in con:
                assert normal_form(con.split(" CHECK (",1)[1][:-1])
