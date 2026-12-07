import base64
import hashlib
import secrets
from datetime import datetime, timezone, timedelta
from urllib.parse import urlencode
import httpx
from security import get_setting, set_setting

AUTH_URL = "https://www.etsy.com/oauth/connect"
TOKEN_URL = "https://api.etsy.com/v3/public/oauth/token"
API = "https://openapi.etsy.com/v3/application"
SCOPES = "listings_r shops_r transactions_r"


class EtsyError(Exception):
    pass


def connect_url(db, redirect_uri: str) -> str:
    key = get_setting(db, "etsy_keystring")
    if not key:
        raise EtsyError("Etsy API keystring girilmedi. Etsy Developers'da uygulama oluşturup onay almanız gerekir.")
    verifier = secrets.token_urlsafe(64)
    state = secrets.token_urlsafe(24)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    set_setting(db, "etsy_oauth_state", f"{state}|{verifier}|{redirect_uri}", secret=True)
    db.commit()
    return AUTH_URL + "?" + urlencode({"response_type": "code", "client_id": key, "redirect_uri": redirect_uri, "scope": SCOPES,
                                        "state": state, "code_challenge": challenge, "code_challenge_method": "S256"})


def _save_tokens(db, j):
    set_setting(db, "etsy_access_token", j["access_token"])
    set_setting(db, "etsy_refresh_token", j["refresh_token"])
    set_setting(db, "etsy_token_expires", (datetime.now(timezone.utc) + timedelta(seconds=int(j.get("expires_in", 3600)))).isoformat())
    db.commit()


def exchange(db, code: str, state: str):
    saved = (get_setting(db, "etsy_oauth_state") or "").split("|")
    if len(saved) != 3 or not secrets.compare_digest(saved[0], state):
        raise EtsyError("OAuth state doğrulanamadı.")
    r = httpx.post(TOKEN_URL, timeout=30, data={"grant_type": "authorization_code", "client_id": get_setting(db, "etsy_keystring"),
                                                 "redirect_uri": saved[2], "code": code, "code_verifier": saved[1]})
    if r.status_code >= 400:
        raise EtsyError(f"Etsy token alınamadı ({r.status_code}).")
    _save_tokens(db, r.json())
    set_setting(db, "etsy_oauth_state", None)
    db.commit()


def _headers(db):
    token = get_setting(db, "etsy_access_token")
    if not token:
        raise EtsyError("Etsy bağlı değil (OAuth yapılmadı).")
    exp = get_setting(db, "etsy_token_expires")
    if exp and datetime.fromisoformat(exp) <= datetime.now(timezone.utc) + timedelta(minutes=2):
        r = httpx.post(TOKEN_URL, timeout=30, data={"grant_type": "refresh_token", "client_id": get_setting(db, "etsy_keystring"),
                                                     "refresh_token": get_setting(db, "etsy_refresh_token")})
        if r.status_code >= 400:
            raise EtsyError("Etsy token yenilenemedi — yeniden bağlanın.")
        _save_tokens(db, r.json())
        token = get_setting(db, "etsy_access_token")
    key = f"{get_setting(db, 'etsy_keystring')}:{get_setting(db, 'etsy_shared_secret') or ''}"
    return {"x-api-key": key, "Authorization": f"Bearer {token}"}


def get(db, path, params=None):
    r = httpx.get(API + path, headers=_headers(db), params=params, timeout=30)
    if r.status_code >= 400:
        raise EtsyError(f"Etsy API hatası {r.status_code}: {r.text[:200]}")
    return r.json()


def me(db):
    return get(db, "/users/me")
