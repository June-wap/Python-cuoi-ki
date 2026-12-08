from datetime import datetime,timezone,timedelta
from decimal import Decimal
from unittest.mock import MagicMock
from contextlib import contextmanager
import pytest
from src.services.events import name_value,positive_int,money,utc_value,validate_dates,check_version,TRANSITIONS,CatalogService,EventService,TicketTypeService
from src.models.entities import Base
from src.models.catalogs import CatalogBase
from src.utils.errors import AppError

pytestmark=pytest.mark.unit


@pytest.mark.parametrize("value",["","   ","x"*101,None])
def test_category_name_validation(value):
    with pytest.raises(AppError): name_value(value,100)


def test_consistent_name_normalization():
    assert name_value("  Hội\t  thảo \nPython ",100)=="Hội thảo Python"
    with pytest.raises(AppError): name_value("😀"*51,100)


@pytest.mark.parametrize("value",[0,-1,2147483648,True,1.5,"12"])
def test_capacity_is_positive_int32(value):
    with pytest.raises(AppError): positive_int(value)


@pytest.mark.parametrize("value",[-1,"NaN","Infinity","10.001",0.1,"10000000000000000.00",None])
def test_price_rejects_invalid_float_or_overflow(value):
    with pytest.raises(AppError): money(value)


def test_decimal_zero_and_exact_price():
    assert money("0")==Decimal("0.00")
    assert money(Decimal("150000.50"))==Decimal("150000.50")
    assert money("9999999999999999.99")==Decimal("9999999999999999.99")


def test_utc_conversion_and_naive_rejection():
    local=datetime(2026,11,17,12,tzinfo=timezone(timedelta(hours=7)))
    assert utc_value(local)==datetime(2026,11,17,5)
    with pytest.raises(AppError): utc_value(datetime(2026,11,17,12))


def test_date_boundaries_and_state_machine():
    now=datetime.now(timezone.utc)
    validate_dates(now,now+timedelta(hours=1),now+timedelta(hours=1),now+timedelta(hours=2))
    with pytest.raises(AppError): validate_dates(now,now,now,now)
    assert TRANSITIONS["Draft"]=={"Published","Cancelled"}
    assert not TRANSITIONS["Cancelled"] and not TRANSITIONS["Completed"]


def test_rowversion_and_metadata_extension_are_separate():
    row=MagicMock(); row.RowVersion=b"12345678"
    check_version(row,b"12345678".hex())
    with pytest.raises(AppError): check_version(row,"old")
    assert len(Base.metadata.tables)==11 and len(CatalogBase.metadata.tables)==3


@contextmanager
def fake_uow(): yield MagicMock()


@pytest.mark.parametrize("service",["catalog","event","type"])
def test_service_calls_cannot_bypass_authorization(service):
    access=MagicMock(); access.current.side_effect=AppError("FORBIDDEN","Denied"); access.require_event.side_effect=AppError("FORBIDDEN","Denied")
    if service=="catalog":
        with pytest.raises(AppError): CatalogService(fake_uow,access,"category").list_items("forged")
    elif service=="event":
        with pytest.raises(AppError): EventService(fake_uow,access).list_events("forged")
    else:
        with pytest.raises(AppError): TicketTypeService(fake_uow,access).list_types("forged",1)
