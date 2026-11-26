"""SQLAlchemy database models, initialization, and seeding."""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
    func,
    inspect,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Session, relationship, sessionmaker

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def _load_streamlit_secrets() -> None:
    """Bridge Streamlit Community Cloud `st.secrets` into `os.environ` safely."""
    try:
        import streamlit as st

        if not hasattr(st, "secrets"):
            return
        for key, value in st.secrets.items():
            if isinstance(value, (str, int, float, bool)):
                os.environ.setdefault(str(key), str(value))
    except Exception:
        # Running outside Streamlit (e.g. pytest/CLI) or no secrets.toml present
        pass


_load_streamlit_secrets()


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    display_name = Column(String(120), nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(32), nullable=False, default="student")  # student | teacher
    is_verified = Column(Boolean, nullable=False, default=True)
    verification_token = Column(String(128), nullable=True, index=True)
    verification_expires_at = Column(DateTime, nullable=True)
    target_exam_board = Column(String(64), nullable=False, default="General A-Level")
    target_grade = Column(String(16), nullable=False, default="A*")
    weekly_goal = Column(Integer, nullable=False, default=15)
    study_bio = Column(Text, nullable=False, default="")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    attempts = relationship("Attempt", back_populates="user", cascade="all, delete-orphan")
    assessments = relationship("Assessment", back_populates="user", cascade="all, delete-orphan")
    tutor_messages = relationship("TutorMessage", back_populates="user", cascade="all, delete-orphan")
    notes = relationship("UserNote", back_populates="user", cascade="all, delete-orphan")


class UserNote(Base):
    __tablename__ = "user_notes"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    topic_id = Column(Integer, ForeignKey("topics.id"), nullable=True)
    title = Column(String(160), nullable=False)
    content = Column(Text, nullable=False, default="")
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    user = relationship("User", back_populates="notes")
    topic = relationship("Topic")


class Topic(Base):
    __tablename__ = "topics"

    id = Column(Integer, primary_key=True)
    code = Column(String(32), unique=True, nullable=False, index=True)
    strand = Column(String(64), nullable=False)
    year_level = Column(String(32), nullable=False)
    title = Column(String(160), nullable=False)
    description = Column(Text, nullable=False, default="")

    questions = relationship("Question", back_populates="topic", cascade="all, delete-orphan")


class Question(Base):
    __tablename__ = "questions"

    id = Column(Integer, primary_key=True)
    topic_id = Column(Integer, ForeignKey("topics.id"), nullable=False, index=True)
    difficulty = Column(String(32), nullable=False, default="Easy")
    question_type = Column(String(32), nullable=False, default="symbolic")  # symbolic | numeric | integral | mcq
    prompt_latex = Column(Text, nullable=False)
    correct_expr = Column(Text, nullable=False)
    answer_format_hint = Column(String(255), nullable=False, default="")
    choices_json = Column(Text, nullable=True)
    hints_json = Column(Text, nullable=False, default="[]")
    solution_latex = Column(Text, nullable=False, default="")
    marks = Column(Integer, nullable=False, default=2)

    topic = relationship("Topic", back_populates="questions")


class Attempt(Base):
    __tablename__ = "attempts"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    question_id = Column(Integer, ForeignKey("questions.id"), nullable=True, index=True)
    topic_id = Column(Integer, ForeignKey("topics.id"), nullable=False, index=True)
    student_answer = Column(Text, nullable=False, default="")
    is_correct = Column(Boolean, nullable=False, default=False)
    hints_used = Column(Integer, nullable=False, default=0)
    time_seconds = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)

    user = relationship("User", back_populates="attempts")
    question = relationship("Question")
    topic = relationship("Topic")


class Assessment(Base):
    __tablename__ = "assessments"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    title = Column(String(160), nullable=False)
    score = Column(Integer, nullable=False, default=0)
    max_score = Column(Integer, nullable=False, default=0)
    duration_seconds = Column(Integer, nullable=False, default=0)
    completed_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    user = relationship("User", back_populates="assessments")
    items = relationship("AssessmentItem", back_populates="assessment", cascade="all, delete-orphan")


class AssessmentItem(Base):
    __tablename__ = "assessment_items"

    id = Column(Integer, primary_key=True)
    assessment_id = Column(Integer, ForeignKey("assessments.id"), nullable=False, index=True)
    question_id = Column(Integer, ForeignKey("questions.id"), nullable=False)
    student_answer = Column(Text, nullable=False, default="")
    is_correct = Column(Boolean, nullable=False, default=False)
    marks_awarded = Column(Integer, nullable=False, default=0)
    max_marks = Column(Integer, nullable=False, default=1)

    assessment = relationship("Assessment", back_populates="items")
    question = relationship("Question")


class TutorMessage(Base):
    __tablename__ = "tutor_messages"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    topic_id = Column(Integer, ForeignKey("topics.id"), nullable=True)
    sender = Column(String(16), nullable=False)  # user | assistant
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)

    user = relationship("User", back_populates="tutor_messages")
    topic = relationship("Topic")


class IssueReport(Base):
    __tablename__ = "issue_reports"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    question_id = Column(Integer, ForeignKey("questions.id"), nullable=True)
    description = Column(Text, nullable=False)
    status = Column(String(32), nullable=False, default="open")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    user = relationship("User")
    question = relationship("Question")


def hash_password(password: str, salt: str | None = None) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256."""
    if salt is None:
        salt = os.urandom(16).hex()
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"{salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password against a stored salt$digest hash."""
    try:
        salt, expected = stored_hash.split("$", 1)
    except ValueError:
        return False
    candidate = hash_password(password, salt).split("$", 1)[1]
    return hashlib.sha256(candidate.encode()).digest() == hashlib.sha256(expected.encode()).digest()


def normalize_database_url(raw_url: str) -> str:
    """Normalize Supabase/Neon/Render PostgreSQL URLs for SQLAlchemy + psycopg2."""
    url = raw_url.strip()
    if url.startswith("postgres://"):
        return "postgresql+psycopg2://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg2://" + url[len("postgresql://") :]
    return url


def get_database_url(explicit_url: str | None = None) -> str:
    if explicit_url:
        return normalize_database_url(explicit_url)
    env_url = os.getenv("DATABASE_URL", "").strip()
    if env_url:
        return normalize_database_url(env_url)
    default_db = PROJECT_ROOT / "alevel_maths.db"
    return f"sqlite:///{default_db.as_posix()}"


_ENGINE_CACHE: dict[str, Any] = {}


def get_engine(database_url: str | None = None):
    url = get_database_url(database_url)
    if url not in _ENGINE_CACHE:
        is_sqlite = url.startswith("sqlite")
        connect_args = {"check_same_thread": False} if is_sqlite else {}
        _ENGINE_CACHE[url] = create_engine(
            url,
            connect_args=connect_args,
            pool_pre_ping=not is_sqlite,
            future=True,
        )
    return _ENGINE_CACHE[url]


def get_session(database_url: str | None = None) -> Session:
    engine = get_engine(database_url)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    return SessionLocal()


def load_syllabus_json() -> dict[str, Any]:
    syllabus_path = PROJECT_ROOT / "content" / "syllabus.json"
    with syllabus_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _ensure_user_columns(engine) -> None:
    """Safely add newly introduced columns to existing `users` tables without data loss."""
    inspector = inspect(engine)
    if "users" not in inspector.get_table_names():
        return
    existing = {col["name"] for col in inspector.get_columns("users")}
    is_pg = engine.dialect.name == "postgresql"
    bool_default_true = "BOOLEAN NOT NULL DEFAULT TRUE" if is_pg else "BOOLEAN NOT NULL DEFAULT 1"
    ts_type = "TIMESTAMP" if is_pg else "DATETIME"
    migrations = [
        ("is_verified", bool_default_true),
        ("verification_token", "VARCHAR(128)"),
        ("verification_expires_at", ts_type),
        ("target_exam_board", "VARCHAR(64) NOT NULL DEFAULT 'General A-Level'"),
        ("target_grade", "VARCHAR(16) NOT NULL DEFAULT 'A*'"),
        ("weekly_goal", "INTEGER NOT NULL DEFAULT 15"),
        ("study_bio", "TEXT NOT NULL DEFAULT ''"),
    ]
    with engine.begin() as conn:
        for col_name, col_def in migrations:
            if col_name not in existing:
                conn.execute(text(f"ALTER TABLE users ADD COLUMN {col_name} {col_def}"))


def init_db(database_url: str | None = None) -> None:
    """Create tables, run safe schema migrations, and sync default users, topics, and questions."""
    engine = get_engine(database_url)
    Base.metadata.create_all(engine)
    _ensure_user_columns(engine)

    with get_session(database_url) as session:
        # Seed default demo accounts
        if session.query(func.count(User.id)).scalar() == 0:
            demo_student = User(
                email="student@alevel.edu",
                display_name="Demo Student",
                password_hash=hash_password("student123"),
                role="student",
            )
            sample_peer = User(
                email="alex@alevel.edu",
                display_name="Alex Chen",
                password_hash=hash_password("student123"),
                role="student",
            )
            demo_teacher = User(
                email="teacher@alevel.edu",
                display_name="Dr. Sarah Patel (Teacher)",
                password_hash=hash_password("teacher123"),
                role="teacher",
            )
            session.add_all([demo_student, sample_peer, demo_teacher])
            session.commit()

        # Sync / upsert all topics & curated questions from content/syllabus.json
        # Preserves any existing student attempts, assessments, and teacher-authored questions.
        was_empty_topics = session.query(func.count(Topic.id)).scalar() == 0
        syllabus = load_syllabus_json()
        existing_topics = {t.code: t for t in session.query(Topic).all()}

        for topic_data in syllabus["topics"]:
            code = topic_data["code"]
            topic = existing_topics.get(code)
            if topic is None:
                topic = Topic(
                    code=code,
                    strand=topic_data["strand"],
                    year_level=topic_data["year_level"],
                    title=topic_data["title"],
                    description=topic_data["description"],
                )
                session.add(topic)
                session.flush()
                existing_topics[code] = topic
            else:
                topic.strand = topic_data["strand"]
                topic.year_level = topic_data["year_level"]
                topic.title = topic_data["title"]
                topic.description = topic_data["description"]

            existing_prompts = {
                q.prompt_latex
                for q in session.query(Question.prompt_latex).filter(Question.topic_id == topic.id).all()
            }
            for q in topic_data.get("questions", []):
                if q["prompt_latex"] in existing_prompts:
                    continue
                session.add(
                    Question(
                        topic_id=topic.id,
                        difficulty=q["difficulty"],
                        question_type=q["question_type"],
                        prompt_latex=q["prompt_latex"],
                        correct_expr=q["correct_expr"],
                        answer_format_hint=q.get("answer_format_hint", ""),
                        choices_json=json.dumps(q["choices"]) if "choices" in q else None,
                        hints_json=json.dumps(q.get("hints", [])),
                        solution_latex=q.get("solution_latex", ""),
                        marks=q.get("marks", 2),
                    )
                )
                existing_prompts.add(q["prompt_latex"])
        session.commit()

        # Seed realistic sample progress for Alex Chen on first initialization
        if was_empty_topics:
            alex = session.query(User).filter_by(email="alex@alevel.edu").first()
            if alex:
                _seed_sample_history(session, alex.id)


def _seed_sample_history(session: Session, user_id: int) -> None:
    """Create realistic historical attempts and a sample assessment for a demo user."""
    questions = session.query(Question).order_by(Question.id).all()
    if not questions:
        return

    now = datetime.now(timezone.utc)
    # Create varied accuracy across topics to demonstrate mastery heatmap & weak-topic recommendations
    topic_accuracy_pattern = {
        "PURE-QUAD": [True, True, True, False, True],
        "PURE-CALC": [True, True, False, False, False],
        "STAT-DIST": [True, False, True, True],
        "MECH-KINE": [True, True, True, True],
    }

    topics_by_id = {t.id: t.code for t in session.query(Topic).all()}
    counters: dict[str, int] = {}

    for idx, q in enumerate(questions):
        code = topics_by_id.get(q.topic_id, "")
        pos = counters.get(code, 0)
        counters[code] = pos + 1
        pattern = topic_accuracy_pattern.get(code, [True])
        is_ok = pattern[pos % len(pattern)]
        attempt = Attempt(
            user_id=user_id,
            question_id=q.id,
            topic_id=q.topic_id,
            student_answer=q.correct_expr if is_ok else "incorrect_attempt",
            is_correct=is_ok,
            hints_used=0 if is_ok else 1,
            time_seconds=35 + (idx * 7) % 60,
            created_at=now - timedelta(days=max(0, 6 - idx // 3), hours=idx % 5),
        )
        session.add(attempt)

    # One completed sample assessment
    sample_qs = questions[:6]
    score = 0
    max_score = 0
    assessment = Assessment(
        user_id=user_id,
        title="Starter Diagnostic Quiz",
        score=0,
        max_score=0,
        duration_seconds=420,
        completed_at=now - timedelta(days=1),
    )
    session.add(assessment)
    session.flush()

    for idx, q in enumerate(sample_qs):
        ok = idx % 3 != 2
        awarded = q.marks if ok else 0
        score += awarded
        max_score += q.marks
        session.add(
            AssessmentItem(
                assessment_id=assessment.id,
                question_id=q.id,
                student_answer=q.correct_expr if ok else "0",
                is_correct=ok,
                marks_awarded=awarded,
                max_marks=q.marks,
            )
        )
    assessment.score = score
    assessment.max_score = max_score
    session.commit()


def seed_demo_progress_for_user(user_id: int, database_url: str | None = None) -> int:
    """Allow the currently logged-in student to populate sample attempts for exploration."""
    with get_session(database_url) as session:
        existing = session.query(func.count(Attempt.id)).filter(Attempt.user_id == user_id).scalar() or 0
        if existing > 0:
            return 0
        _seed_sample_history(session, user_id)
        return session.query(func.count(Attempt.id)).filter(Attempt.user_id == user_id).scalar() or 0
