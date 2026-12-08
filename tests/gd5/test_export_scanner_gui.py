from io import BytesIO
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from datetime import datetime,timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock
import pytest
import numpy as np
import cv2
from src.utils.report_export import xlsx_bytes,pdf_bytes
from src.utils.ticket_export import qr_png,write_export
from src.ui.scanner import decode_image,CameraThread
from src.services.reports import period
from src.utils.errors import AppError
from tools.verify_docker_gui import until


def test_ooxml_typed_numbers_dates_and_no_formula_injection():
    data=xlsx_bytes([("Tiếng Việt",["Tên","VND","Ngày"],[["=HYPERLINK(\"bad\")",Decimal("125.50"),datetime(2026,1,1,tzinfo=timezone.utc)],["+cmd",0,None]])])
    with ZipFile(BytesIO(data)) as archive:
        for name in archive.namelist(): ET.fromstring(archive.read(name))
        xml=archive.read("xl/worksheets/sheet1.xml").decode()
        assert '<f>' not in xml and 't="inlineStr"' in xml and '125.50' in xml and 's="2"' in xml
        assert "=HYPERLINK" in xml


def test_pdf_unicode_multipage_and_long_fields(tmp_path):
    from PySide6.QtPdf import QPdfDocument
    data=pdf_bytes([("Báo cáo",["Tên sự kiện","Thu VND"],[["Hội thảo Tiếng Việt "+"Dài "*30,Decimal("10.25")] for _ in range(100)])],"Thời gian UTC")
    path=tmp_path/"report.pdf"; path.write_bytes(data)
    reader=QPdfDocument(); reader.load(str(path))
    assert reader.pageCount()>1
    text="".join(reader.getAllText(i).text() for i in range(reader.pageCount()))
    assert "Tiếng Việt" in text and "Trang 2" in text
    reader.close()


def test_decode_actual_qr_image(tmp_path):
    value="ETM1:"+"ab"*32; image=tmp_path/"mã vé.png"; image.write_bytes(qr_png(value))
    assert decode_image(image)==value
    blank=tmp_path/"blank.png"; cv2.imwrite(str(blank),np.zeros((120,120,3),dtype=np.uint8))
    with pytest.raises(AppError): decode_image(blank)


@pytest.mark.parametrize("start,end",[("bad",None),(datetime(2026,2,1),datetime(2026,1,1))])
def test_invalid_report_period(start,end):
    with pytest.raises(AppError): period(start,end)


def test_export_invalid_path_and_no_overwrite(tmp_path):
    path=tmp_path/"report.xlsx"; write_export(path,b"one",".xlsx")
    with pytest.raises(AppError): write_export(path,b"two",".xlsx")
    assert path.read_bytes()==b"one"
    with pytest.raises(AppError): write_export(tmp_path/"report.txt",b"x",".xlsx")


def test_camera_worker_debounce_and_cleanup(qt_application_lifetime):
    app=qt_application_lifetime; value="ETM1:"+"cd"*32
    image=cv2.imdecode(np.frombuffer(qr_png(value),dtype=np.uint8),cv2.IMREAD_COLOR)
    class Device:
        released=False
        def isOpened(self): return True
        def read(self): return True,image.copy()
        def release(self): self.released=True
    device=Device(); worker=CameraThread(0,capture_factory=lambda _:device); values=[]
    worker.decoded.connect(values.append); worker.start()
    try:
        until(app,lambda:len(values)==1)
        assert worker.paused.is_set()
        worker.resume(); until(app,lambda:len(values)==2)
    finally: worker.stop(); worker.wait(); app.processEvents()
    assert device.released


def test_camera_unavailable_reports_failure_and_releases(qt_application_lifetime):
    app=qt_application_lifetime; device=MagicMock(); device.isOpened.return_value=False
    worker=CameraThread(0,capture_factory=lambda _:device); errors=[]; worker.failure.connect(errors.append); worker.start()
    until(app,lambda:not worker.isRunning()); worker.wait(); app.processEvents()
    assert errors; device.release.assert_called_once()


def test_manual_verification_confirmation_requires_current_value(qt_application_lifetime):
    from src.ui.attendance_pages import CheckInPage
    from src.ui.workers import Dispatcher
    app=qt_application_lifetime; service=MagicMock(); service.verify.return_value={"code":"VALID","ticket_code":"safe"}; service.check_in.return_value={"code":"CHECKED_IN"}
    dispatcher=Dispatcher(); page=CheckInPage(service,SimpleNamespace(token="test"),dispatcher); page.events.addItem("Test",1)
    page.payload.setText("ETM1:"+"aa"*32); page.verify(); until(app,lambda:not dispatcher.jobs)
    assert page.confirm.isEnabled(); service.check_in.assert_not_called()
    page.payload.setText("changed"); assert not page.confirm.isEnabled()
    page.check_in(); service.check_in.assert_not_called()
    page.verify(); until(app,lambda:not dispatcher.jobs); page.check_in(); until(app,lambda:not dispatcher.jobs)
    assert "thành công" in page.status.text(); page.close()


def test_report_gui_filters_and_export_action(qt_application_lifetime,tmp_path,monkeypatch):
    from PySide6.QtCore import QDate
    from src.ui.attendance_pages import ReportsPage
    from src.ui.workers import Dispatcher
    app=qt_application_lifetime; service=MagicMock(); checkins=MagicMock(); dispatcher=Dispatcher()
    metrics=dict(events=0,upcoming=0,registrations=0,confirmed=0,issued=0,checked_in=0,eligible=0,attendance=0,remaining=0,gross=0,refunded=0,net=0)
    service.load.return_value=dict(metrics=metrics,events=[],types=[])
    page=ReportsPage(service,checkins,SimpleNamespace(token="test"),dispatcher)
    page.filters.events.addItem("Selected event",99); page.filters.enabled.setChecked(True)
    page.filters.start.setDate(QDate(2026,1,1)); page.filters.end.setDate(QDate(2026,1,31)); page.refresh()
    until(app,lambda:not dispatcher.jobs)
    filters=dict(event_id=99,start=datetime(2026,1,1),end=datetime(2026,2,1))
    service.load.assert_called_once_with("test",**filters)
    path=str(tmp_path/"report.xlsx"); monkeypatch.setattr("src.ui.attendance_pages.export_path",lambda *args:path)
    page.export("xlsx"); until(app,lambda:not dispatcher.jobs)
    service.export.assert_called_once_with("test",path,"xlsx",True,**filters)
    assert "Đã xuất" in page.status.text(); page.close()
