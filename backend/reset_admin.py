"""Parolayı unutursanız: python reset_admin.py yeni@eposta.com YeniParola123"""
import sys
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")
from db import SessionLocal, Base, engine  # noqa: E402
from models import AdminUser  # noqa: E402
from security import hash_password  # noqa: E402

if len(sys.argv) != 3 or len(sys.argv[2]) < 8:
    sys.exit("Kullanım: python reset_admin.py <eposta> <parola (en az 8 karakter)>")
Base.metadata.create_all(engine)
with SessionLocal() as db:
    u = db.query(AdminUser).first() or AdminUser(email=sys.argv[1].lower(), password_hash="")
    u.email, u.password_hash = sys.argv[1].lower(), hash_password(sys.argv[2])
    db.add(u)
    db.commit()
    print(f"Yönetici güncellendi: {u.email}")
