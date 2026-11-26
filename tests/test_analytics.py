"""Tests for database seeding, learning analytics, and randomized question generators."""

from core.analytics import classify_mastery, get_class_overview, get_student_evaluation
from core.database import User, get_session, init_db
from core.math_grader import grade_answer
from core.question_gen import generate_random_question


def test_classify_mastery_thresholds():
    assert classify_mastery(0, 0.0) == "Not Started"
    assert classify_mastery(5, 85.0) == "Strong"
    assert classify_mastery(5, 65.0) == "Developing"
    assert classify_mastery(5, 30.0) == "Needs Revision"


def test_db_seed_and_analytics(tmp_path):
    db_url = f"sqlite:///{(tmp_path / 'test_maths.db').as_posix()}"
    init_db(db_url)

    with get_session(db_url) as session:
        alex = session.query(User).filter_by(email="alex@alevel.edu").first()
        assert alex is not None
        alex_id = alex.id

    eval_data = get_student_evaluation(alex_id, database_url=db_url)
    assert eval_data["total_attempts"] > 0
    assert eval_data["assessments_count"] == 1
    assert len(eval_data["mastery"]) == 15
    assert len(eval_data["recommendations"]) >= 1

    overview = get_class_overview(database_url=db_url)
    assert overview["total_students"] >= 2
    assert not overview["topics_df"].empty


def test_random_question_generators_are_self_consistent():
    all_codes = [
        "PURE-PROOF",
        "PURE-QUAD",
        "PURE-COORD",
        "PURE-SEQ",
        "PURE-TRIG",
        "PURE-EXPLOG",
        "PURE-CALC",
        "PURE-NUM",
        "PURE-VEC",
        "STAT-DATA",
        "STAT-DIST",
        "STAT-HYP",
        "MECH-KINE",
        "MECH-FORCE",
        "MECH-MOM",
    ]
    for code in all_codes:
        for diff in ["Easy", "Exam-style", "Challenge"]:
            q = generate_random_question(code, diff)
            res = grade_answer(q["correct_expr"], q["correct_expr"], q["question_type"])
            assert res.is_correct is True, f"Failed self-check for {code} ({diff}): {q}"
