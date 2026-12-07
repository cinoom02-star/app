# Auth credential change tests (PUT /api/auth/credentials). Always restores admin creds.
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
EMAIL, PWD = "admin@kzlystore.com", "KzlyAdmin2026!"
TMP_EMAIL, TMP_PWD = "test_admin_tmp@kzlystore.com", "TEST_TmpPass2026!"


def login(e, p):
    return requests.post(f"{API}/auth/login", json={"email": e, "password": p})


@pytest.fixture(scope="module")
def token():
    r = login(EMAIL, PWD)
    if r.status_code != 200:
        pytest.skip("login failed")
    return r.json()["token"]


class TestCredentials:
    def test_requires_auth(self):
        r = requests.put(f"{API}/auth/credentials", json={"current_password": PWD, "email": EMAIL, "new_password": PWD})
        assert r.status_code == 401

    def test_wrong_current(self, token):
        r = requests.put(f"{API}/auth/credentials", headers={"Authorization": f"Bearer {token}"},
                         json={"current_password": "WrongCurrent1", "email": EMAIL, "new_password": "Whatever123"})
        assert r.status_code == 400 and r.json()["detail"] == "Mevcut parola hatalı"
        assert login(EMAIL, PWD).status_code == 200

    def test_short_new_password(self, token):
        r = requests.put(f"{API}/auth/credentials", headers={"Authorization": f"Bearer {token}"},
                         json={"current_password": PWD, "email": EMAIL, "new_password": "short"})
        assert r.status_code == 422

    def test_change_and_restore(self, token):
        h = {"Authorization": f"Bearer {token}"}
        try:
            r = requests.put(f"{API}/auth/credentials", headers=h,
                             json={"current_password": PWD, "email": TMP_EMAIL.upper(), "new_password": TMP_PWD})
            assert r.status_code == 200 and r.json()["email"] == TMP_EMAIL
            assert login(TMP_EMAIL, TMP_PWD).status_code == 200
            assert login(EMAIL, PWD).status_code == 401
            me = requests.get(f"{API}/auth/me", headers=h)
            assert me.status_code == 200 and me.json()["email"] == TMP_EMAIL
        finally:
            r2 = requests.put(f"{API}/auth/credentials", headers=h,
                              json={"current_password": TMP_PWD, "email": EMAIL, "new_password": PWD})
        assert r2.status_code == 200
        assert login(EMAIL, PWD).status_code == 200
