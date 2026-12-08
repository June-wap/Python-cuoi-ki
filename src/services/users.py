import re
from src.repositories.foundation import UserRepository, audit, utcnow
from src.services.security import ROLES, hash_password
from src.db.transactions import admin_mutex
from src.utils.errors import AppError, invalid


def validate_user(email, name, role):
    email, name = email.strip().lower(), name.strip()
    if len(email) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise invalid("Email không hợp lệ")
    if not 1 <= len(name) <= 150 or role not in ROLES:
        raise invalid("Tên hiển thị hoặc vai trò không hợp lệ")
    return email, name


def user_dto(user):
    return dict(id=user.UserId, email=user.Email, name=user.DisplayName, role=user.Role, active=user.IsActive,
                version=bytes(user.RowVersion).hex() if user.RowVersion else "")


class UserService:
    def __init__(self, uow_factory, access):
        self.uow_factory, self.access = uow_factory, access

    def list_users(self, token, query="", offset=0):
        if not 0 <= offset <= 1_000_000 or len(query) > 254:
            raise invalid()
        with self.uow_factory() as db:
            self.access.current(db, token, admin=True)
            return [user_dto(u) for u in UserRepository(db).search(query.strip(), offset)]

    def create(self, token, email, name, role, active, password):
        # Authorize before expensive hash; re-authorize trong transaction ghi.
        with self.uow_factory() as db:
            self.access.current(db, token, admin=True)
        email, name = validate_user(email, name, role)
        encoded = hash_password(password)
        with self.uow_factory() as db:
            admin_mutex(db)
            actor = self.access.current(db, token, admin=True)
            repo = UserRepository(db)
            if repo.by_email(email):
                raise AppError("DUPLICATE_EMAIL", "Email đã được sử dụng")
            user = repo.add(Email=email, DisplayName=name, Role=role, IsActive=bool(active), PasswordHash=encoded)
            db.flush()
            audit(db, "UserCreated", "Success", actor.UserId, user.UserId)
            result = user_dto(user)
        return result

    def update(self, token, user_id, email, name, role, active, version, password=""):
        with self.uow_factory() as db:
            self.access.current(db, token, admin=True)
        email, name = validate_user(email, name, role)
        encoded = hash_password(password) if password else None
        with self.uow_factory() as db:
            admin_mutex(db)
            actor = self.access.current(db, token, admin=True)
            repo = UserRepository(db)
            user = repo.get(user_id)
            if not user:
                raise AppError("NOT_FOUND", "Không tìm thấy tài khoản")
            if not version or bytes(user.RowVersion).hex() != version:
                raise AppError("STALE_DATA", "Dữ liệu đã thay đổi. Hãy tải lại.")
            other = repo.by_email(email)
            if other and other.UserId != user_id:
                raise AppError("DUPLICATE_EMAIL", "Email đã được sử dụng")
            if user.Role == "ADMINISTRATOR" and user.IsActive and (role != "ADMINISTRATOR" or not active) and repo.active_admin_count() <= 1:
                raise AppError("LAST_ADMIN", "Không thể khóa hoặc hạ quyền quản trị viên cuối cùng")
            if user.Role == "ORGANIZER" and role != user.Role and repo.has_event_assignment(user_id):
                raise AppError("OWNER_TRANSFER_REQUIRED", "Cần chuyển giao sự kiện/phân công trước khi đổi vai trò")
            if active and not (encoded or user.PasswordHash):
                raise invalid("Tài khoản chưa có mật khẩu. Cần đặt mật khẩu trước khi mở khóa")
            old_role, old_active = user.Role, user.IsActive
            user.Email, user.DisplayName, user.Role, user.IsActive = email, name, role, bool(active)
            user.UpdatedAt = utcnow()
            if encoded:
                user.PasswordHash = encoded
            db.flush()
            audit(db, "UserUpdated", "Success", actor.UserId, user_id, reason="PROFILE_CHANGED")
            if old_role != role:
                audit(db, "RoleChanged", "Success", actor.UserId, user_id, reason=f"{old_role}_TO_{role}")
            if old_active != bool(active):
                audit(db, "AccountStatusChanged", "Success", actor.UserId, user_id, reason="ENABLED" if active else "DISABLED")
            if encoded:
                audit(db, "PasswordReset", "Success", actor.UserId, user_id, reason="ADMIN_RESET")
            result = user_dto(user)
        self.access.sessions.revoke_user(user_id)
        return result
