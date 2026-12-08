from dataclasses import dataclass,field
from hashlib import sha256
from secrets import token_bytes,compare_digest
import re
from sqlalchemy import select
from src.models.entities import Ticket,RegistrationDetail,Registration,Event,TicketType
from src.repositories.registrations import RegistrationRepository
from src.repositories.foundation import audit
from src.services.registrations import aware,now_db,validate_list
from src.utils.errors import AppError,invalid
from src.utils.ticket_export import qr_png,ticket_pdf,write_export


def parse_payload(payload):
    if not isinstance(payload,str) or re.fullmatch(r"ETM1:[0-9a-f]{64}",payload) is None: raise invalid("QR phải theo định dạng ETM1 hợp lệ")
    return bytes.fromhex(payload[5:])


@dataclass(frozen=True)
class TicketPreview:
    metadata: dict
    payload: str=field(repr=False)
    png: bytes=field(repr=False)


class TicketService:
    def __init__(self,workflow): self.workflow=workflow

    def metadata(self,db,ticket):
        detail=db.get(RegistrationDetail,ticket.RegistrationDetailId); row=db.get(Registration,detail.RegistrationId)
        event=db.get(Event,ticket.EventId); kind=db.get(TicketType,ticket.TicketTypeId)
        return dict(id=ticket.TicketId,code=str(ticket.TicketCode),status=ticket.Status,event_id=ticket.EventId,event=event.Title,venue=event.Venue,ticket_type=kind.Name,
            registration_id=row.RegistrationId,registration_code=str(row.RegistrationCode),registration_status=row.Status,starts_at=aware(event.StartsAt),ends_at=aware(event.EndsAt))

    def detail(self,token,ticket_id):
        w=self.workflow
        with w.uow_factory() as db:
            ticket=db.get(Ticket,ticket_id)
            if not ticket: raise AppError("NOT_FOUND","Không tìm thấy vé")
            row=db.get(Registration,db.get(RegistrationDetail,ticket.RegistrationDetailId).RegistrationId)
            w.authorize(db,token,row); return self.metadata(db,ticket)

    def list_tickets(self,token,query="",status=None,event_id=None,offset=0):
        validate_list(query,status,{"Active","Used","Cancelled"},offset); w=self.workflow
        with w.uow_factory() as db:
            actor=w.access.current(db,token); rows,total=RegistrationRepository(db).list(actor,query,status,event_id,offset,tickets=True)
            return dict(items=[self.metadata(db,t) for t in rows],total=total)

    def preview(self,token,ticket_id,rotate=False):
        if not isinstance(rotate,bool): raise invalid()
        w=self.workflow; fresh=None
        with w.uow_factory() as db:
            registration_id=db.scalar(select(RegistrationDetail.RegistrationId).join(Ticket,Ticket.RegistrationDetailId==RegistrationDetail.RegistrationDetailId).where(Ticket.TicketId==ticket_id))
            if registration_id is None: raise AppError("NOT_FOUND","Không tìm thấy vé")
            event,row=w.locked(db,registration_id); actor=w.authorize(db,token,row)
            ticket=db.get(Ticket,ticket_id,populate_existing=True)
            if ticket.Status!="Active" or row.Status!="Confirmed" or event.Status=="Cancelled": raise AppError("TICKET_UNAVAILABLE","Vé không còn hoạt động; chỉ xem thông tin lịch sử")
            repo=RegistrationRepository(db)
            if row.TotalAmount>0 and not any(p.Status=="Paid" and p.Amount==row.TotalAmount for p in repo.payments(row.RegistrationId)):
                raise AppError("NOT_PAID","Vé chưa được thanh toán đầy đủ")
            raw=w.cache.get(ticket_id)
            if rotate:
                raw=token_bytes(32); ticket.QRTokenHash=sha256(raw).digest(); ticket.UpdatedAt=now_db(db); fresh={ticket_id:raw}
                audit(db,"QRRotated","Success",actor.UserId,ticket_id,reason="OLD_QR_INVALIDATED",event_id=row.EventId)
                db.flush()
            elif raw is None or not compare_digest(sha256(raw).digest(),bytes(ticket.QRTokenHash)):
                raise AppError("QR_REISSUE_REQUIRED","QR hiện hành không có trên máy này hoặc đã đổi. Tạo lại QR sẽ vô hiệu QR/PDF cũ; cần xác nhận.")
            metadata=self.metadata(db,ticket)
            audit(db,"TicketViewed","Success",actor.UserId,ticket_id,event_id=row.EventId)
        if fresh: w.cache.put_many(fresh)
        payload="ETM1:"+raw.hex()
        return TicketPreview(metadata,payload,qr_png(payload))

    def export(self,token,ticket_id,path,format="pdf",overwrite=False):
        if format not in {"pdf","png"}: raise invalid("Định dạng chỉ PDF hoặc PNG")
        preview=self.preview(token,ticket_id)
        data=ticket_pdf(preview.metadata,preview.payload) if format=="pdf" else preview.png
        return write_export(path,data,"."+format,overwrite)
