import os
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock
import pytest
from PySide6.QtWidgets import QApplication
from src.ui.event_pages import EditDialog,EventsPage,CatalogPage,TicketTypesPage
from src.ui.windows import MainWindow,STYLE

pytestmark=pytest.mark.gui


@pytest.fixture(scope="module")
def app():
    instance=QApplication.instance() or QApplication([]); instance.setStyleSheet(STYLE); return instance


def test_category_and_venue_dialog_validation(app):
    category=EditDialog(None,"category")
    assert callable(category.event)  # Không ghi đè virtual QObject.event bằng payload DTO.
    category.fields["name"].setText("   "); category.validate(); assert category.error.text()
    venue=EditDialog(None,"venue")
    venue.fields["name"].setText("Hội trường"); venue.validate(); assert "Địa chỉ" in venue.error.text()
    category.close(); venue.close()


def test_event_dialog_timezone_and_required_catalogs(app):
    dialog=EditDialog(None,"event")
    for key,value in [("code","E1"),("title","Event"),("organizer_name","Org")]: dialog.fields[key].setText(value)
    dialog.validate(); assert "Chọn" in dialog.error.text()
    assert dialog.values()["starts_at"].tzinfo==timezone.utc
    dialog.close()


def test_free_type_price_zero_is_editable_without_float(app):
    now=datetime.now(timezone.utc)
    event=dict(registration_opens_at=now,registration_closes_at=now+timedelta(days=1))
    dialog=EditDialog(None,"type",dict(name="Free",price=Decimal("0.00"),quota=5),event=event)
    assert dialog.fields["price"].text()=="0.00"
    dialog.fields["price"].setText("-1"); dialog.validate(); assert dialog.error.text()
    dialog.close()


def test_datetime_roundtrip_does_not_apply_host_timezone_twice(app):
    start=datetime(2026,11,17,5,15,30,123000,tzinfo=timezone.utc)
    event=dict(registration_opens_at=start,registration_closes_at=start+timedelta(days=1))
    dialog=EditDialog(None,"type",dict(name="Free",price=Decimal("0.00"),quota=5),event=event)
    assert dialog.values()["sales_opens_at"]==start
    assert dialog.values()["sales_closes_at"]==start+timedelta(days=1)
    assert dialog.fields["sales_opens_at"].time().hour()==12
    dialog.close()


@pytest.mark.parametrize("role,catalogs",[("ADMINISTRATOR",True),("ORGANIZER",True),("PARTICIPANT",False)])
def test_new_navigation_reuses_mainwindow_and_retains_gd2(app,role,catalogs):
    login=SimpleNamespace(token="unit",user_id=1,role=role,display_name="Test")
    services={k:MagicMock() for k in ["events","categories","venues","types"]}
    window=MainWindow(login,MagicMock(),MagicMock(),MagicMock(),services)
    names=[window.nav.item(i).text() for i in range(window.nav.count())]
    assert "Sự kiện" in names and "Tổng quan" in names
    assert ("Người dùng" in names)==(role=="ADMINISTRATOR")
    assert ("Danh mục" in names)==catalogs and ("Địa điểm" in names)==catalogs and ("Loại vé" in names)==catalogs
    assert isinstance(window.events_page,EventsPage)
    if catalogs and role!="ADMINISTRATOR":
        add=[w for w,allowed in window.category_page.buttons if w.text()=="Thêm"][0]
        assert not add.isEnabled()
    window.close()


def test_event_page_filters_and_service_refresh_contract(app):
    login=SimpleNamespace(token="unit",user_id=1,role="ADMINISTRATOR")
    service,dispatcher=MagicMock(),MagicMock()
    page=EventsPage(service,login,dispatcher)
    page.query.setText("Python"); page.load()
    task=dispatcher.submit.call_args.args[0]; task()
    assert service.list_events.call_args.kwargs["query"]=="Python"
    page.enable(False)
    page.loaded(dict(options=dict(categories=[],venues=[],owners=[]),result=dict(items=[],total=0)))
    assert page.grid.rowCount()==0 and "0 sự kiện" in page.status.text()
    page.close()


def test_participant_event_actions_are_disabled(app):
    login=SimpleNamespace(token="unit",user_id=1,role="PARTICIPANT")
    page=EventsPage(MagicMock(),login,MagicMock())
    assert not next(w for w,allowed in page.buttons if w.text()=="Thêm sự kiện").isEnabled()
    page.close()
