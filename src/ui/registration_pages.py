"""GD4 native screens; mọi DB/export operation qua service và Dispatcher."""
from pathlib import Path
from decimal import Decimal
from uuid import uuid4
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QLineEdit,QComboBox,QPushButton,QSpinBox,QDialogButtonBox,
    QTextEdit,QMessageBox,QFileDialog,QInputDialog)
from src.ui.event_pages import AsyncPage,shown
from src.ui.windows import table,fill,title
from src.utils.errors import AppError


class CreateRegistrationDialog(QDialog):
    def __init__(self,parent,workflow,login,dispatcher):
        super().__init__(parent)
        self.workflow,self.login,self.dispatcher=workflow,login,dispatcher
        self.key=uuid4(); self.inventory_data=None; self.spins={}; self.busy=False; self.result_data=None
        self.setWindowTitle("Đăng ký tham dự"); self.resize(900,620)
        layout=QVBoxLayout(self); layout.addWidget(title("Chọn sự kiện và loại vé"))
        bar=QHBoxLayout(); self.query=QLineEdit(); self.query.setPlaceholderText("Tìm tên sự kiện")
        self.events=QComboBox(); self.search=QPushButton("Tìm"); self.load_types=QPushButton("Tải số lượng còn lại")
        for w in [self.query,self.events,self.search,self.load_types]: bar.addWidget(w)
        layout.addLayout(bar); self.grid=table(["Loại vé","Giá VND","Còn khả dụng","Số lượng"]); layout.addWidget(self.grid)
        self.summary=QLabel("Tổng dự kiến: 0.00 VND"); layout.addWidget(self.summary)
        self.status=QLabel(""); self.status.setWordWrap(True); layout.addWidget(self.status)
        self.submit=QPushButton("Xác nhận đăng ký"); layout.addWidget(self.submit)
        self.search.clicked.connect(self.search_events); self.query.returnPressed.connect(self.search_events)
        self.load_types.clicked.connect(self.load_inventory); self.submit.clicked.connect(self.create)
        self.search_events()

    def run(self,fn,done):
        if self.busy: return
        self.busy=True
        for w in [self.search,self.load_types,self.submit,self.events,self.query]: w.setEnabled(False)
        self.status.setText("Đang xử lý…")
        def failed(error): self.status.setText(error.message)
        def finished():
            self.busy=False
            for w in [self.search,self.load_types,self.submit,self.events,self.query]: w.setEnabled(True)
        self.dispatcher.submit(fn,done,failed,finished)
    def search_events(self):
        query=self.query.text()
        def done(rows):
            self.events.clear()
            for row in rows: self.events.addItem(row["title"],row["id"])
            self.inventory_data=None; self.spins={}; fill(self.grid,[])
            self.status.setText("Chọn sự kiện rồi tải loại vé" if rows else "Chưa có sự kiện Published phù hợp")
        self.run(lambda:self.workflow.event_options(self.login.token,query,True),done)
    def load_inventory(self):
        ident=self.events.currentData()
        if ident is None: self.status.setText("Chọn sự kiện trước"); return
        def done(data):
            self.inventory_data=data; self.spins={}
            fill(self.grid,[[r["name"],str(r["price"]),r["available"],""] for r in data["types"]])
            for i,row in enumerate(data["types"]):
                spin=QSpinBox(); spin.setRange(0,min(100,row["available"]) if row["open"] else 0)
                spin.valueChanged.connect(self.total); self.grid.setCellWidget(i,3,spin); self.spins[row["id"]]=spin
            self.status.setText(f"Sức chứa {data['capacity']} • Giữ chỗ {data['reserved']} • Xác nhận {data['confirmed']} • Còn {data['available']}")
            self.total()
        self.run(lambda:self.workflow.inventory(self.login.token,ident),done)
    def total(self):
        total=sum((row["price"]*self.spins[row["id"]].value() for row in self.inventory_data["types"]),Decimal("0.00")) if self.inventory_data else Decimal("0.00")
        self.summary.setText(f"Tổng dự kiến: {total:,.2f} VND. Server sẽ tính lại giá và số lượng.")
    def create(self):
        if self.login.role!="PARTICIPANT": self.status.setText("Chỉ Participant đăng ký cho chính mình"); return
        if self.inventory_data is None or self.events.currentData()!=self.inventory_data["id"]: self.status.setText("Tải lại loại vé cho sự kiện đã chọn"); return
        items=[dict(ticket_type_id=ident,quantity=spin.value()) for ident,spin in self.spins.items() if spin.value()>0]
        if not items: self.status.setText("Chọn ít nhất một vé"); return
        def done(row): self.result_data=row; self.accept()
        self.run(lambda:self.workflow.create(self.login.token,self.inventory_data["id"],items,self.key),done)


class TicketDialog(QDialog):
    def __init__(self,parent,service,login,dispatcher,ticket_id):
        super().__init__(parent)
        self.service,self.login,self.dispatcher,self.ticket_id=service,login,dispatcher,ticket_id
        self.setWindowTitle("Vé điện tử và QR"); self.resize(700,680)
        self.meta=None; self.busy=False
        box=QVBoxLayout(self); self.info=QLabel(""); self.info.setTextFormat(Qt.TextFormat.PlainText); self.info.setWordWrap(True); box.addWidget(self.info)
        self.image=QLabel(); self.image.setAlignment(Qt.AlignmentFlag.AlignCenter); box.addWidget(self.image)
        self.status=QLabel(""); self.status.setWordWrap(True); box.addWidget(self.status)
        actions=QHBoxLayout(); self.rotate=QPushButton("Tạo lại QR"); self.pdf=QPushButton("Xuất PDF"); self.png=QPushButton("Xuất PNG")
        for w in [self.rotate,self.pdf,self.png]: actions.addWidget(w)
        box.addLayout(actions)
        self.rotate.clicked.connect(self.rotate_qr); self.pdf.clicked.connect(lambda:self.export("pdf")); self.png.clicked.connect(lambda:self.export("png"))
        self.run(lambda:self.load_preview(False),self.loaded)
    def run(self,fn,done):
        if self.busy: return
        self.busy=True
        for w in [self.rotate,self.pdf,self.png]: w.setEnabled(False)
        def failed(error): self.status.setText(error.message)
        def finished():
            self.busy=False
            for w in [self.rotate,self.pdf,self.png]: w.setEnabled(self.meta is not None and self.meta["status"]=="Active")
        self.dispatcher.submit(fn,done,failed,finished)
    def load_preview(self,rotate):
        meta=self.service.detail(self.login.token,self.ticket_id)
        try: preview=self.service.preview(self.login.token,self.ticket_id,rotate)
        except AppError as error:
            if error.code not in {"QR_REISSUE_REQUIRED","TICKET_UNAVAILABLE"}: raise
            return dict(meta=meta,png=None,message=error.message)
        return dict(meta=preview.metadata,png=preview.png,message="Giữ kín QR. Xuất lại không tạo thêm vé.")
    def loaded(self,data):
        self.meta=data["meta"]
        m=self.meta; self.info.setText(f"{m['event']}\n{shown(m['starts_at'])} - {shown(m['ends_at'])} (UTC+07)\n{m['venue']}\nLoại vé: {m['ticket_type']} • {m['status']}\nMã vé: {m['code']}")
        if data["png"]:
            pixmap=QPixmap(); pixmap.loadFromData(data["png"]); self.image.setPixmap(pixmap.scaled(300,300,Qt.AspectRatioMode.KeepAspectRatio))
        else: self.image.clear()
        self.status.setText(data["message"])
    def rotate_qr(self):
        if QMessageBox.question(self,"Vô hiệu QR cũ","Tạo lại QR sẽ làm tất cả QR/PDF cũ của vé này mất hiệu lực. Tiếp tục?")==QMessageBox.StandardButton.Yes:
            self.run(lambda:self.load_preview(True),self.loaded)
    def export(self,format):
        path,_=QFileDialog.getSaveFileName(self,"Xuất vé",f"ticket-{self.ticket_id}.{format}",f"{format.upper()} (*.{format})")
        if not path: return
        overwrite=Path(path).exists()
        if overwrite and QMessageBox.question(self,"Ghi đè","File đã tồn tại. Ghi đè file này?")!=QMessageBox.StandardButton.Yes: return
        self.run(lambda:self.service.export(self.login.token,self.ticket_id,path,format,overwrite),lambda result:self.status.setText("Đã xuất vé: "+result))


class RegistrationDetailDialog(QDialog):
    def __init__(self,parent,workflow,payments,tickets,login,dispatcher,row):
        super().__init__(parent); self.setWindowTitle("Chi tiết đăng ký"); self.resize(950,700)
        self.workflow,self.payments,self.tickets,self.login,self.dispatcher,self.row=workflow,payments,tickets,login,dispatcher,row
        layout=QVBoxLayout(self); self.info=QTextEdit(); self.info.setReadOnly(True); layout.addWidget(self.info)
        self.grid=table(["Mã vé","Trạng thái"]); layout.addWidget(self.grid)
        actions=QHBoxLayout(); self.open=QPushButton("Mở vé / QR"); self.retry=QPushButton("Thử thanh toán lại")
        actions.addWidget(self.open); actions.addWidget(self.retry); layout.addLayout(actions)
        self.status=QLabel(""); self.status.setWordWrap(True); layout.addWidget(self.status)
        self.open.clicked.connect(self.open_ticket); self.retry.clicked.connect(self.retry_payment); self.render(row)
    def render(self,row):
        self.row=row
        lines=[f"Mã đăng ký: {row['code']}",f"Sự kiện: {row['event']}",f"Người tham dự: {row['participant']}",f"Trạng thái: {row['status']} • Tổng: {row['total']} VND",f"Hạn giữ chỗ: {shown(row['expires_at'])}","","Các dòng vé:"]
        lines += [f"{d['name']} • {d['quantity']} x {d['unit_price']} VND" for d in row["details"]]
        lines += ["","Thanh toán thủ công (không phải xác minh ngân hàng):"]+[f"#{p['id']} • {p['amount']} • {p['status']} • {p['reference']} • Người xử lý: {p['confirmed_by']}" for p in row["payments"]]
        lines += ["","Lịch sử:"]+[f"{shown(h['created_at'])}: {h['from_status'] or 'Tạo'} → {h['to_status']} • {h['reason']}" for h in row["history"]]
        lines += ["","Audit thanh toán:"]+[f"{shown(a['created_at'])}: {a['action']} • {a['reason']} • Actor #{a['actor_id']}" for a in row.get("payment_audit",[])]
        self.info.setPlainText("\n".join(lines)); fill(self.grid,[[t["code"],t["status"]] for t in row["tickets"]])
        self.retry.setEnabled(row["status"]=="Pending" and row["total"]>0 and not any(p["status"]=="Pending" for p in row["payments"]))
    def open_ticket(self):
        index=self.grid.currentRow()
        if not 0<=index<len(self.row["tickets"]): self.status.setText("Chọn một vé"); return
        dialog=TicketDialog(self,self.tickets,self.login,self.dispatcher,self.row["tickets"][index]["id"]); dialog.exec()
    def retry_payment(self):
        self.retry.setEnabled(False)
        def work(): self.payments.retry(self.login.token,self.row["id"],uuid4()); return self.workflow.detail(self.login.token,self.row["id"])
        self.dispatcher.submit(work,self.render,lambda error:self.status.setText(error.message))


class RecordsPage(AsyncPage):
    def __init__(self,kind,workflow,payments,tickets,login,dispatcher):
        super().__init__(login,dispatcher)
        self.kind,self.workflow,self.payments,self.tickets=kind,workflow,payments,tickets
        self.rows=[]; self.offset=0
        self.layout.addWidget(title({"registrations":"Quản lý đăng ký","payments":"Thanh toán thủ công","tickets":"Vé điện tử"}[kind]))
        if kind=="payments": self.layout.addWidget(QLabel("Paid là xác nhận thủ công của người vận hành. Không có kết nối xác minh ngân hàng."))
        bar=QHBoxLayout(); self.query=QLineEdit(); self.query.setPlaceholderText("Tìm mã đăng ký / tên sự kiện" if kind!="tickets" else "Tìm mã vé / đăng ký / sự kiện")
        self.state=QComboBox(); self.state.addItem("Mọi trạng thái",None)
        statuses={"registrations":["Pending","Confirmed","Cancelled","Expired"],"payments":["Pending","Paid","Failed","Refunded"],"tickets":["Active","Used","Cancelled"]}[kind]
        for value in statuses: self.state.addItem(value,value)
        self.events=QComboBox(); self.events.addItem("Mọi sự kiện",None)
        for w in [self.query,self.state,self.events]: bar.addWidget(w)
        self.button(bar,"Tìm / Làm mới",self.search); self.layout.addLayout(bar)
        actions=QHBoxLayout()
        if kind=="registrations":
            self.button(actions,"Đăng ký mới",self.create,lambda:login.role=="PARTICIPANT")
            self.button(actions,"Chi tiết",self.detail,lambda:self.selected() is not None)
            self.button(actions,"Hủy đăng ký",self.cancel,lambda:self.selected() is not None and self.selected()["can_cancel"])
        elif kind=="payments":
            self.button(actions,"Chi tiết / Lịch sử",self.detail,lambda:self.selected() is not None)
            for action,label in [("Paid","Xác nhận Paid"),("Failed","Từ chối"),("Refunded","Hoàn tiền toàn phần")]:
                self.button(actions,label,lambda checked=False,a=action:self.decide(a),lambda a=action:self.can_decide(a))
        else: self.button(actions,"Mở vé / QR / Xuất",self.detail,lambda:self.selected() is not None)
        self.layout.addLayout(actions)
        self.grid=table({"registrations":["Mã","Sự kiện","Người tham dự","Tổng VND","Trạng thái","Hạn giữ chỗ"],"payments":["ID","Đăng ký","Sự kiện","Số tiền","Trạng thái","Đối soát","Người xử lý"],"tickets":["Mã vé","Sự kiện","Loại vé","Trạng thái"]}[kind])
        self.grid.itemSelectionChanged.connect(lambda:self.enable(self.busy)); self.layout.addWidget(self.grid)
        footer=QHBoxLayout(); self.button(footer,"Trước",lambda:self.page(-50)); self.button(footer,"Sau",lambda:self.page(50)); self.layout.addLayout(footer)
        self.layout.addWidget(self.status); self.controls=[self.query,self.state,self.events]; self.query.returnPressed.connect(self.search); self.enable(False)
    def selected(self):
        index=self.grid.currentRow(); return self.rows[index] if 0<=index<len(self.rows) else None
    def can_decide(self,action):
        row=self.selected()
        return row is not None and (row["can_refund"] and row["status"]=="Paid" if action=="Refunded" else row["can_decide"] and row["status"]=="Pending")
    def search(self): self.offset=0; self.load()
    def page(self,delta): self.offset=max(0,self.offset+delta); self.load()
    def load(self):
        query,state,event_id,offset=self.query.text(),self.state.currentData(),self.events.currentData(),self.offset
        fn={"registrations":self.workflow.list_registrations,"payments":self.payments.list_payments,"tickets":self.tickets.list_tickets}[self.kind]
        self.execute(lambda:dict(options=self.workflow.event_options(self.login.token),result=fn(self.login.token,query,state,event_id,offset)),self.loaded)
    def loaded(self,data):
        current=self.events.currentData(); self.events.clear(); self.events.addItem("Mọi sự kiện",None)
        for e in data["options"]: self.events.addItem(e["title"],e["id"])
        self.events.setCurrentIndex(max(0,self.events.findData(current))); self.rows=data["result"]["items"]
        if self.kind=="registrations": rows=[[r["code"],r["event"],r["participant"],str(r["total"]),r["status"],shown(r["expires_at"])] for r in self.rows]
        elif self.kind=="payments": rows=[[r["id"],r["code"],r["event"],str(r["amount"]),r["status"],r["reference"],r["confirmed_by"] or ""] for r in self.rows]
        else: rows=[[r["code"],r["event"],r["ticket_type"],r["status"]] for r in self.rows]
        fill(self.grid,rows); self.status.setText(f"Trang {self.offset//50+1} • Tổng {data['result']['total']} bản ghi")
    def create(self):
        dialog=CreateRegistrationDialog(self,self.workflow,self.login,self.dispatcher)
        if dialog.exec()==QDialog.DialogCode.Accepted: self.load()
    def detail(self):
        row=self.selected()
        if not row: return
        if self.kind=="tickets": TicketDialog(self,self.tickets,self.login,self.dispatcher,row["id"]).exec(); return
        ident=row["id"] if self.kind=="registrations" else row["registration_id"]
        self.execute(lambda:self.workflow.detail(self.login.token,ident),lambda result:RegistrationDetailDialog(self,self.workflow,self.payments,self.tickets,self.login,self.dispatcher,result).exec())
    def cancel(self):
        row=self.selected()
        if row and QMessageBox.question(self,"Hủy đăng ký","Hủy toàn bộ đăng ký và các vé liên quan? Đơn Paid cần Admin hoàn tiền.")==QMessageBox.StandardButton.Yes:
            self.execute(lambda:self.workflow.cancel(self.login.token,row["id"]),self.saved)
    def decide(self,action):
        row=self.selected()
        if not row: return
        reference,ok=QInputDialog.getText(self,"Đối soát thủ công","Mã đối soát / lý do (không nhập thông tin thẻ):")
        if not ok: return
        amount=None
        if action in {"Paid","Refunded"}:
            amount,ok=QInputDialog.getText(self,"Xác nhận số tiền","Số tiền toàn phần đã đối soát thủ công:",text=str(row["amount"]))
            if not ok: return
        if QMessageBox.question(self,"Quyết định thanh toán",f"Xác nhận {action}? Bạn chịu trách nhiệm đối soát thủ công, ứng dụng không xác minh ngân hàng.")!=QMessageBox.StandardButton.Yes: return
        self.execute(lambda:self.payments.decide(self.login.token,row["id"],action,amount,reference),self.saved)
