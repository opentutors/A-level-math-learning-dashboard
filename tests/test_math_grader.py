"""Unit tests for the SymPy-based A-Level Mathematics answer grader."""

from core.math_grader import grade_answer, preview_latex


def test_symbolic_algebraic_equivalence():
    res = grade_answer("2(x + 1)", "2*x + 2", "symbolic")
    assert res.is_correct is True

    res2 = grade_answer("x^2 + 8x + 5", "(x + 4)**2 - 11", "symbolic")
    assert res2.is_correct is True

    res3 = grade_answer("dy/dx = 12x^2 - 10x + 7", "12*x**2 - 10*x + 7", "symbolic")
    assert res3.is_correct is True

    res_wrong = grade_answer("12x^2 + 10x + 7", "12*x**2 - 10*x + 7", "symbolic")
    assert res_wrong.is_correct is False


def test_numeric_exact_and_tolerance():
    assert grade_answer("0.375", "3/8", "numeric").is_correct is True
    assert grade_answer("3/8", "0.375", "numeric").is_correct is True
    assert grade_answer("0.841", "0.8413", "numeric").is_correct is True
    assert grade_answer("-2", "-2", "numeric").is_correct is True
    assert grade_answer("2.0", "-2", "numeric").is_correct is False


def test_indefinite_integral_requires_constant_c():
    ok = grade_answer("2x^3 + 2x^2 - 3x + C", "2*x**3 + 2*x**2 - 3*x + C", "integral")
    assert ok.is_correct is True

    ok_lower = grade_answer("2x^3 + 2x^2 - 3x + c", "2*x**3 + 2*x**2 - 3*x + C", "integral")
    assert ok_lower.is_correct is True

    missing_c = grade_answer("2x^3 + 2x^2 - 3x", "2*x**3 + 2*x**2 - 3*x + C", "integral")
    assert missing_c.is_correct is False
    assert "+ C" in missing_c.feedback


def test_mcq_and_invalid_inputs():
    assert grade_answer("-3 < k < 3", "-3 < k < 3", "mcq").is_correct is True
    assert grade_answer("k < 3", "-3 < k < 3", "mcq").is_correct is False

    empty = grade_answer("   ", "5", "numeric")
    assert empty.is_correct is False
    assert empty.parse_error == "empty"

    bad = grade_answer("2x + * / (", "2*x", "symbolic")
    assert bad.is_correct is False
    assert bad.parse_error is not None


def test_preview_latex():
    tex = preview_latex("3x^2 - 4x + 1")
    assert tex is not None
    assert "x^{2}" in tex
    assert preview_latex("") is None
