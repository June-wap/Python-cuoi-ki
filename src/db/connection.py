from contextlib import contextmanager
from uuid import uuid4
import pyodbc
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import SQLAlchemyError, IntegrityError
from sqlalchemy.orm.exc import StaleDataError
from src.utils.errors import AppError
from src.utils.logging_config import record
from src.db.diagnostics import connection_error


class ConnectionManager:
    def __init__(self, settings):
        self.settings = settings
        self.engine = create_engine(URL.create("mssql+pyodbc", query={"odbc_connect": settings.odbc_string()}),
            pool_pre_ping=True, pool_recycle=1800, hide_parameters=True,
            connect_args={"timeout": settings.timeout}, echo=False)
        self.session_factory = sessionmaker(self.engine, expire_on_commit=False)

    def uow(self):
        return UnitOfWork(self.session_factory)

    def ping(self):
        if self.settings.driver not in pyodbc.drivers():
            raise AppError("DRIVER_MISSING", f"Chưa cài {self.settings.driver} (x64). Xem hướng dẫn GD2.")
        with self.uow() as session:
            return session.scalar(text("SELECT 1")) == 1

    def close(self):
        self.engine.dispose()


class UnitOfWork:
    """Một session mới mỗi command/thread; commit một lần hoặc rollback toàn bộ."""
    def __init__(self, factory):
        self.factory = factory

    @contextmanager
    def __call__(self):
        session = self.factory()
        try:
            with session.begin():
                yield session
        except AppError:
            raise
        except StaleDataError:
            raise AppError("STALE_DATA", "Dữ liệu đã thay đổi. Hãy tải lại trước khi lưu.") from None
        except IntegrityError:
            raise AppError("DATA_CONFLICT", "Dữ liệu trùng hoặc vi phạm ràng buộc. Hãy tải lại và kiểm tra.") from None
        except SQLAlchemyError as error:
            correlation = str(uuid4())
            safe = connection_error(error)
            record("DatabaseOperation", "Failure", correlation, code=safe.code)
            raise AppError(safe.code, f"{safe.message} Mã: {correlation}") from None
        finally:
            session.close()

    def __enter__(self):
        self._context = self()
        return self._context.__enter__()

    def __exit__(self, *args):
        return self._context.__exit__(*args)
