import csv
import io
import os
import platform
import shutil
import subprocess
import time
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File, Form
from fastapi.responses import FileResponse
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func
from db import get_db, DATABASE_URL, IS_SQLITE
from models import AdminUser, AgentRun, AuditLog, PlanPhase, MetricRecord, DailyReport, JobItem, Setting
from security import (hash_password, verify_password, create_token, current_admin, decode_token, get_setting, set_setting,
                      audit, SECRET_KEYS)
import ai
import agents
import reports
import design

router = APIRouter(prefix="/api")
_attempts: dict[str, list[float]] = {}

PUBLIC_SETTINGS = {"min_net_profit_usd", "paid_ai_budget_usd", "ads_budget_usd", "ads_spent_usd", "shipping_strategy",
                   "risk_reserve_pct", "printify_tax_pct", "orders_per_payout", "usd_try_rate", "usd_try_source", "usd_try_date",
                   "ai_primary", "gemini_enabled", "gemini_model", "ollama_enabled", "ollama_url", "ollama_model",
                   "openai_enabled", "openai_model", "openai_price_in_per_m", "openai_price_out_per_m", "ai_min_interval_sec",
                   "pinterest_pins_per_day", "printify_shop_id", "printify_shop_title", "printify_shop_channel", "etsy_shop_id",
                   "printify_verified_at", "printify_last_error", "gemini_last_error", "ollama_last_error", "openai_last_error",
                   "paid_ai_spent_usd", "etsy_verified_at", "etsy_last_error", "printify_card_confirmed", "etsy_reserve_note"}
READONLY = {"paid_ai_spent_usd", "printify_verified_at", "printify_last_error", "gemini_last_error", "ollama_last_error",
            "openai_last_error", "etsy_verified_at", "etsy_last_error", "printify_shop_title", "printify_shop_channel", "etsy_shop_id"}


class Creds(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


@router.get("/")
def root():
    return {"app": "KZLY POD AI", "ok": True}


@router.get("/auth/status")
def auth_status(db=Depends(get_db)):
    return {"setup_required": db.query(AdminUser).count() == 0}


@router.post("/auth/setup")
def auth_setup(body: Creds, db=Depends(get_db)):
    if db.query(AdminUser).count():
        raise HTTPException(403, "Yönetici zaten oluşturulmuş")
    u = AdminUser(email=body.email.lower(), password_hash=hash_password(body.password))
    db.add(u)
    audit(db, "admin_created", body.email.lower())
    db.commit()
    return {"token": create_token(u.id), "email": u.email}


@router.post("/auth/login")
def login(body: Creds, request: Request, db=Depends(get_db)):
    ip = request.client.host if request.client else "?"
    recent = [t for t in _attempts.get(ip, []) if t > time.time() - 600]
    if len(recent) >= 10:
        raise HTTPException(429, "Çok fazla deneme. 10 dakika sonra tekrar deneyin.")
    u = db.query(AdminUser).filter_by(email=body.email.lower()).first()
    if not u or not verify_password(body.password, u.password_hash):
        _attempts[ip] = recent + [time.time()]
        raise HTTPException(401, "E-posta veya parola hatalı")
    _attempts.pop(ip, None)
    return {"token": create_token(u.id), "email": u.email}


@router.get("/auth/me")
def me(user=Depends(current_admin)):
    return {"email": user.email}


class CredChange(BaseModel):
    current_password: str
    email: EmailStr
    new_password: str = Field(min_length=8, max_length=128)


@router.put("/auth/credentials")
def change_credentials(body: CredChange, db=Depends(get_db), user=Depends(current_admin)):
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(400, "Mevcut parola hatalı")
    user.email, user.password_hash = body.email.lower(), hash_password(body.new_password)
    audit(db, "admin_credentials_changed", user.email)
    db.commit()
    return {"email": user.email}


@router.get("/settings")
def settings(db=Depends(get_db), _=Depends(current_admin)):
    vals = {k: get_setting(db, k) for k in PUBLIC_SETTINGS}
    secrets = {}
    for k in SECRET_KEYS:
        s = db.get(Setting, k)
        secrets[k] = {"set": bool(s and s.value), "updated_at": s.updated_at.isoformat() if s and s.value else None}
    return {"values": vals, "secrets": secrets}


class SettingsBody(BaseModel):
    values: dict[str, str | None]


@router.put("/settings")
def update_settings(body: SettingsBody, db=Depends(get_db), _=Depends(current_admin)):
    for k, v in body.values.items():
        if k not in PUBLIC_SETTINGS or k in READONLY:
            raise HTTPException(400, f"Ayar değiştirilemez: {k}")
        if k in ("paid_ai_budget_usd", "ads_budget_usd", "min_net_profit_usd", "usd_try_rate", "ads_spent_usd") and v:
            try:
                Decimal(v)
            except Exception:
                raise HTTPException(400, f"Geçersiz sayı: {k}")
        set_setting(db, k, v, secret=False)
        audit(db, "setting_changed", k)
    db.commit()
    return {"ok": True}


class SecretBody(BaseModel):
    key: str
    value: str | None = None


@router.put("/settings/secret")
def update_secret(body: SecretBody, db=Depends(get_db), _=Depends(current_admin)):
    if body.key not in SECRET_KEYS:
        raise HTTPException(400, "Bilinmeyen anahtar")
    set_setting(db, body.key, (body.value or "").strip() or None, secret=True)
    if body.key == "printify_token":
        set_setting(db, "printify_last_error", None, secret=False)
        set_setting(db, "printify_verified_at", None, secret=False)
    audit(db, "secret_updated", f"{body.key} {'kaydedildi' if body.value else 'silindi'}")
    db.commit()
    return {"ok": True}


@router.get("/ai/models")
def ai_models(db=Depends(get_db), _=Depends(current_admin)):
    key = get_setting(db, "gemini_api_key")
    if not key:
        raise HTTPException(400, "Gemini API anahtarı girilmedi")
    try:
        return {"models": ai.gemini_models(key), "fetched_at": datetime.now(timezone.utc).isoformat()}
    except ai.AIUnavailable as e:
        set_setting(db, "gemini_last_error", str(e))
        db.commit()
        raise HTTPException(400, str(e))
    except httpx.HTTPError:
        raise HTTPException(502, "Gemini'ye ulaşılamadı")


@router.get("/ai/ollama-models")
def ollama_models(db=Depends(get_db), _=Depends(current_admin)):
    url = get_setting(db, "ollama_url", "http://localhost:11434")
    try:
        r = httpx.get(f"{url.rstrip('/')}/api/tags", timeout=5)
        return {"models": [m["name"] for m in r.json().get("models", [])]}
    except Exception:
        raise HTTPException(400, f"Ollama çalışmıyor veya ulaşılamıyor: {url}")


@router.post("/ai/test")
def ai_test(db=Depends(get_db), _=Depends(current_admin)):
    try:
        res = ai.generate_json(db, "ceo", "Bağlantı testi", "Yalnızca JSON döndür.", 'Return {"ok": true, "msg": "merhaba"}')
        return {"ok": True, "response": res}
    except ai.QuotaError as e:
        raise HTTPException(429, f"{e} ({e.retry_after} sn)")
    except ai.AIUnavailable as e:
        raise HTTPException(400, str(e))


@router.get("/ai/usage")
def ai_usage(db=Depends(get_db), _=Depends(current_admin)):
    rows = db.query(AgentRun.provider, AgentRun.model, func.count(AgentRun.id), func.sum(AgentRun.tokens_in),
                    func.sum(AgentRun.tokens_out)).filter(AgentRun.provider != "local").group_by(AgentRun.provider, AgentRun.model).all()
    costs = {}
    for r in db.query(AgentRun).filter(AgentRun.provider == "openai").all():
        costs[r.model] = costs.get(r.model, Decimal(0)) + Decimal(r.cost_usd)
    errs = db.query(AgentRun).filter(AgentRun.ok.is_(False)).order_by(AgentRun.id.desc()).limit(5).all()
    return {"usage": [{"provider": p, "model": m, "calls": c, "tokens_in": ti or 0, "tokens_out": to or 0,
                       "cost_usd": str(costs.get(m, 0)) if p == "openai" else "0 (ücretsiz kota varsayımı)" if p == "gemini" else "0 (yerel)"}
                      for p, m, c, ti, to in rows],
            "paid_budget": get_setting(db, "paid_ai_budget_usd", "0"), "paid_spent": get_setting(db, "paid_ai_spent_usd", "0"),
            "last_errors": [{"provider": e.provider, "error": e.error, "at": e.created_at.isoformat()} for e in errs],
            "note": "Gemini projenizde faturalandırma açıksa çağrılar ücretlendirilebilir; Google AI Studio'dan katmanınızı doğrulayın."}


@router.get("/system/hardware")
def hardware(_=Depends(current_admin)):
    ram = None
    try:
        import psutil
        ram = round(psutil.virtual_memory().total / 1e9, 1)
    except Exception:
        try:
            ram = round(int(Path("/proc/meminfo").read_text().split()[1]) / 1e6, 1)
        except Exception:
            pass
    gpu = None
    if shutil.which("nvidia-smi"):
        try:
            out = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"], capture_output=True, text=True, timeout=10).stdout
            gpu = out.strip() or None
        except Exception:
            pass
    enough = bool(gpu) and ram and ram >= 16
    return {"os": platform.platform(), "cpu_count": os.cpu_count(), "ram_gb": ram, "gpu": gpu, "ffmpeg": design.ffmpeg_available(),
            "local_image_gen_ok": enough,
            "verdict": "Yerel görsel üretimi (ComfyUI/SDXL) için yeterli görünüyor." if enough else
            "Yerel AI görsel üretimi için yeterli değil (NVIDIA GPU ≥ 8 GB VRAM ve ≥ 16 GB RAM önerilir). Programatik tipografi motoru kullanılacak."}


@router.get("/agents")
def agents_list(db=Depends(get_db), _=Depends(current_admin)):
    out = []
    for a in agents.AGENTS:
        q = db.query(AgentRun).filter_by(agent=a["key"])
        last = q.order_by(AgentRun.id.desc()).first()
        err = q.filter(AgentRun.ok.is_(False)).order_by(AgentRun.id.desc()).first()
        out.append({**a, "completed": q.filter(AgentRun.ok.is_(True)).count(), "failed": q.filter(AgentRun.ok.is_(False)).count(),
                    "tokens": (db.query(func.sum(AgentRun.tokens_in + AgentRun.tokens_out)).filter_by(agent=a["key"]).scalar() or 0),
                    "last_action": last.action if last else None, "last_at": last.created_at.isoformat() if last else None,
                    "last_model": f"{last.provider}/{last.model}" if last else None, "last_duration_ms": last.duration_ms if last else None,
                    "last_error": err.error if err else None,
                    "active_task": (f"Görev #{last.job_id}" if last and last.job_id else None)})
    return out


@router.get("/dashboard")
def dash(db=Depends(get_db), _=Depends(current_admin)):
    return reports.dashboard(db)


@router.get("/report/daily")
def daily(db=Depends(get_db), _=Depends(current_admin)):
    r = db.query(DailyReport).order_by(DailyReport.id.desc()).first()
    return r.content if r else reports.build_daily(db)


@router.post("/report/generate")
def daily_gen(db=Depends(get_db), _=Depends(current_admin)):
    content = reports.build_daily(db)
    r = db.query(DailyReport).filter_by(date=content["date"]).first()
    if r:
        r.content = content
    else:
        db.add(DailyReport(date=content["date"], content=content))
    db.commit()
    return content


class PhaseBody(BaseModel):
    title: str | None = None
    keyword: str | None = None
    target_count: int | None = None
    window: str | None = None
    notes: str | None = None


@router.put("/plan/{pid}")
def plan_update(pid: int, body: PhaseBody, db=Depends(get_db), _=Depends(current_admin)):
    p = db.get(PlanPhase, pid)
    if not p:
        raise HTTPException(404, "Aşama yok")
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(p, k, v)
    db.commit()
    return {"ok": True}


def _pick(row: dict, *names):
    for k, v in row.items():
        kl = (k or "").strip().lower()
        if any(n == kl or n in kl for n in names):
            return v
    return None


def _num(v):
    try:
        return float(str(v).replace(",", "").replace("$", "").strip())
    except Exception:
        return None


@router.post("/imports/csv")
async def import_csv(kind: str = Form(...), file: UploadFile = File(...), db=Depends(get_db), _=Depends(current_admin)):
    if kind not in ("etsy_stats", "etsy_orders", "keywords"):
        raise HTTPException(400, "Geçersiz tür")
    if not (file.filename or "").lower().endswith(".csv"):
        raise HTTPException(400, "Yalnızca .csv dosyası")
    raw = await file.read()
    if len(raw) > 5 * 1024 * 1024:
        raise HTTPException(400, "Dosya 5 MB'tan büyük")
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig", errors="replace"))))
    n = 0
    for row in rows[:5000]:
        if kind == "etsy_stats":
            data = {"visits": _num(_pick(row, "visits", "ziyaret")), "views": _num(_pick(row, "views", "görüntülen")),
                    "clicks": _num(_pick(row, "clicks")), "favorites": _num(_pick(row, "favorites", "favori")),
                    "orders": _num(_pick(row, "orders", "sipariş")), "revenue": _num(_pick(row, "revenue", "gelir"))}
            date = str(_pick(row, "date", "tarih") or "")
            key = date
        elif kind == "etsy_orders":
            data = {"order_id": _pick(row, "order id", "sale id"), "date": _pick(row, "sale date", "order date", "date"),
                    "value": _num(_pick(row, "order value", "order total", "grandtotal")), "items": _num(_pick(row, "number of items", "quantity"))}
            date, key = str(data["date"] or ""), str(data["order_id"] or "")
        else:
            data = {"keyword": _pick(row, "keyword", "anahtar", "tag"), "volume": _num(_pick(row, "volume", "search", "hacim")),
                    "competition": _pick(row, "competition", "rekabet")}
            date, key = "", str(data["keyword"] or "")
        if not any(v not in (None, "") for v in data.values()):
            continue
        if key:
            db.query(MetricRecord).filter_by(kind=kind, key=key[:200]).delete()
        db.add(MetricRecord(source=f"csv:{file.filename[:80]}", kind=kind, date=date[:20], key=key[:200], data=data))
        n += 1
    if kind == "etsy_orders":
        from models import OrderRecord
        for r in db.query(MetricRecord).filter_by(kind="etsy_orders").all():
            if r.key and not db.query(OrderRecord).filter_by(source="etsy", external_id=r.key).first():
                db.add(OrderRecord(source="etsy", external_id=r.key, created=str(r.data.get("date") or ""),
                                   revenue_cents=int(round((r.data.get("value") or 0) * 100)), data=r.data))
    audit(db, "csv_import", f"{kind}: {n} satır ({file.filename})")
    db.commit()
    return {"imported": n, "total_rows": len(rows)}


@router.get("/imports")
def imports(db=Depends(get_db), _=Depends(current_admin)):
    rows = db.query(MetricRecord.kind, MetricRecord.source, func.count(MetricRecord.id), func.max(MetricRecord.imported_at)).group_by(MetricRecord.kind, MetricRecord.source).all()
    return [{"kind": k, "source": s, "rows": c, "imported_at": t.isoformat()} for k, s, c, t in rows]


@router.get("/logs")
def logs(db=Depends(get_db), _=Depends(current_admin)):
    a = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(200).all()
    r = db.query(AgentRun).order_by(AgentRun.id.desc()).limit(200).all()
    return {"audit": [{"id": x.id, "level": x.level, "action": x.action, "detail": x.detail, "at": x.created_at.isoformat()} for x in a],
            "agent_runs": [{"id": x.id, "agent": x.agent, "action": x.action, "provider": x.provider, "model": x.model, "ok": x.ok,
                            "error": x.error, "ms": x.duration_ms, "tokens": x.tokens_in + x.tokens_out, "job_id": x.job_id,
                            "at": x.created_at.isoformat()} for x in r]}


@router.post("/system/backup")
def backup(db=Depends(get_db), _=Depends(current_admin)):
    if not IS_SQLITE:
        raise HTTPException(400, "Otomatik yedek yalnızca SQLite için; PostgreSQL'de pg_dump kullanın.")
    src = Path(DATABASE_URL.replace("sqlite:///", ""))
    dst_dir = design.DATA_DIR / "backups"
    dst_dir.mkdir(parents=True, exist_ok=True)
    dst = dst_dir / f"kzly_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
    import sqlite3
    with sqlite3.connect(src) as s, sqlite3.connect(dst) as d:
        s.backup(d)
    audit(db, "backup", dst.name)
    db.commit()
    return {"file": dst.name}


@router.get("/files/{item_id}/{name}")
def file(item_id: int, name: str, t: str, db=Depends(get_db)):
    try:
        if decode_token(t).get("scope") != "session":
            raise ValueError
    except Exception:
        raise HTTPException(401, "Yetkisiz")
    item = db.get(JobItem, item_id)
    if not item or name not in {v for v in item.files.values() if isinstance(v, str)}:
        raise HTTPException(404, "Dosya yok")
    return FileResponse(design.item_dir(item.job_id, item.idx) / name)
