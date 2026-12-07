import logging
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

from fastapi import FastAPI  # noqa: E402
from fastapi.responses import FileResponse  # noqa: E402
from starlette.middleware.cors import CORSMiddleware  # noqa: E402
from db import engine, Base, SessionLocal  # noqa: E402
import models  # noqa: E402,F401
import seed  # noqa: E402
import worker  # noqa: E402
from routes_core import router as core_router  # noqa: E402
from routes_shop import router as shop_router  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
Path(os.environ["DATA_DIR"]).mkdir(parents=True, exist_ok=True)

app = FastAPI(title="KZLY POD AI")
app.include_router(core_router)
app.include_router(shop_router)
app.add_middleware(CORSMiddleware, allow_credentials=True, allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
                   allow_methods=["*"], allow_headers=["*"])

FRONTEND_DIST = os.environ.get("FRONTEND_DIST")
if FRONTEND_DIST and Path(FRONTEND_DIST).is_dir():
    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        f = Path(FRONTEND_DIST) / path
        return FileResponse(f if path and f.is_file() else Path(FRONTEND_DIST) / "index.html")


@app.on_event("startup")
def startup():
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed.seed(db)
    if os.environ.get("DISABLE_WORKER") != "1":
        worker.start()


@app.on_event("shutdown")
def shutdown():
    worker.stop()
