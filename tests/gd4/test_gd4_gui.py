from types import SimpleNamespace
from unittest.mock import MagicMock,patch
from datetime import datetime,timezone,timedelta
from decimal import Decimal
import pytest
from PySide6.QtWidgets import QApplication
from src.ui.registration_pages import RecordsPage,CreateRegistrationDialog,TicketDialog
from src.ui.windows import MainWindow,STYLE

pytestmark=pytest.mark.gui


@pytest.fixture(scope="module")
def app():
    instance=QApplication.instance() or QApplication([]); instance.setStyleSheet(STYLE); return instance


@pytest.mark.parametrize("role",["ADMINISTRATOR","ORGANIZER","PARTICIPANT"])
def test_native_navigation_and_payment_permissions(app,role):
    login=SimpleNamespace(token="unit",role=role,user_id=1,display_name="Test")
    window=MainWindow(login,MagicMock(),MagicMock(),MagicMock())
    assert isinstance(window.registrations_page,RecordsPage) and isinstance(window.tickets_page,RecordsPage)
    page=window.payments_page
    page.rows=[dict(id=1,status="Pending",can_decide=role!="PARTICIPANT",can_refund=role=="ADMINISTRATOR")]
    page.grid.setRowCount(1); page.grid.selectRow(0)
    assert page.can_decide("Paid")== (role!="PARTICIPANT")
    window.close()


def test_create_registration_form_validates_empty_and_role(app):
    login=SimpleNamespace(token="unit",role="PARTICIPANT",user_id=1)
    form=CreateRegistrationDialog(None,MagicMock(),login,MagicMock())
    form.busy=False; form.create(); assert "Tải lại" in form.status.text()
    now=datetime.now(timezone.utc)
    form.events.addItem("Test",1); form.inventory_data=dict(id=1,types=[dict(id=1,price=Decimal("12.50"))])
    form.spins={}; form.create(); assert "ít nhất" in form.status.text()
    form.close()


def test_ticket_export_interaction_uses_service_not_new_issuance(app,tmp_path):
    service,dispatcher=MagicMock(),MagicMock(); login=SimpleNamespace(token="unit")
    dialog=TicketDialog(None,service,login,dispatcher,7)
    dialog.busy=False; dispatcher.reset_mock()
    target=tmp_path/"ticket.pdf"
    with patch("src.ui.registration_pages.QFileDialog.getSaveFileName",return_value=(str(target),"PDF")):
        dialog.export("pdf")
    job=dispatcher.submit.call_args.args[0]; job()
    service.export.assert_called_once_with("unit",7,str(target),"pdf",False)
    dialog.close()
