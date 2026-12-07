import base64
import io
import re
from datetime import datetime, timezone, timedelta
from PIL import Image
from models import Job, JobItem, ProductTemplate, MetricRecord, AgentRun
from security import get_setting, audit
from ai import generate_json, untrusted, QuotaError, AIUnavailable
from printify import Printify, PrintifyError
import design
import pricing

AGENTS = [
    {"key": "ceo", "name": "CEO / Orkestratör", "specialty": "Türkçe komutu analiz eder, alt görevlere böler, ajanları yönetir"},
    {"key": "market", "name": "ABD Pazar Araştırma", "specialty": "Sezon, hediye alışkanlığı, niş ve trend analizi"},
    {"key": "competitor", "name": "Rakip Analizi", "specialty": "Fiyat, konsept, anahtar kelime ve pazar boşluğu (tahminler etiketli)"},
    {"key": "seo", "name": "Etsy SEO Uzmanı", "specialty": "Başlık, açıklama, 13 etiket, AI ve üretim ortağı açıklaması"},
    {"key": "creative", "name": "Kreatif Direktör", "specialty": "Birbirinden farklı özgün tasarım konseptleri"},
    {"key": "visual", "name": "Görsel Üretim", "specialty": "Baskı dosyası, kapak ve lifestyle görseli (programatik)"},
    {"key": "printify", "name": "Printify Ürün Uzmanı", "specialty": "Katalog, şablon, yükleme, taslak ürün ve mockup"},
    {"key": "finance", "name": "Finans ve Fiyatlandırma", "specialty": "Decimal ile gerçek maliyet ve min. 2,50 USD net kâr kontrolü"},
    {"key": "quality", "name": "Kalite, Telif ve Politika", "specialty": "Çözünürlük, taşma, marka/telif, Etsy kuralları"},
    {"key": "publisher", "name": "İlan ve Yayın Uzmanı", "specialty": "Onaylı ürünleri Printify üzerinden Etsy'ye gönderir"},
    {"key": "marketing", "name": "Pazarlama ve Trafik", "specialty": "Pinterest, Instagram, Facebook organik içerik"},
    {"key": "growth", "name": "Performans ve Büyüme", "specialty": "Gerçek mağaza verisiyle strateji (veri yoksa belirtir)"},
]

TRADEMARKS = ["disney", "marvel", "pixar", "star wars", "harry potter", "pokemon", "nintendo", "barbie", "hello kitty",
              "nfl", "nba", "mlb", "super bowl", "taylor swift", "swiftie", "starbucks", "nike", "adidas", "coca cola",
              "friends tv", "grinch", "snoopy", "peanuts", "bluey", "stanley", "yeti", "olympic", "lego", "sanrio"]
PRODUCT_WORDS = {"mug": "coffee mug", "tshirt": "t-shirt", "sweatshirt": "sweatshirt", "sticker": "sticker",
                 "poster": "poster", "tote": "tote bag"}
ACTIVE = ["pending", "designing", "seo", "qc", "pricing", "uploading", "awaiting_mockup", "publishing"]


def now():
    return datetime.now(timezone.utc)


def log_local(db, agent, action, job_id=None, item_id=None, ok=True, error=None, ms=0):
    db.add(AgentRun(agent=agent, action=action, provider="local", model="deterministik", job_id=job_id,
                    item_id=item_id, ok=ok, error=error, duration_ms=ms))


def ceo_parse(db, command: str) -> dict:
    system = ("Sen bir POD e-ticaret CEO/orkestratör ajanısın. Kullanıcının Türkçe komutunu yapılandırılmış göreve çevir. "
              "JSON şeması: {\"count\":int(1-50),\"product_type\":\"mug|tshirt|sweatshirt|sticker|poster|tote\","
              "\"theme\":str(İngilizce kısa tema),\"occasion\":str,\"audience\":str,\"min_profit\":number|null,"
              "\"create_drafts\":bool,\"summary_tr\":str}")
    res = generate_json(db, "ceo", "Komut analizi", system, untrusted("user_command", command))
    res["count"] = max(1, min(int(res.get("count") or 1), 50))
    if res.get("product_type") not in PRODUCT_WORDS:
        res["product_type"] = "mug"
    return res


def research(db, job: Job) -> dict:
    p = job.parsed
    kw = [r.data for r in db.query(MetricRecord).filter(MetricRecord.kind == "keywords").limit(80).all()]
    system = ("Sen ABD pazar araştırma ve rakip analizi uzmanısın. Gerçek zamanlı veriye erişimin YOK; yalnızca genel bilgi ve "
              "kullanıcının yüklediği anahtar kelime verisiyle çalış. Satış rakamı uydurma. Tüm tahminleri tahmin olarak işaretle. "
              "JSON: {\"insights_tr\":[str],\"buyer_personas\":[str],\"gift_intents\":[str],\"seasonality_tr\":str,"
              "\"gaps_tr\":[str],\"keywords\":[str(İngilizce, 15-25 adet)],\"price_hint\":{\"min\":number,\"max\":number,\"basis\":\"tahmin\"}}")
    prompt = f"Tema: {p.get('theme')}; ürün: {PRODUCT_WORDS[p['product_type']]}; vesile: {p.get('occasion')}; kitle: {p.get('audience')}.\n"
    if kw:
        prompt += "Kullanıcının yüklediği anahtar kelime verisi:\n" + untrusted("keyword_csv", kw)
    res = generate_json(db, "market", "Pazar + rakip araştırması", system, prompt, job_id=job.id)
    res["data_basis"] = "AI genel bilgisi" + (" + yüklenen anahtar kelime CSV" if kw else "") + " — gerçek zamanlı pazar verisi değildir."
    return res


def concepts(db, job: Job, n: int, existing: list[str]) -> list[dict]:
    p, r = job.parsed, job.research
    system = ("Sen bir kreatif direktörsün. Etsy ABD pazarı için tipografi odaklı ÖZGÜN POD tasarım konseptleri üret. "
              "Her konsept birbirinden farklı olmalı: farklı alıntı/espri, farklı hedef kitle, farklı font_style, motif ve renk paleti. "
              "Sadece renk değiştirilmiş kopya yasak. Metin Amerikan İngilizcesi, en fazla 8 kelime, yazım hatasız. "
              "JSON: {\"concepts\":[{\"quote\":str,\"subtext\":str(0-4 kelime, opsiyonel),\"audience\":str,\"gift_for\":str,"
              "\"font_style\":\"bold_condensed|script|retro|slab|display_serif\",\"motif\":\"hearts|stars|lines|dots|pickleball|none\","
              "\"layout\":\"both_sides|center\",\"palette\":{\"text\":\"#hex(koyu, beyaz kupada okunur)\",\"accent\":\"#hex\",\"background_hint\":\"#hex\"},"
              "\"cover_badge\":str(kapak için 2-4 kelime),\"concept_tr\":str}]}")
    prompt = (f"{n} konsept üret. Tema: {p.get('theme')}; ürün: {PRODUCT_WORDS[p['product_type']]}; vesile: {p.get('occasion')}.\n"
              f"Araştırma özeti: {untrusted('research', {k: r.get(k) for k in ('buyer_personas', 'gaps_tr', 'gift_intents')})}\n"
              f"Bunları tekrar etme: {existing[-60:]}")
    res = generate_json(db, "creative", f"{n} konsept", system, prompt, job_id=job.id)
    return [c for c in res.get("concepts", []) if c.get("quote")][:n]


def plan_job(db, job: Job):
    if not job.parsed:
        job.parsed = ceo_parse(db, job.command)
        tpl = db.query(ProductTemplate).filter_by(product_type=job.parsed["product_type"], is_default=True).first()
        if not tpl:
            job.status, job.error = "error", f"'{job.parsed['product_type']}' için varsayılan Printify şablonu yok. Önce Şablonlar ekranında mevcut ürününüzden şablon kaydedin."
            db.commit()
            return
        job.template_id, job.total = tpl.id, job.parsed["count"]
        db.commit()
        return
    if not job.research:
        job.research = research(db, job)
        db.commit()
        return
    have = db.query(JobItem).filter_by(job_id=job.id).all()
    if len(have) < job.total:
        new = concepts(db, job, min(10, job.total - len(have)), [i.concept.get("quote", "") for i in have])
        seen = {i.concept.get("quote", "").lower() for i in have}
        for c in new:
            if c["quote"].lower() in seen or len(have) >= job.total:
                continue
            seen.add(c["quote"].lower())
            idx = len(have)
            item = JobItem(job_id=job.id, idx=idx, idempotency_key=f"job{job.id}-item{idx}", concept=c)
            db.add(item)
            have.append(item)
        db.commit()
        return
    job.stage = "items"
    audit(db, "job_planned", f"Görev #{job.id}: {len(have)} ürün konsepti hazır")
    db.commit()


def _placeholder(tpl: ProductTemplate):
    for p in tpl.placeholders:
        if p.get("position") == tpl.print_position:
            return p
    return tpl.placeholders[0] if tpl.placeholders else None


def step_design(db, job, item, tpl):
    ph = _placeholder(tpl)
    if not ph or not ph.get("width"):
        raise ValueError("Şablonda baskı alanı ölçüsü yok — Printify'dan doğrulanamadı, üretim başlatılmadı.")
    W, H = int(ph["width"]), int(ph["height"])
    img = design.render_print(item.concept, W, H, tpl.product_type, seed=item.idx)
    checks = design.validate_print(img, W, H, tpl.product_type)
    folder = design.item_dir(job.id, item.idx)
    path = folder / "print.png"
    img.save(path, "PNG", optimize=True)
    item.files = {**item.files, "print": path.name, "print_size": [W, H]}
    item.qc = {**item.qc, "print_checks": checks, "font_license": design.FONT_LICENSE}
    if not all(c["ok"] for c in checks):
        raise ValueError("Baskı dosyası kalite kontrolünden geçmedi: " + ", ".join(c["name"] for c in checks if not c["ok"]))
    log_local(db, "visual", "Baskı dosyası üretildi", job.id, item.id)
    item.status = "seo"


def _clean_tags(tags):
    out, seen = [], set()
    for t in tags or []:
        t = re.sub(r"[^A-Za-z0-9 '\-]", "", str(t)).strip().lower()[:20].strip()
        if t and t not in seen:
            seen.add(t)
            out.append(t)
    return out[:13]


def step_seo(db, job, item, tpl):
    c = item.concept
    system = ("Sen Etsy SEO uzmanısın. Etsy kuralları: başlık en fazla 140 karakter, ilk 40-60 karakterde ana arama ifadesi, "
              "aynı kelimeyi tekrar etme, keyword stuffing yok, büyük harf spam yok. 13 etiket, her biri en fazla 20 karakter, "
              "çok kelimeli uzun kuyruklu ifadeler. Açıklama doğal Amerikan İngilizcesi, ilk cümle alıcı niyetini karşılar. "
              "JSON: {\"title\":str,\"alt_titles\":[str,str],\"description\":str,\"tags\":[13 str],\"category\":str,"
              "\"attributes\":{str:str},\"gift_intent\":str,\"target_customer\":str,\"search_intent\":str,\"materials\":[str]}")
    prompt = (f"Ürün: {PRODUCT_WORDS[tpl.product_type]} ({tpl.blueprint_title}, {tpl.capacity} {tpl.color}).\n"
              f"Konsept: {untrusted('concept', c)}\nAnahtar kelimeler: {untrusted('research_keywords', job.research.get('keywords', []))}")
    res = generate_json(db, "seo", "SEO ilan içeriği", system, prompt, job.id, item.id)
    title = re.sub(r"\s+", " ", str(res.get("title", ""))).strip()
    warnings = []
    if len(title) > 140:
        title = title[:140].rsplit(" ", 1)[0]
        warnings.append("Başlık 140 karakteri aştığı için kısaltıldı")
    tags = _clean_tags(res.get("tags"))
    if len(tags) < 13:
        warnings.append(f"Geçerli etiket sayısı {len(tags)}/13")
    disclosure = ("\n\nDesign note: The design concept and text were created by KzlyStore with the assistance of AI tools "
                  "and finished with our own typography layout.\n"
                  "Production partner: This item is printed and shipped by our print-on-demand production partner "
                  "(Printify print network) in the USA.")
    res.update({"title": title, "tags": tags, "description": str(res.get("description", "")).strip() + disclosure,
                "warnings": warnings, "title_length": len(title)})
    item.seo = res
    item.status = "qc"


def step_qc(db, job, item, tpl):
    text = " ".join([item.concept.get("quote", ""), item.concept.get("subtext", ""), item.seo.get("title", ""), " ".join(item.seo.get("tags", []))]).lower()
    hits = [t for t in TRADEMARKS if re.search(rf"\b{re.escape(t)}\b", text)]
    checks = list(item.qc.get("print_checks", []))
    checks += [
        {"name": "Marka/telif kara listesi", "ok": not hits, "detail": ", ".join(hits) or "eşleşme yok"},
        {"name": "Başlık ≤ 140 karakter", "ok": 0 < item.seo.get("title_length", 0) <= 140, "detail": str(item.seo.get("title_length"))},
        {"name": "13 geçerli etiket (≤20 karakter)", "ok": len(item.seo.get("tags", [])) == 13, "detail": str(len(item.seo.get("tags", [])))},
        {"name": "AI ve üretim ortağı açıklaması", "ok": "Production partner" in item.seo.get("description", ""), "detail": "açıklamada"},
    ]
    dup = db.query(JobItem).filter(JobItem.id != item.id, JobItem.seo["title"].as_string() == item.seo.get("title")).first()
    checks.append({"name": "Mükerrer başlık", "ok": dup is None, "detail": f"#{dup.id}" if dup else "yok"})
    item.needs_review = any(not c["ok"] for c in checks) or bool(item.seo.get("warnings"))
    item.qc = {**item.qc, "checks": checks, "trademark_hits": hits,
               "note": "Yazım/anlam kontrolü insan onayında yapılmalı; otomatik kontrol marka listesiyle sınırlıdır."}
    log_local(db, "quality", "Kalite kontrol", job.id, item.id, ok=not item.needs_review)
    if hits:
        raise ValueError(f"Marka/telif riski: {', '.join(hits)} — ürün yayına gönderilmez.")
    item.status = "pricing"


def step_pricing(db, job, item, tpl):
    extra = {}
    if job.parsed.get("min_profit"):
        extra["min_profit"] = job.parsed["min_profit"]
    ph = (job.research or {}).get("price_hint") or {}
    res = pricing.price_template(db, tpl, extra)
    for v in res["variants"]:
        v["chosen_price"] = v["recommended_price"]
        if ph.get("max") and float(v["recommended_price"]) > float(ph["max"]) * 1.3:
            v["warnings"].append(f"Önerilen fiyat tahmini rakip aralığının ({ph.get('min')}–{ph.get('max')} USD, tahmin) çok üstünde.")
    item.pricing = res
    log_local(db, "finance", "Fiyatlandırma", job.id, item.id, ok=res["complete"])
    item.status = "uploading"


def _client(db):
    token, shop = get_setting(db, "printify_token"), get_setting(db, "printify_shop_id")
    if not token or not shop:
        raise PrintifyError(400, "Printify bağlı değil veya mağaza seçilmedi (Printify ekranı).")
    return Printify(token), shop


def step_upload(db, job, item, tpl):
    client, shop = _client(db)
    title = item.seo["title"]
    if not item.printify_product_id and item.attempts > 0:
        for page in (1, 2):
            for p in client.products(shop, page).get("data", []):
                if p.get("title") == title:
                    item.printify_product_id = p["id"]
    if not item.printify_upload_id:
        path = design.item_dir(job.id, item.idx) / item.files["print"]
        b64 = base64.b64encode(path.read_bytes()).decode()
        up = client.upload_image(f"kzly_{item.idempotency_key}.png", b64)
        item.printify_upload_id = up["id"]
        db.commit()
    if not item.printify_product_id:
        prices = {v["variant_id"]: int(round(float(v["chosen_price"]) * 100)) for v in item.pricing["variants"]}
        body = {"title": title, "description": item.seo["description"], "tags": item.seo["tags"],
                "blueprint_id": tpl.blueprint_id, "print_provider_id": tpl.print_provider_id,
                "variants": [{"id": vid, "price": cents, "is_enabled": True} for vid, cents in prices.items()],
                "print_areas": [{"variant_ids": list(prices.keys()), "placeholders": [{"position": tpl.print_position, "images": [
                    {"id": item.printify_upload_id, "x": tpl.x, "y": tpl.y, "scale": tpl.scale, "angle": tpl.angle}]}]}]}
        prod = client.create_product(shop, body)
        item.printify_product_id = prod["id"]
        audit(db, "printify_product_created", f"Taslak ürün {prod['id']} — {title}")
        log_local(db, "printify", "Printify taslak ürün oluşturuldu", job.id, item.id)
    item.status, item.polls = "awaiting_mockup", 0
    item.next_run_at = now() + timedelta(seconds=10)


def step_mockup(db, job, item, tpl):
    client, shop = _client(db)
    prod = client.product(shop, item.printify_product_id)
    imgs = prod.get("images") or []
    if not imgs:
        item.polls += 1
        if item.polls > 20:
            raise ValueError("Printify mockup'ları 20 denemede hazır olmadı.")
        item.next_run_at = now() + timedelta(seconds=20)
        return
    item.mockups = [{"src": i["src"], "position": i.get("position"), "is_default": i.get("is_default"),
                     "variant_ids": i.get("variant_ids", [])[:5]} for i in imgs[:12]]
    base = next((i for i in imgs if i.get("is_default")), imgs[0])
    mock = design.fetch_image(base["src"])
    folder = design.item_dir(job.id, item.idx)
    design.cover_image(mock, item.concept, folder / "cover.jpg")
    design.lifestyle_image(mock, item.concept, folder / "lifestyle.jpg", seed=item.idx)
    headline = item.concept.get("cover_badge") or "Perfect Gift Idea"
    design.social_image(mock, item.concept, (1000, 1500), headline, folder / "pin.jpg")
    design.social_image(mock, item.concept, (1080, 1080), headline, folder / "square.jpg")
    design.social_image(mock, item.concept, (1080, 1920), headline, folder / "story.jpg")
    item.files = {**item.files, "cover": "cover.jpg", "lifestyle": "lifestyle.jpg", "pin": "pin.jpg",
                  "square": "square.jpg", "story": "story.jpg"}
    log_local(db, "visual", "Kapak + lifestyle + sosyal görseller", job.id, item.id)
    item.status = "awaiting_approval"


def step_publishing(db, job, item, tpl):
    client, shop = _client(db)
    prod = client.product(shop, item.printify_product_id)
    ext = prod.get("external") or {}
    if ext.get("id"):
        item.etsy_listing_id = str(ext["id"])
        item.etsy_url = ext.get("handle") or f"https://www.etsy.com/listing/{ext['id']}"
        item.status = "published"
        audit(db, "published", f"Etsy ilanı {item.etsy_listing_id} — {item.seo.get('title')}")
        return
    item.polls += 1
    if item.polls > 30:
        raise ValueError("Yayın Printify tarafında tamamlanmadı; Printify panelinden kontrol edin.")
    item.next_run_at = now() + timedelta(seconds=60)


STEPS = {"pending": None, "designing": step_design, "seo": step_seo, "qc": step_qc, "pricing": step_pricing,
         "uploading": step_upload, "awaiting_mockup": step_mockup, "publishing": step_publishing}


def advance_item(db, job: Job, item: JobItem):
    tpl = db.get(ProductTemplate, job.template_id)
    if item.status == "pending":
        item.status = "designing"
        db.commit()
        return
    try:
        STEPS[item.status](db, job, item, tpl)
        item.error = None
    except QuotaError as e:
        job.status, job.resume_at = "paused", now() + timedelta(seconds=e.retry_after)
        job.error = f"{e} Retry-After {e.retry_after} sn sonra otomatik devam edecek. Ücretli modele izinsiz geçilmez."
        audit(db, "ai_quota", job.error, "warn")
    except AIUnavailable as e:
        job.status, job.error = "paused", str(e)
        audit(db, "ai_unavailable", str(e), "error")
    except PrintifyError as e:
        if e.transient and item.attempts < 3:
            item.attempts += 1
            item.next_run_at = now() + timedelta(seconds=30 * 2 ** item.attempts)
            item.error = f"{e.message} — tekrar denenecek ({item.attempts}/3)"
        else:
            item.status, item.error = "error", e.message
            if e.status in (401, 403):
                job.status, job.error = "paused", e.message
    except Exception as e:
        item.attempts += 1
        item.status, item.error = "error", str(e)[:500]
        audit(db, "item_error", f"Görev #{job.id} ürün #{item.idx}: {e}", "error")
    db.commit()


def plan_safely(db, job: Job):
    try:
        plan_job(db, job)
    except QuotaError as e:
        job.status, job.resume_at = "paused", now() + timedelta(seconds=e.retry_after)
        job.error = f"{e} {e.retry_after} sn sonra otomatik devam."
    except AIUnavailable as e:
        job.status, job.error = "paused", str(e)
    except Exception as e:
        job.status, job.error = "error", f"Planlama hatası: {str(e)[:400]}"
    db.commit()


def marketing_pack(db, item: JobItem):
    tpl_word = "product"
    system = ("Sen organik sosyal medya pazarlama uzmanısın (ABD kitlesi). Sahte etkileşim önermezsin. "
              "JSON: {\"pin_title\":str(≤100),\"pin_description\":str(≤500, SEO uyumlu),\"alt_text\":str(≤500),"
              "\"board\":str(Valentine's Day Gift Ideas|Funny Coffee Mugs|Pickleball Gifts|Gifts for Couples|Personalized Gift Ideas|Gifts for Her|Gifts for Him|diğer),"
              "\"instagram_caption\":str,\"facebook_post\":str,\"hashtags\":[str],\"reel_script\":str}")
    res = generate_json(db, "marketing", "İçerik paketi", system,
                        f"Ürün: {untrusted('listing', {'title': item.seo.get('title'), 'concept': item.concept.get('concept_tr'), 'quote': item.concept.get('quote'), 'type': tpl_word})}",
                        item.job_id, item.id)
    res["pin_title"] = str(res.get("pin_title", ""))[:100]
    res["pin_description"] = str(res.get("pin_description", ""))[:500]
    return res
