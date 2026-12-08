"""Authoritative opaque-QR verification and serialized admission transactions."""
from hashlib import sha256
from datetime import timedelta
from sqlalchemy import select, func, or_, cast
from sqlalchemy.dialects.mssql import NVARCHAR
from src.models.entities import Event, EventOrganizer, Registration, RegistrationDetail, Ticket, Payment, CheckIn, User
from src.services.registrations import inventory_lock, now_db, aware, validate_list
from src.services.tickets import parse_payload
from src.repositories.registrations import registration_scope
from src.repositories.foundation import audit
from src.utils.errors import AppError, invalid


def event_scope(actor):
    if actor.Role == "ADMINISTRATOR": return Event.EventId.is_not(None)
    if actor.Role == "ORGANIZER":
        return or_(Event.OwnerId == actor.UserId, Event.EventId.in_(select(EventOrganizer.EventId).where(EventOrganizer.UserId == actor.UserId)))
    return Event.EventId.in_(select(Registration.EventId).where(Registration.UserId == actor.UserId))


class CheckInService:
    def __init__(self, workflow):
        self.workflow = workflow

    def events(self, token):
        w = self.workflow
        with w.uow_factory() as db:
            actor = w.access.current(db, token)
            return [dict(id=e.EventId, title=e.Title) for e in db.scalars(select(Event).where(event_scope(actor)).order_by(Event.StartsAt.desc()).limit(500))]

    def _inspect(self, db, token, event_id, digest):
        w = self.workflow
        actor = w.access.current(db, token)
        w.access.require_event(db, token, event_id)
        ticket = db.scalar(select(Ticket).where(Ticket.QRTokenHash == digest).execution_options(populate_existing=True))
        if ticket is None: return dict(code="UNKNOWN_TICKET"), actor, None
        if ticket.EventId != event_id: return dict(code="WRONG_EVENT"), actor, ticket
        detail = db.get(RegistrationDetail, ticket.RegistrationDetailId)
        row = db.get(Registration, detail.RegistrationId)
        event = db.get(Event, event_id)
        result = dict(ticket_id=ticket.TicketId, ticket_code=str(ticket.TicketCode), registration_code=str(row.RegistrationCode), event=event.Title)
        check = db.scalar(select(CheckIn).where(CheckIn.TicketId == ticket.TicketId))
        if ticket.Status == "Cancelled" or row.Status == "Cancelled" or event.Status == "Cancelled": code = "CANCELLED_TICKET"
        elif row.Status == "Expired": code = "EXPIRED_TICKET"
        elif row.Status != "Confirmed": code = "PAYMENT_NOT_CONFIRMED"
        elif row.TotalAmount > 0 and not db.scalar(select(Payment.PaymentId).where(Payment.RegistrationId == row.RegistrationId, Payment.Status == "Paid", Payment.Amount == row.TotalAmount)): code = "PAYMENT_NOT_CONFIRMED"
        elif check is not None or ticket.Status == "Used":
            code = "ALREADY_CHECKED_IN"
            if check: result.update(checkin_id=check.CheckInId, checked_at=aware(check.CheckedInAt))
        else:
            now = now_db(db)
            if now >= event.EndsAt: code = "EXPIRED_TICKET"
            elif event.Status not in {"Published", "Closed"} or now < event.StartsAt-timedelta(minutes=60): code = "EVENT_NOT_OPEN"
            else: code = "VALID"
        return dict(result, code=code), actor, ticket

    def _run(self, token, event_id, payload, commit):
        w = self.workflow
        try:
            with w.uow_factory() as db:
                actor = w.access.current(db, token)
                w.access.require_event(db, token, event_id)
                try: digest = sha256(parse_payload(payload)).digest()
                except AppError:
                    audit(db, "CheckInRejected", "Rejected", actor.UserId, reason="INVALID_QR", event_id=event_id)
                    return dict(code="INVALID_QR")
                # Lock selected event before looking up/reading mutable ticket state.
                event=inventory_lock(db, event_id)
                db.refresh(event)
                result, actor, ticket = self._inspect(db, token, event_id, digest)
                if commit and result["code"] == "VALID":
                    now = now_db(db)
                    check = CheckIn(TicketId=ticket.TicketId, EventId=event_id, CheckedInBy=actor.UserId, CheckedInAt=now)
                    db.add(check)
                    ticket.Status, ticket.UpdatedAt = "Used", now
                    db.flush()
                    audit(db, "CheckIn", "Success", actor.UserId, ticket.TicketId, event_id=event_id)
                    result.update(code="CHECKED_IN", checkin_id=check.CheckInId, checked_at=aware(now))
                elif result["code"] != "VALID":
                    audit(db, "CheckInRejected", "Rejected", actor.UserId, ticket.TicketId if ticket and ticket.EventId == event_id else None, reason=result["code"], event_id=event_id)
            # Success only after UnitOfWork commit.
            return result
        except AppError as error:
            if error.code in {"FORBIDDEN", "SESSION_EXPIRED", "AUTH_REQUIRED"}: return dict(code="UNAUTHORIZED")
            if error.code.startswith("DB_") or error.code in {"BUSY", "DATA_CONFLICT"}: return dict(code="DATABASE_ERROR")
            raise

    def verify(self, token, event_id, payload): return self._run(token, event_id, payload, False)
    def check_in(self, token, event_id, payload): return self._run(token, event_id, payload, True)

    def export_history(self, token, path, format="xlsx", overwrite=False, **filters):
        if format not in {"xlsx", "pdf"}: raise invalid()
        from src.services.reports import period
        from src.utils.report_export import xlsx_bytes, pdf_bytes
        from src.utils.ticket_export import write_export
        period(filters.get("start"), filters.get("end"))
        result=self.history(token,limit=5000,**filters)
        if result["total"]>5000: raise AppError("EXPORT_LIMIT","Giới hạn 5000 dòng/lần. Thu hẹp event/ngày/operator để xuất đủ kết quả.")
        keys=["event_id","ticket_code","registration_code","attendee","ticket_type","operator_id","checked_at"]
        tables=[("Lịch sử",["Event ID","Vé","Đăng ký","Người tham dự","Loại vé","Operator","Thời điểm UTC"],[[row[k] for k in keys] for row in result["items"]])]
        data=xlsx_bytes(tables) if format=="xlsx" else pdf_bytes(tables,"Lịch sử trong phạm vi quyền • UTC")
        return write_export(path,data,"."+format,overwrite)

    def history(self, token, event_id=None, query="", start=None, end=None, operator_id=None, offset=0, limit=50):
        from src.services.reports import period
        period(start,end)
        validate_list(query, None, set(), offset)
        if not isinstance(limit, int) or not 1 <= limit <= 5000: raise invalid()
        w = self.workflow
        with w.uow_factory() as db:
            actor = w.access.current(db, token)
            stmt = select(CheckIn, Ticket, Registration, User.DisplayName).join(Ticket, Ticket.TicketId == CheckIn.TicketId).join(RegistrationDetail, RegistrationDetail.RegistrationDetailId == Ticket.RegistrationDetailId).join(Registration, Registration.RegistrationId == RegistrationDetail.RegistrationId).join(User, User.UserId == Registration.UserId).where(registration_scope(actor))
            if event_id is not None:
                if actor.Role != "PARTICIPANT": w.access.require_event(db, token, event_id)
                stmt = stmt.where(CheckIn.EventId == event_id)
            if start: stmt = stmt.where(CheckIn.CheckedInAt >= start)
            if end: stmt = stmt.where(CheckIn.CheckedInAt < end)
            if operator_id is not None: stmt = stmt.where(CheckIn.CheckedInBy == operator_id)
            if query: stmt = stmt.where(or_(cast(Ticket.TicketCode, NVARCHAR(36)).contains(query, autoescape=True), cast(Registration.RegistrationCode, NVARCHAR(36)).contains(query, autoescape=True)))
            total = db.scalar(select(func.count()).select_from(stmt.subquery()))
            from src.models.entities import TicketType
            items = [dict(id=c.CheckInId, event_id=c.EventId, ticket_code=str(t.TicketCode), registration_code=str(r.RegistrationCode), attendee=name,
                          ticket_type=db.get(TicketType, t.TicketTypeId).Name, operator_id=c.CheckedInBy, checked_at=aware(c.CheckedInAt))
                     for c,t,r,name in db.execute(stmt.order_by(CheckIn.CheckedInAt.desc(), CheckIn.CheckInId.desc()).offset(offset).limit(limit))]
            return dict(items=items, total=total)
