from sqlalchemy import select,func,or_,text
from src.models.entities import Event,User,EventOrganizer,TicketType,Registration,RegistrationDetail,Ticket
from src.models.catalogs import Category,Venue,EventCatalogLink
from src.utils.errors import AppError


def catalog_mutex(db):
    result = db.scalar(text("DECLARE @r INT; EXEC @r=sys.sp_getapplock @Resource=N'ETM_GD3_CATALOG',@LockMode='Exclusive',@LockOwner='Transaction',@LockTimeout=5000; SELECT @r;"))
    if result is None or result < 0: raise AppError("BUSY","Danh mục/địa điểm đang được cập nhật. Hãy thử lại.")


def managed_scope(user):
    if user.Role == "ADMINISTRATOR": return Event.EventId.is_not(None)
    return or_(Event.OwnerId==user.UserId,Event.EventId.in_(select(EventOrganizer.EventId).where(EventOrganizer.UserId==user.UserId)))


def visible_scope(user):
    if user.Role == "ADMINISTRATOR": return managed_scope(user)
    if user.Role == "ORGANIZER": return or_(managed_scope(user),Event.Status=="Published")
    return Event.Status=="Published"


class CatalogRepository:
    def __init__(self,db,model): self.db,self.model = db,model

    def list(self,query="",active_only=True,offset=0,limit=50,min_capacity=None):
        stmt = select(self.model)
        if query: stmt = stmt.where(self.model.Name.contains(query,autoescape=True))
        if active_only: stmt = stmt.where(self.model.IsActive==True)
        if min_capacity is not None: stmt = stmt.where(self.model.Capacity>=min_capacity)
        return self.db.scalars(stmt.order_by(self.model.Name,list(self.model.__table__.primary_key.columns)[0]).offset(offset).limit(limit)).all()

    def duplicate(self,name,exclude_id=None):
        stmt = select(self.model).where(self.model.Name==name)
        if exclude_id is not None: stmt = stmt.where(list(self.model.__table__.primary_key.columns)[0]!=exclude_id)
        return self.db.scalar(stmt)


class EventRepository:
    SORTS = {"starts_at":Event.StartsAt,"title":Event.Title,"status":Event.Status,"capacity":Event.Capacity,"created_at":Event.CreatedAt}

    def __init__(self,db): self.db = db

    def list(self,user,query="",category_id=None,venue_id=None,status=None,sort="starts_at",descending=False,offset=0,managed_only=False):
        stmt = select(Event).outerjoin(EventCatalogLink,EventCatalogLink.EventId==Event.EventId)
        stmt = stmt.where(managed_scope(user) if managed_only and user.Role in {"ADMINISTRATOR","ORGANIZER"} else visible_scope(user))
        if managed_only and user.Role=="PARTICIPANT": stmt = stmt.where(Event.EventId<0)
        if query: stmt = stmt.where(Event.Title.contains(query,autoescape=True))
        if category_id is not None: stmt = stmt.where(EventCatalogLink.CategoryId==category_id)
        if venue_id is not None: stmt = stmt.where(EventCatalogLink.VenueId==venue_id)
        if status: stmt = stmt.where(Event.Status==status)
        total = self.db.scalar(select(func.count()).select_from(stmt.subquery()))
        order = self.SORTS[sort]
        return self.db.scalars(stmt.order_by(order.desc() if descending else order.asc(),Event.EventId).offset(offset).limit(50)).all(),total

    def link(self,event_id):
        return self.db.scalar(select(EventCatalogLink).where(EventCatalogLink.EventId==event_id))

    def types(self,event_id):
        return self.db.scalars(select(TicketType).where(TicketType.EventId==event_id).order_by(TicketType.TicketTypeId)).all()

    def commitments(self,event_id,type_id=None):
        stmt = select(func.coalesce(func.sum(RegistrationDetail.Quantity),0)).join(Registration,Registration.RegistrationId==RegistrationDetail.RegistrationId).where(
            Registration.EventId==event_id,Registration.Status.in_(["Pending","Confirmed"]))
        if type_id is not None: stmt = stmt.where(RegistrationDetail.TicketTypeId==type_id)
        return self.db.scalar(stmt)

    def live_tickets(self,event_id,type_id=None):
        stmt = select(func.count()).select_from(Ticket).where(Ticket.EventId==event_id,Ticket.Status.in_(["Active","Used"]))
        if type_id is not None: stmt = stmt.where(Ticket.TicketTypeId==type_id)
        return self.db.scalar(stmt)
