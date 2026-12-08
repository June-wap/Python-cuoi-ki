from sqlalchemy import select,func,or_,cast
from sqlalchemy.dialects.mssql import NVARCHAR
from src.models.entities import Registration,RegistrationDetail,Ticket,Payment,Event,User,EventOrganizer,RegistrationStatusHistory


def registration_scope(actor):
    if actor.Role=="ADMINISTRATOR": return Registration.RegistrationId.is_not(None)
    if actor.Role=="PARTICIPANT": return Registration.UserId==actor.UserId
    events=select(Event.EventId).where(or_(Event.OwnerId==actor.UserId,Event.EventId.in_(select(EventOrganizer.EventId).where(EventOrganizer.UserId==actor.UserId))))
    return Registration.EventId.in_(events)


class RegistrationRepository:
    def __init__(self,db): self.db=db
    def details(self,registration_id):
        return self.db.scalars(select(RegistrationDetail).where(RegistrationDetail.RegistrationId==registration_id).order_by(RegistrationDetail.TicketTypeId)).all()
    def payments(self,registration_id):
        return self.db.scalars(select(Payment).where(Payment.RegistrationId==registration_id).order_by(Payment.PaymentId)).all()
    def tickets(self,registration_id):
        return self.db.scalars(select(Ticket).join(RegistrationDetail,RegistrationDetail.RegistrationDetailId==Ticket.RegistrationDetailId)
            .where(RegistrationDetail.RegistrationId==registration_id).order_by(Ticket.TicketId)).all()
    def history(self,registration_id):
        return self.db.scalars(select(RegistrationStatusHistory).where(RegistrationStatusHistory.RegistrationId==registration_id).order_by(RegistrationStatusHistory.HistoryId)).all()
    def list(self,actor,query="",status=None,event_id=None,offset=0,payments=False,tickets=False):
        entity=Payment if payments else Ticket if tickets else Registration
        stmt=select(entity)
        if payments: stmt=stmt.join(Registration,Registration.RegistrationId==Payment.RegistrationId)
        if tickets: stmt=stmt.join(RegistrationDetail,RegistrationDetail.RegistrationDetailId==Ticket.RegistrationDetailId).join(Registration,Registration.RegistrationId==RegistrationDetail.RegistrationId)
        stmt=stmt.join(Event,Event.EventId==Registration.EventId).where(registration_scope(actor))
        if query:
            predicate=or_(cast(Registration.RegistrationCode,NVARCHAR(36)).contains(query,autoescape=True),Event.Title.contains(query,autoescape=True))
            if tickets: predicate=or_(predicate,cast(Ticket.TicketCode,NVARCHAR(36)).contains(query,autoescape=True))
            stmt=stmt.where(predicate)
        if status: stmt=stmt.where(entity.Status==status)
        if event_id is not None: stmt=stmt.where(Registration.EventId==event_id)
        total=self.db.scalar(select(func.count()).select_from(stmt.subquery()))
        key=Payment.PaymentId if payments else Ticket.TicketId if tickets else Registration.RegistrationId
        return self.db.scalars(stmt.order_by(key.desc()).offset(offset).limit(50)).all(),total
