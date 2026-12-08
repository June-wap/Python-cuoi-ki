"""Chỉ suy luận mã lỗi trong RAM; không xuất raw ODBC error có thể chứa secret."""
from time import monotonic, sleep
import pyodbc
from src.utils.errors import AppError


def connection_error(error):
    message = str(getattr(error, "orig", error)).lower()
    if any(f"({code})" in message for code in (1205,1222)):
        return AppError("BUSY","Dữ liệu đang bận. Tải lại và thử lại với cùng RequestKey để tránh tạo trùng.")
    if any(f"({code})" in message for code in (2628,8152,547,2601,2627)):
        return AppError("DATA_CONFLICT", "Dữ liệu vượt giới hạn, trùng hoặc vi phạm ràng buộc. Kiểm tra dữ liệu và tải lại.")
    if "18456" in message or "28000" in message or "login failed" in message:
        return AppError("DB_AUTH_FAILED", "SQL Server từ chối đăng nhập. Kiểm tra credential local; đổi .env không đổi sa trong volume cũ.")
    if any(s in message for s in ("certificate", "ssl provider", "certificate verify", "cert chain")):
        return AppError("DB_TLS_ERROR", "Không xác minh được certificate SQL Server. Chỉ development/test được cấu hình trust exception.")
    if "4060" in message:
        return AppError("DB_NOT_INITIALIZED", "Chưa mở được database đích. Chạy --wait-db rồi --init-db --twice với quyền phù hợp.")
    if any(s in message for s in ("im002", "im003", "driver manager")):
        return AppError("DRIVER_MISSING", "Chưa tải được ODBC Driver 18 x64 trên Windows host. Docker không cung cấp driver cho Python host.")
    if any(s in message for s in ("08001", "hyt00", "10061", "timeout", "tcp provider")):
        return AppError("DB_NOT_READY", "SQL Server chưa sẵn sàng hoặc không truy cập được cổng. Kiểm tra Docker Desktop, 127.0.0.1:14333 và timeout.")
    return AppError("DB_UNAVAILABLE", "Không truy cập được SQL Server. Kiểm tra driver, server, quyền và certificate.")


def wait_for_server(settings, seconds=120, database="master"):
    """Readiness tại master, hoạt động trước khi database ứng dụng được tạo."""
    if not 1 <= seconds <= 600:
        raise ValueError("Readiness timeout phải từ 1 đến 600 giây")
    if settings.driver not in pyodbc.drivers():
        raise AppError("DRIVER_MISSING", f"Cài {settings.driver} x64 trên Windows host trước khi kiểm chứng kết nối.")
    deadline, last = monotonic()+seconds, None
    while monotonic() < deadline:
        connection = None
        try:
            connection = pyodbc.connect(settings.odbc_string(database), timeout=max(1, min(settings.timeout, int(deadline-monotonic()))), autocommit=True)
            if connection.cursor().execute("SELECT 1").fetchone()[0] == 1:
                return {"status":"PASS", "database":database, "server_ready":True}
        except pyodbc.Error as error:
            last = connection_error(error)
            if last.code in {"DB_AUTH_FAILED", "DB_TLS_ERROR", "DRIVER_MISSING"}:
                raise last from None
        finally:
            if connection is not None:
                connection.close()
        sleep(min(1, max(0, deadline-monotonic())))
    raise AppError("DB_READY_TIMEOUT", f"SQL Server chưa sẵn sàng sau {seconds} giây. " + (last.message if last else "Kiểm tra Docker và cổng.")) from None
