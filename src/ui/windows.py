from datetime import timezone
from zoneinfo import ZoneInfo
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QWidget, QMainWindow, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QCheckBox, QFrame, QListWidget, QStackedWidget, QTableWidget, QTableWidgetItem,
    QHeaderView, QDialog, QFormLayout, QComboBox, QDialogButtonBox, QAbstractItemView)

STYLE = """
QWidget { font-family: 'Segoe UI'; font-size: 14px; color: #172033; }
QMainWindow, QWidget#page { background: #f5f7fb; }
QFrame#card { background: white; border: 1px solid #e2e8f0; border-radius: 12px; }
QLabel#title { font-size: 27px; font-weight: 700; }
QLabel#muted { color: #64748b; }
QLabel#error { color: #b91c1c; }
QLineEdit, QComboBox { background: white; padding: 10px; border: 1px solid #cbd5e1; border-radius: 6px; }
QPushButton { background: #2563eb; color: white; border: 0; padding: 10px 18px; border-radius: 6px; }
QPushButton:hover { background: #1d4ed8; } QPushButton:disabled { background: #94a3b8; }
QListWidget { background: #172033; color: #e2e8f0; border: 0; padding: 14px; }
QListWidget::item { padding: 14px 10px; border-radius: 6px; }
QListWidget::item:selected { background: #2563eb; color: white; }
QTableWidget { background: white; alternate-background-color: #f8fafc; border: 1px solid #e2e8f0; gridline-color: #f1f5f9; }
QHeaderView::section { background: #eef2ff; padding: 10px; border: 0; font-weight: 600; }
"""


def title(text):
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setObjectName("title")
    return label


def table(headers):
    widget = QTableWidget(0, len(headers))
    widget.setHorizontalHeaderLabels(headers)
    widget.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    widget.verticalHeader().hide()
    widget.setAlternatingRowColors(True)
    widget.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    widget.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    widget.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    return widget


def fill(widget, rows):
    widget.setRowCount(len(rows))
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            item = QTableWidgetItem(str(value))
            widget.setItem(r, c, item)


class LoginWindow(QWidget):
    authenticated = Signal(object)

    def __init__(self, auth, dispatcher):
        super().__init__()
        self.auth, self.dispatcher = auth, dispatcher
        self.setObjectName("page")
        self.setWindowTitle("Event Ticket Management • Đăng nhập")
        self.resize(920, 650)
        outer = QVBoxLayout(self)
        outer.addStretch()
        row = QHBoxLayout()
        row.addStretch()
        card = QFrame()
        card.setObjectName("card")
        card.setFixedWidth(470)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(36, 36, 36, 36)
        layout.setSpacing(18)
        layout.addWidget(title("EVENT TICKET"))
        layout.addWidget(QLabel("Quản lý sự kiện và vé tham dự\nĐăng nhập bằng email tài khoản của bạn."))
        self.username = QLineEdit()
        self.username.setPlaceholderText("Email / tên đăng nhập")
        self.username.setMaxLength(254)
        self.username.setAccessibleName("Email đăng nhập")
        self.password = QLineEdit()
        self.password.setPlaceholderText("Mật khẩu")
        self.password.setMaxLength(256)
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setAccessibleName("Mật khẩu")
        self.show_password = QCheckBox("Hiện mật khẩu")
        self.show_password.toggled.connect(lambda checked: self.password.setEchoMode(QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password))
        self.submit = QPushButton("Đăng nhập")
        self.error = QLabel("")
        self.error.setObjectName("error")
        self.error.setWordWrap(True)
        for item in [self.username, self.password, self.show_password, self.submit, self.error]: layout.addWidget(item)
        row.addWidget(card)
        row.addStretch()
        outer.addLayout(row)
        outer.addStretch()
        self.submit.clicked.connect(self.login)
        self.password.returnPressed.connect(self.login)

    def login(self):
        if not self.submit.isEnabled(): return
        if not self.username.text().strip() or not self.password.text():
            self.error.setText("Vui lòng nhập email và mật khẩu")
            return
        email, password = self.username.text(), self.password.text()
        self.password.clear()
        self.submit.setEnabled(False)
        self.error.setText("Đang xác thực…")
        self.dispatcher.submit(lambda: self.auth.login(email, password), self.success,
            lambda err: self.error.setText(err.message), lambda: self.submit.setEnabled(True))

    def success(self, session):
        self.error.clear()
        self.authenticated.emit(session)


class DashboardPage(QWidget):
    def __init__(self, service, login, dispatcher):
        super().__init__()
        self.service, self.login, self.dispatcher = service, login, dispatcher
        layout = QVBoxLayout(self)
        layout.setSpacing(20)
        layout.addWidget(title("Tổng quan"))
        scope = "Toàn hệ thống" if login.role == "ADMINISTRATOR" else ("Sự kiện do bạn phụ trách" if login.role == "ORGANIZER" else "Sự kiện và dữ liệu đăng ký của riêng bạn")
        layout.addWidget(QLabel(scope + " • Số liệu trực tiếp từ SQL Server"))
        cards = QHBoxLayout()
        self.metrics = {}
        for key, caption in [("events", "Sự kiện"), ("registrations", "Đăng ký"), ("tickets", "Vé đã phát hành"), ("checkins", "Check-in thành công")]:
            frame = QFrame()
            frame.setObjectName("card")
            box = QVBoxLayout(frame)
            box.setContentsMargins(20, 20, 20, 20)
            box.addWidget(QLabel(caption))
            value = title("—")
            box.addWidget(value)
            self.metrics[key] = value
            cards.addWidget(frame)
        layout.addLayout(cards)
        self.analytics=QLabel("Tham dự / doanh thu: —")
        self.analytics.setWordWrap(True)
        layout.addWidget(self.analytics)
        bar = QHBoxLayout()
        bar.addWidget(QLabel("Sự kiện gần đây • UTC+07"))
        bar.addStretch()
        self.refresh = QPushButton("Làm mới")
        self.refresh.clicked.connect(self.load)
        bar.addWidget(self.refresh)
        layout.addLayout(bar)
        self.events = table(["Mã", "Tên sự kiện", "Bắt đầu", "Địa điểm", "Trạng thái"])
        layout.addWidget(self.events)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

    def load(self):
        if not self.refresh.isEnabled(): return
        self.refresh.setEnabled(False)
        self.status.setText("Đang tải dữ liệu…")
        self.dispatcher.submit(lambda: self.service.load(self.login.token), self.loaded,
            lambda e: self.status.setText(e.message), lambda: self.refresh.setEnabled(True))

    def loaded(self, values):
        for key, label in self.metrics.items(): label.setText(str(values[key]))
        if "analytics" in values:
            m=values["analytics"]
            self.analytics.setText(f"Sắp tới: {m['upcoming']} • Đơn xác nhận: {m['confirmed']} • Tham dự: {m['checked_in']}/{m['eligible']} ({m['attendance']}%) • Còn chỗ: {m['remaining'] if m['remaining'] is not None else '—'}\nThu xác nhận: {m['gross']:,.2f} • Hoàn: {m['refunded']:,.2f} • Thuần: {m['net']:,.2f} VND • Lọc theo sự kiện tại Báo cáo")
        rows = []
        for event in values["recent"]:
            start = event["starts_at"].replace(tzinfo=timezone.utc).astimezone(ZoneInfo("Asia/Ho_Chi_Minh"))
            rows.append([event["code"], event["title"], start.strftime("%d/%m/%Y %H:%M"), event["venue"], event["status"]])
        fill(self.events, rows)
        self.status.setText("Đã tải dữ liệu" if rows else "Chưa có sự kiện trong phạm vi của bạn")


class UserDialog(QDialog):
    def __init__(self, parent, user=None):
        super().__init__(parent)
        self.setWindowTitle("Sửa tài khoản" if user else "Tạo tài khoản")
        self.resize(500, 390)
        layout = QFormLayout(self)
        self.email, self.name, self.password = QLineEdit(), QLineEdit(), QLineEdit()
        self.email.setMaxLength(254)
        self.name.setMaxLength(150)
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setMaxLength(256)
        self.password.setPlaceholderText("Để trống để giữ mật khẩu" if user else "Tối thiểu 12 ký tự")
        self.role = QComboBox()
        self.role.addItems(["PARTICIPANT", "ORGANIZER", "ADMINISTRATOR"])
        self.active = QCheckBox("Cho phép đăng nhập")
        self.active.setChecked(True)
        for caption, field in [("Email", self.email), ("Tên hiển thị", self.name), ("Vai trò", self.role), ("Mật khẩu mới", self.password), ("Trạng thái", self.active)]: layout.addRow(caption, field)
        self.error = QLabel("")
        self.error.setObjectName("error")
        self.error.setWordWrap(True)
        layout.addRow(self.error)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.validate)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)
        self.user = user
        if user:
            self.email.setText(user["email"])
            self.name.setText(user["name"])
            self.role.setCurrentText(user["role"])
            self.active.setChecked(user["active"])

    def validate(self):
        from src.services.users import validate_user
        from src.utils.errors import AppError
        try:
            validate_user(self.email.text(), self.name.text(), self.role.currentText())
            password = self.password.text()
            if (not self.user or password) and not 12 <= len(password) <= 256:
                raise AppError("VALIDATION", "Mật khẩu cần từ 12 đến 256 ký tự")
        except AppError as e:
            self.error.setText(e.message)
            return
        self.accept()

    def values(self):
        return dict(email=self.email.text(), name=self.name.text(), role=self.role.currentText(), active=self.active.isChecked(), password=self.password.text())


class UsersPage(QWidget):
    session_changed = Signal()

    def __init__(self, service, login, dispatcher):
        super().__init__()
        self.service, self.login, self.dispatcher = service, login, dispatcher
        self.rows, self.offset = [], 0
        layout = QVBoxLayout(self)
        layout.addWidget(title("Quản lý người dùng"))
        layout.addWidget(QLabel("Phân quyền và trạng thái tài khoản • Chỉ Administrator"))
        bar = QHBoxLayout()
        self.query = QLineEdit()
        self.query.setPlaceholderText("Tìm email hoặc tên hiển thị")
        self.query.setMaxLength(254)
        self.search = QPushButton("Tìm kiếm")
        self.create = QPushButton("Tạo tài khoản")
        self.edit = QPushButton("Sửa tài khoản đã chọn")
        for w in [self.query, self.search, self.create, self.edit]: bar.addWidget(w)
        layout.addLayout(bar)
        self.users = table(["ID", "Email", "Tên hiển thị", "Vai trò", "Trạng thái"])
        layout.addWidget(self.users)
        footer = QHBoxLayout()
        self.previous, self.next = QPushButton("Trang trước"), QPushButton("Trang sau")
        self.status = QLabel("")
        self.status.setWordWrap(True)
        for w in [self.previous, self.next, self.status]: footer.addWidget(w)
        layout.addLayout(footer)
        self.search.clicked.connect(self.search_users)
        self.query.returnPressed.connect(self.search_users)
        self.previous.clicked.connect(lambda: self.paginate(-50))
        self.next.clicked.connect(lambda: self.paginate(50))
        self.create.clicked.connect(lambda: self.open_editor())
        self.edit.clicked.connect(self.edit_selected)

    def set_busy(self, busy):
        for button in [self.search, self.create, self.edit, self.previous, self.next]: button.setEnabled(not busy)

    def search_users(self):
        self.offset = 0
        self.load()

    def paginate(self, delta):
        self.offset = max(0, self.offset+delta)
        self.load()

    def load(self):
        self.set_busy(True)
        query, offset = self.query.text(), self.offset
        self.status.setText("Đang tải…")
        self.dispatcher.submit(lambda: self.service.list_users(self.login.token, query, offset), self.loaded,
            lambda e: self.status.setText(e.message), lambda: self.set_busy(False))

    def loaded(self, rows):
        self.rows = rows
        fill(self.users, [[u["id"], u["email"], u["name"], u["role"], "Hoạt động" if u["active"] else "Đã khóa"] for u in rows])
        self.status.setText(f"Trang {self.offset//50+1} • {len(rows)} tài khoản")

    def edit_selected(self):
        row = self.users.currentRow()
        if row < 0 or row >= len(self.rows):
            self.status.setText("Chọn một tài khoản trước khi sửa")
            return
        self.open_editor(self.rows[row])

    def open_editor(self, user=None):
        dialog = UserDialog(self, user)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            dialog.password.clear()
            dialog.deleteLater()
            return
        values = dialog.values()
        dialog.password.clear()
        dialog.deleteLater()
        self.set_busy(True)
        def task():
            if user:
                return self.service.update(self.login.token, user["id"], version=user["version"], **values)
            return self.service.create(self.login.token, **values)
        def done(result):
            self.status.setText("Đã lưu tài khoản")
            if result["id"] == self.login.user_id:
                self.session_changed.emit()
            else:
                self.load()
        self.dispatcher.submit(task, done, lambda e: self.status.setText(e.message), lambda: self.set_busy(False))


class MainWindow(QMainWindow):
    logout_requested = Signal()

    def __init__(self, login, dashboard, users, dispatcher, event_services=None,registration_services=None):
        super().__init__()
        self.setWindowTitle("Event Ticket Management")
        self.resize(1280, 820)
        root = QWidget()
        root.setObjectName("page")
        self.setCentralWidget(root)
        shell = QHBoxLayout(root)
        shell.setContentsMargins(0, 0, 0, 0)
        self.nav = QListWidget()
        self.nav.setFixedWidth(220)
        shell.addWidget(self.nav)
        content = QVBoxLayout()
        content.setContentsMargins(28, 20, 28, 24)
        header = QHBoxLayout()
        header.addWidget(QLabel("EVENT TICKET MANAGEMENT"))
        header.addStretch()
        header.addWidget(QLabel(f"{login.display_name} • {login.role}"))
        logout = QPushButton("Đăng xuất")
        logout.clicked.connect(self.logout_requested.emit)
        header.addWidget(logout)
        content.addLayout(header)
        self.pages = QStackedWidget()
        content.addWidget(self.pages)
        shell.addLayout(content)
        self.dashboard = DashboardPage(dashboard, login, dispatcher)
        self.add_page("Tổng quan", self.dashboard)
        if login.role == "ADMINISTRATOR":
            self.user_page = UsersPage(users, login, dispatcher)
            self.user_page.session_changed.connect(self.logout_requested.emit)
            self.add_page("Người dùng", self.user_page)
        from src.services.events import EventService,CatalogService,TicketTypeService
        from src.ui.event_pages import EventsPage,CatalogPage,TicketTypesPage
        if event_services is None:
            event_services=dict(events=EventService(dashboard.uow_factory,dashboard.access),categories=CatalogService(dashboard.uow_factory,dashboard.access,"category"),
                venues=CatalogService(dashboard.uow_factory,dashboard.access,"venue"),types=TicketTypeService(dashboard.uow_factory,dashboard.access))
        self.events_page=EventsPage(event_services["events"],login,dispatcher)
        self.events_page.session_expired.connect(self.logout_requested.emit)
        self.add_page("Sự kiện",self.events_page)
        if login.role in {"ADMINISTRATOR","ORGANIZER"}:
            self.category_page=CatalogPage(event_services["categories"],login,dispatcher,"category")
            self.venue_page=CatalogPage(event_services["venues"],login,dispatcher,"venue")
            self.ticket_page=TicketTypesPage(event_services["types"],event_services["events"],login,dispatcher)
            for name,page in [("Danh mục",self.category_page),("Địa điểm",self.venue_page),("Loại vé",self.ticket_page)]:
                page.session_expired.connect(self.logout_requested.emit); self.add_page(name,page)
            self.events_page.ticket_types_requested.connect(self.show_types)
        from src.services.registrations import RegistrationService,PaymentService
        from src.services.tickets import TicketService
        from src.ui.registration_pages import RecordsPage
        if registration_services is None:
            from src.config.settings import Settings
            workflow=RegistrationService(dashboard.uow_factory,dashboard.access,Settings.load().reservation_minutes)
            registration_services=dict(registrations=workflow,payments=PaymentService(workflow),tickets=TicketService(workflow))
        self.registration_workflow=registration_services["registrations"]
        for name,kind,attribute in [("Đăng ký","registrations","registrations_page"),("Thanh toán","payments","payments_page"),("Vé của tôi","tickets","tickets_page")]:
            page=RecordsPage(kind,registration_services["registrations"],registration_services["payments"],registration_services["tickets"],login,dispatcher)
            page.session_expired.connect(self.logout_requested.emit); setattr(self,attribute,page); self.add_page(name,page)
        from src.services.checkins import CheckInService
        from src.services.reports import ReportingService
        from src.ui.attendance_pages import CheckInPage,HistoryPage,ReportsPage
        checkins=CheckInService(self.registration_workflow)
        self.checkin_page=None
        if login.role in {"ADMINISTRATOR", "ORGANIZER"}:
            self.checkin_page=CheckInPage(checkins,login,dispatcher)
            self.add_page("Check-in",self.checkin_page)
        self.history_page=HistoryPage(checkins,login,dispatcher)
        self.add_page("Lịch sử tham dự",self.history_page)
        self.reports_page=ReportsPage(ReportingService(self.registration_workflow),checkins,login,dispatcher)
        self.add_page("Báo cáo",self.reports_page)
        self.nav.currentRowChanged.connect(self.navigate)
        self.nav.setCurrentRow(0)

    def add_page(self, name, page):
        self.nav.addItem(name)
        self.pages.addWidget(page)

    def shutdown(self):
        if self.checkin_page: self.checkin_page.shutdown()

    def closeEvent(self,event):
        self.shutdown()
        super().closeEvent(event)

    def navigate(self, index):
        self.pages.setCurrentIndex(index)
        page = self.pages.widget(index)
        if callable(getattr(page,"load",None)): page.load()

    def show_types(self,event):
        self.nav.blockSignals(True)
        self.nav.setCurrentRow(self.pages.indexOf(self.ticket_page))
        self.nav.blockSignals(False)
        self.pages.setCurrentWidget(self.ticket_page)
        self.ticket_page.set_event(event)
