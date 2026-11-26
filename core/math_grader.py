"""SymPy-powered symbolic, numeric, integral, and MCQ math answer grading."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

import sympy as sp
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

TRANSFORMATIONS = standard_transformations + (
    implicit_multiplication_application,
    convert_xor,
)

SAFE_LOCALS = {
    "x": sp.Symbol("x"),
    "y": sp.Symbol("y"),
    "t": sp.Symbol("t"),
    "k": sp.Symbol("k"),
    "n": sp.Symbol("n"),
    "C": sp.Symbol("C"),
    "c": sp.Symbol("C"),
    "pi": sp.pi,
    "e": sp.E,
    "sqrt": sp.sqrt,
    "sin": sp.sin,
    "cos": sp.cos,
    "tan": sp.tan,
    "ln": sp.log,
    "log": sp.log,
    "exp": sp.exp,
    "abs": sp.Abs,
}


@dataclass
class GradeResult:
    is_correct: bool
    feedback: str
    parsed_latex: str | None = None
    parse_error: str | None = None


def _clean_expression(raw: str) -> str:
    text = raw.strip()
    # Remove leading "y =", "f'(x) =", "dy/dx =", etc. if student wrote an equation
    text = re.sub(r"^(?:dy/dx|f'\(x\)|f\(x\)|y|v|s|a|x)\s*=\s*", "", text, flags=re.IGNORECASE)
    # Normalize unicode minus, multiplication, and powers
    text = text.replace("−", "-").replace("×", "*").replace("·", "*")
    text = text.replace("²", "^2").replace("³", "^3")
    return text.strip()


def parse_math_input(raw: str) -> tuple[sp.Expr | None, str | None]:
    """Parse a student's mathematical expression into a SymPy Expr."""
    cleaned = _clean_expression(raw)
    if not cleaned:
        return None, "Please enter an answer before submitting."
    try:
        expr = parse_expr(cleaned, local_dict=SAFE_LOCALS, transformations=TRANSFORMATIONS)
        return expr, None
    except Exception:
        return None, (
            "Could not parse your math expression. Try syntax like `2x^2 - 3x + 1`, "
            "`(x+4)^2 - 11`, `3/8`, or `sqrt(2)`."
        )


def preview_latex(raw: str) -> str | None:
    """Return a LaTeX preview of what SymPy parsed, or None if invalid/empty."""
    expr, err = parse_math_input(raw)
    if err or expr is None:
        return None
    try:
        return sp.latex(expr)
    except Exception:
        return None


def grade_answer(
    student_raw: str,
    correct_expr: str,
    question_type: str = "symbolic",
    rel_tol: float = 0.005,
    abs_tol: float = 0.005,
) -> GradeResult:
    """Grade a student answer against the expected expression."""
    if not student_raw or not student_raw.strip():
        return GradeResult(is_correct=False, feedback="Please enter an answer first.", parse_error="empty")

    qtype = (question_type or "symbolic").lower().strip()

    if qtype == "mcq":
        is_ok = student_raw.strip().lower() == correct_expr.strip().lower()
        return GradeResult(
            is_correct=is_ok,
            feedback="Correct! Well done." if is_ok else "Not quite — review the hint or worked solution below.",
        )

    student_expr, err = parse_math_input(student_raw)
    if err or student_expr is None:
        return GradeResult(is_correct=False, feedback=err or "Invalid expression.", parse_error=err)

    expected_expr, exp_err = parse_math_input(correct_expr)
    if exp_err or expected_expr is None:
        return GradeResult(is_correct=False, feedback="Internal error parsing expected answer.", parse_error=exp_err)

    parsed_tex = sp.latex(student_expr)

    if qtype == "numeric":
        try:
            s_val = complex(student_expr.evalf())
            e_val = complex(expected_expr.evalf())
            if abs(s_val.imag) > 1e-9 or abs(e_val.imag) > 1e-9:
                return GradeResult(
                    is_correct=False,
                    feedback="Expected a real numerical value.",
                    parsed_latex=parsed_tex,
                )
            is_ok = math.isclose(s_val.real, e_val.real, rel_tol=rel_tol, abs_tol=abs_tol)
            if is_ok:
                return GradeResult(
                    is_correct=True,
                    feedback="Correct! Your numerical answer matches the mark scheme.",
                    parsed_latex=parsed_tex,
                )
            return GradeResult(
                is_correct=False,
                feedback="Not quite — check your arithmetic, signs, or rounding (3 s.f.).",
                parsed_latex=parsed_tex,
            )
        except Exception:
            return GradeResult(
                is_correct=False,
                feedback="Expected a numerical value (e.g., `12`, `-2`, `3/8`, or `0.841`).",
                parsed_latex=parsed_tex,
            )

    if qtype == "integral":
        x = SAFE_LOCALS["x"]
        c_sym = SAFE_LOCALS["C"]
        has_constant = c_sym in student_expr.free_symbols
        diff_deriv = sp.simplify(sp.diff(student_expr, x) - sp.diff(expected_expr, x))
        deriv_matches = diff_deriv == 0 or sp.expand(diff_deriv) == 0

        if deriv_matches and has_constant:
            return GradeResult(
                is_correct=True,
                feedback="Correct! Accurate antiderivative and you remembered the constant `+ C`.",
                parsed_latex=parsed_tex,
            )
        if deriv_matches and not has_constant:
            return GradeResult(
                is_correct=False,
                feedback="Almost! Your antiderivative is correct, but you forgot the constant of integration `+ C`.",
                parsed_latex=parsed_tex,
            )
        return GradeResult(
            is_correct=False,
            feedback="Not quite — check the powers and coefficients when integrating each term.",
            parsed_latex=parsed_tex,
        )

    # Default: symbolic algebraic equivalence
    try:
        diff = sp.simplify(student_expr - expected_expr)
        is_ok = diff == 0 or sp.expand(student_expr - expected_expr) == 0
    except Exception:
        is_ok = False

    if is_ok:
        return GradeResult(
            is_correct=True,
            feedback="Correct! Your expression is mathematically equivalent to the mark scheme.",
            parsed_latex=parsed_tex,
        )
    return GradeResult(
        is_correct=False,
        feedback="Not quite equivalent yet — double-check your signs, coefficients, and brackets.",
        parsed_latex=parsed_tex,
    )
