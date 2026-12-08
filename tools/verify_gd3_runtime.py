"""Native Qt + SQL Server thật; chỉ dùng DB test mới, không sửa user vận hành."""
import json,subprocess
from dataclasses import replace
from secrets import token_urlsafe
from uuid import uuid4
from sqlalchemy import select
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication,QMessageBox
from src.config.settings import Settings,ROOT
from src.db.connection import ConnectionManager
from src.db.bootstrap import initialize
from src.db.gd3_migration import migrate_gd3,verify_gd3
from src.db.diagnostics import wait_for_server
from src.models.entities import Event,TicketType
from src.models.catalogs import Category,Venue,EventCatalogLink
from src.services.bootstrap_admin import setup_initial_admin
from src.services.security import SessionStore
from src.services.auth import AuthService,AccessControl
from src.services.users import UserService
from src.services.dashboard import DashboardService
from src.ui.windows import LoginWindow,MainWindow,STYLE
from src.ui.workers import Dispatcher
from src.ui.event_pages import EditDialog,EventDetailDialog
from tools.verify_docker_gui import until


def main():
    base=Settings.load()
    if base.app_env=="production" or base.server!="127.0.0.1,14333": raise RuntimeError("Local Docker only")
    settings=replace(base,app_env="test",database="ETM_Test_GD3GUI_"+uuid4().hex[:10])
    manager=ConnectionManager(settings); initialize(manager); migrate_gd3(manager)
    email="gd3-gui-"+uuid4().hex+"@example.invalid"; password="Etm1!"+token_urlsafe(32)
    setup_initial_admin(manager,email,"GD3 Test Admin",password)
    app=QApplication.instance() or QApplication([]); app.setStyleSheet(STYLE)
    dispatcher,store=Dispatcher(),SessionStore()
    auth,access=AuthService(manager.uow,store),AccessControl(store)
    dashboard,users=DashboardService(manager.uow,access),UserService(manager.uow,access)
    login=LoginWindow(auth,dispatcher); state={}; timers=[]
    def accepted(session):
        state["session"]=session
        window=MainWindow(session,dashboard,users,dispatcher); state["window"]=window
        def logout():
            dispatcher.submit(auth.begin_logout(session.token),lambda _:state.update(logged_out=True),lambda e:state.update(error=e.code))
            window.hide(); login.show()
        window.logout_requested.connect(logout); window.show(); login.hide()
    login.authenticated.connect(accepted)
    def form_action(fill):
        timer=QTimer(); timer.setInterval(50)
        def check():
            dialog=app.activeModalWidget()
            if isinstance(dialog,EditDialog):
                timer.stop(); fill(dialog); dialog.validate()
                if dialog.error.text(): state["form_error"]=dialog.error.text(); dialog.reject()
        timer.timeout.connect(check); timer.start(); timers.append(timer)
    def confirm():
        timer=QTimer(); timer.setInterval(50)
        def check():
            dialog=app.activeModalWidget()
            if isinstance(dialog,QMessageBox): timer.stop(); dialog.button(QMessageBox.StandardButton.Yes).click()
        timer.timeout.connect(check); timer.start(); timers.append(timer)
    def ready():
        until(app,lambda:not dispatcher.jobs and app.activeModalWidget() is None)
        if state.get("form_error"): raise RuntimeError(state["form_error"])
    def go(page):
        window.nav.setCurrentRow(window.pages.indexOf(page)); ready()
    def snapshot():
        with manager.uow() as db:
            return tuple(str(x) for x in db.execute(select(Event.EventId,Event.Title,Event.Status,Category.Name,Venue.Name,Venue.Capacity,TicketType.Quota,TicketType.Price)
                .join(EventCatalogLink,EventCatalogLink.EventId==Event.EventId).join(Category,Category.CategoryId==EventCatalogLink.CategoryId)
                .join(Venue,Venue.VenueId==EventCatalogLink.VenueId).join(TicketType,TicketType.EventId==Event.EventId).where(Event.EventId==event_id)).one())
    try:
        login.show(); login.username.setText(email); login.password.setText(password); login.login()
        until(app,lambda:"window" in state); ready(); window=state["window"]
        go(window.category_page)
        category_name="GD3 Native Category"
        form_action(lambda d:(d.fields["name"].setText(category_name),d.fields["description"].setPlainText("Native SQL verification")))
        window.category_page.edit(); ready()
        assert len(window.category_page.rows)==1; category_id=window.category_page.rows[0]["id"]
        window.category_page.query.setText("Native"); window.category_page.search(); ready(); assert len(window.category_page.rows)==1
        go(window.venue_page)
        form_action(lambda d:(d.fields["name"].setText("GD3 Native Venue"),d.fields["address"].setText("TP. Hồ Chí Minh"),d.fields["capacity"].setValue(20)))
        window.venue_page.edit(); ready(); assert len(window.venue_page.rows)==1; venue_id=window.venue_page.rows[0]["id"]
        window.venue_page.minimum.setValue(21); window.venue_page.search(); ready(); assert not window.venue_page.rows
        window.venue_page.minimum.setValue(0); window.venue_page.search(); ready()
        go(window.events_page)
        def create_event(d):
            for key,text in [("code","GD3-"+uuid4().hex),("title","GD3 Native Event"),("organizer_name","GD3 Test")]: d.fields[key].setText(text)
            for key,value in [("category_id",category_id),("venue_id",venue_id),("owner_id",state["session"].user_id)]: d.fields[key].setCurrentIndex(d.fields[key].findData(value))
            d.fields["capacity"].setValue(10)
        form_action(create_event); window.events_page.edit(); ready()
        event=next(r for r in window.events_page.rows if r["title"]=="GD3 Native Event"); event_id=event["id"]
        form_action(lambda d:d.fields["title"].setText("GD3 Native Edited")); window.events_page.edit(event); ready()
        event=next(r for r in window.events_page.rows if r["id"]==event_id); assert event["title"]=="GD3 Native Edited"
        window.show_types(event); ready(); assert window.ticket_page.event_context["id"]==event_id
        form_action(lambda d:(d.fields["name"].setText("Native VIP"),d.fields["price"].setText("123.45"),d.fields["quota"].setValue(7)))
        window.ticket_page.edit(); ready(); assert len(window.ticket_page.rows)==1
        row=window.ticket_page.rows[0]
        form_action(lambda d:(d.fields["price"].setText("0.00"),d.fields["quota"].setValue(8)))
        window.ticket_page.edit(row); ready(); assert window.ticket_page.rows[0]["quota"]==8
        window.ticket_page.grid.selectRow(0); confirm(); window.ticket_page.deactivate(); ready(); assert not window.ticket_page.rows[0]["is_active"]
        row=window.ticket_page.rows[0]
        form_action(lambda d:d.fields["is_active"].setChecked(True)); window.ticket_page.edit(row); ready()
        go(window.events_page)
        window.events_page.query.setText("Native Edited"); window.events_page.category.setCurrentIndex(window.events_page.category.findData(category_id))
        window.events_page.search(); ready(); assert len(window.events_page.rows)==1
        window.events_page.grid.selectRow(0); confirm(); window.events_page.transition("Published"); ready()
        assert window.events_page.rows[0]["status"]=="Published"
        window.events_page.grid.selectRow(0)
        detail_timer=QTimer(); detail_timer.setInterval(50)
        def close_detail():
            dialog=app.activeModalWidget()
            if isinstance(dialog,EventDetailDialog):
                detail_timer.stop(); dialog.grab().save(str(ROOT/"docs/gd3/event_detail.png")); dialog.accept(); state["detail"]=True
        detail_timer.timeout.connect(close_detail); detail_timer.start(); timers.append(detail_timer)
        window.events_page.detail(); ready(); assert state.get("detail")
        window.grab().save(str(ROOT/"docs/gd3/events_page.png"))
        before=snapshot()
        window.logout_requested.emit(); until(app,lambda:state.get("logged_out",False)); ready()
        window.close(); login.close(); app.processEvents(); manager.close()
        fmt='{{index .Config.Labels "com.docker.compose.project"}}'
        project=subprocess.run(["docker","inspect","--format",fmt,"eventticket_sqlserver"],capture_output=True,text=True,check=True).stdout.strip()
        if project!="eventticketmanagement": raise RuntimeError("Refuse unrelated container restart")
        subprocess.run(["docker","restart","--timeout","30","eventticket_sqlserver"],check=True,capture_output=True,text=True,timeout=90)
        wait_for_server(settings,120)
        assert snapshot()==before
        verified=verify_gd3(manager)
        result=dict(status="PASS",native_gui=True,real_sql_server=True,test_database=settings.database,category_create_search=True,venue_create_filter=True,
            event_create_edit_publish_detail_filter=True,ticket_type_create_edit_deactivate=True,logout=True,persistence_after_restart=True,schema=verified)
        (ROOT/"docs/gd3/runtime_results.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
        print("PASS: native GD3 catalog/venue/event/type forms, SQL persistence after restart, logout; core 11 + 3 extensions verified.")
    finally:
        for timer in timers: timer.stop()
        dispatcher.pool.waitForDone()
        if "window" in state: state["window"].close()
        login.close(); app.processEvents(); manager.close(); app.quit()


if __name__=="__main__": main()
