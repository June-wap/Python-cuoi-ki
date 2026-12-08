"""GD3: catalog/event/type configuration. Không bán vé/thanh toán/check-in."""
from datetime import datetime,timezone
from decimal import Decimal,InvalidOperation
from sqlalchemy import select,func
from src.models.entities import Event,User,TicketType,Registration
from src.models.catalogs import Category,Venue,EventCatalogLink
from src.repositories.events import CatalogRepository,EventRepository,catalog_mutex,visible_scope
from src.repositories.foundation import audit,utcnow
from src.db.transactions import lock_event,admin_mutex
from src.utils.errors import AppError,invalid

ACTIVE_STATES = {"Draft","Published","Closed"}
TRANSITIONS = {"Draft":{"Published","Cancelled"},"Published":{"Closed","Cancelled"},"Closed":{"Completed","Cancelled"},"Completed":set(),"Cancelled":set()}


def name_value(value,maximum,label="Tên"):
    if not isinstance(value,str): raise invalid(f"{label} không hợp lệ")
    value = " ".join(value.split())
    if not 1<=len(value.encode("utf-16-le"))//2<=maximum: raise invalid(f"{label} cần từ 1 đến {maximum} ký tự, trong giới hạn dữ liệu Unicode")
    return value


def description_value(value,maximum=1000):
    if value is None: return None
    if not isinstance(value,str) or len(value.encode("utf-16-le"))//2>maximum: raise invalid(f"Mô tả tối đa {maximum} ký tự, trong giới hạn dữ liệu Unicode")
    return value.strip() or None


def positive_int(value,label="Số lượng"):
    if isinstance(value,bool) or not isinstance(value,int) or not 1<=value<=2147483647:
        raise invalid(f"{label} phải là số nguyên từ 1 đến 2147483647")
    return value


def bool_value(value):
    if not isinstance(value,bool): raise invalid("Trạng thái hoạt động phải là giá trị bật/tắt")
    return value


def money(value):
    if isinstance(value,(float,bool)): raise invalid("Giá phải dùng Decimal hoặc chuỗi số, không dùng float")
    try: amount = Decimal(value)
    except (InvalidOperation,ValueError,TypeError): raise invalid("Giá không hợp lệ") from None
    if not amount.is_finite() or amount<0 or amount>Decimal("9999999999999999.99"):
        raise invalid("Giá ngoài phạm vi DECIMAL(18,2)")
    if amount!=amount.quantize(Decimal("0.01")): raise invalid("Giá có tối đa 2 chữ số thập phân")
    return amount.quantize(Decimal("0.01"))


def utc_value(value):
    if not isinstance(value,datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise invalid("Thời gian cần timezone rõ ràng")
    result = value.astimezone(timezone.utc).replace(tzinfo=None)
    return result.replace(microsecond=result.microsecond//1000*1000)


def aware(value): return value.replace(tzinfo=timezone.utc)
def version(row): return bytes(row.RowVersion).hex()
def check_version(row,expected):
    if not expected or version(row)!=expected: raise AppError("STALE_DATA","Dữ liệu đã thay đổi. Hãy tải lại trước khi lưu.")


def validate_dates(opens,closes,starts,ends):
    if not opens<closes<=starts<ends: raise invalid("Cần mở đăng ký < đóng đăng ký <= bắt đầu < kết thúc")


def category_dto(row):
    return dict(id=row.CategoryId,name=row.Name,description=row.Description or "",is_active=row.IsActive,version=version(row))


def venue_dto(row):
    return dict(id=row.VenueId,name=row.Name,address=row.Address,capacity=row.Capacity,description=row.Description or "",is_active=row.IsActive,version=version(row))


class CatalogService:
    def __init__(self,uow_factory,access,kind):
        if kind not in {"category","venue"}: raise ValueError("Invalid catalog kind")
        self.uow_factory,self.access,self.kind = uow_factory,access,kind
        self.model = Category if kind=="category" else Venue
        self.to_dto = category_dto if kind=="category" else venue_dto

    def list_items(self,token,query="",include_inactive=False,offset=0,min_capacity=None):
        if len(query)>150 or not 0<=offset<=1000000: raise invalid()
        if min_capacity is not None: positive_int(min_capacity,"Sức chứa tối thiểu")
        with self.uow_factory() as db:
            actor = self.access.current(db,token)
            if include_inactive and actor.Role!="ADMINISTRATOR": include_inactive=False
            rows = CatalogRepository(db,self.model).list(query.strip(),not include_inactive,offset,min_capacity=min_capacity)
            return [self.to_dto(row) for row in rows]

    def save(self,token,values,item_id=None,expected_version=None):
        name = name_value(values.get("name"),100 if self.kind=="category" else 150)
        description = description_value(values.get("description"))
        capacity = positive_int(values.get("capacity"),"Sức chứa địa điểm") if self.kind=="venue" else None
        address = name_value(values.get("address"),300,"Địa chỉ") if self.kind=="venue" else None
        with self.uow_factory() as db:
            catalog_mutex(db)
            actor = self.access.current(db,token,admin=True)
            repo = CatalogRepository(db,self.model)
            row = db.get(self.model,item_id) if item_id else None
            if item_id and row is None: raise AppError("NOT_FOUND","Không tìm thấy danh mục/địa điểm")
            if row: check_version(row,expected_version)
            if repo.duplicate(name,item_id): raise AppError("DUPLICATE_NAME","Tên đã được sử dụng, kể cả dữ liệu ngừng dùng")
            if row and self.kind=="venue":
                maximum = db.scalar(select(func.max(Event.Capacity)).join(EventCatalogLink,EventCatalogLink.EventId==Event.EventId).where(
                    EventCatalogLink.VenueId==item_id,Event.Status.in_(ACTIVE_STATES))) or 0
                if capacity<maximum: raise AppError("CAPACITY_CONFLICT","Sức chứa nhỏ hơn sự kiện đang tham chiếu")
            active = bool_value(values.get("is_active",True))
            if row and not active: self._check_unused(db,item_id)
            if row is None:
                row = self.model(); db.add(row)
            row.Name,row.Description,row.IsActive = name,description,active
            row.UpdatedAt = utcnow()
            if self.kind=="venue": row.Address,row.Capacity = address,capacity
            db.flush()
            result = self.to_dto(row)
            audit(db,self.kind.title()+"Saved","Success",actor.UserId,result["id"])
        return result

    def _check_unused(self,db,item_id):
        column = EventCatalogLink.CategoryId if self.kind=="category" else EventCatalogLink.VenueId
        used = db.scalar(select(Event.EventId).join(EventCatalogLink,EventCatalogLink.EventId==Event.EventId).where(column==item_id,Event.Status.in_(ACTIVE_STATES)).limit(1))
        if used is not None: raise AppError("IN_USE","Dữ liệu đang được sự kiện Draft/Published/Closed tham chiếu; không thể ngừng dùng")

    def deactivate(self,token,item_id,expected_version):
        with self.uow_factory() as db:
            catalog_mutex(db)
            actor = self.access.current(db,token,admin=True)
            row = db.get(self.model,item_id)
            if row is None: raise AppError("NOT_FOUND","Không tìm thấy dữ liệu")
            check_version(row,expected_version)
            self._check_unused(db,item_id)
            row.IsActive,row.UpdatedAt = False,utcnow()
            db.flush()
            audit(db,self.kind.title()+"Deactivated","Success",actor.UserId,item_id)
            result = self.to_dto(row)
        return result


class EventService:
    def __init__(self,uow_factory,access): self.uow_factory,self.access = uow_factory,access

    def options(self,token,include_inactive=False):
        with self.uow_factory() as db:
            actor = self.access.current(db,token)
            category_query,venue_query=select(Category),select(Venue)
            if not include_inactive or actor.Role!="ADMINISTRATOR":
                category_query=category_query.where(Category.IsActive==True); venue_query=venue_query.where(Venue.IsActive==True)
            categories = db.scalars(category_query.order_by(Category.Name)).all()
            venues = db.scalars(venue_query.order_by(Venue.Name)).all()
            owners = db.scalars(select(User).where(User.IsActive==True,User.Role.in_(["ADMINISTRATOR","ORGANIZER"])).order_by(User.DisplayName)).all() if actor.Role=="ADMINISTRATOR" else [actor]
            return dict(categories=[category_dto(r) for r in categories],venues=[venue_dto(r) for r in venues],owners=[dict(id=r.UserId,name=r.DisplayName) for r in owners])

    def list_events(self,token,**filters):
        if set(filters)-{"query","category_id","venue_id","status","sort","descending","offset","managed_only"}: raise invalid()
        if len(filters.get("query",""))>200 or not 0<=filters.get("offset",0)<=1000000: raise invalid()
        if filters.get("sort","starts_at") not in EventRepository.SORTS or filters.get("status") not in (None,"",*TRANSITIONS): raise invalid()
        with self.uow_factory() as db:
            actor = self.access.current(db,token)
            rows,total = EventRepository(db).list(actor,**filters)
            return dict(items=[self._dto(db,r,actor) for r in rows],total=total)

    def _can_manage(self,db,event,actor):
        if actor.Role=="ADMINISTRATOR": return True
        if actor.Role!="ORGANIZER": return False
        from src.models.entities import EventOrganizer
        return event.OwnerId==actor.UserId or db.scalar(select(EventOrganizer.EventOrganizerId).where(EventOrganizer.EventId==event.EventId,EventOrganizer.UserId==actor.UserId)) is not None

    def _dto(self,db,row,actor,details=False):
        repo = EventRepository(db)
        link = repo.link(row.EventId)
        category = db.get(Category,link.CategoryId) if link else None
        venue = db.get(Venue,link.VenueId) if link else None
        can_manage = self._can_manage(db,row,actor)
        result = dict(id=row.EventId,code=row.EventCode,title=row.Title,description=row.Description or "",organizer_name=row.OrganizerName,owner_id=row.OwnerId,
            category_id=link.CategoryId if link else None,category=category.Name if category else "Chưa phân loại",venue_id=link.VenueId if link else None,
            venue=venue.Name if venue else row.Venue,address=venue.Address if venue else "",capacity=row.Capacity,status=row.Status,version=version(row),can_manage=can_manage,
            starts_at=aware(row.StartsAt),ends_at=aware(row.EndsAt),registration_opens_at=aware(row.RegistrationOpensAt),registration_closes_at=aware(row.RegistrationClosesAt))
        if details:
            types = repo.types(row.EventId)
            result["ticket_types"] = [ticket_dto(r) for r in types if can_manage or r.IsActive]
            result["quota_total"] = sum(r.Quota for r in types)
            if can_manage:
                result["committed"] = repo.commitments(row.EventId)
                result["live_tickets"] = repo.live_tickets(row.EventId)
        return result

    def detail(self,token,event_id):
        with self.uow_factory() as db:
            actor = self.access.current(db,token)
            event = db.scalar(select(Event).where(Event.EventId==event_id,visible_scope(actor)))
            if event is None: raise AppError("FORBIDDEN","Không có quyền xem sự kiện")
            return self._dto(db,event,actor,True)

    def save(self,token,values,event_id=None,expected_version=None):
        title = name_value(values.get("title"),200,"Tên sự kiện")
        code = name_value(values.get("code"),40,"Mã sự kiện")
        organizer = name_value(values.get("organizer_name"),200,"Đơn vị tổ chức")
        description = description_value(values.get("description"),10000)
        capacity = positive_int(values.get("capacity"),"Sức chứa sự kiện")
        starts,ends,opens,closes = [utc_value(values.get(k)) for k in ("starts_at","ends_at","registration_opens_at","registration_closes_at")]
        validate_dates(opens,closes,starts,ends)
        with self.uow_factory() as db:
            admin_mutex(db); catalog_mutex(db)
            actor = self.access.current(db,token)
            if actor.Role not in {"ADMINISTRATOR","ORGANIZER"}: raise AppError("FORBIDDEN","Bạn không có quyền tạo/sửa sự kiện")
            row = lock_event(db,event_id) if event_id else None
            if row:
                self.access.require_event(db,token,event_id); check_version(row,expected_version)
                if row.Status not in ACTIVE_STATES: raise AppError("STATE_CONFLICT","Không sửa sự kiện đã kết thúc/hủy")
            category,venue = db.get(Category,positive_int(values.get("category_id"),"ID danh mục")),db.get(Venue,positive_int(values.get("venue_id"),"ID địa điểm"))
            if not category or not category.IsActive or not venue or not venue.IsActive: raise invalid("Cần chọn danh mục và địa điểm đang hoạt động")
            if capacity>venue.Capacity: raise AppError("CAPACITY_CONFLICT","Sức chứa sự kiện vượt sức chứa địa điểm")
            owner_id = positive_int(values.get("owner_id",actor.UserId),"ID người phụ trách")
            if actor.Role!="ADMINISTRATOR" and owner_id!=(row.OwnerId if row else actor.UserId): raise AppError("FORBIDDEN","Chỉ Admin được chuyển owner")
            owner = db.get(User,owner_id)
            if not owner or not owner.IsActive or owner.Role not in {"ADMINISTRATOR","ORGANIZER"}: raise invalid("Owner phải là Admin/Organizer đang hoạt động")
            duplicate = db.scalar(select(Event.EventId).where(Event.EventCode==code,Event.EventId!=(event_id or 0)))
            if duplicate is not None: raise AppError("DUPLICATE_CODE","Mã sự kiện đã tồn tại")
            repo = EventRepository(db)
            if row:
                types = repo.types(event_id)
                if sum(t.Quota for t in types)>capacity or max(repo.commitments(event_id),repo.live_tickets(event_id))>capacity:
                    raise AppError("CAPACITY_CONFLICT","Sức chứa nhỏ hơn tổng hạn mức/cam kết/vé còn hiệu lực")
                if any(t.SalesOpensAt<opens or t.SalesClosesAt>closes for t in types): raise invalid("Cửa sổ đăng ký mới không chứa thời hạn bán các loại vé")
                link = repo.link(event_id)
                if repo.commitments(event_id)>0 and (row.StartsAt!=starts or row.EndsAt!=ends or not link or link.VenueId!=venue.VenueId):
                    raise AppError("COMMITMENT_CONFLICT","Không đổi lịch/địa điểm khi còn đăng ký đang giữ/xác nhận")
            else:
                row = Event(Status="Draft"); db.add(row)
                link = None
            row.EventCode,row.Title,row.Description,row.OrganizerName,row.OwnerId = code,title,description,organizer,owner_id
            row.Venue,row.Capacity,row.StartsAt,row.EndsAt = venue.Name,capacity,starts,ends
            row.RegistrationOpensAt,row.RegistrationClosesAt,row.UpdatedAt = opens,closes,utcnow()
            db.flush()
            if not link:
                link = EventCatalogLink(EventId=row.EventId,CategoryId=category.CategoryId,VenueId=venue.VenueId); db.add(link)
            else: link.CategoryId,link.VenueId,link.UpdatedAt = category.CategoryId,venue.VenueId,utcnow()
            db.flush()
            audit(db,"EventSaved","Success",actor.UserId,row.EventId,event_id=row.EventId)
            result = self._dto(db,row,actor,True)
        return result

    def transition(self,token,event_id,target,expected_version):
        with self.uow_factory() as db:
            catalog_mutex(db)
            row = lock_event(db,event_id)
            self.access.require_event(db,token,event_id)
            actor = self.access.current(db,token)
            check_version(row,expected_version)
            if target not in TRANSITIONS[row.Status]: raise AppError("STATE_CONFLICT","Chuyển trạng thái không hợp lệ")
            repo = EventRepository(db)
            now = db.scalar(select(func.sysutcdatetime()))
            if target=="Published":
                link = repo.link(event_id)
                category = db.get(Category,link.CategoryId) if link else None
                venue = db.get(Venue,link.VenueId) if link else None
                types = repo.types(event_id)
                if not category or not category.IsActive or not venue or not venue.IsActive: raise invalid("Cần danh mục/địa điểm đang hoạt động trước xuất bản")
                if row.Capacity>venue.Capacity or sum(t.Quota for t in types)>row.Capacity: raise invalid("Cấu hình sức chứa không hợp lệ")
                if row.RegistrationClosesAt<=now or not any(t.IsActive and t.SalesClosesAt>now for t in types): raise invalid("Cần loại vé đang hoạt động và thời hạn đăng ký/bán chưa kết thúc")
                for t in types:
                    if not row.RegistrationOpensAt<=t.SalesOpensAt<t.SalesClosesAt<=row.RegistrationClosesAt: raise invalid("Thời hạn loại vé không hợp lệ")
            if target=="Cancelled" and (repo.commitments(event_id)>0 or repo.live_tickets(event_id)>0):
                raise AppError("COMMITMENT_CONFLICT","Còn đăng ký/vé có hiệu lực; xử lý hủy/hoàn tiền ở giai đoạn sau trước khi hủy sự kiện")
            if target=="Completed" and now<row.EndsAt: raise invalid("Chỉ hoàn tất sau thời gian kết thúc")
            row.Status,row.UpdatedAt = target,utcnow()
            db.flush()
            audit(db,"EventStatusChanged","Success",actor.UserId,event_id,reason=target,event_id=event_id)
            result = self._dto(db,row,actor,True)
        return result


def ticket_dto(row):
    return dict(id=row.TicketTypeId,event_id=row.EventId,name=row.Name,price=row.Price,quota=row.Quota,is_active=row.IsActive,
        sales_opens_at=aware(row.SalesOpensAt),sales_closes_at=aware(row.SalesClosesAt),version=version(row))


class TicketTypeService:
    def __init__(self,uow_factory,access): self.uow_factory,self.access = uow_factory,access

    def list_types(self,token,event_id):
        return EventService(self.uow_factory,self.access).detail(token,event_id)["ticket_types"]

    def save(self,token,event_id,values,type_id=None,expected_version=None):
        name,price = name_value(values.get("name"),100),money(values.get("price"))
        quota = positive_int(values.get("quota"),"Hạn mức loại vé (0 dùng Ngừng bán)")
        opens,closes = utc_value(values.get("sales_opens_at")),utc_value(values.get("sales_closes_at"))
        with self.uow_factory() as db:
            event = lock_event(db,event_id)
            self.access.require_event(db,token,event_id)
            actor = self.access.current(db,token)
            if event.Status not in ACTIVE_STATES: raise AppError("STATE_CONFLICT","Không sửa vé của sự kiện đã hủy/kết thúc")
            if not event.RegistrationOpensAt<=opens<closes<=event.RegistrationClosesAt: raise invalid("Thời gian bán phải nằm trong cửa sổ đăng ký sự kiện")
            repo = EventRepository(db)
            types = repo.types(event_id)
            row = next((t for t in types if t.TicketTypeId==type_id),None)
            if type_id and row is None: raise AppError("NOT_FOUND","Loại vé không thuộc sự kiện này")
            if row: check_version(row,expected_version)
            if db.scalar(select(TicketType.TicketTypeId).where(TicketType.EventId==event_id,TicketType.Name==name,TicketType.TicketTypeId!=(type_id or 0))) is not None:
                raise AppError("DUPLICATE_NAME","Tên loại vé trùng trong sự kiện")
            if sum(t.Quota for t in types if t.TicketTypeId!=type_id)+quota>event.Capacity: raise AppError("CAPACITY_CONFLICT","Tổng hạn mức loại vé vượt sức chứa sự kiện")
            if row and quota<max(repo.commitments(event_id,type_id),repo.live_tickets(event_id,type_id)):
                raise AppError("COMMITMENT_CONFLICT","Hạn mức nhỏ hơn lượng cam kết/vé có hiệu lực")
            if row is None: row = TicketType(EventId=event_id); db.add(row)
            row.Name,row.Price,row.Quota = name,price,quota
            row.SalesOpensAt,row.SalesClosesAt,row.IsActive,row.UpdatedAt = opens,closes,bool_value(values.get("is_active",True)),utcnow()
            event.UpdatedAt = utcnow()
            db.flush()
            audit(db,"TicketTypeSaved","Success",actor.UserId,row.TicketTypeId,event_id=event_id)
            result = ticket_dto(row)
        return result

    def deactivate(self,token,event_id,type_id,expected_version):
        with self.uow_factory() as db:
            event = lock_event(db,event_id)
            self.access.require_event(db,token,event_id)
            actor = self.access.current(db,token)
            if event.Status not in ACTIVE_STATES: raise AppError("STATE_CONFLICT","Sự kiện không cho thay đổi loại vé")
            row = db.get(TicketType,type_id)
            if not row or row.EventId!=event_id: raise AppError("NOT_FOUND","Loại vé không thuộc sự kiện")
            check_version(row,expected_version)
            row.IsActive,row.UpdatedAt,event.UpdatedAt = False,utcnow(),utcnow()
            db.flush()
            audit(db,"TicketTypeDeactivated","Success",actor.UserId,type_id,event_id=event_id)
            result = ticket_dto(row)
        return result
