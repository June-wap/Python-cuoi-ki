from dataclasses import dataclass, field
from pathlib import Path
import os
import re
import sys
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[2]
# Bundled immutable assets and external machine configuration have different roots.
CONFIG_ROOT = Path(sys.executable).resolve().parent if getattr(sys,"frozen",False) else ROOT


@dataclass(frozen=True)
class Settings:
    app_env: str = "development"
    server: str = r"localhost\SQLEXPRESS"
    database: str = "EventTicketManagementDB"
    driver: str = "ODBC Driver 18 for SQL Server"
    trusted_connection: bool = True
    username: str = field(default="", repr=False)
    password: str = field(default="", repr=False)
    encrypt: bool = True
    trust_certificate: bool = False
    timeout: int = 5
    session_minutes: int = 30
    reservation_minutes: int = 15

    def __post_init__(self):
        if self.app_env not in {"development", "test", "production"}:
            raise ValueError("APP_ENV không hợp lệ")
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,127}", self.database):
            raise ValueError("DB_NAME chỉ chấp nhận chữ, số, dấu gạch dưới")
        if not self.server or not self.driver or not 1 <= self.timeout <= 60 or not 1 <= self.session_minutes <= 1440:
            raise ValueError("Cấu hình kết nối/session không hợp lệ")
        if self.app_env == "production" and (not self.encrypt or self.trust_certificate):
            raise ValueError("Production bắt buộc TLS và xác minh certificate")
        if not 1 <= self.reservation_minutes <= 1440:
            raise ValueError("RESERVATION_TTL_MINUTES phải từ 1 đến 1440")
        if not self.trusted_connection and (not self.username or not self.password):
            raise ValueError("SQL Authentication cần DB_USER và DB_PASSWORD")

    @classmethod
    def load(cls, env=None, env_file=None):
        values = dict(dotenv_values(env_file or CONFIG_ROOT / ".env", interpolate=False))
        values.update(os.environ if env is None else env)
        def flag(key, default):
            value = str(values.get(key, default)).lower()
            if value not in {"yes", "no", "true", "false", "1", "0"}:
                raise ValueError(f"{key} phải là yes/no")
            return value in {"yes", "true", "1"}
        trusted = flag("DB_TRUSTED_CONNECTION", "yes")
        username = values.get("DB_USER", "")
        password = values.get("DB_PASSWORD", "")
        docker_password = values.get("MSSQL_SA_PASSWORD", "")
        if not trusted and username.lower() == "sa" and docker_password:
            if password and password != docker_password:
                raise ValueError("DB_PASSWORD và MSSQL_SA_PASSWORD khác nhau cho sa. Giữ một nguồn secret hoặc cấu hình nhất quán.")
            password = docker_password
        return cls(app_env=values.get("APP_ENV", "development"), server=values.get("DB_SERVER", r"localhost\SQLEXPRESS"),
                   database=values.get("DB_NAME", "EventTicketManagementDB"), driver=values.get("DB_DRIVER", "ODBC Driver 18 for SQL Server"),
                   trusted_connection=trusted, username=username, password=password,
                   encrypt=flag("DB_ENCRYPT", "yes"), trust_certificate=flag("DB_TRUST_SERVER_CERTIFICATE", "no"),
                   timeout=int(values.get("DB_CONNECT_TIMEOUT", "5")), session_minutes=int(values.get("SESSION_TTL_MINUTES", "30")),
                   reservation_minutes=int(values.get("RESERVATION_TTL_MINUTES","15")))

    def odbc_string(self, database=None):
        def quote(value):
            return "{" + str(value).replace("}", "}}") + "}"
        parts = [f"DRIVER={quote(self.driver)}", f"SERVER={quote(self.server)}", f"DATABASE={quote(database or self.database)}",
                 f"Encrypt={'yes' if self.encrypt else 'no'}", f"TrustServerCertificate={'yes' if self.trust_certificate else 'no'}"]
        parts += ["Trusted_Connection=yes"] if self.trusted_connection else [f"UID={quote(self.username)}", f"PWD={quote(self.password)}"]
        return ";".join(parts)
