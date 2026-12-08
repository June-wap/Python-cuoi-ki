from datetime import datetime, time, timedelta, timezone
from collections import Counter
from PySide6.QtCore import Qt, QDate
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QComboBox,QLineEdit,QFileDialog,QMessageBox,QDateEdit,QCheckBox,QSpinBox
from src.ui.windows import title,table,fill
from src.ui.scanner import CameraThread,decode_image


MESSAGES={"VALID":"Vé hợp lệ — chưa ghi nhận check-in", "CHECKED_IN":"Check-in thành công, đã commit", "ALREADY_CHECKED_IN":"Vé đã check-in trước đó", "INVALID_QR":"QR sai định dạng", "UNKNOWN_TICKET":"QR không tồn tại hoặc đã được thay mới", "CANCELLED_TICKET":"Vé/đơn/sự kiện đã hủy", "EXPIRED_TICKET":"Vé/đơn hết hiệu lực", "WRONG_EVENT":"Vé thuộc sự kiện khác", "EVENT_NOT_OPEN":"Chưa trong thời gian check-in", "PAYMENT_NOT_CONFIRMED":"Đơn chưa xác nhận hoặc thiếu thanh toán", "UNAUTHORIZED":"Không có quyền hoặc phiên đăng nhập hết hạn", "DATABASE_ERROR":"Không xác nhận được giao dịch. Kiểm tra lại sau khi kết nối phục hồi."}


def export_path(parent,format):
    path,_=QFileDialog.getSaveFileName(parent,"Xuất báo cáo","report."+format,format.upper()+" (*."+format+")")
    return path


class CheckInPage(QWidget):
    def __init__(self,service,login,dispatcher):
        super().__init__(); self.service,self.login,self.dispatcher=service,login,dispatcher; self.camera=None; self.busy=False; self.verified=None
        layout=QVBoxLayout(self); layout.addWidget(title("QR Check-in")); bar=QHBoxLayout(); self.events=QComboBox(); bar.addWidget(self.events)
        refresh=QPushButton("Tải sự kiện"); refresh.clicked.connect(self.load); bar.addWidget(refresh); layout.addLayout(bar)
        self.events.currentIndexChanged.connect(self.reset)
        bar=QHBoxLayout(); self.camera_id=QSpinBox(); self.camera_id.setRange(0,99); self.camera_id.setAccessibleName("Chỉ số camera")
        bar.addWidget(QLabel("Camera device index")); bar.addWidget(self.camera_id)
        for text,fn in [("Bắt đầu / Quét tiếp",self.start_camera),("Dừng camera",self.stop_camera),("Mở ảnh QR",self.import_image)]:
            button=QPushButton(text); button.clicked.connect(fn); bar.addWidget(button)
        layout.addLayout(bar); self.preview=QLabel("Camera chưa mở • Có thể nhập QR hoặc chọn ảnh PNG/JPG"); self.preview.setMinimumHeight(180); self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter); layout.addWidget(self.preview)
        self.payload=QLineEdit(); self.payload.setMaxLength(512); self.payload.setEchoMode(QLineEdit.EchoMode.Password); self.payload.setPlaceholderText("ETM1:… (giữ kín giá trị QR)"); layout.addWidget(self.payload)
        self.payload.textChanged.connect(self.reset)
        bar=QHBoxLayout(); self.verify_button=QPushButton("Kiểm tra vé"); self.verify_button.clicked.connect(self.verify); bar.addWidget(self.verify_button)
        self.confirm=QPushButton("Xác nhận check-in"); self.confirm.setEnabled(False); self.confirm.clicked.connect(self.check_in); bar.addWidget(self.confirm); layout.addLayout(bar)
        self.status=QLabel(""); self.status.setTextFormat(Qt.TextFormat.PlainText); self.status.setWordWrap(True); layout.addWidget(self.status); layout.addStretch()

    def load(self):
        if self.busy: return
        selected=self.events.currentData()
        def done(rows):
            self.events.clear()
            for row in rows: self.events.addItem(row["title"],row["id"])
            index=self.events.findData(selected)
            if index>=0: self.events.setCurrentIndex(index)
        self.dispatcher.submit(lambda:self.service.events(self.login.token),done,self.failed)

    def reset(self,*args): self.verified=None; self.confirm.setEnabled(False)
    def failed(self,error): self.status.setText(error.message)

    def operate(self,commit=False):
        if self.busy or self.events.currentData() is None: return
        event_id,payload=self.events.currentData(),self.payload.text()
        if commit and self.verified!=(event_id,payload): return
        self.busy=True; self.confirm.setEnabled(False); self.verify_button.setEnabled(False); self.status.setText("Đang kiểm tra SQL Server…")
        fn=self.service.check_in if commit else self.service.verify
        def done(result):
            # Ignore a result for a selection/value edited while worker was running.
            if (self.events.currentData(),self.payload.text())!=(event_id,payload): return
            self.status.setText(MESSAGES.get(result["code"],result["code"])+("\nMã vé: "+result["ticket_code"] if "ticket_code" in result else ""))
            self.verified=(event_id,payload) if result["code"]=="VALID" else None
            self.confirm.setEnabled(self.verified is not None)
        def finished(): self.busy=False; self.verify_button.setEnabled(True)
        self.dispatcher.submit(lambda:fn(self.login.token,event_id,payload),done,self.failed,finished)
    def verify(self): self.operate()
    def check_in(self): self.operate(True)
    def scanned(self,value):
        if self.busy: return
        self.payload.setText(value); self.verify()
    def start_camera(self):
        if self.camera:
            if not self.camera.isInterruptionRequested(): self.camera.resume()
            return
        self.camera=CameraThread(self.camera_id.value(),self)
        self.camera.frame.connect(lambda frame:self.preview.setPixmap(QPixmap.fromImage(frame).scaled(self.preview.size(),Qt.AspectRatioMode.KeepAspectRatio)))
        self.camera.decoded.connect(self.scanned); self.camera.failure.connect(self.status.setText)
        worker=self.camera
        def finished():
            if self.camera is worker: self.camera=None
            worker.deleteLater()
        worker.finished.connect(finished); worker.start()
    def stop_camera(self):
        if self.camera: self.camera.stop()
    def shutdown(self):
        if self.camera:
            self.camera.stop(); self.camera.wait()
    def hideEvent(self,event): self.stop_camera(); super().hideEvent(event)
    def import_image(self):
        path,_=QFileDialog.getOpenFileName(self,"QR image","","QR (*.png *.jpg *.jpeg)")
        if path: self.dispatcher.submit(lambda:decode_image(path),self.scanned,self.failed)


class Filters(QWidget):
    def __init__(self):
        super().__init__(); bar=QHBoxLayout(self); self.events=QComboBox(); self.enabled=QCheckBox("Lọc ngày UTC")
        self.start=QDateEdit(QDate.currentDate().addMonths(-1)); self.end=QDateEdit(QDate.currentDate().addMonths(1))
        for control in [self.start,self.end]: control.setCalendarPopup(True); control.setDisplayFormat("yyyy-MM-dd")
        for item in [self.events,self.enabled,QLabel("Từ"),self.start,QLabel("Đến (gồm ngày)"),self.end]: bar.addWidget(item)
    def values(self):
        result=dict(event_id=self.events.currentData())
        if self.enabled.isChecked():
            result.update(start=datetime.combine(self.start.date().toPython(),time.min),end=datetime.combine(self.end.date().toPython()+timedelta(days=1),time.min))
        return result


class ReportsPage(QWidget):
    def __init__(self,service,checkins,login,dispatcher):
        super().__init__(); self.service,self.checkins,self.login,self.dispatcher=service,checkins,login,dispatcher; self.busy=False
        layout=QVBoxLayout(self); layout.addWidget(title("Báo cáo và tổng quan tham dự")); self.filters=Filters(); layout.addWidget(self.filters)
        bar=QHBoxLayout()
        for text,fn in [("Làm mới",self.refresh),("Xuất Excel",lambda:self.export("xlsx")),("Xuất PDF",lambda:self.export("pdf"))]:
            b=QPushButton(text); b.clicked.connect(fn); bar.addWidget(b)
        layout.addLayout(bar); self.metrics=QLabel("—"); self.metrics.setWordWrap(True); self.metrics.setMinimumHeight(82); layout.addWidget(self.metrics)
        self.grid=table(["Sự kiện","Đăng ký","Vé hợp lệ","Check-in","Tỷ lệ %","Thuần VND"]); layout.addWidget(self.grid)
        from matplotlib.figure import Figure
        from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
        self.figure=Figure(figsize=(8,2.4),layout="constrained"); self.canvas=FigureCanvasQTAgg(self.figure); self.canvas.setMinimumHeight(180); self.canvas.setMaximumHeight(240); layout.addWidget(self.canvas)
        self.status=QLabel(""); self.status.setWordWrap(True); layout.addWidget(self.status)
    def failed(self,e): self.status.setText(e.message)
    def load(self):
        if self.filters.events.count(): self.refresh(); return
        def done(rows):
            self.filters.events.addItem("Tất cả trong quyền",None)
            for row in rows: self.filters.events.addItem(row["title"],row["id"])
            self.refresh()
        self.dispatcher.submit(lambda:self.checkins.events(self.login.token),done,self.failed)
    def refresh(self):
        if self.busy: return
        self.busy=True; self.status.setText("Đang tải SQL…"); filters=self.filters.values()
        self.dispatcher.submit(lambda:self.service.load(self.login.token,**filters),self.loaded,self.failed,lambda:setattr(self,"busy",False))
    def loaded(self,result):
        m=result["metrics"]
        self.metrics.setText(f"Sự kiện: {m['events']} • Sắp tới: {m['upcoming']} • Đăng ký: {m['registrations']} • Xác nhận: {m['confirmed']}\nVé phát hành: {m['issued']} • Check-in: {m['checked_in']}/{m['eligible']} ({m['attendance']}%) • Còn chỗ: {m['remaining'] if m['remaining'] is not None else '—'}\nThu xác nhận: {m['gross']:,.2f} • Hoàn: {m['refunded']:,.2f} • Thuần: {m['net']:,.2f} VND")
        fill(self.grid,[[e[k] for k in ["event","registrations","eligible","checked_in","attendance","net"]] for e in result["events"]])
        self.figure.clear(); axes=self.figure.subplots(1,3)
        for ax,key,caption,rows,name in [(axes[0],"checked_in","Attendance",result["events"],"event"),(axes[1],"issued","Tickets by type",result["types"],"ticket_type"),(axes[2],"net","Net VND",result["events"],"event")]:
            subset=rows[:8]; ax.bar(range(len(subset)),[float(r[key]) for r in subset],color="#2563eb"); ax.set_title(caption); ax.set_xticks(range(len(subset)),[r[name][:12] for r in subset],rotation=20,fontsize=7)
        self.canvas.draw_idle(); self.status.setText("Snapshot hiện tại; ngày lọc sự kiện/thu/hoàn/timeline theo UTC. Mẫu số chỉ vé Active/Used, đơn Confirmed và đủ tiền.")
    def export(self,format):
        path=export_path(self,format)
        if not path: return
        filters=self.filters.values()
        # QFileDialog handles overwrite confirmation itself.
        self.dispatcher.submit(lambda:self.service.export(self.login.token,path,format,True,**filters),lambda _:self.status.setText("Đã xuất báo cáo"),self.failed)


class HistoryPage(QWidget):
    def __init__(self,service,login,dispatcher):
        super().__init__(); self.service,self.login,self.dispatcher=service,login,dispatcher; self.offset=0; self.total=0
        layout=QVBoxLayout(self); layout.addWidget(title("Lịch sử check-in")); self.filters=Filters(); layout.addWidget(self.filters)
        bar=QHBoxLayout(); self.query=QLineEdit(); self.query.setPlaceholderText("Mã vé / mã đăng ký"); self.query.setMaxLength(200); bar.addWidget(self.query)
        self.operator=QLineEdit(); self.operator.setPlaceholderText("Operator ID (tùy chọn)"); bar.addWidget(self.operator)
        for text,fn in [("Tìm",self.search),("Trước",lambda:self.move(-50)),("Sau",lambda:self.move(50)),("Excel",lambda:self.export("xlsx")),("PDF",lambda:self.export("pdf"))]:
            b=QPushButton(text); b.clicked.connect(fn); bar.addWidget(b)
        layout.addLayout(bar); self.grid=table(["Vé","Đăng ký","Người tham dự","Loại vé","Operator","Thời điểm UTC"]); layout.addWidget(self.grid); self.status=QLabel(""); layout.addWidget(self.status)
    def failed(self,e): self.status.setText(e.message)
    def values(self):
        result=self.filters.values(); result.update(query=self.query.text())
        if self.operator.text():
            try: result["operator_id"]=int(self.operator.text())
            except ValueError: raise ValueError("Operator ID phải là số")
        return result
    def load(self):
        if self.filters.events.count(): self.search(); return
        def done(rows):
            self.filters.events.addItem("Tất cả trong quyền",None)
            for row in rows: self.filters.events.addItem(row["title"],row["id"])
            self.search()
        self.dispatcher.submit(lambda:self.service.events(self.login.token),done,self.failed)
    def search(self): self.offset=0; self.refresh()
    def move(self,delta):
        value=max(0,self.offset+delta)
        if value>=self.total and value: return
        self.offset=value; self.refresh()
    def refresh(self):
        try: filters=self.values()
        except ValueError as e: self.status.setText(str(e)); return
        self.dispatcher.submit(lambda:self.service.history(self.login.token,offset=self.offset,**filters),self.loaded,self.failed)
    def loaded(self,result):
        self.total=result["total"]; fill(self.grid,[[r[k] for k in ["ticket_code","registration_code","attendee","ticket_type","operator_id","checked_at"]] for r in result["items"]]); self.status.setText(f"{self.offset+1 if self.total else 0}–{min(self.offset+50,self.total)} / {self.total}")
    def export(self,format):
        try: filters=self.values()
        except ValueError as e: self.status.setText(str(e)); return
        path=export_path(self,format)
        if not path: return
        self.dispatcher.submit(lambda:self.service.export_history(self.login.token,path,format,True,**filters),lambda _:self.status.setText("Đã xuất lịch sử trong quyền"),self.failed)
