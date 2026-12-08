"""Native GD4 + real SQL/PDF probe. Chỉ DB disposable, không user vận hành."""
from dataclasses import replace
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from pathlib import Path
from secrets import token_urlsafe
from uuid import uuid4
from unittest.mock import patch
import json,subprocess
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication,QMessageBox,QInputDialog
from sqlalchemy import select,func
from src.config.settings import Settings,ROOT
from src.db.connection import ConnectionManager
from src.db.bootstrap import initialize,execute_scripts
from src.db.gd3_migration import migrate_gd3,verify_gd3
from src.db.diagnostics import wait_for_server
from src.models.entities import Registration,Ticket,RegistrationDetail
from src.services.bootstrap_admin import setup_initial_admin
from src.services.security import SessionStore
from src.services.auth import AuthService,AccessControl
from src.services.users import UserService
from src.services.dashboard import DashboardService
from src.services.events import CatalogService,EventService,TicketTypeService
from src.services.registrations import RegistrationService,PaymentService
from src.services.tickets import TicketService
from src.ui.windows import MainWindow,LoginWindow,STYLE
from src.ui.registration_pages import CreateRegistrationDialog,TicketDialog
from src.ui.workers import Dispatcher
from tools.verify_docker_gui import until


def main():
    base=Settings.load()
    if base.app_env=="production" or base.server!="127.0.0.1,14333": raise RuntimeError("Local test Docker only")
    settings=replace(base,app_env="test",database="ETM_Test_GD4GUI_"+uuid4().hex[:10]); manager=ConnectionManager(settings)
    initialize(manager); migrate_gd3(manager)
    secret="Etm1!"+token_urlsafe(32); email="gd4-admin-"+uuid4().hex+"@example.invalid"
    setup_initial_admin(manager,email,"GD4 Test Admin",secret)
    store=SessionStore(); access=AccessControl(store); auth=AuthService(manager.uow,store)
    users=UserService(manager.uow,access); admin=auth.login(email,secret)
    org=users.create(admin.token,"gd4-org-"+uuid4().hex+"@example.invalid","GD4 Operator","ORGANIZER",True,secret)
    participant=users.create(admin.token,"gd4-p-"+uuid4().hex+"@example.invalid","GD4 Participant","PARTICIPANT",True,secret)
    categories,venues=CatalogService(manager.uow,access,"category"),CatalogService(manager.uow,access,"venue")
    events,types=EventService(manager.uow,access),TicketTypeService(manager.uow,access)
    cat=categories.save(admin.token,dict(name="GD4 Test Category")); venue=venues.save(admin.token,dict(name="Hội trường Công nghệ",address="TP. Hồ Chí Minh",capacity=50))
    now=datetime.now(timezone.utc).replace(microsecond=0); fixture=[]
    for name,price in [("MẪU THỬ NGHIỆM - Hội thảo Python miễn phí","0.00"),("MẪU THỬ NGHIỆM - Vé trả phí","50.00")]:
        event=events.save(admin.token,dict(code="GD4-"+uuid4().hex,title=name,organizer_name="GD4 Test",owner_id=org["id"],category_id=cat["id"],venue_id=venue["id"],capacity=10,
            registration_opens_at=now-timedelta(hours=1),registration_closes_at=now+timedelta(hours=2),starts_at=now+timedelta(days=1),ends_at=now+timedelta(days=1,hours=2)))
        types.save(admin.token,event["id"],dict(name="Tiêu chuẩn",price=price,quota=10,sales_opens_at=event["registration_opens_at"],sales_closes_at=event["registration_closes_at"]))
        event=events.detail(admin.token,event["id"]); fixture.append(events.transition(admin.token,event["id"],"Published",event["version"]))
    workflow=RegistrationService(manager.uow,access,settings.reservation_minutes); payments=PaymentService(workflow); tickets=TicketService(workflow)
    services=dict(registrations=workflow,payments=payments,tickets=tickets)
    app=QApplication.instance() or QApplication([]); app.setStyleSheet(STYLE); dispatcher=Dispatcher()
    login=LoginWindow(auth,dispatcher); state={}; timers=[]; retired=[]
    def accepted(session):
        state["session"]=session
        window=MainWindow(session,DashboardService(manager.uow,access),users,dispatcher,registration_services=services); state["window"]=window
        def logout():
            workflow.cache.clear(); dispatcher.submit(auth.begin_logout(session.token),lambda _:None,lambda e:state.update(error=e.code))
            window.hide(); retired.append(window); login.show()
        window.logout_requested.connect(logout); window.show(); login.hide()
    login.authenticated.connect(accepted)
    def ready(): until(app,lambda:not dispatcher.jobs and app.activeModalWidget() is None)
    def sign_in(username):
        state.pop("window",None); login.username.setText(username); login.password.setText(secret); login.login()
        until(app,lambda:"window" in state); ready(); return state["window"]
    def go(window,page): window.nav.setCurrentRow(window.pages.indexOf(page)); ready()
    def register(window,event_id,quantity):
        phase={"value":0}; timer=QTimer(); timer.setInterval(50)
        def fill():
            dialog=app.activeModalWidget()
            if not isinstance(dialog,CreateRegistrationDialog) or dialog.busy: return
            if phase["value"]==0 and dialog.events.count():
                dialog.events.setCurrentIndex(dialog.events.findData(event_id)); phase["value"]=1; dialog.load_inventory()
            elif phase["value"]==1 and dialog.spins:
                phase["value"]=2; timer.stop(); next(iter(dialog.spins.values())).setValue(quantity); dialog.create()
        timer.timeout.connect(fill); timer.start(); timers.append(timer)
        window.registrations_page.create(); ready()
    def confirmations():
        timer=QTimer(); timer.setInterval(50)
        def respond():
            dialog=app.activeModalWidget()
            if isinstance(dialog,QInputDialog):
                if "Mã" in dialog.labelText(): dialog.setTextValue("GD4-MANUAL-TEST")
                dialog.accept()
            elif isinstance(dialog,QMessageBox): timer.stop(); dialog.button(QMessageBox.StandardButton.Yes).click()
        timer.timeout.connect(respond); timer.start(); timers.append(timer)
    def snapshot():
        with manager.uow() as db:
            return [(r.RegistrationId,r.Status,str(r.TotalAmount)) for r in db.scalars(select(Registration).order_by(Registration.RegistrationId)).all()],db.scalar(select(func.count()).select_from(Ticket))
    output=ROOT/"output/pdf"; output.mkdir(parents=True,exist_ok=True)
    pdf_path=output/"gd4_ticket_sample.pdf"
    try:
        login.show(); window=sign_in(participant["email"]); go(window,window.registrations_page)
        register(window,fixture[0]["id"],2)
        rows=window.registrations_page.rows; free=next(r for r in rows if r["event_id"]==fixture[0]["id"])
        assert free["status"]=="Confirmed" and len(free["tickets"])==2
        register(window,fixture[1]["id"],1)
        paid=next(r for r in window.registrations_page.rows if r["event_id"]==fixture[1]["id"]); assert paid["status"]=="Pending"
        window.grab().save(str(ROOT/"docs/gd4/registrations_page.png"))
        window.logout_requested.emit(); ready(); window=sign_in(org["email"]); go(window,window.payments_page)
        index=next(i for i,p in enumerate(window.payments_page.rows) if p["registration_id"]==paid["id"])
        window.payments_page.grid.selectRow(index); confirmations(); window.payments_page.decide("Paid"); ready()
        assert window.payments_page.rows[index]["status"]=="Paid"
        window.grab().save(str(ROOT/"docs/gd4/payments_page.png"))
        window.logout_requested.emit(); ready(); window=sign_in(participant["email"]); go(window,window.tickets_page)
        assert len(window.tickets_page.rows)==3
        ticket_id=free["tickets"][0]["id"]
        dialog=TicketDialog(window,tickets,state["session"],dispatcher,ticket_id); dialog.show()
        until(app,lambda:not dialog.busy and dialog.meta is not None)
        assert "Tạo lại" in dialog.status.text() or "tạo lại" in dialog.status.text()
        confirmations(); dialog.rotate_qr(); until(app,lambda:not dialog.busy)
        assert dialog.image.pixmap() is not None and not dialog.image.pixmap().isNull()
        # Only the file-picker is stubbed for automation; real export handler/service/SQL/PDF writer execute.
        with patch("src.ui.registration_pages.QFileDialog.getSaveFileName",return_value=(str(pdf_path),"PDF")):
            if pdf_path.exists(): confirmations()
            dialog.export("pdf")
        until(app,lambda:not dialog.busy); assert pdf_path.read_bytes().startswith(b"%PDF-")
        dialog.grab().save(str(ROOT/"docs/gd4/ticket_dialog.png")); dialog.close()
        go(window,window.registrations_page)
        index=next(i for i,r in enumerate(window.registrations_page.rows) if r["id"]==free["id"])
        window.registrations_page.grid.selectRow(index); confirmations(); window.registrations_page.cancel(); ready()
        assert next(r for r in window.registrations_page.rows if r["id"]==free["id"])["status"]=="Cancelled"
        before=snapshot(); window.logout_requested.emit(); ready(); window.close(); login.close(); app.processEvents(); manager.close()
        project=subprocess.run(["docker","inspect","--format",'{{index .Config.Labels "com.docker.compose.project"}}',"eventticket_sqlserver"],check=True,capture_output=True,text=True).stdout.strip()
        if project!="eventticketmanagement": raise RuntimeError("Refuse unrelated container restart")
        subprocess.run(["docker","restart","--timeout","30","eventticket_sqlserver"],check=True,capture_output=True,text=True,timeout=90)
        wait_for_server(settings,120); wait_for_server(settings,120,database=settings.database); assert snapshot()==before
        execute_scripts(settings,["06_verify_schema.sql"]); schema=verify_gd3(manager)
        result=dict(status="PASS",database=settings.database,native_registration_free_paid=True,native_manual_payment=True,native_qr_rotation=True,
            pdf_export=True,file_picker_stub_only=True,sample_pdf_invalidated_by_cancellation=True,native_cancellation_logout=True,persistence_after_restart=True,schema=schema)
        (ROOT/"docs/gd4/runtime_results.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
        print("PASS: native registration/payment/QR/PDF/cancellation/logout + real SQL persistence and invariants; sample QR cancelled.")
    finally:
        for timer in timers: timer.stop()
        dispatcher.pool.waitForDone()
        for window in retired: window.close()
        if "window" in state: state["window"].close()
        login.close(); app.processEvents(); manager.close(); app.quit()


if __name__=="__main__": main()
