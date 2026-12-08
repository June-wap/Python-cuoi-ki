"""Nền tảng cho GD3; không triển khai toàn bộ reserve/pay/QR workflow."""
from sqlalchemy import select, text
from src.models.entities import Event, RegistrationStatusHistory
from src.utils.errors import AppError


def admin_mutex(session):
    result = session.scalar(text("""
        DECLARE @r INT;
        EXEC @r=sys.sp_getapplock @Resource=N'ETM_ADMIN_MUTATION', @LockMode='Exclusive',
            @LockOwner='Transaction', @LockTimeout=5000;
        SELECT @r;
    """))
    if result is None or result < 0:
        raise AppError("BUSY", "Thao tác quản trị đang bận. Hãy thử lại.")


def lock_event(session, event_id: int):
    event = session.scalar(select(Event).with_hint(Event, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql").where(Event.EventId == event_id))
    if event is None:
        raise AppError("NOT_FOUND", "Không tìm thấy sự kiện")
    return event


PAYMENT_TRANSITIONS = {"Pending": {"Paid", "Failed"}, "Paid": {"Refunded"}, "Failed": set(), "Refunded": set()}
REGISTRATION_TRANSITIONS = {"Pending": {"Confirmed", "Cancelled", "Expired"}, "Confirmed": {"Cancelled"}, "Expired": set(), "Cancelled": set()}


def validate_transition(current, target, transitions):
    if target not in transitions.get(current, set()):
        raise AppError("STATE_CONFLICT", "Chuyển trạng thái không hợp lệ")


def append_registration_history(session, registration, target, actor_id, reason):
    validate_transition(registration.Status, target, REGISTRATION_TRANSITIONS)
    session.add(RegistrationStatusHistory(RegistrationId=registration.RegistrationId, FromStatus=registration.Status,
        ToStatus=target, ChangedBy=actor_id, Reason=reason))
    # Caller phải kiểm đầy đủ tồn kho/payment/issue trước khi chuyển; helper không commit.
