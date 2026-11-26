"""End-to-end integrity tests for syllabus content, compilation, auth, and assessment persistence."""

from __future__ import annotations

import py_compile
from pathlib import Path

from core.analytics import get_student_evaluation
from core.database import (
    Assessment,
    AssessmentItem,
    Attempt,
    IssueReport,
    Question,
    User,
    get_session,
    hash_password,
    init_db,
    load_syllabus_json,
    normalize_database_url,
    seed_demo_progress_for_user,
    verify_password,
)
from core.math_grader import grade_answer

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_all_python_files_compile():
    py_files = [
        PROJECT_ROOT / "app.py",
        *sorted((PROJECT_ROOT / "pages").glob("*.py")),
        *sorted((PROJECT_ROOT / "core").glob("*.py")),
    ]
    assert len(py_files) == 17
    for path in py_files:
        py_compile.compile(str(path), doraise=True)


def test_all_curated_syllabus_questions_self_grade():
    syllabus = load_syllabus_json()
    assert len(syllabus["topics"]) == 15
    total_questions = 0
    for topic in syllabus["topics"]:
        assert topic["examples"], f"Missing examples for {topic['code']}"
        for q in topic["questions"]:
            total_questions += 1
            res = grade_answer(q["correct_expr"], q["correct_expr"], q["question_type"])
            assert res.is_correct is True, f"Self-grade failed for {topic['code']}: {q['prompt_latex']}"
    assert total_questions >= 50


def test_idempotent_db_sync(tmp_path):
    db_url = f"sqlite:///{(tmp_path / 'sync_test.db').as_posix()}"
    init_db(db_url)
    with get_session(db_url) as session:
        q_count_first = session.query(Question).count()
    # Calling init_db again must not duplicate topics or questions
    init_db(db_url)
    with get_session(db_url) as session:
        q_count_second = session.query(Question).count()
    assert q_count_first == q_count_second
    assert q_count_first >= 50


def test_password_hashing_roundtrip():
    h = hash_password("secret-maths-2026")
    assert verify_password("secret-maths-2026", h) is True
    assert verify_password("wrong-password", h) is False


def test_full_student_workflow_persistence(tmp_path):
    db_url = f"sqlite:///{(tmp_path / 'workflow.db').as_posix()}"
    init_db(db_url)

    with get_session(db_url) as session:
        student = session.query(User).filter_by(email="student@alevel.edu").first()
        questions = session.query(Question).order_by(Question.id).limit(3).all()
        assert student is not None and len(questions) == 3

        # Log a practice attempt + an assessment + an issue report
        session.add(
            Attempt(
                user_id=student.id,
                question_id=questions[0].id,
                topic_id=questions[0].topic_id,
                student_answer=questions[0].correct_expr,
                is_correct=True,
                hints_used=0,
                time_seconds=25,
            )
        )
        assessment = Assessment(
            user_id=student.id,
            title="Mini Pure Check",
            score=questions[0].marks,
            max_score=questions[0].marks,
            duration_seconds=90,
        )
        session.add(assessment)
        session.flush()
        session.add(
            AssessmentItem(
                assessment_id=assessment.id,
                question_id=questions[0].id,
                student_answer=questions[0].correct_expr,
                is_correct=True,
                marks_awarded=questions[0].marks,
                max_marks=questions[0].marks,
            )
        )
        session.add(
            IssueReport(
                user_id=student.id,
                question_id=questions[1].id,
                description="Test report from automated suite.",
            )
        )
        session.commit()
        uid = student.id

    eval_data = get_student_evaluation(uid, database_url=db_url)
    assert eval_data["total_attempts"] == 1
    assert eval_data["overall_accuracy"] == 100.0
    assert eval_data["assessments_count"] == 1

    # Demo progress helper should no-op when attempts already exist
    assert seed_demo_progress_for_user(uid, database_url=db_url) == 0


def test_normalize_postgres_urls():
    assert (
        normalize_database_url("postgres://u:p@host:5432/db")
        == "postgresql+psycopg2://u:p@host:5432/db"
    )
    assert (
        normalize_database_url("postgresql://u:p@host:5432/db?sslmode=require")
        == "postgresql+psycopg2://u:p@host:5432/db?sslmode=require"
    )
    assert normalize_database_url("sqlite:///alevel_maths.db") == "sqlite:///alevel_maths.db"
