from decimal import Decimal
from uuid import uuid4
import pytest
from src.services.registrations import basket,request_uuid,TokenCache
from src.services.tickets import parse_payload,TicketPreview
from src.utils.ticket_export import qr_png,write_export
from src.utils.errors import AppError
from src.config.settings import Settings,ROOT
from datetime import datetime,timezone,timedelta
from src.utils.ticket_export import ticket_pdf
import re

pytestmark=pytest.mark.unit


@pytest.mark.parametrize("items",[[],None,[dict(ticket_type_id=1,quantity=0)],[dict(ticket_type_id=1,quantity=True)],[dict(ticket_type_id=1,quantity=101)],
    [dict(ticket_type_id=1,quantity=1),dict(ticket_type_id=1,quantity=2)],[dict(ticket_type_id=1,quantity=1,price="0")]])
def test_basket_rejects_untrusted_or_invalid_input(items):
    with pytest.raises(AppError): basket(items)


def test_key_and_basket_normalization():
    key=uuid4(); assert request_uuid(str(key))==key
    assert list(basket([dict(ticket_type_id=2,quantity=1),dict(ticket_type_id=1,quantity=3)]))==[1,2]
    with pytest.raises(AppError): request_uuid("bad")


@pytest.mark.parametrize("payload",["https://example.invalid","ETM1:"+"A"*64,"ETM1:"+"0"*63,"ETM1:"+"z"*64,None])
def test_qr_parser_never_accepts_urls_pii_or_malformed(payload):
    with pytest.raises(AppError): parse_payload(payload)


def test_qr_is_deterministic_and_token_not_in_repr():
    payload="ETM1:"+"a0"*32
    assert parse_payload(payload)==bytes.fromhex("a0"*32)
    assert qr_png(payload)==qr_png(payload)
    assert payload not in repr(TicketPreview({},payload,b"png"))
    cache=TokenCache(); cache.put_many({1:b"opaque"}); assert cache.get(1)==b"opaque"
    cache.clear(); assert cache.get(1) is None


def test_export_path_and_overwrite_safety(tmp_path):
    target=tmp_path/"ticket.png"
    write_export(target,b"first",".png")
    with pytest.raises(AppError): write_export(target,b"second",".png")
    assert target.read_bytes()==b"first"
    write_export(target,b"replacement",".png",True)
    assert target.read_bytes()==b"replacement"
    with pytest.raises(AppError): write_export(ROOT/"src/unsafe.pdf",b"data",".pdf")
    with pytest.raises(AppError): write_export(tmp_path/".env",b"data",".pdf")


def test_reservation_ttl_configuration(tmp_path):
    file=tmp_path/"env"; file.write_text("RESERVATION_TTL_MINUTES=7\n",encoding="utf-8")
    assert Settings.load({},file).reservation_minutes==7
    with pytest.raises(ValueError): Settings(reservation_minutes=0)


def test_long_vietnamese_fields_remain_on_one_pdf_page():
    metadata=dict(code=str(uuid4()),event=("Hội thảo Công nghệ và đổi mới sáng tạo "*6)[:200],venue=("Địa điểm tổ chức sự kiện tại Thành phố Hồ Chí Minh "*7)[:300],
        ticket_type="Vé tiêu chuẩn "*7,starts_at=datetime.now(timezone.utc),ends_at=datetime.now(timezone.utc)+timedelta(hours=2))
    pdf=ticket_pdf(metadata,"ETM1:"+"a0"*32)
    assert len(re.findall(rb"/Type /Page\b",pdf))==1
