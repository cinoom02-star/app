"""Pipeline state-machine test. Printify/Gemini are replaced by in-test fakes (no network); live APIs are NOT verified here."""
import os
import sys
import tempfile
from pathlib import Path

TMP = tempfile.mkdtemp()
os.environ.update(DATABASE_URL=f"sqlite:///{TMP}/t.db", DATA_DIR=TMP, APP_SECRET_KEY="test-secret")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from PIL import Image  # noqa: E402
import pytest  # noqa: E402
from db import engine, Base, SessionLocal  # noqa: E402
import seed  # noqa: E402
import agents  # noqa: E402
import pricing  # noqa: E402
import ai  # noqa: E402
from models import Job, JobItem, ProductTemplate  # noqa: E402
from security import set_setting, get_setting  # noqa: E402


class FakePrintify:
    created = []

    def __init__(self, token):
        pass

    def upload_image(self, name, b64):
        return {"id": "up_" + name}

    def create_product(self, shop, body):
        FakePrintify.created.append(body)
        return {"id": f"prod{len(FakePrintify.created)}"}

    def product(self, shop, pid):
        return {"images": [{"src": "fake://mock", "is_default": True, "position": "front", "variant_ids": [1]}], "external": {}}

    def products(self, shop, page):
        return {"data": []}


def fake_ai(db, agent, action, system, prompt, job_id=None, item_id=None):
    if agent == "ceo":
        return {"count": 2, "product_type": "mug", "theme": "valentine", "occasion": "Valentine's Day", "audience": "couples", "create_drafts": True, "summary_tr": "test"}
    if agent == "market":
        return {"insights_tr": ["x"], "keywords": ["valentine mug"], "price_hint": {"min": 15, "max": 25, "basis": "tahmin"}}
    if agent == "creative":
        return {"concepts": [{"quote": "Love You A Latte", "font_style": "script", "motif": "hearts", "palette": {"text": "#3a0d16", "accent": "#d62839"}},
                             {"quote": "Coffee And You Forever", "font_style": "bold_condensed", "motif": "stars", "palette": {"text": "#222222", "accent": "#335577"}}]}
    if agent == "seo":
        return {"title": f"Valentine Coffee Mug Gift For Her {item_id}", "description": "A cute mug.",
                "tags": [f"valentine tag {i}" for i in range(13)]}
    raise AssertionError(agent)


@pytest.fixture()
def db(monkeypatch):
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    s = SessionLocal()
    seed.seed(s)
    set_setting(s, "printify_token", "tok")
    set_setting(s, "printify_shop_id", "1", secret=False)
    set_setting(s, "usd_try_rate", "40", secret=False)
    s.add(ProductTemplate(name="Ana Kupa", product_type="mug", blueprint_id=68, print_provider_id=1, is_default=True,
                          variants=[{"id": 1, "title": "11oz", "cost_cents": 560}], placeholders=[{"position": "front", "width": 2700, "height": 1100}],
                          shipping_first_cents=669, shipping_additional_cents=300))
    s.commit()
    monkeypatch.setattr(agents, "generate_json", fake_ai)
    monkeypatch.setattr(agents, "Printify", FakePrintify)
    monkeypatch.setattr(agents.design, "fetch_image", lambda url: Image.new("RGBA", (800, 800), (255, 255, 255, 255)))
    FakePrintify.created = []
    yield s
    s.close()


def run(db, job, n=60):
    for _ in range(n):
        db.refresh(job)
        if job.stage == "planning":
            agents.plan_safely(db, job)
            continue
        items = [i for i in db.query(JobItem).filter_by(job_id=job.id).all() if i.status in agents.ACTIVE]
        if not items:
            return
        i = items[0]
        i.next_run_at = None
        agents.advance_item(db, job, i)


def test_full_pipeline_to_approval(db):
    job = Job(command="2 sevgililer kupası")
    db.add(job)
    db.commit()
    run(db, job)
    items = db.query(JobItem).filter_by(job_id=job.id).all()
    assert len(items) == 2
    for i in items:
        assert i.status == "awaiting_approval", (i.status, i.error)
        assert len(i.seo["tags"]) == 13 and len(i.seo["title"]) <= 140
        assert all(v["meets_min_profit"] for v in i.pricing["variants"])
        assert {"print", "cover", "lifestyle", "pin"} <= set(i.files)
        img = Image.open(Path(TMP) / "products" / f"job{job.id}_item{i.idx:03d}" / "print.png")
        assert img.size == (2700, 1100)
    assert len(FakePrintify.created) == 2
    body = FakePrintify.created[0]
    assert body["blueprint_id"] == 68 and body["print_areas"][0]["placeholders"][0]["position"] == "front"


def test_idempotent_retry_does_not_duplicate(db):
    job = Job(command="x")
    db.add(job)
    db.commit()
    run(db, job)
    i = db.query(JobItem).filter_by(job_id=job.id).first()
    i.status = "uploading"
    db.commit()
    agents.advance_item(db, job, i)
    assert len(FakePrintify.created) == 2


def test_trademark_blocked(db, monkeypatch):
    def tm_ai(db_, agent, *a, **k):
        r = fake_ai(db_, agent, *a, **k)
        if agent == "creative":
            r["concepts"][0]["quote"] = "Disney Lover Coffee"
        return r
    monkeypatch.setattr(agents, "generate_json", tm_ai)
    job = Job(command="x")
    db.add(job)
    db.commit()
    run(db, job)
    statuses = sorted(i.status for i in db.query(JobItem).filter_by(job_id=job.id))
    assert statuses == ["awaiting_approval", "error"]


def test_quota_pauses_job(db, monkeypatch):
    def q(*a, **k):
        raise ai.QuotaError("quota", 42)
    monkeypatch.setattr(agents, "generate_json", q)
    job = Job(command="x")
    db.add(job)
    db.commit()
    agents.plan_safely(db, job)
    db.refresh(job)
    assert job.status == "paused" and job.resume_at is not None


def test_low_resolution_upload_rejected():
    import design
    assert not design.validate_upload(Image.new("RGBA", (1000, 400)), 2700, 1100)["ok"]


def test_pricing_min_profit_discount_offsite(db):
    base = {"production_cost": "5.60", "printify_shipping": "6.69", "shipping_charged": "6.69"}
    r = pricing.compute(db, base)
    assert r["meets_min_profit"] and r["complete"]
    assert float(r["net_profit"]) >= 2.5
    r2 = pricing.compute(db, {**base, "price": r["recommended_price"], "discount_pct": "20"})
    assert not r2["meets_min_profit"]
    r3 = pricing.compute(db, {**base, "price": r["recommended_price"], "offsite_ads": True})
    assert float(r3["net_profit"]) < float(r["net_profit"])
    set_setting(db, "usd_try_rate", None, secret=False)
    assert not pricing.compute(db, base)["complete"]


def test_no_ai_provider_raises(db):
    with pytest.raises(ai.AIUnavailable):
        ai.generate_json(db, "ceo", "t", "s", "p")


def test_secrets_encrypted_at_rest(db):
    from models import Setting
    set_setting(db, "gemini_api_key", "AIzaSECRET123")
    db.commit()
    raw = db.get(Setting, "gemini_api_key").value
    assert "AIzaSECRET123" not in raw and get_setting(db, "gemini_api_key") == "AIzaSECRET123"
