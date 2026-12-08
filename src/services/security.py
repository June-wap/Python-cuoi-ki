from dataclasses import dataclass, field
from secrets import token_urlsafe
from threading import RLock
from time import monotonic
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError
from src.utils.errors import AppError, invalid

ROLES = {"ADMINISTRATOR", "ORGANIZER", "PARTICIPANT"}
hasher = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
_dummy_hash = hasher.hash(token_urlsafe(32))


def hash_password(password: str):
    if not isinstance(password, str) or len(password) < 12 or len(password) > 256:
        raise invalid("Mật khẩu cần từ 12 đến 256 ký tự")
    return hasher.hash(password)


def verify_password(encoded, password):
    try:
        return hasher.verify(encoded or _dummy_hash, password)
    except (VerificationError, InvalidHashError):
        return False


@dataclass(frozen=True)
class LoginSession:
    token: str = field(repr=False)
    user_id: int
    email: str
    display_name: str
    role: str


class SessionStore:
    def __init__(self, minutes=30):
        self.ttl = minutes * 60
        self._sessions = {}
        self._lock = RLock()

    def create(self, user):
        token = token_urlsafe(48)
        with self._lock:
            self._sessions[token] = (user.UserId, monotonic() + self.ttl)
        return LoginSession(token, user.UserId, user.Email, user.DisplayName, user.Role)

    def resolve(self, token):
        with self._lock:
            item = self._sessions.get(token)
            if item is None or item[1] <= monotonic():
                self._sessions.pop(token, None)
                raise AppError("SESSION_EXPIRED", "Phiên đăng nhập hết hạn. Vui lòng đăng nhập lại.")
            return item[0]

    def revoke(self, token):
        with self._lock:
            self._sessions.pop(token, None)

    def revoke_user(self, user_id):
        with self._lock:
            self._sessions = {k:v for k,v in self._sessions.items() if v[0] != user_id}


class LoginThrottle:
    """Giới hạn local per-process; không thay distributed rate limiter production."""
    def __init__(self):
        self._attempts = {}
        self._lock = RLock()

    def blocked(self, key):
        with self._lock:
            times = [t for t in self._attempts.get(key, []) if monotonic()-t < 900]
            if times:
                self._attempts[key] = times
            else:
                self._attempts.pop(key, None)
            return len(times) >= 5

    def failed(self, key):
        with self._lock:
            # Bound memory; keys là SHA-256 email, không PII/password.
            if len(self._attempts) > 10000:
                self._attempts.clear()
            self._attempts.setdefault(key, []).append(monotonic())

    def clear(self, key):
        with self._lock:
            self._attempts.pop(key, None)
