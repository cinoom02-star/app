import logging
import threading
from datetime import datetime, timezone
from db import SessionLocal
from models import Job, JobItem
import agents
import reports

log = logging.getLogger("worker")
_stop = threading.Event()


def _now():
    return datetime.now(timezone.utc)


def _aware(dt):
    return dt if dt is None or dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def tick():
    with SessionLocal() as db:
        reports.maybe_daily(db)
        for j in db.query(Job).filter(Job.status == "paused", Job.resume_at.isnot(None)).all():
            if _aware(j.resume_at) <= _now():
                j.status, j.resume_at, j.error = "running", None, None
        db.commit()
        for job in db.query(Job).filter(Job.status.in_(["running", "awaiting_approval"])).order_by(Job.id).all():
            if job.status == "running" and job.stage == "planning":
                agents.plan_safely(db, job)
                return
            items = db.query(JobItem).filter(JobItem.job_id == job.id, JobItem.status.in_(agents.ACTIVE)).order_by(JobItem.idx).all()
            if job.status == "awaiting_approval":
                items = [i for i in items if i.status == "publishing"]
            ready = [i for i in items if not i.next_run_at or _aware(i.next_run_at) <= _now()]
            if ready:
                agents.advance_item(db, job, ready[0])
                return
            if not items and job.status == "running":
                waiting = db.query(JobItem).filter_by(job_id=job.id, status="awaiting_approval").count()
                job.status = "awaiting_approval" if waiting else "completed"
                db.commit()


def _loop():
    while not _stop.is_set():
        try:
            tick()
        except Exception:
            log.exception("worker tick failed")
        _stop.wait(2)


def start():
    _stop.clear()
    threading.Thread(target=_loop, daemon=True, name="kzly-worker").start()


def stop():
    _stop.set()
