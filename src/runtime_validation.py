"""Opt-in acceptance probe; test DB only, authenticates normally via LoginWindow.

Input credentials and QR are read from a private pipe, never command-line/logs.
No fixture setup or authentication bypass is included in the packaged application.
"""
import json,sys,time
from pathlib import Path
from PySide6.QtCore import QEventLoop,QTimer
from PySide6.QtWidgets import QApplication
from src.services.security import SessionStore
from src.services.auth import AuthService,AccessControl
from src.services.users import UserService
from src.services.dashboard import DashboardService
from src.services.registrations import RegistrationService,PaymentService
from src.services.tickets import TicketService
from src.ui.workers import Dispatcher
from src.ui.windows import LoginWindow,MainWindow,STYLE


def run(manager):
    settings=manager.settings
    if settings.app_env!="test" or not settings.database.startswith("ETM_Test_"):
        raise ValueError("Runtime validation requires disposable ETM_Test_* and APP_ENV=test")
    request=json.loads(sys.stdin.readline()); output=Path(request["output"]).resolve(); output.mkdir(parents=True,exist_ok=True)
    app=QApplication.instance() or QApplication([]); app.setQuitOnLastWindowClosed(False); app.setStyleSheet(STYLE)
    dispatcher=Dispatcher(); store=SessionStore(); access=AccessControl(store); auth=AuthService(manager.uow,store)
    login=LoginWindow(auth,dispatcher); state={}; windows=[]
    def until(predicate,seconds=40):
        deadline=time.monotonic()+seconds
        while not predicate() and time.monotonic()<deadline:
            loop=QEventLoop(); QTimer.singleShot(30,loop.quit); loop.exec()
        if not predicate(): raise RuntimeError("Runtime verification timeout")
    login.authenticated.connect(lambda session:state.update(session=session))
    login.show(); login.username.setText(request["email"]); login.password.setText(request["password"]); login.login()
    try:
        until(lambda:"session" in state); until(lambda:not dispatcher.jobs)
        session=state["session"]; workflow=RegistrationService(manager.uow,access)
        window=MainWindow(session,DashboardService(manager.uow,access),UserService(manager.uow,access),dispatcher,
            registration_services=dict(registrations=workflow,payments=PaymentService(workflow),tickets=TicketService(workflow)))
        windows.append(window); window.show(); login.hide()
        page=window.checkin_page; window.nav.setCurrentRow(window.pages.indexOf(page)); until(lambda:not dispatcher.jobs)
        page.events.setCurrentIndex(page.events.findData(request["event_id"])); page.payload.setText(request["qr"]); page.verify()
        until(lambda:not dispatcher.jobs)
        assert page.confirm.isEnabled(),"QR verification failed"
        page.check_in(); until(lambda:not dispatcher.jobs)
        assert "thành công" in page.status.text(),"Check-in not committed"
        page.verify(); until(lambda:not dispatcher.jobs)
        assert "trước đó" in page.status.text(),"Duplicate check-in not rejected"
        window.grab().save(str(output/"checkin.png"))
        history=window.history_page; window.nav.setCurrentRow(window.pages.indexOf(history)); until(lambda:not dispatcher.jobs)
        assert history.total>=1; window.grab().save(str(output/"history.png"))
        reports=window.reports_page; window.nav.setCurrentRow(window.pages.indexOf(reports)); until(lambda:not dispatcher.jobs)
        assert reports.grid.rowCount()>=1; window.grab().save(str(output/"reports.png"))
        # The same service/export writer called by QFileDialog actions, real SQL and bytes.
        reports.service.export(session.token,output/"gd5_event_report.xlsx","xlsx",True,event_id=request["event_id"])
        reports.service.export(session.token,output/"gd5_event_report.pdf","pdf",True,event_id=request["event_id"])
        report=reports.service.load(session.token,event_id=request["event_id"])
        assert report["metrics"]["checked_in"]==request.get("expected_checked_in",1)
        assert report["metrics"]["net"]==request["expected_revenue"]
        history.service.export_history(session.token,output/"gd5_history.xlsx","xlsx",True,event_id=request["event_id"])
        auth.logout(session.token)
        print(json.dumps(dict(status="PASS",login=True,qr_verify=True,atomic_checkin=True,duplicate_rejected=True,history=True,reports=True,excel_pdf=True,logout=True,frozen=bool(getattr(sys,"frozen",False)))),flush=True)
        return 0
    finally:
        for window in windows: window.shutdown(); window.close()
        login.close(); dispatcher.pool.waitForDone(); app.processEvents()
