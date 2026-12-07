# KZLY POD AI backend regression tests (run serially: pytest -n 0)
import io
import os
import time
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
EMAIL, PWD = "admin@kzlystore.com", "KzlyAdmin2026!"
FAKE = "fake-invalid-token-123"
CREATED_JOBS = []


@pytest.fixture(scope="session")
def s():
    r = requests.post(f"{API}/auth/login", json={"email": EMAIL, "password": PWD})
    if r.status_code != 200:
        pytest.skip("login failed")
    ses = requests.Session()
    ses.headers["Authorization"] = f"Bearer {r.json()['token']}"
    yield ses
    # cleanup
    ses.put(f"{API}/settings/secret", json={"key": "printify_token", "value": None})
    for jid in CREATED_JOBS:
        ses.post(f"{API}/jobs/{jid}/control/cancel")


# ---- Auth ----
class TestAuth:
    def test_status(self):
        r = requests.get(f"{API}/auth/status")
        assert r.status_code == 200 and r.json()["setup_required"] is False

    def test_login_ok(self):
        r = requests.post(f"{API}/auth/login", json={"email": EMAIL, "password": PWD})
        assert r.status_code == 200 and len(r.json()["token"]) > 20

    def test_login_wrong(self):
        r = requests.post(f"{API}/auth/login", json={"email": EMAIL, "password": "WrongPass123"})
        assert r.status_code == 401 and "hatalı" in r.json()["detail"]

    def test_setup_forbidden(self):
        r = requests.post(f"{API}/auth/setup", json={"email": "TEST_x@x.com", "password": "abcdefgh1"})
        assert r.status_code == 403

    @pytest.mark.parametrize("path", ["/settings", "/dashboard", "/jobs", "/agents", "/fees", "/logs"])
    def test_protected(self, path):
        assert requests.get(f"{API}{path}").status_code == 401

    def test_bad_token(self):
        assert requests.get(f"{API}/settings", headers={"Authorization": "Bearer abc"}).status_code == 401


# ---- Settings & Printify ----
class TestSettingsPrintify:
    def test_secret_never_exposed(self, s):
        assert s.put(f"{API}/settings/secret", json={"key": "printify_token", "value": FAKE}).status_code == 200
        r = s.get(f"{API}/settings")
        assert r.status_code == 200
        assert FAKE not in r.text
        sec = r.json()["secrets"]["printify_token"]
        assert sec["set"] is True and set(sec.keys()) == {"set", "updated_at"}

    def test_readonly(self, s):
        r = s.put(f"{API}/settings", json={"values": {"paid_ai_spent_usd": "5"}})
        assert r.status_code == 400

    def test_unknown_secret(self, s):
        assert s.put(f"{API}/settings/secret", json={"key": "nope", "value": "x"}).status_code == 400

    def test_verify_invalid(self, s):
        r = s.post(f"{API}/printify/verify")
        assert r.status_code == 400, r.text
        print("verify detail:", r.json()["detail"])
        v = s.get(f"{API}/settings").json()["values"]
        assert v["printify_last_error"]
        assert FAKE not in s.get(f"{API}/logs").text

    def test_template_from_product_no_printify(self, s):
        r = s.post(f"{API}/templates/from-product", json={"product_id": "abc", "name": "TEST_tpl"})
        assert r.status_code == 400, r.text

    def test_templates_list(self, s):
        r = s.get(f"{API}/templates")
        assert r.status_code == 200 and isinstance(r.json(), list)


# ---- Pricing & fees ----
class TestPricing:
    BASE = {"production_cost": "5.60", "printify_shipping": "6.69", "shipping_charged": "6.69"}

    def test_missing_fx(self, s):
        old = s.get(f"{API}/settings").json()["values"].get("usd_try_rate")
        s.put(f"{API}/settings", json={"values": {"usd_try_rate": None}})
        d = s.post(f"{API}/pricing/calculate", json=self.BASE).json()
        if old:
            s.put(f"{API}/settings", json={"values": {"usd_try_rate": old}})
        assert d["complete"] is False and len(d["missing"]) > 0

    def test_fx_and_calc(self, s):
        r = s.post(f"{API}/pricing/fx")
        assert r.status_code == 200, r.text
        assert float(r.json()["usd_try"]) > 10
        d = s.post(f"{API}/pricing/calculate", json=self.BASE).json()
        assert d["complete"] is True
        assert float(d["net_profit"]) >= 2.50 and d["meets_min_profit"] is True
        assert float(d["breakeven_price"]) < float(d["recommended_price"])
        rec = d["recommended_price"]
        d2 = s.post(f"{API}/pricing/calculate", json={**self.BASE, "price": rec, "discount_pct": 20}).json()
        assert d2["meets_min_profit"] is False and d2["warnings"]
        d3 = s.post(f"{API}/pricing/calculate", json={**self.BASE, "price": rec, "offsite_ads": True}).json()
        assert float(d3["net_profit"]) < float(d["net_profit"])

    def test_garbage_input(self, s):
        r = s.post(f"{API}/pricing/calculate", json={"production_cost": "abc", "discount_pct": "100"})
        assert r.status_code in (200, 400), r.text

    def test_fees(self, s):
        f = s.get(f"{API}/fees").json()
        assert len(f) == 10 and sum(1 for x in f if x.get("source_url")) >= 9
        fid = f[0]["id"]
        assert s.put(f"{API}/fees/{fid}", json={"value": "abc"}).status_code == 400
        orig = f[0]["verified_by_user"]
        assert s.put(f"{API}/fees/{fid}", json={"verified_by_user": not orig}).status_code == 200
        assert s.get(f"{API}/fees").json()[0]["verified_by_user"] == (not orig)
        s.put(f"{API}/fees/{fid}", json={"verified_by_user": orig})
        assert s.put(f"{API}/fees/999999", json={"value": "1"}).status_code == 404


# ---- Jobs ----
class TestJobs:
    def test_job_pauses_without_ai(self, s):
        r = s.post(f"{API}/jobs", json={"command": "TEST_ ABD için 1 adet sevgililer günü kupası oluştur"})
        assert r.status_code == 200, r.text
        jid = r.json()["id"]
        CREATED_JOBS.append(jid)
        st = None
        for _ in range(15):
            time.sleep(1)
            j = s.get(f"{API}/jobs/{jid}").json()
            st = j["status"]
            if st == "paused":
                break
        print("job:", st, j.get("error"))
        assert st == "paused" and j.get("error")
        assert s.post(f"{API}/jobs/{jid}/control/pause").status_code == 400
        assert s.post(f"{API}/jobs/{jid}/control/bogus").status_code == 400
        assert s.post(f"{API}/jobs/{jid}/control/resume").json()["status"] == "running"
        assert s.post(f"{API}/jobs/{jid}/control/pause").json()["status"] == "paused"
        assert s.post(f"{API}/jobs/{jid}/control/cancel").json()["status"] == "cancelled"
        assert s.post(f"{API}/jobs/{jid}/control/cancel").status_code == 400
        assert any(x["id"] == jid for x in s.get(f"{API}/jobs").json())

    def test_short_command(self, s):
        assert s.post(f"{API}/jobs", json={"command": "ab"}).status_code == 400

    def test_job_404(self, s):
        assert s.get(f"{API}/jobs/99999999").status_code == 404

    def test_publish_no_confirm(self, s):
        r = s.post(f"{API}/jobs/1/publish", json={"item_ids": [1]})
        assert r.status_code == 400


# ---- CSV, dashboard, reports, performance ----
class TestData:
    def test_dashboard_and_perf(self, s):
        d = s.get(f"{API}/dashboard").json()
        print("days_left", d.get("days_left"), "phases", len(d.get("plan", d.get("phases", []))))
        before = d["metrics"]["visits"]["value"]
        p = s.post(f"{API}/performance/analyze").json()
        print("perf before:", p["status"])
        if before is None:
            assert p["status"] == "no_data"
        csv = "Date,Visits,Views,Favorites,Orders,Revenue\n2026-12-01,10,50,2,0,0\n2026-12-02,15,70,3,1,24.99\n"
        r = s.post(f"{API}/imports/csv", data={"kind": "etsy_stats"}, files={"file": ("TEST_stats.csv", csv, "text/csv")})
        assert r.status_code == 200 and r.json()["imported"] == 2
        m = s.get(f"{API}/dashboard").json()["metrics"]["visits"]
        print("visits after:", m)
        assert m["value"] == (before or 0) + 25 and "CSV" in str(m.get("source", "")).upper()
        p = s.post(f"{API}/performance/analyze")
        assert p.status_code == 200 and p.json()["status"] == "ok" and p.json()["summary_tr"]

    def test_csv_bad(self, s):
        r = s.post(f"{API}/imports/csv", data={"kind": "etsy_stats"}, files={"file": ("x.txt", "a,b", "text/plain")})
        assert r.status_code == 400

    def test_csv_keywords(self, s):
        r = s.post(f"{API}/imports/csv", data={"kind": "keywords"},
                   files={"file": ("TEST_kw.csv", "Keyword,Volume,Competition\nvalentine mug,1200,high\n", "text/csv")})
        assert r.status_code == 200 and r.json()["imported"] == 1

    def test_reports(self, s):
        for r in (s.get(f"{API}/report/daily"), s.post(f"{API}/report/generate")):
            assert r.status_code == 200
            assert "top_tasks" in r.json() and "cash_warnings" in r.json()

    def test_agents(self, s):
        a = s.get(f"{API}/agents").json()
        assert len(a) == 12 and all("completed" in x and "failed" in x for x in a)


# ---- AI / Etsy / System ----
class TestMisc:
    def test_ai(self, s):
        assert s.get(f"{API}/ai/models").status_code == 400
        r = s.post(f"{API}/ai/test")
        assert r.status_code == 400, r.text
        assert s.get(f"{API}/ai/usage").status_code == 200
        assert "verdict" in s.get(f"{API}/system/hardware").json()

    def test_etsy(self, s):
        r = s.post(f"{API}/etsy/connect-url", json={"origin": BASE_URL})
        assert r.status_code == 400, r.text
        r = s.post(f"{API}/etsy/test")
        assert r.status_code == 400 and "Etsy" in r.json()["detail"]
        assert s.post(f"{API}/etsy/sync-orders").status_code == 400

    def test_backup_logs(self, s):
        r = s.post(f"{API}/system/backup")
        assert r.status_code == 200 and r.json()["file"].endswith(".db")
        l = s.get(f"{API}/logs").json()
        assert "audit" in l and "agent_runs" in l

    def test_files_bad_token(self):
        assert requests.get(f"{API}/files/1/x.png?t=bad").status_code == 401

    def test_marketing_schedule(self, s):
        assert s.get(f"{API}/marketing/schedule").status_code == 200
