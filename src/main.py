"""python -m src.main — GUI hoặc CLI quản trị, không tự sửa DB lúc startup."""
import argparse
import getpass
import json
import sys
from uuid import uuid4
from src.config.settings import Settings, ROOT
from src.utils.errors import AppError
from src.utils.logging_config import configure_logging


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="EventTicketManagement — GD2")
    parser.add_argument("--diagnose", action="store_true")
    parser.add_argument("--runtime-check",action="store_true",help="Opt-in acceptance probe, authenticated disposable test DB only")
    parser.add_argument("--init-db", action="store_true")
    parser.add_argument("--verify-db", action="store_true")
    parser.add_argument("--migrate-gd3",action="store_true",help="Migration 001 bổ sung catalog/link, không thay 11 bảng lõi")
    parser.add_argument("--verify-gd3",action="store_true")
    parser.add_argument("--expire-reservations",action="store_true",help="Cleanup các hold hết hạn theo giờ SQL Server")
    parser.add_argument("--wait-db", action="store_true", help="Đợi SQL Server/master, không yêu cầu DB ứng dụng tồn tại")
    parser.add_argument("--wait-timeout", type=int, default=120)
    parser.add_argument("--twice", action="store_true")
    parser.add_argument("--setup-admin", action="store_true")
    parser.add_argument("--smoke", action="store_true", help="Mở Login, lưu screenshot và tự đóng sau 1 giây")
    args = parser.parse_args(argv)
    manager = None
    try:
        settings = Settings.load()
        configure_logging()
        from src.db.connection import ConnectionManager
        manager = ConnectionManager(settings)
        if args.runtime_check:
            from src.runtime_validation import run
            return run(manager)
        if args.expire_reservations:
            from src.services.registrations import RegistrationService
            print(json.dumps(RegistrationService(manager.uow,None,settings.reservation_minutes).expire_all()))
            return 0
        if args.migrate_gd3 or args.verify_gd3:
            from src.db.gd3_migration import migrate_gd3,verify_gd3
            print(json.dumps(migrate_gd3(manager) if args.migrate_gd3 else verify_gd3(manager)))
            return 0
        if args.wait_db:
            from src.db.diagnostics import wait_for_server
            print(json.dumps(wait_for_server(settings, args.wait_timeout)))
            return 0
        if args.diagnose:
            import pyodbc
            print(json.dumps({"drivers": pyodbc.drivers(), "configured_driver": settings.driver, "server": settings.server, "database": settings.database}, ensure_ascii=False))
            manager.ping()
            print("SQL Server connection: Passed")
            return 0
        if args.init_db:
            from src.db.bootstrap import initialize
            print(json.dumps(initialize(manager, args.twice)))
            return 0
        if args.verify_db:
            from src.db.bootstrap import verify_schema, execute_scripts
            manager.ping()
            print(json.dumps(verify_schema(manager.engine)))
            execute_scripts(settings, ["06_verify_schema.sql"])
            return 0
        if args.setup_admin:
            from src.services.bootstrap_admin import setup_initial_admin
            manager.ping()
            email = input("Email Admin: ").strip()
            name = input("Tên hiển thị: ").strip()
            password = getpass.getpass("Mật khẩu mới (12–256 ký tự): ")
            if password != getpass.getpass("Nhập lại mật khẩu: "):
                raise AppError("VALIDATION", "Mật khẩu xác nhận không khớp")
            setup_initial_admin(manager, email, name, password)
            print("Đã thiết lập Admin đầu tiên. Không có mật khẩu mặc định.")
            return 0
        from PySide6.QtWidgets import QApplication
        from PySide6.QtCore import QTimer
        from src.ui.windows import LoginWindow, MainWindow, STYLE
        from src.ui.workers import Dispatcher
        from src.services.security import SessionStore
        from src.services.auth import AuthService, AccessControl
        from src.services.users import UserService
        from src.services.dashboard import DashboardService
        app = QApplication.instance() or QApplication(sys.argv[:1])
        app.setStyleSheet(STYLE)
        dispatcher = Dispatcher()
        sessions = SessionStore(settings.session_minutes)
        auth, access = AuthService(manager.uow, sessions), AccessControl(sessions)
        users, dashboard = UserService(manager.uow, access), DashboardService(manager.uow, access)
        from src.services.registrations import RegistrationService,PaymentService
        from src.services.tickets import TicketService
        workflow=RegistrationService(manager.uow,access,settings.reservation_minutes)
        registration_services=dict(registrations=workflow,payments=PaymentService(workflow),tickets=TicketService(workflow))
        login = LoginWindow(auth, dispatcher)
        state = {"main": None, "session": None, "retired": []}

        def logout():
            workflow.cache.clear()
            session = state["session"]
            if session:
                persist = auth.begin_logout(session.token)
                dispatcher.submit(persist, lambda _: None, lambda e: login.error.setText("Đã đăng xuất tại máy. " + e.message))
            login.show()
            if state["main"]:
                state["main"].shutdown()
                state["main"].hide()
                state["retired"].append(state["main"])
            state["main"], state["session"] = None, None

        def authenticated(session):
            state["session"] = session
            window = MainWindow(session, dashboard, users, dispatcher,registration_services=registration_services)
            window.logout_requested.connect(logout)
            state["main"] = window
            window.show()
            login.hide()

        def cleanup():
            if not dispatcher.jobs:
                for window in state["retired"]: window.deleteLater()
                state["retired"].clear()
        timer = QTimer()
        timer.timeout.connect(cleanup)
        timer.start(250)
        expiry_timer=QTimer()
        def expire_holds():
            if state["session"] is not None and not dispatcher.jobs:
                from src.utils.logging_config import record
                dispatcher.submit(workflow.expire_all,lambda _:None,lambda error:record("ReservationExpiry","Failure",str(uuid4()),code=error.code))
        expiry_timer.timeout.connect(expire_holds); expiry_timer.start(60000)
        login.authenticated.connect(authenticated)
        login.show()
        if args.smoke:
            def capture():
                output = ROOT / "docs/gd2/login_smoke.png"
                output.parent.mkdir(exist_ok=True)
                login.grab().save(str(output))
                app.quit()
            QTimer.singleShot(1000, capture)
        code = app.exec()
        if state["main"]: state["main"].shutdown()
        dispatcher.pool.waitForDone()
        return code
    except (AppError, ValueError) as error:
        print(f"{getattr(error, 'code', 'CONFIG_INVALID')}: {error}", file=sys.stderr)
        return 2
    finally:
        if manager: manager.close()


if __name__ == "__main__":
    raise SystemExit(main())
