import os
import base64
import hashlib
from datetime import datetime, timezone, timedelta
import bcrypt
import jwt
from cryptography.fernet import Fernet, InvalidToken
from fastapi import Depends, HTTPException, Request
from db import get_db
from models import AdminUser, Setting, AuditLog

SECRET = os.environ["APP_SECRET_KEY"]
_fernet = Fernet(base64.urlsafe_b64encode(hashlib.sha256(SECRET.encode()).digest()))

SECRET_KEYS = {
    "printify_token", "gemini_api_key", "openai_api_key",
    "etsy_keystring", "etsy_shared_secret", "etsy_access_token", "etsy_refresh_token",
}


def hash_password(p: str) -> str:
    return bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode()


def verify_password(p: str, h: str) -> bool:
    return bcrypt.checkpw(p.encode(), h.encode())


def create_token(uid: int, minutes: int = 60 * 24 * 7, scope: str = "session") -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    return jwt.encode({"sub": str(uid), "exp": exp, "scope": scope}, SECRET, algorithm="HS256")


def decode_token(token: str) -> dict:
    return jwt.decode(token, SECRET, algorithms=["HS256"])


def current_admin(request: Request, db=Depends(get_db)) -> AdminUser:
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(401, "Giriş gerekli")
    try:
        payload = decode_token(auth[7:])
    except jwt.PyJWTError:
        raise HTTPException(401, "Oturum geçersiz veya süresi doldu")
    if payload.get("scope") != "session":
        raise HTTPException(401, "Oturum geçersiz")
    user = db.get(AdminUser, int(payload["sub"]))
    if not user:
        raise HTTPException(401, "Kullanıcı bulunamadı")
    return user


def get_setting(db, key: str, default=None):
    s = db.get(Setting, key)
    if not s or s.value is None:
        return default
    if s.is_secret:
        try:
            return _fernet.decrypt(s.value.encode()).decode()
        except InvalidToken:
            return default
    return s.value


def set_setting(db, key: str, value, secret: bool | None = None):
    secret = key in SECRET_KEYS if secret is None else secret
    s = db.get(Setting, key) or Setting(key=key)
    if value is None or value == "":
        s.value = None
    else:
        value = str(value)
        s.value = _fernet.encrypt(value.encode()).decode() if secret else value
    s.is_secret = secret
    db.merge(s)


def audit(db, action: str, detail: str = "", level: str = "info"):
    db.add(AuditLog(action=action, detail=detail[:2000], level=level))
