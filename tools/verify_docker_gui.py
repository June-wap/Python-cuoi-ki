"""Native Qt smoke với SQL Docker thật; tài khoản ngẫu nhiên chỉ trong DB test riêng."""
import json
import sys
from dataclasses import replace
from uuid import uuid4
from secrets import token_urlsafe
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication
from src.config.settings import Settings, ROOT
from src.db.bootstrap import initialize
from src.db.connection import ConnectionManager
from src.services.bootstrap_admin import setup_initial_admin
from src.services.security import SessionStore
from src.services.auth import AuthService, AccessControl
from src.services.users import UserService
from src.services.dashboard import DashboardService
from src.ui.workers import Dispatcher
from src.ui.windows import LoginWindow, MainWindow, UserDialog, STYLE


def until(app, predicate, seconds=20):
    if predicate(): return
    loop = QEventLoop()
    poll = QTimer()
    poll.timeout.connect(lambda: loop.quit() if predicate() else None)
    poll.start(50)
    QTimer.singleShot(seconds*1000,loop.quit)
    loop.exec()
    poll.stop()
    if not predicate(): raise RuntimeError("GUI verification timeout; inspect UI status, no fabricated success")


def main():
    base = Settings.load()
    if base.server != "127.0.0.1,14333" or base.app_env == "production":
        raise RuntimeError("GUI probe requires local Docker development environment")
    settings = replace(base,app_env="test",database="ETM_Test_GUI_"+uuid4().hex[:12])
    manager = ConnectionManager(settings)
    initialize(manager,twice=True)
    secret = "Etm1!"+token_urlsafe(32)
    email = "gui-admin-"+uuid4().hex+"@example.invalid"
    setup_initial_admin(manager,email,"Docker GUI Admin",secret)
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setStyleSheet(STYLE)
    dispatcher, store = Dispatcher(), SessionStore()
    auth, access = AuthService(manager.uow,store), AccessControl(store)
    users, dashboard = UserService(manager.uow,access), DashboardService(manager.uow,access)
    login = LoginWindow(auth,dispatcher)
    state = {}
    def logout():
        job = auth.begin_logout(state["login"].token)
        dispatcher.submit(job,lambda _:state.update(logged_out=True),lambda e:state.update(error=e.code))
        state["window"].hide()
        login.show()
    def accepted(session):
        state["login"] = session
        state["window"] = MainWindow(session,dashboard,users,dispatcher)
        state["window"].logout_requested.connect(logout)
        state["window"].show()
        login.hide()
    login.authenticated.connect(accepted)
    try:
        login.show()
        app.processEvents()
        login.username.setText(email)
        login.password.setText(secret)
        login.login()
        until(app,lambda:"window" in state and state["window"].dashboard.metrics["events"].text()!="—")
        window = state["window"]
        assert window.isVisible()
        assert window.dashboard.metrics["events"].text() == "1"  # query thật: seed demo event
        window.nav.setCurrentRow(1)
        page = window.user_page
        until(app,lambda:any(row["email"]==email for row in page.rows))
        target_email = "gui-user-"+uuid4().hex+"@example.invalid"
        def create_form():
            dialog = app.activeModalWidget()
            if not isinstance(dialog,UserDialog): raise RuntimeError("Expected native UserDialog")
            dialog.email.setText(target_email)
            dialog.name.setText("Disposable GUI User")
            dialog.password.setText(secret)
            dialog.validate()
        QTimer.singleShot(100,create_form)
        page.open_editor()
        until(app,lambda:any(row["email"]==target_email for row in page.rows))
        index = next(i for i,row in enumerate(page.rows) if row["email"]==target_email)
        page.users.selectRow(index)
        def edit_form():
            dialog = app.activeModalWidget()
            dialog.name.setText("Đã xác minh Docker GUI")
            dialog.active.setChecked(False)
            dialog.validate()
        QTimer.singleShot(100,edit_form)
        page.edit_selected()
        until(app,lambda:any(row["email"]==target_email and not row["active"] and row["name"]=="Đã xác minh Docker GUI" for row in page.rows))
        # Không xuất email/password disposable lên ảnh bàn giao.
        page.query.clear()
        window.nav.setCurrentRow(0)
        until(app,lambda:not dispatcher.jobs)
        app.processEvents()
        screenshot = ROOT/"docs/gd2/docker_dashboard_smoke.png"
        if not window.grab().save(str(screenshot)): raise RuntimeError("Could not save screenshot")
        window.logout_requested.emit()
        until(app,lambda:state.get("logged_out",False) and login.isVisible())
        try:
            store.resolve(state["login"].token)
        except Exception:
            revoked = True
        else:
            revoked = False
        assert revoked and "error" not in state
        result = dict(status="PASS",test_database=settings.database,sql_server_real=True,login=True,main_window=True,dashboard=True,
            user_list=True,user_create=True,user_update=True,logout=True,token_revoked=True,native_qt=True)
        (ROOT/"docs/gd2/docker_gui_results.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
        print("PASS: native Qt Login/Main/Dashboard/Users create-update/logout verified against Docker SQL Server (disposable test DB).")
    finally:
        dispatcher.pool.waitForDone()
        if "window" in state: state["window"].close()
        login.close()
        app.processEvents()
        manager.close()
        app.quit()


if __name__ == "__main__":
    main()
