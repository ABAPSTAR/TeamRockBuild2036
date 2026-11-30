"""SQLAlchemy models. SQLite locally, Postgres on Render (set DATABASE_URL)."""
from datetime import datetime, timezone

from sqlalchemy import JSON, Column, DateTime, Integer, String, Text, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from .config import settings


def _now():
    return datetime.now(timezone.utc)


_connect_args = {"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True, connect_args=_connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
Base = declarative_base()


class Run(Base):
    __tablename__ = "runs"
    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime(timezone=True), default=_now)
    name = Column(String(200))
    summary = Column(JSON)
    results = Column(JSON)


class Action(Base):
    """A drafted outbound item (supplier email, notice reply) waiting for human approval."""
    __tablename__ = "actions"
    id = Column(Integer, primary_key=True)
    run_id = Column(Integer, index=True, nullable=True)
    kind = Column(String(40))  # supplier_email | notice_reply
    supplier = Column(String(200))
    gstin = Column(String(20))
    to_email = Column(String(200), default="")
    subject = Column(String(300))
    body = Column(Text)
    status = Column(String(20), default="pending", index=True)  # pending | approved | rejected
    meta = Column(JSON)
    created_at = Column(DateTime(timezone=True), default=_now)
    updated_at = Column(DateTime(timezone=True), default=_now, onupdate=_now)


class Audit(Base):
    __tablename__ = "audit"
    id = Column(Integer, primary_key=True)
    ts = Column(DateTime(timezone=True), default=_now, index=True)
    actor = Column(String(60), default="system")
    event = Column(String(60))
    detail = Column(JSON)


def init_db():
    Base.metadata.create_all(engine)


def log_audit(db, event: str, detail: dict, actor: str = "system"):
    db.add(Audit(event=event, detail=detail, actor=actor))
