import hashlib
from uuid import uuid4
from sqlalchemy import select
from src.models.entities import Event, EventOrganizer
from src.repositories.foundation import UserRepository, audit, utcnow
from src.services.security import verify_password, hasher, LoginThrottle
from src.utils.errors import AppError
from src.utils.logging_config import record


class AuthService:
    def __init__(self, uow_factory, sessions):
        self.uow_factory = uow_factory
        self.sessions = sessions
        self.throttle = LoginThrottle()

    def login(self, username: str, password: str):
        email = username.strip().lower()
        if not email or len(email) > 254 or not password or len(password) > 256:
            raise AppError("AUTH_INVALID", "Email hoặc mật khẩu không hợp lệ")
        key = hashlib.sha256(email.encode()).digest()
        if self.throttle.blocked(key):
            raise AppError("AUTH_THROTTLED", "Đã thử quá nhiều lần. Vui lòng đợi 15 phút.")
        accepted_id = None
        with self.uow_factory() as db:
            user = UserRepository(db).by_email(email)
            verified = verify_password(user.PasswordHash if user else None, password)
            if user and user.IsActive and user.PasswordHash and verified:
                if hasher.check_needs_rehash(user.PasswordHash):
                    user.PasswordHash = hasher.hash(password)
                    user.UpdatedAt = utcnow()
                accepted_id = user.UserId
                audit(db, "Login", "Success", user.UserId)
                # Session không tạo trước commit audit/password update.
                details = (user.UserId, user.Email, user.DisplayName, user.Role)
            else:
                audit(db, "Login", "Rejected", user.UserId if user else None, reason="AUTH_INVALID")
        if accepted_id is None:
            self.throttle.failed(key)
            raise AppError("AUTH_INVALID", "Email hoặc mật khẩu không hợp lệ hoặc tài khoản đã bị khóa")
        self.throttle.clear(key)
        from types import SimpleNamespace
        return self.sessions.create(SimpleNamespace(UserId=details[0], Email=details[1], DisplayName=details[2], Role=details[3]))

    def logout(self, token):
        self.begin_logout(token)()

    def begin_logout(self, token):
        """Thu hồi ngay tại caller; trả tác vụ audit để GUI chạy ở worker."""
        try:
            user_id = self.sessions.resolve(token)
        except AppError:
            self.sessions.revoke(token)
            return lambda: None
        # Đăng xuất tại máy luôn có hiệu lực kể cả DB mất kết nối.
        self.sessions.revoke(token)
        def persist():
            with self.uow_factory() as db:
                audit(db, "Logout", "Success", user_id)
        return persist


class AccessControl:
    def __init__(self, sessions):
        self.sessions = sessions

    def current(self, db, token, admin=False):
        user = UserRepository(db).get(self.sessions.resolve(token))
        if not user or not user.IsActive:
            self.sessions.revoke(token)
            raise AppError("SESSION_EXPIRED", "Tài khoản không còn hoạt động. Hãy đăng nhập lại.")
        if admin and user.Role != "ADMINISTRATOR":
            record("Authorization", "Rejected", str(uuid4()), user.UserId, "FORBIDDEN")
            raise AppError("FORBIDDEN", "Bạn không có quyền quản trị người dùng")
        return user

    def require_event(self, db, token, event_id):
        user = self.current(db, token)
        event = db.get(Event, event_id)
        assigned = db.scalar(select(EventOrganizer.EventOrganizerId).where(EventOrganizer.EventId == event_id, EventOrganizer.UserId == user.UserId))
        if not event or not (user.Role == "ADMINISTRATOR" or
            (user.Role == "ORGANIZER" and (event.OwnerId == user.UserId or assigned is not None))):
            record("EventAuthorization", "Rejected", str(uuid4()), user.UserId, "FORBIDDEN")
            raise AppError("FORBIDDEN", "Bạn không có quyền quản lý sự kiện này")
        return event
