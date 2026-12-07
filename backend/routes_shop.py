from datetime import datetime, timezone, timedelta
import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from db import get_db
from models import (PrintifyProduct, ProductTemplate, CatalogCache, FeeRate, Job, JobItem, OrderRecord, MetricRecord)
from security import current_admin, get_setting, set_setting, audit
from printify import Printify, PrintifyError, us_shipping
import pricing
import agents
import ai
import etsy
import reports

router = APIRouter(prefix="/api")


def _now():
    return datetime.now(timezone.utc)


def client(db) -> Printify:
    token = get_setting(db, "printify_token")
    if not token:
        raise HTTPException(400, "Printify API token girilmedi (Bağlantılar).")
    return Printify(token)


def shop_id(db) -> str:
    s = get_setting(db, "printify_shop_id")
    if not s:
        raise HTTPException(400, "Printify mağazası seçilmedi.")
    return s


def perr(e: PrintifyError, db=None):
    if db is not None:
        set_setting(db, "printify_last_error", e.message)
        db.commit()
    raise HTTPException(400 if e.status in (401, 403, 404, 422) else 502, e.message)


def cached(db, key, ttl_hours, fetch):
    c = db.get(CatalogCache, key)
    if c and c.fetched_at.replace(tzinfo=timezone.utc) > _now() - timedelta(hours=ttl_hours):
        return c.data
    data = fetch()
    db.merge(CatalogCache(key=key, data=data, fetched_at=_now()))
    db.commit()
    return data


# ---------- Printify ----------
@router.post("/printify/verify")
def verify(db=Depends(get_db), _=Depends(current_admin)):
    try:
        shops = client(db).shops()
    except PrintifyError as e:
        set_setting(db, "printify_verified_at", None)
        perr(e, db)
    set_setting(db, "printify_verified_at", _now().isoformat())
    set_setting(db, "printify_last_error", None)
    if len(shops) == 1 and not get_setting(db, "printify_shop_id"):
        _set_shop(db, shops[0])
    audit(db, "printify_verified", f"{len(shops)} mağaza")
    db.commit()
    return {"shops": shops}


def _set_shop(db, s):
    set_setting(db, "printify_shop_id", str(s["id"]), secret=False)
    set_setting(db, "printify_shop_title", s.get("title", ""), secret=False)
    set_setting(db, "printify_shop_channel", s.get("sales_channel", ""), secret=False)


class ShopBody(BaseModel):
    shop_id: int


@router.post("/printify/shop")
def select_shop(body: ShopBody, db=Depends(get_db), _=Depends(current_admin)):
    try:
        shops = client(db).shops()
    except PrintifyError as e:
        perr(e, db)
    s = next((s for s in shops if s["id"] == body.shop_id), None)
    if not s:
        raise HTTPException(404, "Mağaza bulunamadı")
    _set_shop(db, s)
    db.commit()
    return s


@router.post("/printify/sync-products")
def sync_products(db=Depends(get_db), _=Depends(current_admin)):
    c, sid = client(db), shop_id(db)
    page, n = 1, 0
    try:
        while True:
            res = c.products(sid, page)
            for p in res.get("data", []):
                ext = p.get("external") or {}
                img = next((i["src"] for i in p.get("images", []) if i.get("is_default")), (p.get("images") or [{}])[0].get("src"))
                db.merge(PrintifyProduct(id=p["id"], shop_id=sid, title=p.get("title", ""), blueprint_id=p.get("blueprint_id"),
                                         print_provider_id=p.get("print_provider_id"), visible=bool(p.get("visible")),
                                         external_id=str(ext["id"]) if ext.get("id") else None, external_url=ext.get("handle"),
                                         image=img, data=p, synced_at=_now()))
                n += 1
            if page >= res.get("last_page", 1):
                break
            page += 1
    except PrintifyError as e:
        db.commit()
        perr(e, db)
    audit(db, "printify_sync", f"{n} ürün senkronize edildi (salt okunur)")
    db.commit()
    return {"synced": n}


@router.get("/printify/products")
def products(db=Depends(get_db), _=Depends(current_admin)):
    rows = db.query(PrintifyProduct).order_by(PrintifyProduct.title).all()
    return [{"id": p.id, "title": p.title, "blueprint_id": p.blueprint_id, "print_provider_id": p.print_provider_id,
             "external_id": p.external_id, "external_url": p.external_url, "image": p.image, "visible": p.visible,
             "variants_enabled": sum(1 for v in p.data.get("variants", []) if v.get("is_enabled")),
             "synced_at": p.synced_at.isoformat()} for p in rows]


@router.get("/printify/catalog/blueprints")
def blueprints(q: str = "", db=Depends(get_db), _=Depends(current_admin)):
    try:
        data = cached(db, "blueprints", 24 * 7, lambda: client(db).blueprints())
    except PrintifyError as e:
        perr(e, db)
    ql = q.lower()
    out = [{"id": b["id"], "title": b["title"], "brand": b.get("brand"), "model": b.get("model"), "image": (b.get("images") or [None])[0]}
           for b in data if not ql or ql in b["title"].lower()]
    return {"count": len(out), "items": out[:200]}


@router.get("/printify/catalog/blueprints/{bid}/providers")
def providers(bid: int, db=Depends(get_db), _=Depends(current_admin)):
    try:
        return cached(db, f"providers:{bid}", 24, lambda: client(db).providers(bid))
    except PrintifyError as e:
        perr(e, db)


@router.get("/printify/catalog/blueprints/{bid}/providers/{pid}")
def provider_detail(bid: int, pid: int, db=Depends(get_db), _=Depends(current_admin)):
    try:
        c = client(db)
        variants = cached(db, f"variants:{bid}:{pid}", 24, lambda: c.variants(bid, pid))
        ship = cached(db, f"shipping:{bid}:{pid}", 24, lambda: c.shipping(bid, pid))
    except PrintifyError as e:
        perr(e, db)
    first, add, ht = us_shipping(ship, [v["id"] for v in variants.get("variants", [])])
    return {"variants": variants.get("variants", []), "us_shipping_first_cents": first, "us_shipping_additional_cents": add,
            "handling": ht, "note": "Katalog API üretim maliyeti döndürmez; maliyet mevcut ürününüzden veya manuel girişten alınır."}


@router.post("/printify/sync-orders")
def sync_orders(db=Depends(get_db), _=Depends(current_admin)):
    c, sid = client(db), shop_id(db)
    n, page = 0, 1
    try:
        while page <= 20:
            res = c.orders(sid, page)
            for o in res.get("data", []):
                prod = sum((li.get("cost") or 0) * (li.get("quantity") or 1) for li in o.get("line_items", []))
                rec = db.query(OrderRecord).filter_by(source="printify", external_id=o["id"]).first() or OrderRecord(source="printify", external_id=o["id"])
                rec.status, rec.created = o.get("status", ""), o.get("created_at", "")
                rec.production_cents, rec.shipping_cents, rec.tax_cents = prod, o.get("total_shipping"), o.get("total_tax")
                rec.data, rec.synced_at = {"line_items": len(o.get("line_items", [])), "status": o.get("status")}, _now()
                db.add(rec)
                n += 1
            if page >= res.get("last_page", 1):
                break
            page += 1
    except PrintifyError as e:
        db.commit()
        perr(e, db)
    db.commit()
    return {"synced": n}


# ---------- Templates ----------
class TemplateFromProduct(BaseModel):
    product_id: str
    name: str
    product_type: str = "mug"
    make_default: bool = True


def _tpl_out(t: ProductTemplate):
    return {c.name: getattr(t, c.name) for c in ProductTemplate.__table__.columns} | {"created_at": t.created_at.isoformat()}


@router.get("/templates")
def templates(db=Depends(get_db), _=Depends(current_admin)):
    return [_tpl_out(t) for t in db.query(ProductTemplate).order_by(ProductTemplate.id).all()]


@router.post("/templates/from-product")
def template_from_product(body: TemplateFromProduct, db=Depends(get_db), _=Depends(current_admin)):
    c, sid = client(db), shop_id(db)
    try:
        p = c.product(sid, body.product_id)
        bid, pid = p["blueprint_id"], p["print_provider_id"]
        bp = cached(db, f"blueprint:{bid}", 24 * 7, lambda: c.blueprint(bid))
        cat = cached(db, f"variants:{bid}:{pid}", 24, lambda: c.variants(bid, pid))
        ship = cached(db, f"shipping:{bid}:{pid}", 24, lambda: c.shipping(bid, pid))
        prov = next((x for x in cached(db, f"providers:{bid}", 24, lambda: c.providers(bid)) if x["id"] == pid), {})
    except PrintifyError as e:
        perr(e, db)
    enabled = [v for v in p.get("variants", []) if v.get("is_enabled")]
    catv = {v["id"]: v for v in cat.get("variants", [])}
    area = (p.get("print_areas") or [{}])[0]
    ph = (area.get("placeholders") or [{}])[0]
    img = (ph.get("images") or [{}])[0]
    position = ph.get("position", "front")
    first_cat = catv.get(enabled[0]["id"]) if enabled else None
    placeholders = [{"position": x["position"], "width": x["width"], "height": x["height"], "decoration_method": x.get("decoration_method")}
                    for x in (first_cat or {}).get("placeholders", [])]
    first, add, ht = us_shipping(ship, [v["id"] for v in enabled])
    opts = (first_cat or {}).get("options", {})
    t = ProductTemplate(name=body.name, product_type=body.product_type, source_product_id=p["id"], blueprint_id=bid,
                        blueprint_title=bp.get("title", ""), print_provider_id=pid, print_provider_title=prov.get("title", ""),
                        variants=[{"id": v["id"], "title": v.get("title", ""), "options": catv.get(v["id"], {}).get("options", {}),
                                   "cost_cents": v.get("cost"), "price_cents": v.get("price")} for v in enabled],
                        placeholders=placeholders, print_position=position, x=img.get("x", 0.5), y=img.get("y", 0.5),
                        scale=img.get("scale", 1), angle=img.get("angle", 0), capacity=opts.get("size", ""), color=opts.get("color", ""),
                        shipping_first_cents=first, shipping_additional_cents=add, handling_days=ht,
                        mockup_prefs={"default_camera": next((i.get("position") for i in p.get("images", []) if i.get("is_default")), None)})
    if body.make_default:
        db.query(ProductTemplate).filter_by(product_type=body.product_type).update({"is_default": False})
        t.is_default = True
    db.add(t)
    audit(db, "template_saved", f"{body.name} ← Printify ürün {p['id']} (blueprint {bid}, provider {pid})")
    db.commit()
    return _tpl_out(t)


class TemplatePatch(BaseModel):
    name: str | None = None
    shipping_first_cents: int | None = None
    shipping_additional_cents: int | None = None
    variant_costs: dict[str, int] | None = None


@router.patch("/templates/{tid}")
def template_patch(tid: int, body: TemplatePatch, db=Depends(get_db), _=Depends(current_admin)):
    t = db.get(ProductTemplate, tid)
    if not t:
        raise HTTPException(404, "Şablon yok")
    if body.name:
        t.name = body.name
    if body.shipping_first_cents is not None:
        t.shipping_first_cents = body.shipping_first_cents
    if body.shipping_additional_cents is not None:
        t.shipping_additional_cents = body.shipping_additional_cents
    if body.variant_costs:
        t.variants = [{**v, "cost_cents": body.variant_costs.get(str(v["id"]), v.get("cost_cents"))} for v in t.variants]
    audit(db, "template_updated", t.name)
    db.commit()
    return _tpl_out(t)


@router.post("/templates/{tid}/default")
def template_default(tid: int, db=Depends(get_db), _=Depends(current_admin)):
    t = db.get(ProductTemplate, tid)
    if not t:
        raise HTTPException(404, "Şablon yok")
    db.query(ProductTemplate).filter_by(product_type=t.product_type).update({"is_default": False})
    t.is_default = True
    db.commit()
    return {"ok": True}


@router.delete("/templates/{tid}")
def template_delete(tid: int, db=Depends(get_db), _=Depends(current_admin)):
    t = db.get(ProductTemplate, tid)
    if not t:
        raise HTTPException(404, "Şablon yok")
    if db.query(Job).filter(Job.template_id == tid).count():
        raise HTTPException(400, "Bu şablon görevlerde kullanılıyor; silinemez.")
    db.delete(t)
    db.commit()
    return {"ok": True}


# ---------- Fees & pricing ----------
@router.get("/fees")
def fees(db=Depends(get_db), _=Depends(current_admin)):
    return [{c.name: getattr(f, c.name) for c in FeeRate.__table__.columns if c.name != "updated_at"} | {"updated_at": f.updated_at.isoformat()}
            for f in db.query(FeeRate).order_by(FeeRate.id).all()]


class FeeBody(BaseModel):
    value: str | None = None
    enabled: bool | None = None
    verified_by_user: bool | None = None
    source_url: str | None = None
    effective_date: str | None = None


@router.put("/fees/{fid}")
def fee_update(fid: int, body: FeeBody, db=Depends(get_db), _=Depends(current_admin)):
    f = db.get(FeeRate, fid)
    if not f:
        raise HTTPException(404, "Ücret yok")
    if body.value is not None:
        try:
            from decimal import Decimal
            Decimal(body.value)
        except Exception:
            raise HTTPException(400, "Geçersiz değer")
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(f, k, v)
    audit(db, "fee_updated", f"{f.key}={f.value}")
    db.commit()
    return {"ok": True}


@router.post("/pricing/fx")
def fx(db=Depends(get_db), _=Depends(current_admin)):
    try:
        r = httpx.get("https://open.er-api.com/v6/latest/USD", timeout=15).json()
        rate = r["rates"]["TRY"]
    except Exception:
        raise HTTPException(502, "Kur servisine ulaşılamadı — kuru manuel girin.")
    set_setting(db, "usd_try_rate", str(rate), secret=False)
    set_setting(db, "usd_try_source", "open.er-api.com (ExchangeRate-API ücretsiz uç)", secret=False)
    set_setting(db, "usd_try_date", r.get("time_last_update_utc", ""), secret=False)
    db.commit()
    return {"usd_try": rate, "date": r.get("time_last_update_utc")}


@router.post("/pricing/calculate")
def calculate(body: dict, db=Depends(get_db), _=Depends(current_admin)):
    return pricing.compute(db, body)


@router.get("/pricing/template/{tid}")
def price_tpl(tid: int, db=Depends(get_db), _=Depends(current_admin)):
    t = db.get(ProductTemplate, tid)
    if not t:
        raise HTTPException(404, "Şablon yok")
    return pricing.price_template(db, t)


# ---------- Jobs ----------
class JobBody(BaseModel):
    command: str


def _item_out(i: JobItem):
    return {c.name: getattr(i, c.name) for c in JobItem.__table__.columns if c.name not in ("next_run_at", "updated_at")} | {
        "updated_at": i.updated_at.isoformat()}


def _job_out(db, j: Job, items=False):
    counts = {}
    for s, in db.query(JobItem.status).filter_by(job_id=j.id).all():
        counts[s] = counts.get(s, 0) + 1
    out = {c.name: getattr(j, c.name) for c in Job.__table__.columns if c.name not in ("created_at", "updated_at", "resume_at")} | {
        "created_at": j.created_at.isoformat(), "resume_at": j.resume_at.isoformat() if j.resume_at else None, "counts": counts}
    if items:
        out["items"] = [_item_out(i) for i in db.query(JobItem).filter_by(job_id=j.id).order_by(JobItem.idx).all()]
    return out


@router.post("/jobs")
def create_job(body: JobBody, db=Depends(get_db), _=Depends(current_admin)):
    if len(body.command.strip()) < 5:
        raise HTTPException(400, "Komut çok kısa")
    j = Job(command=body.command.strip()[:4000])
    db.add(j)
    audit(db, "job_created", body.command[:200])
    db.commit()
    return _job_out(db, j)


@router.get("/jobs")
def jobs(db=Depends(get_db), _=Depends(current_admin)):
    return [_job_out(db, j) for j in db.query(Job).order_by(Job.id.desc()).limit(50).all()]


def _job(db, jid) -> Job:
    j = db.get(Job, jid)
    if not j:
        raise HTTPException(404, "Görev yok")
    return j


@router.get("/jobs/{jid}")
def job(jid: int, db=Depends(get_db), _=Depends(current_admin)):
    return _job_out(db, _job(db, jid), items=True)


@router.post("/jobs/{jid}/control/{action}")
def job_action(jid: int, action: str, db=Depends(get_db), _=Depends(current_admin)):
    j = _job(db, jid)
    if action == "pause" and j.status == "running":
        j.status = "paused"
    elif action == "resume" and j.status in ("paused", "error"):
        j.status, j.error, j.resume_at = "running", None, None
    elif action == "cancel" and j.status not in ("completed", "cancelled"):
        j.status = "cancelled"
        db.query(JobItem).filter(JobItem.job_id == jid, JobItem.status.in_(agents.ACTIVE[:-1])).update({"status": "cancelled"}, synchronize_session=False)
    else:
        raise HTTPException(400, f"'{action}' bu durumda uygulanamaz ({j.status})")
    audit(db, f"job_{action}", f"#{jid}")
    db.commit()
    return _job_out(db, j)


def _item(db, iid) -> JobItem:
    i = db.get(JobItem, iid)
    if not i:
        raise HTTPException(404, "Ürün yok")
    return i


RETRY_FROM = {"seo": "designing", "qc": "designing"}


@router.post("/items/{iid}/retry")
def retry(iid: int, db=Depends(get_db), _=Depends(current_admin)):
    i = _item(db, iid)
    if i.status not in ("error", "cancelled"):
        raise HTTPException(400, "Yalnızca hatalı/iptal ürünler tekrar denenir")
    if i.printify_product_id:
        i.status = "awaiting_mockup" if not i.mockups else "awaiting_approval"
    elif i.pricing:
        i.status = "uploading"
    elif i.seo:
        i.status = "qc"
    elif i.files.get("print"):
        i.status = "seo"
    else:
        i.status = "designing"
    i.error, i.next_run_at, i.polls = None, None, 0
    j = db.get(Job, i.job_id)
    if j.status in ("completed", "awaiting_approval", "cancelled", "error"):
        j.status = "running"
    audit(db, "item_retry", f"#{iid} → {i.status} (mükerrer kontrolü: upload={bool(i.printify_upload_id)}, ürün={bool(i.printify_product_id)})")
    db.commit()
    return _item_out(i)


@router.post("/items/{iid}/reject")
def reject(iid: int, db=Depends(get_db), _=Depends(current_admin)):
    i = _item(db, iid)
    if i.status != "awaiting_approval":
        raise HTTPException(400, "Yalnızca onay bekleyen ürün reddedilebilir")
    i.status = "cancelled"
    audit(db, "item_rejected", f"#{iid} — Printify taslağı silinmedi (silme için açık onay gerekir)")
    db.commit()
    return _item_out(i)


class PublishBody(BaseModel):
    item_ids: list[int]
    confirm_cost: bool = False


def _publish_preview(db, items):
    channel = get_setting(db, "printify_shop_channel")
    blocked = []
    for i in items:
        if i.status != "awaiting_approval":
            blocked.append({"id": i.id, "reason": "Onay bekleyen durumda değil"})
        elif not i.pricing.get("complete"):
            blocked.append({"id": i.id, "reason": "Fiyat hesabı eksik veri içeriyor (kur veya kargo) — kesin kâr doğrulanamadı"})
        elif any(not v.get("meets_min_profit") for v in i.pricing.get("variants", [])):
            blocked.append({"id": i.id, "reason": "Minimum net kâr sağlanmıyor"})
    ok = [i for i in items if i.id not in {b["id"] for b in blocked}]
    fee = pricing.to_d(db.query(FeeRate).filter_by(key="etsy_listing_fee_usd").first().value)
    return {"publishable": [i.id for i in ok], "blocked": blocked, "listing_fee_each_usd": str(fee),
            "total_cost_usd": str(pricing.q(fee * len(ok))), "sales_channel": channel,
            "channel_ok": channel == "etsy",
            "note": "Yayın Printify'ın Etsy entegrasyonu ile yapılır (mükerrer ilan oluşmaması için Etsy API ile ayrıca ilan açılmaz). Özel kapak/lifestyle görsellerini Etsy'de ilana elle eklemeniz gerekir."}


@router.post("/jobs/{jid}/publish-preview")
def publish_preview(jid: int, body: PublishBody, db=Depends(get_db), _=Depends(current_admin)):
    items = db.query(JobItem).filter(JobItem.job_id == jid, JobItem.id.in_(body.item_ids)).all()
    return _publish_preview(db, items)


@router.post("/jobs/{jid}/publish")
def publish(jid: int, body: PublishBody, db=Depends(get_db), _=Depends(current_admin)):
    if not body.confirm_cost:
        raise HTTPException(400, "Ücretli yayın için maliyet onayı gerekli")
    items = db.query(JobItem).filter(JobItem.job_id == jid, JobItem.id.in_(body.item_ids)).all()
    prev = _publish_preview(db, items)
    if not prev["channel_ok"]:
        raise HTTPException(400, "Seçili Printify mağazası Etsy'ye bağlı değil (sales_channel ≠ etsy).")
    c, sid = client(db), shop_id(db)
    done, failed = [], []
    for i in items:
        if i.id not in prev["publishable"]:
            continue
        try:
            c.publish(sid, i.printify_product_id)
            i.status, i.polls, i.next_run_at = "publishing", 0, _now() + timedelta(seconds=30)
            done.append(i.id)
        except PrintifyError as e:
            failed.append({"id": i.id, "error": e.message})
    j = _job(db, jid)
    if done:
        j.status = "awaiting_approval" if j.status != "running" else j.status
    audit(db, "publish_approved", f"Görev #{jid}: {len(done)} ürün yayına gönderildi, tahmini ilan ücreti {prev['listing_fee_each_usd']}×{len(done)} USD")
    db.commit()
    return {"published": done, "failed": failed, "blocked": prev["blocked"]}


@router.post("/items/{iid}/marketing")
def marketing(iid: int, db=Depends(get_db), _=Depends(current_admin)):
    i = _item(db, iid)
    if not i.seo:
        raise HTTPException(400, "Önce SEO içeriği oluşmalı")
    try:
        pack = agents.marketing_pack(db, i)
    except ai.QuotaError as e:
        raise HTTPException(429, f"{e} ({e.retry_after} sn)")
    except ai.AIUnavailable as e:
        raise HTTPException(400, str(e))
    link = i.etsy_url
    pack["link"] = f"{link}?utm_source=pinterest&utm_medium=social&utm_campaign=kzly_organic" if link else None
    pack["link_note"] = None if link else "Gerçek Etsy bağlantısı yayından sonra eklenir."
    i.marketing = pack
    db.commit()
    return pack


@router.get("/marketing/schedule")
def schedule(db=Depends(get_db), _=Depends(current_admin)):
    per_day = max(1, int(get_setting(db, "pinterest_pins_per_day", "3")))
    slots = ["09:00 ET", "14:00 ET", "20:30 ET", "12:00 PT", "21:00 PT"][:per_day]
    items = db.query(JobItem).filter(JobItem.files["pin"].as_string().isnot(None)).order_by(JobItem.id).all()
    start = _now().date() + timedelta(days=1)
    out = []
    for n, i in enumerate(items):
        out.append({"item_id": i.id, "title": i.seo.get("title"), "date": (start + timedelta(days=n // per_day)).isoformat(),
                    "slot": slots[n % per_day], "has_pack": bool(i.marketing), "published": i.status == "published",
                    "marketing": i.marketing or None,
                    "board": i.marketing.get("board") if i.marketing else None})
    return {"per_day": per_day, "schedule": out, "pinterest_api": "Bağlı değil — manuel paylaşım paketi kullanılır."}


# ---------- Etsy ----------
@router.post("/etsy/connect-url")
def etsy_connect(body: dict, db=Depends(get_db), _=Depends(current_admin)):
    origin = str(body.get("origin", "")).rstrip("/")
    if not origin.startswith("http"):
        raise HTTPException(400, "origin gerekli")
    try:
        return {"url": etsy.connect_url(db, f"{origin}/api/etsy/callback"), "redirect_uri": f"{origin}/api/etsy/callback"}
    except etsy.EtsyError as e:
        raise HTTPException(400, str(e))


@router.get("/etsy/callback", response_class=HTMLResponse)
def etsy_callback(code: str = "", state: str = "", error: str = "", db=Depends(get_db)):
    if error or not code:
        return HTMLResponse(f"<h3>Etsy bağlantısı reddedildi: {error[:80]}</h3>", 400)
    try:
        etsy.exchange(db, code, state)
    except etsy.EtsyError as e:
        return HTMLResponse(f"<h3>{e}</h3>", 400)
    audit(db, "etsy_connected", "OAuth tamamlandı")
    db.commit()
    return HTMLResponse("<h3>Etsy bağlandı. Bu pencereyi kapatıp panele dönebilirsiniz.</h3>")


@router.post("/etsy/test")
def etsy_test(db=Depends(get_db), _=Depends(current_admin)):
    try:
        m = etsy.me(db)
    except (etsy.EtsyError, httpx.HTTPError) as e:
        set_setting(db, "etsy_last_error", str(e)[:300], secret=False)
        db.commit()
        raise HTTPException(400, str(e))
    set_setting(db, "etsy_shop_id", str(m.get("shop_id") or ""), secret=False)
    set_setting(db, "etsy_verified_at", _now().isoformat(), secret=False)
    db.commit()
    return m


@router.post("/etsy/sync-orders")
def etsy_sync(db=Depends(get_db), _=Depends(current_admin)):
    sid = get_setting(db, "etsy_shop_id")
    if not sid:
        raise HTTPException(400, "Etsy bağlı değil — önce bağlantıyı test edin.")
    try:
        res = etsy.get(db, f"/shops/{sid}/receipts", {"limit": 100})
    except etsy.EtsyError as e:
        raise HTTPException(400, str(e))
    n = 0
    for r in res.get("results", []):
        rec = db.query(OrderRecord).filter_by(source="etsy", external_id=str(r["receipt_id"])).first() or OrderRecord(source="etsy", external_id=str(r["receipt_id"]))
        gt = r.get("grandtotal") or {}
        rec.revenue_cents = int(round(gt.get("amount", 0) * 100 / (gt.get("divisor") or 100))) if gt else None
        rec.created, rec.status, rec.data, rec.synced_at = str(r.get("created_timestamp", "")), r.get("status", ""), {"items": len(r.get("transactions", []))}, _now()
        db.add(rec)
        n += 1
    db.commit()
    return {"synced": n}


# ---------- Performance ----------
@router.post("/performance/analyze")
def analyze(db=Depends(get_db), _=Depends(current_admin)):
    d = reports.dashboard(db)["metrics"]
    data = {k: d[k]["value"] for k in ("visits", "views", "clicks", "favorites", "orders", "revenue", "production_cost", "active_listings")}
    if all(v in (None, 0) for k, v in data.items() if k != "active_listings"):
        return {"status": "no_data", "message": "Gerçek mağaza verisi yok. Etsy Stats CSV yükleyin veya Etsy/Printify siparişlerini senkronize edin. Veri olmadan strateji üretilmez."}
    rules = []
    v, c, o = data.get("views"), data.get("clicks"), data.get("orders")
    if v is not None and v < 100:
        rules.append("Gösterim az → SEO, kategori, rekabet ve ürün talebini araştır.")
    if v and c is not None and v >= 100 and c / v < 0.01:
        rules.append("Gösterim yüksek, tıklama az → kapak görseli ve başlığı incele.")
    if c and o is not None and c >= 50 and o / c < 0.02:
        rules.append("Tıklama yüksek, sipariş az → fiyat, kargo, teslimat süresi, açıklama ve mağaza güvenilirliği.")
    if o:
        rules.append("Sipariş var → üretim, reklam ve fiyatlandırma kâr marjını kontrol et.")
    try:
        res = ai.generate_json(db, "growth", "Performans analizi",
                               "Sen e-ticaret büyüme uzmanısın. Yalnızca verilen gerçek verilerle Türkçe öneri üret; az örneklemde kesin sonuç çıkarma. JSON: {\"summary_tr\":str,\"recommendations\":[{\"title\":str,\"why\":str,\"action\":str}],\"confidence\":\"düşük|orta|yüksek\"}",
                               ai.untrusted("store_metrics", {"metrics": data, "rule_findings": rules}))
    except (ai.QuotaError, ai.AIUnavailable) as e:
        res = {"summary_tr": f"AI kullanılamadı ({e}); kural tabanlı bulgular gösteriliyor.", "recommendations": [], "confidence": "düşük"}
    return {"status": "ok", "data": data, "rules": rules, **res, "approval_note": "Öneriler otomatik uygulanmaz; onayınızla elle uygulayın."}
