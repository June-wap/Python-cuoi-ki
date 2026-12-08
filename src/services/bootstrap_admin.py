from src.services.users import validate_user
from src.services.security import hash_password
from src.repositories.foundation import UserRepository, audit, utcnow
from src.db.transactions import admin_mutex
from src.utils.errors import AppError


def setup_initial_admin(manager, email, name, password):
    email, name = validate_user(email, name, "ADMINISTRATOR")
    encoded = hash_password(password)
    with manager.uow() as db:
        admin_mutex(db)
        repo = UserRepository(db)
        if repo.active_admin_count():
            raise AppError("ADMIN_EXISTS", "Đã có Admin hoạt động. Dùng màn hình quản trị tài khoản.")
        user = repo.by_email(email)
        if user and (user.Role != "ADMINISTRATOR" or user.IsActive):
            raise AppError("EMAIL_IN_USE", "Email không phải tài khoản bootstrap Admin bị khóa")
        if not user:
            user = repo.add(Email=email, DisplayName=name, Role="ADMINISTRATOR", IsActive=False)
        user.PasswordHash, user.DisplayName, user.IsActive = encoded, name, True
        user.UpdatedAt = utcnow()
        db.flush()
        audit(db, "InitialAdminSetup", "Success", user.UserId, user.UserId)
    return True
