from datetime import datetime, timezone, timedelta, date
from zoneinfo import ZoneInfo
from sqlalchemy import func
from models import (PrintifyProduct, OrderRecord, MetricRecord, PlanPhase, JobItem, Job, AuditLog, DailyReport, AgentRun)
from security import get_setting

TARGET = date(2027, 2, 14)
IST = ZoneInfo("Europe/Istanbul")


def _m(value, source, updated=None, note=""):
    return {"value": value, "source": source, "updated_at": updated.isoformat() if updated else None, "note": note}


def plan_progress(db):
    synced = db.query(func.max(PrintifyProduct.synced_at)).scalar()
    out = []
    for p in db.query(PlanPhase).order_by(PlanPhase.order).all():
        count = None
        if synced and p.keyword:
            count = db.query(PrintifyProduct).filter(func.lower(PrintifyProduct.title).contains(p.keyword.lower())).count()
        out.append({"id": p.id, "order": p.order, "title": p.title, "keyword": p.keyword, "target": p.target_count,
                    "reported": p.reported_count, "verified_count": count, "window": p.window, "notes": p.notes,
                    "remaining": (max(p.target_count - count, 0) if count is not None else None)})
    return {"phases": out, "verified": synced is not None, "synced_at": synced.isoformat() if synced else None}


def _sum_metric(db, kind, field):
    rows = db.query(MetricRecord).filter_by(kind=kind).all()
    vals = [r.data.get(field) for r in rows if r.data.get(field) not in (None, "")]
    if not vals:
        return None, None
    latest = max(r.imported_at for r in rows)
    return sum(float(v) for v in vals), latest


def dashboard(db):
    synced = db.query(func.max(PrintifyProduct.synced_at)).scalar()
    m = {}
    if synced:
        m["active_listings"] = _m(db.query(PrintifyProduct).filter(PrintifyProduct.external_id.isnot(None)).count(), "Printify ürün senkronu (Etsy'ye yayınlı)", synced)
        m["draft_listings"] = _m(db.query(PrintifyProduct).filter(PrintifyProduct.external_id.is_(None)).count(), "Printify ürün senkronu (yayınlanmamış)", synced)
    else:
        m["active_listings"] = _m(None, "Printify senkronu yapılmadı")
        m["draft_listings"] = _m(None, "Printify senkronu yapılmadı")
    for key, field, label in (("visits", "visits", "Ziyaret"), ("views", "views", "Gösterim"), ("clicks", "clicks", "Tıklama"),
                              ("favorites", "favorites", "Favori")):
        v, t = _sum_metric(db, "etsy_stats", field)
        m[key] = _m(v, "Etsy Stats CSV içe aktarma" if v is not None else "Veri mevcut değil (Etsy Stats API'de yok — CSV yükleyin)", t)
    etsy_orders = db.query(OrderRecord).filter_by(source="etsy")
    pf_orders = db.query(OrderRecord).filter_by(source="printify")
    eo_t = db.query(func.max(OrderRecord.synced_at)).filter_by(source="etsy").scalar()
    po_t = db.query(func.max(OrderRecord.synced_at)).filter_by(source="printify").scalar()
    m["orders"] = _m(etsy_orders.count() if eo_t else (pf_orders.count() if po_t else None),
                     "Etsy siparişleri" if eo_t else ("Printify siparişleri" if po_t else "Veri mevcut değil"), eo_t or po_t)
    rev = db.query(func.sum(OrderRecord.revenue_cents)).filter_by(source="etsy").scalar() if eo_t else None
    m["revenue"] = _m(round(rev / 100, 2) if rev is not None else None, "Etsy siparişleri (grandtotal)" if eo_t else "Veri mevcut değil (Etsy bağlantısı veya sipariş CSV gerekli)", eo_t)
    prod = db.query(func.sum(OrderRecord.production_cents)).filter_by(source="printify").scalar() if po_t else None
    ship = db.query(func.sum(OrderRecord.shipping_cents)).filter_by(source="printify").scalar() if po_t else None
    m["production_cost"] = _m(round(prod / 100, 2) if prod is not None else None, "Printify siparişleri" if po_t else "Veri mevcut değil", po_t)
    m["shipping_cost"] = _m(round(ship / 100, 2) if ship is not None else None, "Printify siparişleri" if po_t else "Veri mevcut değil", po_t)
    m["etsy_fees"] = _m(None, "Veri mevcut değil (Etsy ödeme hesabı CSV'si henüz desteklenmiyor)")
    ads = get_setting(db, "ads_spent_usd")
    m["ad_spend"] = _m(float(ads) if ads else None, "Manuel giriş" if ads else "Veri mevcut değil")
    complete = all(m[k]["value"] is not None for k in ("revenue", "production_cost", "shipping_cost", "etsy_fees"))
    m["net_profit"] = _m(round(m["revenue"]["value"] - m["production_cost"]["value"] - m["shipping_cost"]["value"] - m["etsy_fees"]["value"] - (m["ad_spend"]["value"] or 0), 2) if complete else None,
                         "Hesaplandı" if complete else "Hesaplanamıyor — gelir veya Etsy kesinti verisi eksik")
    v, o = m["visits"]["value"], m["orders"]["value"]
    m["conversion_rate"] = _m(round(o / v * 100, 2) if v and o is not None else None, "Sipariş / ziyaret" if v else "Veri mevcut değil",
                              note="Yetersiz örneklem" if v and v < 500 else "")
    m["pinterest_clicks"] = _m(None, "Pinterest bağlı değil")
    pipeline = dict(db.query(JobItem.status, func.count(JobItem.id)).group_by(JobItem.status).all())
    return {"metrics": m, "pipeline": pipeline, "plan": plan_progress(db), "days_left": (TARGET - datetime.now(IST).date()).days,
            "ai_paid_spent": get_setting(db, "paid_ai_spent_usd", "0"), "ai_paid_budget": get_setting(db, "paid_ai_budget_usd", "0")}


def build_daily(db):
    d = dashboard(db)
    since = datetime.now(timezone.utc) - timedelta(days=1)
    errors = [a.detail for a in db.query(AuditLog).filter(AuditLog.level == "error", AuditLog.created_at >= since).limit(10)]
    awaiting = db.query(JobItem).filter_by(status="awaiting_approval").count()
    tasks = []
    if not get_setting(db, "printify_token"):
        tasks.append("Printify API token'ını Bağlantılar ekranından bağla.")
    elif not d["plan"]["verified"]:
        tasks.append("Printify ürünlerini senkronize et ve mevcut kupa sayısını doğrula.")
    if not get_setting(db, "gemini_api_key") and get_setting(db, "ollama_enabled", "false") != "true":
        tasks.append("Gemini API anahtarını gir (ücretsiz kota) — AI ajanları bunsuz çalışmaz.")
    if awaiting:
        tasks.append(f"{awaiting} ürün yayın onayı bekliyor — Görev Kuyruğu'ndan incele ve onayla.")
    for ph in d["plan"]["phases"]:
        if ph["remaining"]:
            tasks.append(f"{ph['title']}: {ph['remaining']} ürün eksik — komut merkezinden üret.")
            break
    if not get_setting(db, "usd_try_rate"):
        tasks.append("Kâr hesabı için USD/TRY kurunu güncelle (Kâr Merkezi).")
    if d["metrics"]["visits"]["value"] is None:
        tasks.append("Etsy Stats CSV'sini yükle — ziyaret/gösterim verisi olmadan performans analizi yapılamaz.")
    cash = ["Printify ödeme kartı/bakiyesi API ile doğrulanamaz — Printify > Billing ekranından kontrol et.",
            "Yeni Etsy mağazalarında ödeme rezervi/bekletme olabilir: ilk siparişlerin Printify üretim maliyetini peşin karşılayacak nakit ayır."]
    return {"date": datetime.now(IST).date().isoformat(), "days_left": d["days_left"], "plan": d["plan"], "errors": errors,
            "orders": d["metrics"]["orders"], "visits": d["metrics"]["visits"], "top_tasks": tasks[:5], "cash_warnings": cash,
            "costs": {"paid_ai_spent_usd": d["ai_paid_spent"], "pending_listing_fees_usd": round(awaiting * 0.20, 2),
                      "ai_calls_24h": db.query(AgentRun).filter(AgentRun.created_at >= since, AgentRun.provider != "local").count()}}


def maybe_daily(db):
    t = datetime.now(IST)
    if t.hour < 6 or db.query(DailyReport).filter_by(date=t.date().isoformat()).first():
        return
    db.add(DailyReport(date=t.date().isoformat(), content=build_daily(db)))
    db.commit()
