from decimal import Decimal as D, ROUND_HALF_UP, ROUND_CEILING
from models import FeeRate
from security import get_setting

CENT = D("0.01")


def q(x: D) -> D:
    return x.quantize(CENT, ROUND_HALF_UP)


def to_d(v, default="0") -> D:
    try:
        return D(str(v)) if v not in (None, "") else D(default)
    except Exception:
        return D(default)


def rates(db) -> dict:
    return {r.key: r for r in db.query(FeeRate).filter(FeeRate.enabled.is_(True)).all()}


def _pct(r, key):
    return to_d(r[key].value) / 100 if key in r else D(0)


def _charm(x: D) -> D:
    """Round up to next .99 price point."""
    whole = x.to_integral_value(ROUND_CEILING)
    p = whole - D("0.01")
    return p if p >= x else whole + D("0.99")


def compute(db, inp: dict) -> dict:
    r = rates(db)
    usd_try = to_d(get_setting(db, "usd_try_rate"), "0")
    missing = []
    vat = _pct(r, "etsy_fee_vat_pct")
    price = to_d(inp.get("price"))
    ship_charged = to_d(inp.get("shipping_charged"))
    discount = to_d(inp.get("discount_pct")) / 100
    production = to_d(inp.get("production_cost"))
    pf_ship = to_d(inp.get("printify_shipping"))
    pf_tax = production * to_d(inp.get("printify_tax_pct", get_setting(db, "printify_tax_pct", "0"))) / 100
    ads = to_d(inp.get("etsy_ads_per_sale"))
    image_cost = to_d(inp.get("image_cost"))
    risk = to_d(inp.get("risk_pct", get_setting(db, "risk_reserve_pct", "3"))) / 100
    target = to_d(inp.get("min_profit", get_setting(db, "min_net_profit_usd", "2.50")))
    offsite = bool(inp.get("offsite_ads"))

    pct_fees = (_pct(r, "etsy_transaction_pct") + _pct(r, "etsy_processing_pct") + _pct(r, "etsy_regulatory_pct")) * (1 + vat)
    fx = _pct(r, "etsy_currency_conversion_pct") * (1 + vat)
    off = _pct(r, "etsy_offsite_ads_pct") * (1 + vat) if offsite else D(0)
    a = pct_fees + fx + off + risk

    def try_to_usd(key):
        if key not in r:
            return D(0)
        val = to_d(r[key].value)
        if val == 0:
            return D(0)
        if usd_try <= 0:
            missing.append(f"USD/TRY kuru yok — {r[key].label} USD'ye çevrilemedi")
            return D(0)
        return val / usd_try

    proc_fixed = try_to_usd("etsy_processing_fixed_try")
    payout_alloc = try_to_usd("etsy_payout_fee_try") / max(to_d(get_setting(db, "orders_per_payout", "1"), "1"), D(1))
    bank_fee = try_to_usd("bank_withdrawal_fee_try") / max(to_d(get_setting(db, "orders_per_payout", "1"), "1"), D(1))
    listing = to_d(r["etsy_listing_fee_usd"].value) if "etsy_listing_fee_usd" in r else D(0)
    F = (proc_fixed + listing) * (1 + vat) + payout_alloc + bank_fee
    C = production + pf_ship + pf_tax + ads + image_cost
    if production <= 0:
        missing.append("Üretim maliyeti girilmedi")

    def order_total(p):
        return p * (1 - discount) + ship_charged

    def net_at(p):
        o = order_total(p)
        return o * (1 - a) - F - C

    def price_for(net_target):
        o = (net_target + F + C) / (1 - a)
        return (o - ship_charged) / (1 - discount) if discount < 1 else D(0)

    breakeven = price_for(D(0))
    min_price = price_for(target)
    recommended = _charm(min_price)
    comp_min, comp_max = inp.get("competitor_min"), inp.get("competitor_max")
    warnings = []
    if comp_min not in (None, "") and to_d(comp_min) > recommended:
        recommended = _charm(to_d(comp_min))
    if comp_max not in (None, "") and to_d(comp_max) < min_price:
        warnings.append("Rakip fiyat aralığının üstü bile minimum kârı karşılamıyor — zararına satış yapılmaz.")
    use_price = price if price > 0 else recommended
    o = order_total(use_price)
    net = net_at(use_price)
    o_target = (target + F + C) / (1 - a)
    max_disc = (1 - (o_target - ship_charged) / use_price) * 100 if use_price > 0 else D(0)
    breakdown = [
        {"label": "Printify üretim maliyeti", "amount": str(q(production))},
        {"label": "Printify kargo maliyeti (ABD)", "amount": str(q(pf_ship))},
        {"label": "Printify vergi", "amount": str(q(pf_tax))},
        {"label": "Etsy işlem + ödeme + düzenleyici ücret (KDV dahil)", "amount": str(q(o * pct_fees))},
        {"label": "Para birimi dönüşümü (KDV dahil)", "amount": str(q(o * fx))},
        {"label": "Offsite Ads (KDV dahil)", "amount": str(q(o * off))},
        {"label": "Ödeme işlem sabit ücreti + ilan ücreti (KDV dahil)", "amount": str(q((proc_fixed + listing) * (1 + vat)))},
        {"label": "Para çekme / banka payı", "amount": str(q(payout_alloc + bank_fee))},
        {"label": "Etsy Ads (satış başına)", "amount": str(q(ads))},
        {"label": "Görsel üretim maliyeti", "amount": str(q(image_cost))},
        {"label": "İade/hasar risk karşılığı", "amount": str(q(o * risk))},
    ]
    if net < target:
        warnings.append(f"Bu fiyatla net kâr {q(net)} USD — minimum {q(target)} USD hedefinin altında. Satışa açılmamalı.")
    return {
        "price": str(q(use_price)), "order_total": str(q(o)), "customer_price_with_shipping": str(q(use_price * (1 - discount) + ship_charged)),
        "net_profit": str(q(net)), "net_margin_pct": str(q(net / o * 100)) if o > 0 else "0",
        "breakeven_price": str(q(breakeven)), "min_profitable_price": str(q(min_price)),
        "recommended_price": str(q(recommended)), "max_discount_pct": str(q(max(max_disc, D(0)))),
        "max_ad_spend_per_sale": str(q(max(net - target, D(0)))), "meets_min_profit": net >= target,
        "min_profit": str(q(target)), "breakdown": breakdown, "complete": not missing, "missing": missing,
        "warnings": warnings, "is_estimate": True,
        "assumptions": "Tahmini hesap: Etsy Türkiye ücret tablosu + KDV, sipariş toplamı (ürün + kargo) üzerinden. ABD satış vergisi Etsy tarafından tahsil edilir ve hesaba dahil edilmemiştir.",
    }


def price_template(db, tpl, extra: dict | None = None) -> dict:
    extra = extra or {}
    strategy = get_setting(db, "shipping_strategy", "pass_through")
    ship_cost = D(tpl.shipping_first_cents or 0) / 100
    out = []
    for v in tpl.variants:
        cost = D(v.get("cost_cents") or 0) / 100
        res = compute(db, {**extra, "production_cost": cost, "printify_shipping": ship_cost,
                           "shipping_charged": ship_cost if strategy == "pass_through" else 0})
        out.append({"variant_id": v["id"], "title": v.get("title", ""), **res})
    complete = all(o["complete"] for o in out) and tpl.shipping_first_cents is not None
    return {"variants": out, "complete": complete, "shipping_strategy": strategy,
            "shipping_known": tpl.shipping_first_cents is not None}
