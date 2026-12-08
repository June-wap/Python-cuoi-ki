import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from types import SimpleNamespace
from unittest.mock import MagicMock
import pytest
from PySide6.QtWidgets import QApplication, QLineEdit
from src.ui.windows import LoginWindow, MainWindow, STYLE, UserDialog

pytestmark = pytest.mark.gui


@pytest.fixture(scope="module")
def app():
    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(STYLE)
    return app


def test_login_initialization_and_input_validation(app):
    dispatcher = MagicMock()
    login = LoginWindow(MagicMock(), dispatcher)
    login.show()
    app.processEvents()
    assert login.password.echoMode() == QLineEdit.EchoMode.Password
    login.show_password.setChecked(True)
    assert login.password.echoMode() == QLineEdit.EchoMode.Normal
    login.login()
    assert login.error.text() and not dispatcher.submit.called
    login.username.setText("test@example.invalid")
    login.password.setText("unit-password-123")
    login.login()
    assert dispatcher.submit.called and not login.password.text()
    login.close()


@pytest.mark.parametrize("role,users_visible", [("ADMINISTRATOR",True),("ORGANIZER",False),("PARTICIPANT",False)])
def test_shell_role_sensitive_navigation(app, role, users_visible):
    login = SimpleNamespace(token="unit-token", user_id=1, display_name="Test", role=role)
    window = MainWindow(login, MagicMock(), MagicMock(), MagicMock())
    names = [window.nav.item(i).text() for i in range(window.nav.count())]
    assert ("Người dùng" in names) == users_visible
    assert "Tổng quan" in names
    assert window.dashboard.metrics["events"].text() == "—"
    window.close()


def test_user_dialog_rejects_bad_email_and_short_password(app):
    dialog = UserDialog(None)
    dialog.email.setText("bad")
    dialog.validate()
    assert dialog.error.text()
    dialog.email.setText("test@example.invalid")
    dialog.name.setText("Nguyễn An")
    dialog.password.setText("short")
    dialog.validate()
    assert "12" in dialog.error.text()
    dialog.close()


def test_worker_delivers_callback_on_gui_thread(app):
    from PySide6.QtCore import QEventLoop, QTimer, QThread
    from src.ui.workers import Dispatcher
    dispatcher = Dispatcher()
    loop = QEventLoop()
    result = []
    def done(value):
        result.append((value, QThread.currentThread() == app.thread()))
        loop.quit()
    dispatcher.submit(lambda: 42, done, lambda error: loop.quit())
    QTimer.singleShot(5000, loop.quit)
    loop.exec()
    dispatcher.pool.waitForDone()
    app.processEvents()
    assert result == [(42, True)]


def test_real_worker_login_signals_and_dashboard_update(app):
    from PySide6.QtCore import QEventLoop, QTimer
    from src.ui.workers import Dispatcher
    from src.ui.windows import DashboardPage
    dispatcher = Dispatcher()
    auth = MagicMock()
    auth.login.return_value = SimpleNamespace(token="unit-token", role="PARTICIPANT")
    window = LoginWindow(auth, dispatcher)
    loop, received = QEventLoop(), []
    window.authenticated.connect(lambda value: (received.append(value), loop.quit()))
    window.username.setText("test@example.invalid")
    window.password.setText("unit-password-123")
    window.login()
    QTimer.singleShot(5000, loop.quit)
    loop.exec()
    dispatcher.pool.waitForDone()
    app.processEvents()
    assert received and window.submit.isEnabled()
    service = MagicMock()
    service.load.return_value = dict(events=2, registrations=3, tickets=4, checkins=1, recent=[])
    page = DashboardPage(service, received[0], dispatcher)
    page.load()
    loop = QEventLoop()
    QTimer.singleShot(150, loop.quit)
    loop.exec()
    dispatcher.pool.waitForDone()
    app.processEvents()
    assert page.metrics["tickets"].text() == "4"
    window.close()
    page.close()
