from datetime import datetime, timezone
from sqlalchemy import select, func, or_, exists
from src.models.entities import User, Event, EventOrganizer, Registration, RegistrationDetail, Ticket, CheckIn, AuditLog


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def audit(session, action, outcome, actor_id=None, entity_id=None, reason="OK", event_id=None):
    session.add(AuditLog(ActorId=actor_id, EventId=event_id, Action=action, Outcome=outcome, EntityId=entity_id, ReasonCode=reason))


class UserRepository:
    def __init__(self, session):
        self.session = session

    def by_email(self, email):
        return self.session.scalar(select(User).where(User.Email == email))

    def get(self, user_id):
        return self.session.get(User, user_id)

    def search(self, query="", offset=0):
        stmt = select(User)
        if query:
            stmt = stmt.where(or_(User.Email.contains(query, autoescape=True), User.DisplayName.contains(query, autoescape=True)))
        return self.session.scalars(stmt.order_by(User.UserId).offset(offset).limit(50)).all()

    def active_admin_count(self):
        # SQL Server BIT dùng = 1; IS TRUE bị dialect render thành IS 1 (T-SQL không hợp lệ).
        return self.session.scalar(select(func.count()).select_from(User).where(User.Role == "ADMINISTRATOR", User.IsActive == True))

    def has_event_assignment(self, user_id):
        # T-SQL không cho EXISTS làm biểu thức trực tiếp trong SELECT.
        return (self.session.scalar(select(Event.EventId).where(Event.OwnerId == user_id).limit(1)) is not None or
                self.session.scalar(select(EventOrganizer.EventOrganizerId).where(EventOrganizer.UserId == user_id).limit(1)) is not None)

    def add(self, **values):
        user = User(**values)
        self.session.add(user)
        return user


def event_scope(user):
    if user.Role == "ADMINISTRATOR":
        return Event.EventId.is_not(None)
    if user.Role == "ORGANIZER":
        return or_(Event.OwnerId == user.UserId, Event.EventId.in_(select(EventOrganizer.EventId).where(EventOrganizer.UserId == user.UserId)))
    # Dashboard của participant hiển thị các event có đăng ký của chính mình.
    return Event.EventId.in_(select(Registration.EventId).where(Registration.UserId == user.UserId))


class DashboardRepository:
    def __init__(self, session):
        self.session = session

    def metrics(self, user):
        events = select(Event.EventId).where(event_scope(user))
        registration_scope = Registration.EventId.in_(events)
        if user.Role == "PARTICIPANT":
            registration_scope = registration_scope & (Registration.UserId == user.UserId)
        registrations = select(Registration.RegistrationId).where(registration_scope)
        details = select(RegistrationDetail.RegistrationDetailId).where(RegistrationDetail.RegistrationId.in_(registrations))
        tickets = select(Ticket.TicketId).where(Ticket.RegistrationDetailId.in_(details))
        def count(entity, predicate):
            return self.session.scalar(select(func.count()).select_from(entity).where(predicate)) or 0
        # Separate facts: không join tickets/payments/details để cộng đếm bị nhân dòng.
        result = dict(events=count(Event, event_scope(user)), registrations=count(Registration, registration_scope),
                      tickets=count(Ticket, Ticket.TicketId.in_(tickets)), checkins=count(CheckIn, CheckIn.TicketId.in_(tickets)))
        recent = self.session.scalars(select(Event).where(event_scope(user)).order_by(Event.StartsAt.desc(), Event.EventId.desc()).limit(8)).all()
        result["recent"] = [dict(code=e.EventCode, title=e.Title, starts_at=e.StartsAt, venue=e.Venue, status=e.Status) for e in recent]
        return result
