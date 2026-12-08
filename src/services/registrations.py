"""GD4 atomic workflows. Mọi inventory writer giữ event lock đến commit."""
from datetime import timedelta,timezone
from decimal import Decimal
from uuid import UUID,uuid4
from secrets import token_bytes
from hashlib import sha256
from threading import RLock
from sqlalchemy import select,func,text,cast
from sqlalchemy.dialects.mssql import DATETIME2
from src.models.entities import Event,User,TicketType,Registration,RegistrationDetail,Payment,Ticket,CheckIn,RegistrationStatusHistory,AuditLog
from src.repositories.events import EventRepository
from src.repositories.registrations import RegistrationRepository,registration_scope
from src.repositories.foundation import audit
from src.db.transactions import lock_event
from src.services.events import money
from src.utils.errors import AppError,invalid


def request_uuid(value):
    try: return value if isinstance(value,UUID) else UUID(str(value))
    except (ValueError,TypeError,AttributeError): raise invalid("Request/Attempt key phải là UUID") from None


def basket(items):
    if not isinstance(items,list) or not 1<=len(items)<=50: raise invalid("Chọn từ 1 đến 50 loại vé")
    result={}
    for item in items:
        if not isinstance(item,dict) or set(item)!={"ticket_type_id","quantity"}: raise invalid("Dòng giỏ vé không hợp lệ")
        ident,quantity=item["ticket_type_id"],item["quantity"]
        if isinstance(ident,bool) or not isinstance(ident,int) or not 1<=ident<=9223372036854775807: raise invalid("ID loại vé không hợp lệ")
        if isinstance(quantity,bool) or not isinstance(quantity,int) or not 1<=quantity<=100: raise invalid("Số lượng mỗi loại vé từ 1 đến 100")
        if ident in result: raise invalid("Mỗi loại vé chỉ xuất hiện một lần trong giỏ")
        result[ident]=quantity
    return dict(sorted(result.items()))


def now_db(db): return db.scalar(select(cast(func.sysutcdatetime(),DATETIME2(precision=3))))
def aware(value): return value.replace(tzinfo=timezone.utc) if value else None


def inventory_lock(db,event_id):
    db.execute(text("SET LOCK_TIMEOUT 5000"))
    return lock_event(db,event_id)


class TokenCache:
    """Chỉ RAM; mọi lần dùng vẫn phải đối chiếu hash và quyền trên SQL."""
    def __init__(self): self._values={}; self._lock=RLock()
    def put_many(self,values):
        with self._lock: self._values.update(values)
    def get(self,ticket_id):
        with self._lock: return self._values.get(ticket_id)
    def discard(self,ticket_ids):
        with self._lock:
            for ident in ticket_ids: self._values.pop(ident,None)
    def clear(self):
        with self._lock: self._values.clear()


class RegistrationService:
    def __init__(self,uow_factory,access,ttl_minutes=15,token_cache=None):
        if not isinstance(ttl_minutes,int) or not 1<=ttl_minutes<=1440: raise ValueError("Invalid reservation TTL")
        self.uow_factory,self.access,self.ttl=uow_factory,access,ttl_minutes
        self.cache=token_cache if token_cache is not None else TokenCache()

    def authorize(self,db,token,row,operator=False,admin=False):
        actor=self.access.current(db,token,admin=admin)
        if actor.Role=="ADMINISTRATOR": return actor
        if actor.Role=="PARTICIPANT" and row.UserId==actor.UserId and not operator: return actor
        if actor.Role=="ORGANIZER":
            self.access.require_event(db,token,row.EventId); return actor
        raise AppError("FORBIDDEN","Không có quyền truy cập đăng ký/thanh toán/vé này")

    def locked(self,db,registration_id):
        event_id=db.scalar(select(Registration.EventId).where(Registration.RegistrationId==registration_id))
        if event_id is None: raise AppError("NOT_FOUND","Không tìm thấy đăng ký")
        event=inventory_lock(db,event_id)
        row=db.get(Registration,registration_id,populate_existing=True)
        return event,row

    def set_status(self,db,row,target,actor_id,reason,now):
        transitions={"Pending":{"Confirmed","Cancelled","Expired"},"Confirmed":{"Cancelled"},"Cancelled":set(),"Expired":set()}
        if target not in transitions[row.Status]: raise AppError("STATE_CONFLICT","Chuyển trạng thái đăng ký không hợp lệ")
        db.add(RegistrationStatusHistory(RegistrationId=row.RegistrationId,FromStatus=row.Status,ToStatus=target,ChangedBy=actor_id,Reason=reason))
        row.Status,row.UpdatedAt=target,now
        if target=="Confirmed": row.ConfirmedAt=now
        audit(db,"Registration"+target,"Success",actor_id,row.RegistrationId,reason=reason,event_id=row.EventId)

    def expire_locked(self,db,event_id,now):
        rows=db.scalars(select(Registration).where(Registration.EventId==event_id,Registration.Status=="Pending",Registration.ExpiresAt<=now)).all()
        repo=RegistrationRepository(db)
        for row in rows:
            self.set_status(db,row,"Expired",None,"HOLD_EXPIRED",now)
            for payment in repo.payments(row.RegistrationId):
                if payment.Status=="Pending":
                    payment.Status,payment.UpdatedAt="Failed",now
                    audit(db,"PaymentRejected","Success",None,payment.PaymentId,reason="HOLD_EXPIRED",event_id=event_id)
        db.flush()
        return len(rows)

    def expire_all(self,limit_events=100):
        if not isinstance(limit_events,int) or not 1<=limit_events<=1000: raise invalid()
        with self.uow_factory() as db:
            ids=db.scalars(select(Registration.EventId).where(Registration.Status=="Pending",Registration.ExpiresAt<=func.sysutcdatetime()).distinct().order_by(Registration.EventId).limit(limit_events)).all()
        count=0
        for event_id in ids:
            with self.uow_factory() as db:
                inventory_lock(db,event_id); count+=self.expire_locked(db,event_id,now_db(db))
        return dict(expired=count,events_processed=len(ids))

    def event_options(self,token,query="",creation=False):
        if not isinstance(query,str) or len(query)>200: raise invalid()
        with self.uow_factory() as db:
            actor=self.access.current(db,token)
            stmt=select(Event)
            if creation: stmt=stmt.where(Event.Status=="Published")
            else: stmt=stmt.where(Event.EventId.in_(select(Registration.EventId).where(registration_scope(actor))))
            if query: stmt=stmt.where(Event.Title.contains(query,autoescape=True))
            return [dict(id=e.EventId,title=e.Title) for e in db.scalars(stmt.order_by(Event.StartsAt,Event.EventId).limit(100)).all()]

    def inventory(self,token,event_id):
        with self.uow_factory() as db:
            actor=self.access.current(db,token)
            event=inventory_lock(db,event_id)
            if event.Status!="Published":
                if actor.Role=="PARTICIPANT": raise AppError("REGISTRATION_CLOSED","Sự kiện chưa mở đăng ký")
                self.access.require_event(db,token,event_id)
            now=now_db(db); self.expire_locked(db,event_id,now)
            repo=EventRepository(db); held=0; allocated=0
            for status in ["Pending","Confirmed"]:
                amount=db.scalar(select(func.coalesce(func.sum(RegistrationDetail.Quantity),0)).join(Registration,Registration.RegistrationId==RegistrationDetail.RegistrationId).where(Registration.EventId==event_id,Registration.Status==status))
                if status=="Pending": held=amount
                else: allocated=amount
            types=[]
            for kind in repo.types(event_id):
                committed=repo.commitments(event_id,kind.TicketTypeId)
                if kind.IsActive:
                    types.append(dict(id=kind.TicketTypeId,name=kind.Name,price=kind.Price,quota=kind.Quota,committed=committed,
                        available=max(0,min(kind.Quota-committed,event.Capacity-held-allocated)),sales_opens_at=aware(kind.SalesOpensAt),sales_closes_at=aware(kind.SalesClosesAt),
                        open=event.Status=="Published" and event.RegistrationOpensAt<=now<event.RegistrationClosesAt and kind.SalesOpensAt<=now<kind.SalesClosesAt))
            return dict(id=event_id,title=event.Title,capacity=event.Capacity,reserved=held,confirmed=allocated,available=max(0,event.Capacity-held-allocated),types=types,server_time=aware(now))

    def issue_locked(self,db,event,row,actor_id,now):
        if row.Status!="Confirmed" or event.Status=="Cancelled": raise AppError("NOT_CONFIRMED","Đăng ký chưa được xác nhận hoặc sự kiện đã hủy")
        repo=RegistrationRepository(db); details=repo.details(row.RegistrationId)
        total=sum((d.UnitPrice*d.Quantity for d in details),Decimal("0.00"))
        if total!=row.TotalAmount: raise AppError("AMOUNT_MISMATCH","Tổng đăng ký không khớp giá snapshot")
        if total>0 and not any(p.Status=="Paid" and p.Amount==total for p in repo.payments(row.RegistrationId)):
            raise AppError("NOT_PAID","Chưa có thanh toán được xác nhận đủ tiền")
        occupied={(t.RegistrationDetailId,t.Ordinal) for t in repo.tickets(row.RegistrationId)}; raw={}
        for detail in details:
            for ordinal in range(1,detail.Quantity+1):
                if (detail.RegistrationDetailId,ordinal) in occupied: continue
                token=token_bytes(32)
                ticket=Ticket(RegistrationDetailId=detail.RegistrationDetailId,EventId=row.EventId,TicketTypeId=detail.TicketTypeId,DetailQuantity=detail.Quantity,
                    Ordinal=ordinal,TicketCode=uuid4(),QRTokenHash=sha256(token).digest(),Status="Active",IssuedAt=now)
                db.add(ticket); db.flush(); raw[ticket.TicketId]=token
                audit(db,"TicketIssued","Success",actor_id,ticket.TicketId,event_id=row.EventId)
        return raw

    def create(self,token,event_id,items,request_key):
        quantities=basket(items); key=request_uuid(request_key); raw={}
        with self.uow_factory() as db:
            actor=self.access.current(db,token)
            if actor.Role!="PARTICIPANT": raise AppError("FORBIDDEN","Chỉ Participant đăng ký vé cho chính mình")
            event=inventory_lock(db,event_id); now=now_db(db); self.expire_locked(db,event_id,now)
            old=db.scalar(select(Registration).where(Registration.UserId==actor.UserId,Registration.RequestKey==key))
            repo=RegistrationRepository(db)
            if old:
                if old.EventId!=event_id or {d.TicketTypeId:d.Quantity for d in repo.details(old.RegistrationId)}!=quantities:
                    raise AppError("IDEMPOTENCY_CONFLICT","RequestKey đã được dùng cho giỏ khác")
                result=self.dto(db,old,actor)
            else:
                if event.Status!="Published" or not event.RegistrationOpensAt<=now<event.RegistrationClosesAt: raise AppError("REGISTRATION_CLOSED","Ngoài thời gian đăng ký sự kiện")
                available={t.TicketTypeId:t for t in EventRepository(db).types(event_id)}
                expires=min(now+timedelta(minutes=self.ttl),event.RegistrationClosesAt)
                total=Decimal("0.00"); inventory=EventRepository(db)
                if inventory.commitments(event_id)+sum(quantities.values())>event.Capacity: raise AppError("SOLD_OUT","Không đủ sức chứa sự kiện")
                for ident,quantity in quantities.items():
                    kind=available.get(ident)
                    if not kind or not kind.IsActive or not kind.SalesOpensAt<=now<kind.SalesClosesAt: raise AppError("TYPE_UNAVAILABLE","Loại vé không thuộc sự kiện hoặc ngoài thời hạn bán")
                    if inventory.commitments(event_id,ident)+quantity>kind.Quota: raise AppError("SOLD_OUT","Loại vé không còn đủ số lượng")
                    expires=min(expires,kind.SalesClosesAt); total+=kind.Price*quantity
                total=money(total)
                row=Registration(RegistrationCode=uuid4(),RequestKey=key,UserId=actor.UserId,EventId=event_id,TotalAmount=total,ExpiresAt=expires,CreatedAt=now,UpdatedAt=now,Status="Pending")
                db.add(row); db.flush()
                for ident,quantity in quantities.items(): db.add(RegistrationDetail(RegistrationId=row.RegistrationId,EventId=event_id,TicketTypeId=ident,Quantity=quantity,UnitPrice=available[ident].Price))
                db.add(RegistrationStatusHistory(RegistrationId=row.RegistrationId,FromStatus=None,ToStatus="Pending",ChangedBy=actor.UserId,Reason="REGISTERED"))
                audit(db,"RegistrationCreated","Success",actor.UserId,row.RegistrationId,event_id=event_id); db.flush()
                if total==0:
                    self.set_status(db,row,"Confirmed",actor.UserId,"FREE_REGISTRATION",now); db.flush()
                    raw=self.issue_locked(db,event,row,actor.UserId,now)
                else:
                    payment=Payment(RegistrationId=row.RegistrationId,AttemptKey=uuid4(),Amount=total,Status="Pending",Method="Manual")
                    db.add(payment); db.flush(); audit(db,"PaymentCreated","Success",actor.UserId,payment.PaymentId,event_id=event_id)
                result=self.dto(db,row,actor)
        self.cache.put_many(raw)
        return result

    def dto(self,db,row,actor):
        repo=RegistrationRepository(db); event=db.get(Event,row.EventId); person=db.get(User,row.UserId)
        details=[dict(id=d.RegistrationDetailId,ticket_type_id=d.TicketTypeId,name=db.get(TicketType,d.TicketTypeId).Name,quantity=d.Quantity,unit_price=d.UnitPrice) for d in repo.details(row.RegistrationId)]
        payments=[payment_dto(p) for p in repo.payments(row.RegistrationId)]
        tickets=[dict(id=t.TicketId,code=str(t.TicketCode),status=t.Status) for t in repo.tickets(row.RegistrationId)]
        history=[dict(from_status=h.FromStatus,to_status=h.ToStatus,reason=h.Reason,actor_id=h.ChangedBy,created_at=aware(h.CreatedAt)) for h in repo.history(row.RegistrationId)]
        payment_ids=[p["id"] for p in payments]
        payment_audit=[dict(action=a.Action,actor_id=a.ActorId,reason=a.ReasonCode,created_at=aware(a.CreatedAt)) for a in db.scalars(select(AuditLog)
            .where(AuditLog.EventId==row.EventId,AuditLog.EntityId.in_(payment_ids),AuditLog.Action.startswith("Payment")).order_by(AuditLog.AuditLogId.desc()).limit(100)).all()] if payment_ids else []
        return dict(id=row.RegistrationId,code=str(row.RegistrationCode),event_id=row.EventId,event=event.Title,user_id=row.UserId,participant=person.DisplayName,
            status=row.Status,total=row.TotalAmount,expires_at=aware(row.ExpiresAt),details=details,payments=payments,tickets=tickets,history=history,payment_audit=payment_audit,
            can_cancel=row.Status in {"Pending","Confirmed"} and (actor.Role!="PARTICIPANT" or now_db(db)<event.StartsAt),can_pay=actor.Role in {"ADMINISTRATOR","ORGANIZER"})

    def detail(self,token,registration_id):
        with self.uow_factory() as db:
            row=db.get(Registration,registration_id)
            if not row: raise AppError("NOT_FOUND","Không tìm thấy đăng ký")
            actor=self.authorize(db,token,row); return self.dto(db,row,actor)

    def list_registrations(self,token,query="",status=None,event_id=None,offset=0):
        validate_list(query,status,{"Pending","Confirmed","Cancelled","Expired"},offset)
        with self.uow_factory() as db:
            actor=self.access.current(db,token); rows,total=RegistrationRepository(db).list(actor,query,status,event_id,offset)
            return dict(items=[self.dto(db,row,actor) for row in rows],total=total)

    def cancel_locked(self,db,row,actor,now,reason):
        repo=RegistrationRepository(db); tickets=repo.tickets(row.RegistrationId)
        if any(t.Status=="Used" for t in tickets) or db.scalar(select(CheckIn.CheckInId).where(CheckIn.TicketId.in_([t.TicketId for t in tickets])).limit(1)) is not None:
            raise AppError("ALREADY_USED","Không hủy đăng ký đã check-in")
        for t in tickets:
            if t.Status=="Active":
                t.Status,t.UpdatedAt="Cancelled",now; audit(db,"TicketCancelled","Success",actor.UserId,t.TicketId,event_id=row.EventId)
        for p in repo.payments(row.RegistrationId):
            if p.Status=="Pending": p.Status,p.UpdatedAt="Failed",now; audit(db,"PaymentRejected","Success",actor.UserId,p.PaymentId,reason="REGISTRATION_CANCELLED",event_id=row.EventId)
        self.set_status(db,row,"Cancelled",actor.UserId,reason,now)

    def cancel(self,token,registration_id):
        with self.uow_factory() as db:
            event,row=self.locked(db,registration_id); actor=self.authorize(db,token,row); now=now_db(db)
            if row.Status=="Cancelled": return self.dto(db,row,actor)
            if row.Status=="Expired": raise AppError("STATE_CONFLICT","Đăng ký đã hết hạn")
            if actor.Role=="PARTICIPANT" and now>=event.StartsAt: raise AppError("CANCELLATION_CLOSED","Đã qua thời hạn tự hủy")
            if any(p.Status=="Paid" for p in RegistrationRepository(db).payments(row.RegistrationId)): raise AppError("REFUND_REQUIRED","Admin phải xác nhận hoàn tiền toàn phần trước khi hủy đơn Paid")
            self.cancel_locked(db,row,actor,now,"USER_CANCELLED"); db.flush(); result=self.dto(db,row,actor)
        return result

    def ensure_issued(self,token,registration_id):
        with self.uow_factory() as db:
            event,row=self.locked(db,registration_id); actor=self.authorize(db,token,row)
            raw=self.issue_locked(db,event,row,actor.UserId,now_db(db)); result=self.dto(db,row,actor)
        self.cache.put_many(raw); return result


def payment_dto(p):
    return dict(id=p.PaymentId,registration_id=p.RegistrationId,attempt_key=str(p.AttemptKey),amount=p.Amount,status=p.Status,method=p.Method,
        reference=p.Reference or "",confirmed_by=p.ConfirmedBy,paid_at=aware(p.PaidAt),refunded_at=aware(p.RefundedAt))


def validate_list(query,status,states,offset):
    if not isinstance(query,str) or len(query)>200 or status not in (None,"",*states) or not isinstance(offset,int) or not 0<=offset<=1000000: raise invalid()


class PaymentService:
    def __init__(self,workflow): self.workflow=workflow
    def list_payments(self,token,query="",status=None,event_id=None,offset=0):
        validate_list(query,status,{"Pending","Paid","Failed","Refunded"},offset)
        with self.workflow.uow_factory() as db:
            actor=self.workflow.access.current(db,token); rows,total=RegistrationRepository(db).list(actor,query,status,event_id,offset,payments=True)
            result=[]
            for p in rows:
                row=db.get(Registration,p.RegistrationId)
                item=payment_dto(p); item.update(code=str(row.RegistrationCode),event=db.get(Event,row.EventId).Title,can_decide=actor.Role in {"ADMINISTRATOR","ORGANIZER"},can_refund=actor.Role=="ADMINISTRATOR")
                result.append(item)
            return dict(items=result,total=total)

    def retry(self,token,registration_id,attempt_key):
        key=request_uuid(attempt_key); w=self.workflow; failure=None
        with w.uow_factory() as db:
            event,row=w.locked(db,registration_id); actor=w.authorize(db,token,row); now=now_db(db); w.expire_locked(db,event.EventId,now)
            if row.Status!="Pending": failure=AppError("STATE_CONFLICT","Chỉ thử thanh toán lại khi đăng ký còn Pending")
            else:
                repo=RegistrationRepository(db); old=next((p for p in repo.payments(registration_id) if p.AttemptKey==key),None)
                pending=next((p for p in repo.payments(registration_id) if p.Status=="Pending"),None)
                if old: result=payment_dto(old)
                elif pending: result=payment_dto(pending)
                else:
                    payment=Payment(RegistrationId=registration_id,AttemptKey=key,Amount=row.TotalAmount,Status="Pending",Method="Manual")
                    db.add(payment); db.flush(); audit(db,"PaymentCreated","Success",actor.UserId,payment.PaymentId,event_id=row.EventId); result=payment_dto(payment)
        if failure: raise failure
        return result

    def decide(self,token,payment_id,action,observed_amount=None,reference=""):
        if action not in {"Paid","Failed","Refunded"}: raise invalid("Quyết định thanh toán không hợp lệ")
        if not isinstance(reference,str) or len(reference.encode("utf-16-le"))//2>100: raise invalid("Mã đối soát tối đa 100 ký tự")
        amount=money(observed_amount) if observed_amount is not None else None
        w=self.workflow; raw={}; failure=None
        with w.uow_factory() as db:
            registration_id=db.scalar(select(Payment.RegistrationId).where(Payment.PaymentId==payment_id))
            if registration_id is None: raise AppError("NOT_FOUND","Không tìm thấy thanh toán")
            event,row=w.locked(db,registration_id); actor=w.authorize(db,token,row,operator=True,admin=action=="Refunded")
            now=now_db(db); w.expire_locked(db,event.EventId,now); payment=db.get(Payment,payment_id,populate_existing=True)
            if payment.Status==action:
                if action=="Paid" and (row.Status!="Confirmed" or amount is not None and amount!=row.TotalAmount): raise AppError("AMOUNT_MISMATCH","Trạng thái/số tiền không khớp")
            elif action=="Refunded":
                if payment.Status!="Paid" or row.Status!="Confirmed": raise AppError("STATE_CONFLICT","Chỉ hoàn tiền toàn phần cho Paid/Confirmed")
                if amount is not None and amount!=row.TotalAmount: raise AppError("AMOUNT_MISMATCH","Hoàn tiền phải toàn phần")
                w.cancel_locked(db,row,actor,now,"MANUAL_REFUND")
                payment.Status,payment.RefundedAt,payment.ConfirmedBy,payment.UpdatedAt="Refunded",now,actor.UserId,now
                audit(db,"PaymentRefunded","Success",actor.UserId,payment_id,event_id=row.EventId)
            elif row.Status!="Pending" or payment.Status!="Pending":
                failure=AppError("HOLD_EXPIRED" if row.Status=="Expired" else "STATE_CONFLICT","Đăng ký đã hết hạn hoặc thanh toán không còn Pending. Đối soát tiền đến muộn, không tự phát hành vé.")
            elif action=="Failed":
                payment.Status,payment.ConfirmedBy,payment.UpdatedAt="Failed",actor.UserId,now
                payment.Reference=reference.strip() or None
                audit(db,"PaymentRejected","Success",actor.UserId,payment_id,event_id=row.EventId)
            else:
                total=sum((d.UnitPrice*d.Quantity for d in RegistrationRepository(db).details(row.RegistrationId)),Decimal("0.00"))
                if total!=row.TotalAmount or payment.Amount!=total or amount is not None and amount!=total: raise AppError("AMOUNT_MISMATCH","Số tiền đối soát không khớp tổng snapshot")
                if event.Status not in {"Published","Closed"}: raise AppError("REGISTRATION_CLOSED","Sự kiện không cho xác nhận giữ chỗ hiện hữu")
                payment.Status,payment.ConfirmedBy,payment.PaidAt,payment.Reference,payment.UpdatedAt="Paid",actor.UserId,now,reference.strip() or None,now
                w.set_status(db,row,"Confirmed",actor.UserId,"MANUAL_PAYMENT",now); db.flush()
                raw=w.issue_locked(db,event,row,actor.UserId,now)
                audit(db,"PaymentConfirmed","Success",actor.UserId,payment_id,event_id=row.EventId)
            db.flush(); result=payment_dto(payment)
        w.cache.put_many(raw)
        if failure: raise failure
        return result
