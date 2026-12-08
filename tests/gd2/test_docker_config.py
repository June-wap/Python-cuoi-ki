from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest
from src.config.settings import Settings, ROOT
from src.db.bootstrap import catalog_type
from src.db.diagnostics import connection_error, wait_for_server
from src.utils.errors import AppError

pytestmark = pytest.mark.unit


def test_sa_secret_is_shared_without_duplicate_password(tmp_path):
    env = tmp_path / "env"
    env.write_text("DB_SERVER=127.0.0.1,14333\nDB_TRUSTED_CONNECTION=no\nDB_USER=sa\nDB_PASSWORD=\nMSSQL_SA_PASSWORD='test$literal${untouched}'\n",encoding="utf-8")
    settings = Settings.load({}, env)
    assert settings.password == "test$literal${untouched}"
    assert "test$literal" not in repr(settings)
    assert settings.server == "127.0.0.1,14333"


def test_conflicting_sa_secrets_are_rejected(tmp_path):
    env = tmp_path / "env"
    env.write_text("DB_TRUSTED_CONNECTION=no\nDB_USER=sa\nDB_PASSWORD=one\nMSSQL_SA_PASSWORD=two\n",encoding="utf-8")
    with pytest.raises(ValueError,match="khác nhau"): Settings.load({},env)


def test_environment_secret_overrides_dotenv(tmp_path):
    env = tmp_path / "env"
    env.write_text("DB_TRUSTED_CONNECTION=no\nDB_USER=sa\nMSSQL_SA_PASSWORD=local\n",encoding="utf-8")
    assert Settings.load({"MSSQL_SA_PASSWORD":"environment"},env).password == "environment"
    assert Settings(trusted_connection=False,username="appuser",password="separate").password == "separate"


@pytest.mark.parametrize("raw,code", [("[28000] Login failed 18456 secret-value","DB_AUTH_FAILED"), ("SSL Provider certificate secret-value","DB_TLS_ERROR"), ("08001 TCP Provider secret-value","DB_NOT_READY"), ("IM002 secret-value","DRIVER_MISSING"), ("4060 secret-value","DB_NOT_INITIALIZED")])
def test_odbc_errors_are_classified_without_leaking_details(raw,code):
    error = connection_error(Exception(raw))
    assert error.code == code and "secret-value" not in str(error)


def test_master_readiness_closes_connection():
    settings = Settings()
    with patch("src.db.diagnostics.pyodbc") as odbc:
        odbc.drivers.return_value = [settings.driver]
        connection = odbc.connect.return_value
        connection.cursor.return_value.execute.return_value.fetchone.return_value = [1]
        assert wait_for_server(settings,1)["database"] == "master"
        assert "DATABASE={master}" in odbc.connect.call_args.args[0]
        connection.close.assert_called_once()


def test_readiness_missing_driver_is_actionable():
    with patch("src.db.diagnostics.pyodbc.drivers",return_value=[]):
        with pytest.raises(AppError) as e: wait_for_server(Settings(),1)
    assert e.value.code == "DRIVER_MISSING"


def test_catalog_preserves_lengths_and_datetime_scale():
    assert catalog_type("nvarchar",508,0,0) == "NVARCHAR(254)"
    assert catalog_type("nvarchar",-1,0,0) == "NVARCHAR(MAX)"
    assert catalog_type("datetime2",7,0,3) == "DATETIME2(3)"
    assert catalog_type("decimal",9,18,2) == "DECIMAL(18,2)"
    assert catalog_type("timestamp",8,0,0) == "ROWVERSION"


def test_compose_and_setup_preserve_storage_and_local_binding():
    compose = (ROOT/"docker-compose.yml").read_text(encoding="utf-8")
    script = (ROOT/"setup_docker_db.ps1").read_text(encoding="utf-8")
    assert '127.0.0.1:14333:1433' in compose
    assert 'sqlserver_data:/var/opt/mssql' in compose
    assert '${MSSQL_SA_PASSWORD:?' in compose
    assert 'privileged:' not in compose and 'healthcheck:' not in compose
    assert '--no-recreate' in script and 'ReuseExistingData' in script
    assert 'down -v' not in script and 'volume rm' not in script


def test_admin_count_and_assignment_queries_use_valid_tsql():
    from src.repositories.foundation import UserRepository
    from sqlalchemy.dialects import mssql
    session = MagicMock()
    session.scalar.return_value = None
    repo = UserRepository(session)
    repo.active_admin_count()
    sql = str(session.scalar.call_args.args[0].compile(dialect=mssql.dialect()))
    assert 'IS 1' not in sql and '= 1' in sql
    repo.has_event_assignment(1)
    for call in session.scalar.call_args_list[1:]:
        sql = str(call.args[0].compile(dialect=mssql.dialect()))
        assert 'SELECT EXISTS' not in sql and 'TOP' in sql
