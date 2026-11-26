"""Comprehensive accuracy tests for the Neuro-Symbolic AI Tutor & SymPy/SciPy tools."""

from core.database import User, get_session, init_db
from core.symbolic_solver import (
    analyze_math_query,
    stats_probability,
    suvat_solve,
    sympy_compute,
    verify_student_step,
)
from core.tutor_service import (
    generate_tutor_reply,
    retrieve_syllabus_context,
    save_tutor_message,
)


def test_sympy_compute_tools_exactness():
    assert "12*x**2 - 10*x + 7" in sympy_compute("differentiate", "4x^3 - 5x^2 + 7x - 9")
    assert "14" in sympy_compute("definite_integral", "3x^2 - 4x + 2", lower_limit="1", upper_limit="3")
    assert "2*x + 1" in sympy_compute("tangent", "x^3 - 3x^2 + 2x + 5", point="2")
    cs = sympy_compute("complete_square", "2x^2 - 12x + 11")
    assert "2*(x - 3)**2 - 7" in cs and "(3, -7)" in cs
    pf = sympy_compute("partial_fractions", "(5x + 1)/((x - 1)*(x + 2))")
    assert "2/(x - 1)" in pf and "3/(x + 2)" in pf
    stat_pts = sympy_compute("stationary_points", "x^3 - 3x^2 - 9x + 5")
    assert "Local Maximum" in stat_pts and "Local Minimum" in stat_pts


def test_stats_and_suvat_tools_exactness():
    # Normal N(50, 4^2): P(X > 56) -> z = 1.5 -> 0.0668
    norm_res = stats_probability("normal", 50, 4, ">", 56)
    assert "z = 1.5000" in norm_res and "0.0668" in norm_res

    # Binomial B(10, 0.3): E(X) = 3, P(X <= 2) = 0.38278
    bin_res = stats_probability("binomial", 10, 0.3, "<=", 2)
    assert "E(X)=3" in bin_res and "0.38278" in bin_res

    # SUVAT: u=4, a=3, t=6 -> v=22, s=78
    suv_res = suvat_solve(u="4", a="3", t="6")
    assert "22.0" in suv_res and "78.0" in suv_res


def test_student_error_diagnostics():
    # Exact sign error
    diag_sign = verify_student_step("-12x^2 + 10x - 7", "12*x**2 - 10*x + 7", "symbolic")
    assert "SIGN ERROR" in diag_sign

    # Constant offset error (e.g. completing the square slip)
    diag_const = verify_student_step("(x + 4)^2 + 5", "(x + 4)**2 - 11", "symbolic")
    assert "Constant term error" in diag_const

    # Missing +C in indefinite integral
    diag_c = verify_student_step("2x^3 + 2x^2 - 3x", "2*x**3 + 2*x**2 - 3*x + C", "integral")
    assert "+ C" in diag_c


def test_natural_language_math_analyzer_and_tutor_modes(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    db_url = f"sqlite:///{(tmp_path / 'test_tutor_acc.db').as_posix()}"
    init_db(db_url)

    with get_session(db_url) as session:
        student = session.query(User).filter_by(email="student@alevel.edu").first()
        uid = student.id

    # Definite integral worked solution
    reply_def, mode = generate_tutor_reply(
        user_id=uid,
        user_message="integrate 3x^2 - 4x + 2 from 1 to 3",
        topic_title="Differentiation & Integration",
        tutor_style="worked_solution",
        database_url=db_url,
    )
    assert mode == "offline_demo"
    assert "\\mathbf{14}" in reply_def
    assert "Verified deterministically" in reply_def

    # Normal distribution N(60, 25) correctly takes sigma = sqrt(25) = 5 (NOT 25!)
    norm_analysis = analyze_math_query("Given X ~ N(60, 25), find P(X < 70)")
    assert norm_analysis.matched is True
    assert "2.0000" in norm_analysis.socratic_reply
    assert "0.9772" in norm_analysis.worked_reply

    # Active practice question answer verification via chat
    q_ctx = {
        "prompt_latex": r"\text{Differentiate } 4x^3 - 5x^2 + 7x - 9",
        "correct_expr": "12*x**2 - 10*x + 7",
        "question_type": "symbolic",
        "hints": ["Use the power rule."],
    }
    check_ok, _ = generate_tutor_reply(
        user_id=uid,
        user_message="my answer is 12x^2 - 10x + 7",
        question_context=q_ctx,
        database_url=db_url,
    )
    assert "Verified Correct" in check_ok

    # Syllabus RAG retrieves relevant examiner tip
    rag = retrieve_syllabus_context("Binomial & Normal Distributions", "standardize normal")
    assert "Examiner Tip" in rag


def test_real_user_queries_bare_equations_and_pasted_katex(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    db_url = f"sqlite:///{(tmp_path / 'test_real_inputs.db').as_posix()}"
    init_db(db_url)

    with get_session(db_url) as session:
        student = session.query(User).filter_by(email="student@alevel.edu").first()
        uid = student.id

    # 1. Bare equation without 'solve'
    r1, _ = generate_tutor_reply(uid, "x + 10 = 20", database_url=db_url)
    assert "x = 10" in r1 and "Worked Solution" in r1

    # 2. 'solve 10+x=20' and 'solve x + 3 = 10'
    r2, _ = generate_tutor_reply(uid, "solve 10+x=20", database_url=db_url)
    assert "x = 10" in r2
    r3, _ = generate_tutor_reply(uid, "solve x + 3 = 10", database_url=db_url)
    assert "x = 7" in r3

    # 3. Copy-pasted multi-line KaTeX question (even while question_context is active!)
    pasted_katex = "Write x \n2\n +8x+5 in completed square form (x+p) \n2\n +q."
    active_ctx = {
        "prompt_latex": r"\text{Write } x^2 + 8x + 5 \text{ in completed square form } (x + p)^2 + q.",
        "correct_expr": "(x + 4)**2 - 11",
        "question_type": "symbolic",
        "hints": ["Halve the coefficient of x: 8 / 2 = 4."],
        "solution_latex": "x^2 + 8x + 5 = (x + 4)^2 - 11.",
    }
    r4, _ = generate_tutor_reply(uid, pasted_katex, question_context=active_ctx, database_url=db_url)
    assert "\\left(x + 4\\right)^{2} - 11" in r4 or "(x + 4)^2 - 11" in r4
    assert "Turning Point" in r4


def test_daily_rate_limit(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("TUTOR_DAILY_LIMIT", "2")
    db_url = f"sqlite:///{(tmp_path / 'test_limit.db').as_posix()}"
    init_db(db_url)

    with get_session(db_url) as session:
        student = session.query(User).filter_by(email="student@alevel.edu").first()
        uid = student.id

    save_tutor_message(uid, "user", "msg 1", database_url=db_url)
    save_tutor_message(uid, "user", "msg 2", database_url=db_url)

    reply, mode = generate_tutor_reply(
        user_id=uid,
        user_message="msg 3",
        database_url=db_url,
    )
    assert mode == "rate_limited"
    assert "daily tutor limit" in reply.lower()
