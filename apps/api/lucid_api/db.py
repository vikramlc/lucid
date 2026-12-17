import os
from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy import create_engine, String, Text, DateTime, Float, ForeignKey, Boolean, Integer, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker

DATABASE_URL = os.getenv('DATABASE_URL', 'postgresql+psycopg://lucid:lucid@localhost:5439/lucid')
engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(engine, expire_on_commit=False)

def now(): return datetime.now(timezone.utc)
def uid(): return str(uuid4())
class Base(DeclarativeBase): pass
class Workspace(Base):
    __tablename__ = 'workspaces'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    goal: Mapped[str] = mapped_column(Text)
    role: Mapped[str] = mapped_column(String(100), default='Exploring')
    level: Mapped[str] = mapped_column(String(40), default='Some experience')
    minutes: Mapped[int] = mapped_column(Integer, default=20)
    context: Mapped[str] = mapped_column(Text, default='')
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
class Document(Base):
    __tablename__ = 'documents'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    canonical_url: Mapped[str] = mapped_column(Text, unique=True)
    title: Mapped[str] = mapped_column(Text)
    publisher: Mapped[str] = mapped_column(String(100))
    published_at: Mapped[str] = mapped_column(String(30), default='')
    body_hash: Mapped[str] = mapped_column(String(64), default='')
    fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default='catalogued')
    source_kind: Mapped[str] = mapped_column(String(30), default='engineering_blog')
    passages: Mapped[list['Passage']] = relationship(back_populates='document', cascade='all, delete-orphan', order_by='Passage.position')
class Passage(Base):
    __tablename__ = 'passages'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    document_id: Mapped[str] = mapped_column(ForeignKey('documents.id'), index=True)
    position: Mapped[int] = mapped_column(Integer)
    heading: Mapped[str] = mapped_column(Text, default='')
    body: Mapped[str] = mapped_column(Text)
    anchor: Mapped[str] = mapped_column(Text, default='')
    document: Mapped[Document] = relationship(back_populates='passages')
    __table_args__ = (UniqueConstraint('document_id','position'),)
class Brief(Base):
    __tablename__ = 'briefs'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey('workspaces.id'), index=True)
    document_id: Mapped[str] = mapped_column(ForeignKey('documents.id'), index=True)
    headline: Mapped[str] = mapped_column(Text)
    summary: Mapped[str] = mapped_column(Text)
    relevance: Mapped[str] = mapped_column(Text)
    implementation: Mapped[str] = mapped_column(Text, default='')
    limitation: Mapped[str] = mapped_column(Text, default='')
    model: Mapped[str] = mapped_column(String(100), default='extractive')
    status: Mapped[str] = mapped_column(String(30), default='source_only')
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    __table_args__ = (UniqueConstraint('workspace_id','document_id'),)
class Citation(Base):
    __tablename__ = 'citations'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    brief_id: Mapped[str] = mapped_column(ForeignKey('briefs.id'), index=True)
    passage_id: Mapped[str] = mapped_column(ForeignKey('passages.id'))
    claim: Mapped[str] = mapped_column(Text)
    caveat: Mapped[str] = mapped_column(Text)
class BriefLesson(Base):
    __tablename__ = 'brief_lessons'
    brief_id: Mapped[str] = mapped_column(ForeignKey('briefs.id'), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    payload: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
class Job(Base):
    __tablename__ = 'jobs'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey('workspaces.id'), index=True)
    kind: Mapped[str] = mapped_column(String(30), default='refresh')
    status: Mapped[str] = mapped_column(String(30), default='queued')
    stage: Mapped[str] = mapped_column(String(100), default='Queued')
    error: Mapped[str] = mapped_column(Text, default='')
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    leased_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
class JobTarget(Base):
    __tablename__ = 'job_targets'
    job_id: Mapped[str] = mapped_column(ForeignKey('jobs.id'), primary_key=True)
    brief_id: Mapped[str] = mapped_column(ForeignKey('briefs.id'), index=True)
class Saved(Base):
    __tablename__ = 'saved'
    workspace_id: Mapped[str] = mapped_column(ForeignKey('workspaces.id'), primary_key=True)
    document_id: Mapped[str] = mapped_column(ForeignKey('documents.id'), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)

class LabAttempt(Base):
    __tablename__ = 'lab_attempts'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey('workspaces.id'), index=True)
    lab_id: Mapped[str] = mapped_column(String(80))
    use_key: Mapped[bool] = mapped_column(Boolean)
    operation_count: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
