from datetime import datetime, timedelta, timezone
from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session
from app.config.settings import settings
from app.core.http import fail
from app.database.session import get_db
from app.entity.models import User

bearer = HTTPBearer(auto_error=False)
ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    import bcrypt
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    import bcrypt
    return bcrypt.checkpw(password.encode(), password_hash.encode())


def create_token(user: User) -> str:
    payload = {"sub": str(user.id), "exp": datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)}
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=ALGORITHM)


def current_user(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    token = credentials.credentials if credentials else request.cookies.get("access_token")
    if not token:
        fail(401, "未登录或登录已过期")
    try:
        user_id = int(jwt.decode(token, settings.jwt_secret_key, algorithms=[ALGORITHM])["sub"])
    except (JWTError, KeyError, ValueError):
        fail(401, "无效登录凭据")
    user = db.get(User, user_id)
    if not user or not user.is_active:
        fail(401, "账号不可用")
    return user


def permission(code: str):
    def checker(user: User = Depends(current_user)):
        codes = {p.code for role in user.roles for p in role.permissions}
        if "super_admin" not in {role.name for role in user.roles} and code not in codes:
            fail(403, "无权限访问该资源")
        return user
    return checker
