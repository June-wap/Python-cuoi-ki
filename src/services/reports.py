"""Scoped current admission snapshots and payment cash flows (UTC half-open period)."""
from datetime import datetime
from decimal import Decimal
from sqlalchemy import select, func, case, and_, or_
from src.models.entities import Event, Registration, RegistrationDetail, Ticket, TicketType, Payment, CheckIn, User
from src.services.checkins import event_scope
from src.services.registrations import now_db, aware
from src.repositories.registrations import registration_scope
from src.repositories.foundation import audit
from src.utils.errors import invalid


def period(start, end):
    if any(v is not None and not isinstance(v, datetime) for v in [start,end]): raise invalid("Khoảng ngày không hợp lệ")
    if start and end and start >= end: raise invalid("Ngày kết thúc phải sau ngày bắt đầu")


class ReportingService:
    def __init__(self, workflow): self.workflow = workflow

    def load(self, token, event_id=None, start=None, end=None):
        period(start,end); w=self.workflow
        with w.uow_factory() as db:
            actor=w.access.current(db,token)
            events=select(Event).where(event_scope(actor))
            if event_id is not None:
                if actor.Role != "PARTICIPANT": w.access.require_event(db,token,event_id)
                events=events.where(Event.EventId==event_id)
            # Date range applies to event StartsAt, payment cash-flow dates, and timeline.
            if start: events=events.where(Event.StartsAt>=start)
            if end: events=events.where(Event.StartsAt<end)
            now=now_db(db); summaries=[]; distributions=[]; timeline=[]; admissions_list=[]
            def count(stmt): return db.scalar(stmt) or 0
            def in_period(column):
                return and_(column.is_not(None), *([column>=start] if start else []), *([column<end] if end else []))
            for event in db.scalars(events.order_by(Event.StartsAt,Event.EventId)):
                regs=select(Registration.RegistrationId).where(Registration.EventId==event.EventId,registration_scope(actor))
                details=select(RegistrationDetail.RegistrationDetailId).where(RegistrationDetail.RegistrationId.in_(regs))
                eligible_regs=select(Registration.RegistrationId).where(Registration.RegistrationId.in_(regs),Registration.Status=="Confirmed",
                    or_(Registration.TotalAmount==0,select(Payment.PaymentId).where(Payment.RegistrationId==Registration.RegistrationId,Payment.Status=="Paid",Payment.Amount==Registration.TotalAmount).exists()))
                eligible_details=select(RegistrationDetail.RegistrationDetailId).where(RegistrationDetail.RegistrationId.in_(eligible_regs))
                eligible=and_(Ticket.RegistrationDetailId.in_(eligible_details),Ticket.Status.in_(["Active","Used"]),event.Status!="Cancelled")
                issued=count(select(func.count()).select_from(Ticket).where(Ticket.RegistrationDetailId.in_(details)))
                admissions=count(select(func.count()).select_from(Ticket).where(eligible))
                used=count(select(func.count()).select_from(CheckIn).join(Ticket,Ticket.TicketId==CheckIn.TicketId).where(eligible))
                committed=count(select(func.coalesce(func.sum(RegistrationDetail.Quantity),0)).join(Registration,Registration.RegistrationId==RegistrationDetail.RegistrationId).where(Registration.EventId==event.EventId,Registration.Status.in_(["Pending","Confirmed"])))
                payments=select(Payment).where(Payment.RegistrationId.in_(regs))
                cash=payments.subquery()
                gross=count(select(func.sum(cash.c.Amount)).where(cash.c.Status.in_(["Paid","Refunded"]),in_period(cash.c.PaidAt)))
                refund=count(select(func.sum(cash.c.Amount)).where(cash.c.Status=="Refunded",in_period(cash.c.RefundedAt)))
                registrations=count(select(func.count()).select_from(Registration).where(Registration.RegistrationId.in_(regs)))
                confirmed=count(select(func.count()).select_from(Registration).where(Registration.RegistrationId.in_(regs),Registration.Status=="Confirmed"))
                capacity=event.Capacity if actor.Role!="PARTICIPANT" else None
                remaining=max(0,event.Capacity-committed) if capacity is not None else None
                summaries.append(dict(event_id=event.EventId,event=event.Title,date=aware(event.StartsAt),venue=event.Venue,capacity=capacity,remaining=remaining,
                    quota=count(select(func.sum(TicketType.Quota)).where(TicketType.EventId==event.EventId)) if capacity is not None else None,
                    registrations=registrations,confirmed=confirmed,issued=issued,eligible=admissions,checked_in=used,attendance=round(100*used/admissions,2) if admissions else 0,
                    gross=Decimal(gross),refunded=Decimal(refund),net=Decimal(gross)-Decimal(refund)))
                for kind in db.scalars(select(TicketType).where(TicketType.EventId==event.EventId)):
                    td=select(RegistrationDetail.RegistrationDetailId).where(RegistrationDetail.RegistrationId.in_(regs),RegistrationDetail.TicketTypeId==kind.TicketTypeId)
                    issued_type=count(select(func.count()).select_from(Ticket).where(Ticket.RegistrationDetailId.in_(td)))
                    cancelled=count(select(func.count()).select_from(Ticket).where(Ticket.RegistrationDetailId.in_(td),Ticket.Status=="Cancelled"))
                    attended=count(select(func.count()).select_from(CheckIn).join(Ticket,Ticket.TicketId==CheckIn.TicketId).where(eligible,Ticket.TicketTypeId==kind.TicketTypeId))
                    # Snapshot line amount allocates full payments exactly once by detail, not by tickets.
                    line=select(func.sum(RegistrationDetail.UnitPrice*RegistrationDetail.Quantity)).join(Payment,Payment.RegistrationId==RegistrationDetail.RegistrationId).where(RegistrationDetail.RegistrationDetailId.in_(td),Payment.Status.in_(["Paid","Refunded"]),in_period(Payment.PaidAt))
                    line_refund=select(func.sum(RegistrationDetail.UnitPrice*RegistrationDetail.Quantity)).join(Payment,Payment.RegistrationId==RegistrationDetail.RegistrationId).where(RegistrationDetail.RegistrationDetailId.in_(td),Payment.Status=="Refunded",in_period(Payment.RefundedAt))
                    used_type=count(select(func.coalesce(func.sum(RegistrationDetail.Quantity),0)).join(Registration,Registration.RegistrationId==RegistrationDetail.RegistrationId).where(Registration.EventId==event.EventId,Registration.Status.in_(["Pending","Confirmed"]),RegistrationDetail.TicketTypeId==kind.TicketTypeId))
                    distributions.append(dict(event=event.Title,ticket_type=kind.Name,issued=issued_type,cancelled=cancelled,checked_in=attended,
                        free=count(select(func.count()).select_from(Ticket).join(RegistrationDetail,RegistrationDetail.RegistrationDetailId==Ticket.RegistrationDetailId).where(Ticket.RegistrationDetailId.in_(td),RegistrationDetail.UnitPrice==0)),
                        remaining=max(0,min(kind.Quota-used_type,event.Capacity-committed)) if capacity is not None else None,
                        revenue=Decimal(count(line))-Decimal(count(line_refund))))
                for c in db.scalars(select(CheckIn).join(Ticket,Ticket.TicketId==CheckIn.TicketId).where(eligible,in_period(CheckIn.CheckedInAt)).order_by(CheckIn.CheckedInAt)):
                    timeline.append(dict(event=event.Title,checked_at=aware(c.CheckedInAt)))
                admission_query=select(Ticket.TicketCode,TicketType.Name,User.DisplayName,CheckIn.CheckedInAt).join(RegistrationDetail,RegistrationDetail.RegistrationDetailId==Ticket.RegistrationDetailId).join(Registration,Registration.RegistrationId==RegistrationDetail.RegistrationId).join(User,User.UserId==Registration.UserId).join(TicketType,TicketType.TicketTypeId==Ticket.TicketTypeId).outerjoin(CheckIn,CheckIn.TicketId==Ticket.TicketId).where(eligible)
                for code,kind,name,checked in db.execute(admission_query.order_by(Ticket.TicketId)):
                    admissions_list.append(dict(event=event.Title,ticket_code=str(code),ticket_type=kind,attendee=name,checked_at=aware(checked),status="Checked in" if checked else "Not checked in"))
            keys=["registrations","confirmed","issued","eligible","checked_in","gross","refunded","net"]
            metrics={k:sum((e[k] for e in summaries),Decimal(0) if k in {"gross","refunded","net"} else 0) for k in keys}
            metrics.update(events=len(summaries),upcoming=sum(e["date"]>aware(now) for e in summaries),remaining=sum(e["remaining"] or 0 for e in summaries) if actor.Role!="PARTICIPANT" else None)
            metrics["attendance"]=round(100*metrics["checked_in"]/metrics["eligible"],2) if metrics["eligible"] else 0
            return dict(metrics=metrics,events=summaries,types=distributions,timeline=timeline,admissions=admissions_list,generated_at=aware(now),start=start,end=end,scope=actor.Role)

    def export(self,token,path,format="xlsx",overwrite=False,**filters):
        if format not in {"xlsx","pdf"}: raise invalid()
        report=self.load(token,**filters)
        from src.utils.report_export import render_report
        from src.utils.ticket_export import write_export
        result=write_export(path,render_report(report,format),"."+format,overwrite)
        with self.workflow.uow_factory() as db:
            actor=self.workflow.access.current(db,token)
            audit(db,"ReportExport","Success",actor.UserId,reason=format.upper())
        return result
