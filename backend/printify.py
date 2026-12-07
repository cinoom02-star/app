import time
import httpx

BASE = "https://api.printify.com"
UA = "KZLY-POD-AI/1.0"


class PrintifyError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message

    @property
    def transient(self):
        return self.status in (0, 429, 500, 502, 503, 504)


def _message(r: httpx.Response) -> str:
    if r.status_code == 401:
        return "Printify token geçersiz veya süresi dolmuş (401)."
    if r.status_code == 403:
        return "Printify token bu işlem için yetkili değil — token kapsamlarını (scopes) kontrol edin (403)."
    if r.status_code == 429:
        return "Printify istek limiti aşıldı (429)."
    try:
        j = r.json()
        msg = j.get("message") or ""
        errs = j.get("errors")
        if isinstance(errs, dict) and errs.get("reason"):
            msg = f"{msg} {errs['reason']}"
        return f"Printify hatası {r.status_code}: {msg}".strip()[:500]
    except Exception:
        return f"Printify hatası {r.status_code}"


def _retry_after(r: httpx.Response, attempt: int) -> int:
    try:
        return min(int(r.headers.get("Retry-After", "")), 60)
    except ValueError:
        return 2 ** (attempt + 1)


class Printify:
    def __init__(self, token: str):
        self.token = token

    def _req(self, method: str, path: str, **kw):
        headers = {"Authorization": f"Bearer {self.token}", "User-Agent": UA,
                   "Content-Type": "application/json;charset=utf-8"}
        for attempt in range(4):
            try:
                r = httpx.request(method, BASE + path, headers=headers, timeout=60, **kw)
            except httpx.HTTPError as e:
                if attempt == 3:
                    raise PrintifyError(0, f"Printify bağlantı hatası: {type(e).__name__}")
                time.sleep(2 ** attempt)
                continue
            if r.status_code in (429, 502, 503) and attempt < 3:
                time.sleep(_retry_after(r, attempt))
                continue
            if r.status_code >= 400:
                raise PrintifyError(r.status_code, _message(r))
            return r.json() if r.content else {}

    def shops(self):
        return self._req("GET", "/v1/shops.json")

    def products(self, shop_id, page=1):
        return self._req("GET", f"/v1/shops/{shop_id}/products.json", params={"limit": 50, "page": page})

    def product(self, shop_id, product_id):
        return self._req("GET", f"/v1/shops/{shop_id}/products/{product_id}.json")

    def blueprints(self):
        return self._req("GET", "/v1/catalog/blueprints.json")

    def blueprint(self, bid):
        return self._req("GET", f"/v1/catalog/blueprints/{bid}.json")

    def providers(self, bid):
        return self._req("GET", f"/v1/catalog/blueprints/{bid}/print_providers.json")

    def variants(self, bid, pid):
        return self._req("GET", f"/v1/catalog/blueprints/{bid}/print_providers/{pid}/variants.json")

    def shipping(self, bid, pid):
        return self._req("GET", f"/v1/catalog/blueprints/{bid}/print_providers/{pid}/shipping.json")

    def upload_image(self, file_name: str, b64: str):
        return self._req("POST", "/v1/uploads/images.json", json={"file_name": file_name, "contents": b64})

    def create_product(self, shop_id, body: dict):
        return self._req("POST", f"/v1/shops/{shop_id}/products.json", json=body)

    def publish(self, shop_id, product_id):
        body = {"title": True, "description": True, "images": True, "variants": True,
                "tags": True, "keyFeatures": True, "shipping_template": True}
        return self._req("POST", f"/v1/shops/{shop_id}/products/{product_id}/publish.json", json=body)

    def orders(self, shop_id, page=1):
        return self._req("GET", f"/v1/shops/{shop_id}/orders.json", params={"limit": 10, "page": page})


def us_shipping(shipping: dict, variant_ids: list[int]):
    """Return (first_cents, additional_cents, handling) for US from v1 shipping response."""
    vset = set(variant_ids)
    first = add = None
    for p in shipping.get("profiles", []):
        if "US" in p.get("countries", []) and (not vset or vset & set(p.get("variant_ids", []))):
            f, a = p["first_item"]["cost"], p["additional_items"]["cost"]
            first = f if first is None else max(first, f)
            add = a if add is None else max(add, a)
    ht = shipping.get("handling_time") or {}
    return first, add, f"{ht.get('value', '')} {ht.get('unit', '')}".strip()
