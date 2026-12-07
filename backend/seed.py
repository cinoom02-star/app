from models import FeeRate, PlanPhase
from security import get_setting, set_setting

ETSY_FEES = "https://www.etsy.com/legal/fees/"
ETSY_ROF = "https://help.etsy.com/hc/en-us/articles/1500011073202-What-is-a-Regulatory-Operating-Fee"
ETSY_PP = "https://help.etsy.com/hc/en-us/articles/115015628847"

FEES = [
    ("etsy_listing_fee_usd", "Etsy ilan/yenileme ücreti (satış başına yenileme)", "0.20", "USD", "her ilan ve her satışta otomatik yenileme", ETSY_FEES),
    ("etsy_transaction_pct", "Etsy işlem ücreti", "6.5", "percent", "sipariş toplamı (ürün + kargo + hediye paketi)", ETSY_FEES),
    ("etsy_processing_pct", "Etsy Payments işlem ücreti (Türkiye)", "6.5", "percent", "sipariş toplamı", ETSY_PP),
    ("etsy_processing_fixed_try", "Etsy Payments sabit ücret (Türkiye)", "14", "TRY", "sipariş başına", ETSY_PP),
    ("etsy_regulatory_pct", "Düzenleyici işletim ücreti (Türkiye)", "1.67", "percent", "sipariş toplamı", ETSY_ROF),
    ("etsy_fee_vat_pct", "Etsy ücretlerine uygulanan KDV (VAT ID yoksa)", "20", "percent", "tüm Etsy ücretleri", ETSY_FEES),
    ("etsy_currency_conversion_pct", "Para birimi dönüşüm ücreti (USD ilan → TRY hesap)", "2.5", "percent", "sipariş toplamı", ETSY_FEES),
    ("etsy_offsite_ads_pct", "Offsite Ads ücreti (yıllık < 10.000 USD satış)", "15", "percent", "Offsite Ads ile gelen sipariş toplamı (max 100 USD)", ETSY_FEES),
    ("etsy_payout_fee_try", "Para çekme ücreti (600 TRY altı ödemelerde)", "42", "TRY", "ödeme başına", ETSY_PP),
    ("bank_withdrawal_fee_try", "Banka / döviz çekme gideri", "0", "TRY", "ödeme başına — bankanıza göre girin", ""),
]

PHASES = [
    (1, "Aşama 1 — 20 Pickleball kupası", "pickleball", 20, 12, "Hemen", "Başlangıçta bildirilen mevcut sayı 12; Printify senkronuyla doğrulanır."),
    (2, "Aşama 2 — 20 Sevgililer Günü kupası", "valentine", 20, None, "4–9 Aralık 2026", "Hedef tarih 14 Şubat 2027."),
    (3, "Aşama 3a — 20 günlük hayat & mizah kupası", "funny", 20, None, "Aralık 2026 – Ocak 2027", ""),
    (4, "Aşama 3b — 20 popüler tema kupası", "", 20, None, "Ocak 2027", "Tema anahtar kelimesini düzenleyin."),
    (5, "Aşama 4 — Yeni nişler, tişört, sweatshirt, sticker", "", 0, None, "10 Ocak 2027 sonrası", "Gerçek mağaza verisine göre yeniden önceliklendirilecek."),
]

DEFAULTS = {"min_net_profit_usd": "2.50", "paid_ai_budget_usd": "0", "paid_ai_spent_usd": "0", "ads_budget_usd": "0",
            "shipping_strategy": "pass_through", "risk_reserve_pct": "3", "printify_tax_pct": "0", "orders_per_payout": "1",
            "ai_primary": "gemini", "gemini_enabled": "true", "ollama_enabled": "false", "openai_enabled": "false",
            "ollama_url": "http://localhost:11434", "ai_min_interval_sec": "4", "pinterest_pins_per_day": "3"}


def seed(db):
    if not db.query(FeeRate).count():
        for k, label, v, unit, applies, src in FEES:
            db.add(FeeRate(key=k, label=label, value=v, unit=unit, applies_to=applies, source_url=src, seller_country="TR",
                           effective_date="2026 (ROF Haziran 2026 güncellemesi)",
                           notes="Resmi Etsy sayfasından doğrulayın ve 'doğrulandı' işaretleyin."))
    if not db.query(PlanPhase).count():
        for o, t, kw, target, rep, win, notes in PHASES:
            db.add(PlanPhase(order=o, title=t, keyword=kw, target_count=target, reported_count=rep, window=win, notes=notes))
    for k, v in DEFAULTS.items():
        if get_setting(db, k) is None:
            set_setting(db, k, v, secret=False)
    db.commit()
