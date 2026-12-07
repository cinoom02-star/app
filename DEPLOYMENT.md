# DEPLOYMENT.md — Bağımsız sunucu
## Linux (Ubuntu 22.04+)
```bash
git clone <repo> kzly && cd kzly
python3.12 -m venv .venv && . .venv/bin/activate
pip install -r backend/requirements-core.txt
cp backend/.env.example backend/.env   # APP_SECRET_KEY'i değiştirin: python -c "import secrets;print(secrets.token_hex(32))"
cd frontend && corepack enable && echo "REACT_APP_BACKEND_URL=https://alanadiniz.com" > .env.production.local && yarn install && yarn build && cd ..
cd backend && alembic upgrade head   # şema (ilk açılışta create_all da çalışır)
uvicorn server:app --host 127.0.0.1 --port 8001
```
- `FRONTEND_DIST=../frontend/build` ile arayüz aynı porttan servis edilir.
- Nginx/Caddy ile HTTPS ters proxy kurun (Etsy OAuth ve Printify webhooks için HTTPS gerekir).
- systemd servisi önerilir; **tek worker** (`--workers 1`) çalıştırın — kuyruk worker'ı süreç içi thread'dir.

## PostgreSQL
`DATABASE_URL=postgresql+psycopg://user:pass@host/kzly` ve `pip install psycopg[binary]`. (Henüz test edilmedi.)

## Yedekleme
SQLite: panelden veya `sqlite3 data/kzly.db ".backup data/backups/x.db"`; `data/products` klasörünü de yedekleyin.
