"""PySide6 GD3 pages; database chỉ được truy cập qua service trên worker."""
from datetime import datetime,timedelta,timezone
from zoneinfo import ZoneInfo
from PySide6.QtCore import QDate,QTime,QDateTime,QTimeZone,Qt,Signal
from PySide6.QtWidgets import (QWidget,QDialog,QVBoxLayout,QHBoxLayout,QFormLayout,QLabel,QLineEdit,QTextEdit,QSpinBox,QComboBox,
    QCheckBox,QPushButton,QDialogButtonBox,QMessageBox,QDateTimeEdit)
from src.services.events import name_value,positive_int,money,utc_value,validate_dates,TRANSITIONS
from src.utils.errors import AppError

ZONE = ZoneInfo("Asia/Ho_Chi_Minh")


def shown(value): return value.astimezone(ZONE).strftime("%d/%m/%Y %H:%M")


class EditDialog(QDialog):
    def __init__(self,parent,kind,data=None,options=None,event=None):
        super().__init__(parent)
        self.kind,self.data,self.event_context = kind,data or {},event
        self.fields = {}
        self.setWindowTitle({"category":"Danh mục","venue":"Địa điểm","event":"Sự kiện","type":"Loại vé"}[kind])
        self.resize(640,450 if kind in {"category","venue"} else 700)
        layout = QFormLayout(self)
        if kind in {"category","venue","type"}: self.add(layout,"name","Tên","text")
        if kind=="venue":
            self.add(layout,"address","Địa chỉ","text")
            self.add(layout,"capacity","Sức chứa","int",1)
        if kind in {"category","venue"}:
            self.add(layout,"description","Mô tả","description")
            self.add(layout,"is_active","Đang hoạt động","bool",True)
        if kind=="event":
            self.add(layout,"code","Mã sự kiện","text")
            self.add(layout,"title","Tên sự kiện","text")
            self.add(layout,"description","Mô tả","description")
            self.add(layout,"organizer_name","Đơn vị tổ chức","text")
            options = options or dict(categories=[],venues=[],owners=[])
            for key,label,source in [("category_id","Danh mục","categories"),("venue_id","Địa điểm","venues"),("owner_id","Người phụ trách","owners")]:
                rows = [row for row in options[source] if row.get("is_active",True) or row["id"]==self.data.get(key)]
                self.add(layout,key,label,"combo",rows)
            self.add(layout,"capacity","Sức chứa sự kiện","int",1)
            now = datetime.now(timezone.utc).replace(second=0,microsecond=0)
            defaults = dict(starts_at=now+timedelta(days=7),ends_at=now+timedelta(days=7,hours=3),registration_opens_at=now,registration_closes_at=now+timedelta(days=6))
            for key,label in [("registration_opens_at","Mở đăng ký"),("registration_closes_at","Đóng đăng ký"),("starts_at","Bắt đầu"),("ends_at","Kết thúc")]:
                self.add(layout,key,label+" (UTC+07)","datetime",defaults[key])
            layout.addRow(QLabel("Trạng thái: "+self.data.get("status","Draft")+". Chuyển trạng thái qua nút trên danh sách."))
        if kind=="type":
            self.add(layout,"price","Giá VND (tối đa 2 số lẻ)","text","0.00")
            self.add(layout,"quota","Hạn mức (>0)","int",1)
            self.add(layout,"sales_opens_at","Mở bán (UTC+07)","datetime",event["registration_opens_at"])
            self.add(layout,"sales_closes_at","Đóng bán (UTC+07)","datetime",event["registration_closes_at"])
            self.add(layout,"is_active","Đang bán","bool",True)
        self.error = QLabel("")
        self.error.setWordWrap(True); self.error.setObjectName("error")
        layout.addRow(self.error)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.validate); buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def add(self,layout,key,label,kind,default=""):
        value = self.data.get(key,default)
        if kind=="int":
            widget = QSpinBox(); widget.setRange(1,2147483647); widget.setValue(int(value))
        elif kind=="bool": widget=QCheckBox(); widget.setChecked(bool(value))
        elif kind=="description": widget=QTextEdit(); widget.setPlainText(str(value or "")); widget.setMaximumHeight(95)
        elif kind=="combo":
            widget=QComboBox(); widget.addItem("Chọn…",None)
            for row in default: widget.addItem(row["name"],row["id"])
            idx=widget.findData(self.data.get(key)); widget.setCurrentIndex(max(0,idx))
        elif kind=="datetime":
            widget=QDateTimeEdit(); widget.setCalendarPopup(True); widget.setDisplayFormat("dd/MM/yyyy HH:mm:ss")
            zone=QTimeZone(b"Asia/Ho_Chi_Minh")
            widget.setTimeZone(zone)
            widget.setDateTime(QDateTime.fromMSecsSinceEpoch(round(value.timestamp()*1000),zone))
        else: widget=QLineEdit(str(value if value is not None else ""))
        widget.setAccessibleName(label)
        self.fields[key]=widget
        layout.addRow(label,widget)

    def values(self):
        result={}
        for key,w in self.fields.items():
            if isinstance(w,QSpinBox): result[key]=w.value()
            elif isinstance(w,QCheckBox): result[key]=w.isChecked()
            elif isinstance(w,QComboBox): result[key]=w.currentData()
            elif isinstance(w,QTextEdit): result[key]=w.toPlainText()
            elif isinstance(w,QDateTimeEdit):
                d,t=w.dateTime().date(),w.dateTime().time()
                result[key]=datetime(d.year(),d.month(),d.day(),t.hour(),t.minute(),t.second(),t.msec()*1000,tzinfo=ZONE).astimezone(timezone.utc)
            else: result[key]=w.text()
        return result

    def validate(self):
        try:
            data=self.values()
            if self.kind=="event":
                for field,limit in [("title",200),("code",40),("organizer_name",200)]: name_value(data[field],limit)
                if any(data[k] is None for k in ["category_id","venue_id","owner_id"]): raise AppError("VALIDATION","Chọn danh mục, địa điểm và người phụ trách")
                validate_dates(*[utc_value(data[k]) for k in ["registration_opens_at","registration_closes_at","starts_at","ends_at"]])
            else: name_value(data["name"],150 if self.kind=="venue" else 100)
            if "capacity" in data: positive_int(data["capacity"],"Sức chứa")
            if self.kind=="venue": name_value(data["address"],300,"Địa chỉ")
            if self.kind=="type":
                money(data["price"])
                if not self.event_context["registration_opens_at"]<=data["sales_opens_at"]<data["sales_closes_at"]<=self.event_context["registration_closes_at"]: raise AppError("VALIDATION","Thời hạn bán phải nằm trong thời hạn đăng ký")
        except AppError as e:
            self.error.setText(e.message); return
        self.accept()


class AsyncPage(QWidget):
    session_expired=Signal()

    def __init__(self,login,dispatcher):
        super().__init__()
        self.login,self.dispatcher=login,dispatcher
        self.busy=False; self.buttons=[]; self.controls=[]; self.reload_after=False
        self.layout=QVBoxLayout(self)
        self.status=QLabel(""); self.status.setWordWrap(True)

    def button(self,bar,label,fn,allowed=lambda:True):
        widget=QPushButton(label); widget.clicked.connect(fn); bar.addWidget(widget)
        self.buttons.append((widget,allowed)); return widget

    def enable(self,busy):
        self.busy=busy
        for widget,allowed in self.buttons: widget.setEnabled(not busy and allowed())
        for widget in self.controls: widget.setEnabled(not busy)

    def execute(self,fn,done):
        if self.busy: return
        self.enable(True); self.status.setText("Đang xử lý…")
        def failed(error):
            self.status.setText(error.message)
            if error.code=="SESSION_EXPIRED": self.session_expired.emit()
        def finished():
            if self.status.text()=="Đang xử lý…": self.status.setText("Hoàn tất")
            self.enable(False)
            if self.reload_after:
                self.reload_after=False; self.load()
        self.dispatcher.submit(fn,done,failed,finished)

    def saved(self,_):
        self.status.setText("Đã lưu thành công"); self.reload_after=True


class CatalogPage(AsyncPage):
    def __init__(self,service,login,dispatcher,kind):
        super().__init__(login,dispatcher)
        from src.ui.windows import title,table
        self.service,self.kind,self.rows,self.offset=service,kind,[],0
        self.layout.addWidget(title("Danh mục sự kiện" if kind=="category" else "Địa điểm"))
        bar=QHBoxLayout(); self.query=QLineEdit(); self.query.setPlaceholderText("Tìm theo tên")
        self.inactive=QCheckBox("Gồm ngừng dùng"); self.inactive.setVisible(login.role=="ADMINISTRATOR")
        bar.addWidget(self.query); bar.addWidget(self.inactive)
        self.button(bar,"Tìm",self.search)
        self.button(bar,"Thêm",lambda:self.edit(),lambda:login.role=="ADMINISTRATOR")
        self.button(bar,"Sửa",lambda:self.edit(self.selected()),lambda:login.role=="ADMINISTRATOR" and self.selected() is not None)
        self.button(bar,"Ngừng dùng",self.deactivate,lambda:login.role=="ADMINISTRATOR" and self.selected() is not None)
        self.layout.addLayout(bar)
        if kind=="venue":
            filterbar=QHBoxLayout(); filterbar.addWidget(QLabel("Sức chứa tối thiểu"))
            self.minimum=QSpinBox(); self.minimum.setRange(0,2147483647); filterbar.addWidget(self.minimum); self.layout.addLayout(filterbar)
            self.controls.append(self.minimum)
        self.grid=table(["Tên","Mô tả","Hoạt động"] if kind=="category" else ["Tên","Địa chỉ","Sức chứa","Mô tả","Hoạt động"])
        self.grid.itemSelectionChanged.connect(lambda:self.enable(self.busy))
        self.layout.addWidget(self.grid)
        footer=QHBoxLayout(); self.button(footer,"Trước",lambda:self.page(-50)); self.button(footer,"Sau",lambda:self.page(50))
        self.layout.addLayout(footer); self.layout.addWidget(self.status)
        self.controls += [self.query,self.inactive]
        self.query.returnPressed.connect(self.search); self.enable(False)

    def selected(self):
        idx=self.grid.currentRow(); return self.rows[idx] if 0<=idx<len(self.rows) else None
    def search(self): self.offset=0; self.load()
    def page(self,delta): self.offset=max(0,self.offset+delta); self.load()
    def load(self):
        query,include,offset=self.query.text(),self.inactive.isChecked(),self.offset
        minimum=self.minimum.value() or None if self.kind=="venue" else None
        self.execute(lambda:self.service.list_items(self.login.token,query,include,offset,minimum),self.loaded)
    def loaded(self,rows):
        from src.ui.windows import fill
        self.rows=rows
        fill(self.grid,[[r["name"],r["description"],"Có" if r["is_active"] else "Không"] if self.kind=="category" else [r["name"],r["address"],r["capacity"],r["description"],"Có" if r["is_active"] else "Không"] for r in rows])
        self.status.setText(f"Trang {self.offset//50+1} • {len(rows)} bản ghi")
    def edit(self,row=None):
        dialog=EditDialog(self,self.kind,row)
        if dialog.exec()!=QDialog.DialogCode.Accepted: dialog.deleteLater(); return
        values=dialog.values(); dialog.deleteLater()
        self.execute(lambda:self.service.save(self.login.token,values,row["id"] if row else None,row["version"] if row else None),self.saved)
    def deactivate(self):
        row=self.selected()
        if row and QMessageBox.question(self,"Ngừng sử dụng","Ngừng sử dụng dữ liệu này? Lịch sử được giữ nguyên; sẽ từ chối nếu sự kiện đang tham chiếu.") == QMessageBox.StandardButton.Yes:
            self.execute(lambda:self.service.deactivate(self.login.token,row["id"],row["version"]),self.saved)


class EventDetailDialog(QDialog):
    def __init__(self,parent,event):
        super().__init__(parent)
        from src.ui.windows import table,fill,title
        self.setWindowTitle("Chi tiết sự kiện"); self.resize(900,550)
        box=QVBoxLayout(self); box.addWidget(title(event["title"]))
        label=QLabel(f"{event['code']} • {event['status']}\n{event['category']} • {event['venue']}\n{event['address']}\n{shown(event['starts_at'])} → {shown(event['ends_at'])} (UTC+07)\nSức chứa: {event['capacity']} • Tổng hạn mức: {event['quota_total']}\n{event['description']}")
        label.setTextFormat(Qt.TextFormat.PlainText); label.setWordWrap(True); box.addWidget(label)
        grid=table(["Loại vé","Giá","Hạn mức","Mở bán","Đóng bán","Hoạt động"])
        fill(grid,[[t["name"],str(t["price"]),t["quota"],shown(t["sales_opens_at"]),shown(t["sales_closes_at"]),t["is_active"]] for t in event["ticket_types"]]); box.addWidget(grid)
        close=QPushButton("Đóng"); close.clicked.connect(self.accept); box.addWidget(close)


class EventsPage(AsyncPage):
    ticket_types_requested=Signal(object)

    def __init__(self,service,login,dispatcher):
        super().__init__(login,dispatcher)
        from src.ui.windows import title,table
        self.service,self.rows,self.offset,self.options=service,[],0,{}
        self.layout.addWidget(title("Quản lý sự kiện"))
        bar=QHBoxLayout(); self.query=QLineEdit(); self.query.setPlaceholderText("Tìm tên sự kiện")
        self.category,self.venue,self.state,self.sort=QComboBox(),QComboBox(),QComboBox(),QComboBox()
        self.descending=QCheckBox("Giảm dần")
        for combo in [self.category,self.venue]: combo.addItem("Tất cả",None)
        self.state.addItem("Mọi trạng thái",None)
        for status in TRANSITIONS: self.state.addItem(status,status)
        for key,label in [("starts_at","Ngày bắt đầu"),("title","Tên"),("capacity","Sức chứa"),("status","Trạng thái"),("created_at","Ngày tạo")]: self.sort.addItem(label,key)
        bar.addWidget(self.query)
        self.button(bar,"Tìm / Lọc",self.search); self.layout.addLayout(bar)
        filterbar=QHBoxLayout()
        for w in [self.category,self.venue,self.state,self.sort]:
            w.setMinimumWidth(150); filterbar.addWidget(w)
        filterbar.addWidget(self.descending); self.layout.addLayout(filterbar)
        actions=QHBoxLayout()
        self.button(actions,"Thêm sự kiện",lambda:self.edit(),lambda:login.role in {"ADMINISTRATOR","ORGANIZER"})
        self.button(actions,"Sửa",lambda:self.edit(self.selected()),self.can_edit)
        self.button(actions,"Chi tiết",self.detail,lambda:self.selected() is not None)
        self.button(actions,"Loại vé",lambda:self.ticket_types_requested.emit(self.selected()),self.can_edit)
        for target,label in [("Published","Xuất bản"),("Closed","Đóng"),("Completed","Hoàn tất"),("Cancelled","Hủy sự kiện")]:
            self.button(actions,label,lambda checked=False,t=target:self.transition(t),lambda t=target:self.can_transition(t))
        self.layout.addLayout(actions)
        self.grid=table(["Mã","Tên","Danh mục","Địa điểm","Bắt đầu UTC+07","Sức chứa","Trạng thái"])
        self.grid.itemSelectionChanged.connect(lambda:self.enable(self.busy)); self.layout.addWidget(self.grid)
        footer=QHBoxLayout(); self.button(footer,"Trước",lambda:self.page(-50)); self.button(footer,"Sau",lambda:self.page(50))
        self.layout.addLayout(footer); self.layout.addWidget(self.status)
        self.controls=[self.query,self.category,self.venue,self.state,self.sort,self.descending]
        self.query.returnPressed.connect(self.search); self.enable(False)

    def selected(self):
        idx=self.grid.currentRow(); return self.rows[idx] if 0<=idx<len(self.rows) else None
    def can_edit(self):
        row=self.selected(); return row is not None and row["can_manage"] and row["status"] in {"Draft","Published","Closed"}
    def can_transition(self,target):
        row=self.selected(); return row is not None and row["can_manage"] and target in TRANSITIONS[row["status"]]
    def search(self): self.offset=0; self.load()
    def page(self,delta): self.offset=max(0,self.offset+delta); self.load()
    def load(self):
        filters=dict(query=self.query.text(),category_id=self.category.currentData(),venue_id=self.venue.currentData(),status=self.state.currentData(),sort=self.sort.currentData(),descending=self.descending.isChecked(),offset=self.offset)
        self.execute(lambda:dict(options=self.service.options(self.login.token,include_inactive=True),result=self.service.list_events(self.login.token,**filters)),self.loaded)
    def loaded(self,data):
        from src.ui.windows import fill
        self.options=data["options"]; self.rows=data["result"]["items"]
        for combo,key in [(self.category,"categories"),(self.venue,"venues")]:
            current=combo.currentData(); combo.clear(); combo.addItem("Tất cả",None)
            for row in self.options[key]: combo.addItem(row["name"],row["id"])
            combo.setCurrentIndex(max(0,combo.findData(current)))
        fill(self.grid,[[r["code"],r["title"],r["category"],r["venue"],shown(r["starts_at"]),r["capacity"],r["status"]] for r in self.rows])
        self.status.setText(f"Trang {self.offset//50+1} • Tổng {data['result']['total']} sự kiện")
    def edit(self,row=None):
        holder={}
        def opened(data):
            dialog=EditDialog(self,"event",data["event"],data["options"])
            if self.login.role!="ADMINISTRATOR" and row:
                dialog.fields["owner_id"].addItem("Owner hiện tại",row["owner_id"])
                dialog.fields["owner_id"].setCurrentIndex(dialog.fields["owner_id"].findData(row["owner_id"]))
                dialog.fields["owner_id"].setEnabled(False)
            if not row and self.login.role=="ORGANIZER": dialog.fields["owner_id"].setCurrentIndex(dialog.fields["owner_id"].findData(self.login.user_id))
            if dialog.exec()==QDialog.DialogCode.Accepted:
                values=dialog.values()
                ident,ver=row["id"] if row else None,data["event"]["version"] if row else None
                self.execute(lambda:self.service.save(self.login.token,values,ident,ver),self.saved)
            dialog.deleteLater()
        def loaded(data): holder["data"]=data
        # Form options/detail luôn đọc mới trên worker trước khi dialog mở.
        if self.busy: return
        self.enable(True); self.status.setText("Đang tải form…")
        def finish():
            self.enable(False)
            if "data" in holder: opened(holder["data"])
        def fail(e):
            self.status.setText(e.message)
            if e.code=="SESSION_EXPIRED": self.session_expired.emit()
        self.dispatcher.submit(lambda:dict(options=self.service.options(self.login.token),event=self.service.detail(self.login.token,row["id"]) if row else None),loaded,fail,finish)
    def detail(self):
        row=self.selected()
        if row: self.execute(lambda:self.service.detail(self.login.token,row["id"]),lambda event:EventDetailDialog(self,event).exec())
    def transition(self,target):
        row=self.selected()
        if row and QMessageBox.question(self,"Đổi trạng thái",f"Chuyển sự kiện sang {target}? Đăng ký/vé đang có hiệu lực có thể chặn thao tác.")==QMessageBox.StandardButton.Yes:
            self.execute(lambda:self.service.transition(self.login.token,row["id"],target,row["version"]),self.saved)


class TicketTypesPage(AsyncPage):
    def __init__(self,service,event_service,login,dispatcher):
        super().__init__(login,dispatcher)
        from src.ui.windows import title,table
        self.service,self.event_service,self.rows,self.event_context=service,event_service,[],None
        self.layout.addWidget(title("Cấu hình loại vé"))
        bar=QHBoxLayout(); self.search_event=QLineEdit(); self.search_event.setPlaceholderText("Tìm sự kiện phụ trách theo tên")
        self.selector=QComboBox(); bar.addWidget(self.search_event); bar.addWidget(self.selector)
        self.button(bar,"Tìm sự kiện",self.load); self.button(bar,"Tải loại vé",self.load_selected)
        self.layout.addLayout(bar)
        actions=QHBoxLayout(); self.button(actions,"Thêm",lambda:self.edit(),self.can_edit)
        self.button(actions,"Sửa",lambda:self.edit(self.selected()),lambda:self.can_edit() and self.selected() is not None)
        self.button(actions,"Ngừng bán",self.deactivate,lambda:self.can_edit() and self.selected() is not None)
        self.layout.addLayout(actions)
        self.summary=QLabel(""); self.summary.setTextFormat(Qt.TextFormat.PlainText); self.layout.addWidget(self.summary)
        self.grid=table(["Tên","Giá VND","Hạn mức","Mở bán UTC+07","Đóng bán UTC+07","Đang bán"])
        self.grid.itemSelectionChanged.connect(lambda:self.enable(self.busy)); self.layout.addWidget(self.grid); self.layout.addWidget(self.status)
        self.controls=[self.selector,self.search_event]; self.enable(False)
    def selected(self):
        idx=self.grid.currentRow(); return self.rows[idx] if 0<=idx<len(self.rows) else None
    def can_edit(self): return self.event_context is not None and self.event_context["can_manage"] and self.event_context["status"] in {"Draft","Published","Closed"}
    def set_event(self,event):
        if not event: return
        self.selector.clear(); self.selector.addItem(event["title"],event["id"]); self.load_selected()
    def load(self):
        if self.event_context is not None and not self.search_event.text(): self.load_selected(); return
        query=self.search_event.text()
        def got(data):
            self.selector.clear()
            for row in data["items"]: self.selector.addItem(row["title"],row["id"])
            self.status.setText("Chọn sự kiện rồi Tải loại vé" if data["items"] else "Chưa có sự kiện phụ trách")
            self.event_context=None; self.rows=[]
            from src.ui.windows import fill
            fill(self.grid,[])
        self.execute(lambda:self.event_service.list_events(self.login.token,query=query,managed_only=True),got)
    def load_selected(self):
        ident=self.selector.currentData()
        if ident is None: return
        self.execute(lambda:self.event_service.detail(self.login.token,ident),self.loaded)
    def loaded(self,event):
        from src.ui.windows import fill
        self.event_context,self.rows=event,event["ticket_types"]
        self.summary.setText(f"{event['title']} • {event['status']} • Sức chứa {event['capacity']} • Tổng hạn mức {event['quota_total']} • Cam kết {event.get('committed','—')}")
        fill(self.grid,[[r["name"],str(r["price"]),r["quota"],shown(r["sales_opens_at"]),shown(r["sales_closes_at"]),"Có" if r["is_active"] else "Không"] for r in self.rows])
        self.status.setText("Giá dùng Decimal; ngừng bán không xóa lịch sử hoặc tự giải phóng hạn mức")
    def edit(self,row=None):
        if not self.event_context: return
        dialog=EditDialog(self,"type",row,event=self.event_context)
        if dialog.exec()!=QDialog.DialogCode.Accepted: dialog.deleteLater(); return
        values=dialog.values(); dialog.deleteLater(); event_id=self.event_context["id"]
        self.execute(lambda:self.service.save(self.login.token,event_id,values,row["id"] if row else None,row["version"] if row else None),self.saved)
    def deactivate(self):
        row=self.selected()
        if row and QMessageBox.question(self,"Ngừng bán","Ngừng bán loại vé? Vé/đăng ký cũ và hạn mức vẫn giữ nguyên.")==QMessageBox.StandardButton.Yes:
            self.execute(lambda:self.service.deactivate(self.login.token,self.event_context["id"],row["id"],row["version"]),self.saved)
