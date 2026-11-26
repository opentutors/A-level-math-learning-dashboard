"""Parameterized SymPy-backed randomized A-Level question generators for all 15 syllabus topics."""

from __future__ import annotations

import math
import random
from typing import Any

import sympy as sp


def generate_random_question(topic_code: str, difficulty: str = "Exam-style") -> dict[str, Any]:
    """Generate a fresh, mathematically verified A-Level practice question for any topic code."""
    generators = {
        "PURE-PROOF": _gen_proof,
        "PURE-QUAD": _gen_quadratic,
        "PURE-COORD": _gen_coord,
        "PURE-SEQ": _gen_series,
        "PURE-TRIG": _gen_trig,
        "PURE-EXPLOG": _gen_explog,
        "PURE-CALC": _gen_calculus,
        "PURE-NUM": _gen_numerical,
        "PURE-VEC": _gen_vectors,
        "STAT-DATA": _gen_stat_data,
        "STAT-DIST": _gen_statistics,
        "STAT-HYP": _gen_hypothesis,
        "MECH-KINE": _gen_kinematics,
        "MECH-FORCE": _gen_forces,
        "MECH-MOM": _gen_moments,
    }
    fn = generators.get(topic_code, _gen_quadratic)
    return fn(difficulty)


def _gen_proof(difficulty: str) -> dict[str, Any]:
    if difficulty == "Challenge" and random.random() < 0.5:
        # Partial fractions: (p*x + q) / ((x - a)(x + b)) = A/(x - a) + B/(x + b) -> find A + B
        a = random.choice([1, 2, 3])
        b = random.choice([1, 2, 4])
        A = random.choice([2, 3, 4, 5])
        B = random.choice([-3, -2, 2, 3, 4])
        p = A + B
        q = A * b - B * a
        q_str = f"+ {q}" if q >= 0 else f"- {abs(q)}"
        return {
            "id": None,
            "topic_code": "PURE-PROOF",
            "difficulty": difficulty,
            "question_type": "numeric",
            "prompt_latex": (
                rf"\text{{Given }} \frac{{{p}x {q_str}}}{{(x - {a})(x + {b})}} \equiv "
                rf"\frac{{A}}{{x - {a}}} + \frac{{B}}{{x + {b}}}, \text{{ find }} A + B."
            ),
            "correct_expr": str(p),
            "answer_format_hint": "Enter an integer",
            "hints": [
                f"Multiply through: {p}x {q_str} ≡ A(x + {b}) + B(x - {a}).",
                "Compare the coefficient of x on both sides (or substitute x = a and x = -b).",
            ],
            "solution_latex": rf"A = {A}, \; B = {B} \implies A + B = {p}.",
            "marks": 3,
            "is_generated": True,
        }

    # Factor theorem: f(x) = x^3 + b x^2 + k x + d has factor (x - r) -> solve for k
    r = random.choice([2, 3, -2, -1])
    b = random.choice([-4, -2, 1, 2, 3])
    k = random.choice([-5, -3, -1, 2, 4, 6])
    d = -(r**3 + b * r**2 + k * r)
    sign_r = f"- {r}" if r > 0 else f"+ {abs(r)}"
    b_str = f"+ {b}x^2" if b > 0 else f"- {abs(b)}x^2"
    d_str = f"+ {d}" if d >= 0 else f"- {abs(d)}"
    return {
        "id": None,
        "topic_code": "PURE-PROOF",
        "difficulty": difficulty,
        "question_type": "numeric",
        "prompt_latex": (
            rf"\text{{Given }} f(x) = x^3 {b_str} + kx {d_str} \text{{ has factor }} (x {sign_r}), "
            rf"\text{{ find the value of }} k."
        ),
        "correct_expr": str(k),
        "answer_format_hint": "Enter an integer",
        "hints": [
            f"By the Factor Theorem, f({r}) = 0.",
            f"Substitute x = {r} and solve the linear equation for k.",
        ],
        "solution_latex": rf"f({r}) = ({r})^3 + ({b})({r})^2 + ({r})k + ({d}) = 0 \implies k = {k}.",
        "marks": 2,
        "is_generated": True,
    }


def _gen_quadratic(difficulty: str) -> dict[str, Any]:
    x = sp.Symbol("x")
    if difficulty == "Easy":
        a = random.choice([1, 2, 3])
        b = random.choice([-7, -5, -3, 3, 5, 7])
        c = random.choice([-4, -2, -1, 1, 2, 4])
        disc = b**2 - 4 * a * c
        poly = sp.latex(a * x**2 + b * x + c)
        return {
            "id": None,
            "topic_code": "PURE-QUAD",
            "difficulty": difficulty,
            "question_type": "numeric",
            "prompt_latex": rf"\text{{Find the discriminant }} b^2 - 4ac \text{{ of }} {poly} = 0.",
            "correct_expr": str(disc),
            "answer_format_hint": "Enter an integer",
            "hints": [f"Identify a = {a}, b = {b}, c = {c}.", f"Compute ({b})^2 - 4({a})({c})."],
            "solution_latex": rf"\Delta = ({b})^2 - 4({a})({c}) = {disc}.",
            "marks": 2,
            "is_generated": True,
        }

    a = 1 if difficulty == "Exam-style" else random.choice([2, 3])
    p = random.choice([-5, -4, -3, -2, 2, 3, 4, 5])
    q = random.choice([-9, -6, -4, -1, 2, 5, 7])
    expanded = sp.expand(a * (x + p) ** 2 + q)
    completed = a * (x + p) ** 2 + q
    return {
        "id": None,
        "topic_code": "PURE-QUAD",
        "difficulty": difficulty,
        "question_type": "symbolic",
        "prompt_latex": (
            rf"\text{{Express }} {sp.latex(expanded)} \text{{ in completed square form }} "
            rf"{'' if a == 1 else str(a)}(x + p)^2 + q."
        ),
        "correct_expr": str(completed),
        "answer_format_hint": "Enter an expression in x, e.g. 2(x - 3)^2 + 5",
        "hints": [
            f"Factor out {a} from the x² and x terms." if a != 1 else "Halve the coefficient of x.",
            f"Expand (x {'+' if p > 0 else '-'} {abs(p)})^2 and adjust the constant term.",
        ],
        "solution_latex": rf"{sp.latex(expanded)} = {sp.latex(completed)}.",
        "marks": 3,
        "is_generated": True,
    }


def _gen_coord(difficulty: str) -> dict[str, Any]:
    if difficulty == "Easy":
        p, q = random.choice([(2, 3), (3, 4), (4, 5), (2, 5), (3, 5)])
        sign = random.choice([1, -1])
        m = sp.Rational(sign * p, q)
        m_perp = -1 / m
        return {
            "id": None,
            "topic_code": "PURE-COORD",
            "difficulty": difficulty,
            "question_type": "numeric",
            "prompt_latex": rf"\text{{A line has gradient }} {sp.latex(m)}. \text{{ Find the gradient of a perpendicular line.}}",
            "correct_expr": str(m_perp),
            "answer_format_hint": "Enter exact fraction or decimal",
            "hints": ["Perpendicular gradients satisfy m1 * m2 = -1.", "Take the negative reciprocal."],
            "solution_latex": rf"m_{{\perp}} = -\frac{{1}}{{{sp.latex(m)}}} = {sp.latex(m_perp)}.",
            "marks": 1,
            "is_generated": True,
        }

    # Circle radius from expanded equation
    a = random.choice([-5, -3, -2, 2, 3, 4])
    b = random.choice([-4, -2, 1, 3, 5])
    r = random.choice([3, 4, 5, 6, 7])
    const = a**2 + b**2 - r**2
    x, y = sp.symbols("x y")
    lhs = sp.expand((x - a) ** 2 + (y - b) ** 2 - r**2)
    return {
        "id": None,
        "topic_code": "PURE-COORD",
        "difficulty": difficulty,
        "question_type": "numeric",
        "prompt_latex": rf"\text{{Find the radius of the circle }} {sp.latex(lhs)} = 0.",
        "correct_expr": str(r),
        "answer_format_hint": "Enter a positive integer",
        "hints": [
            "Complete the square for both x and y.",
            f"Rearrange into (x - {a})^2 + (y - {b})^2 = r^2 (constant on LHS is {const}).",
        ],
        "solution_latex": rf"(x - ({a}))^2 + (y - ({b}))^2 = {r**2} \implies r = {r}.",
        "marks": 3,
        "is_generated": True,
    }


def _gen_series(difficulty: str) -> dict[str, Any]:
    if difficulty == "Easy":
        a = random.choice([2, 4, 5, 7, 10])
        d = random.choice([2, 3, 4, 5, -2])
        n = random.choice([10, 12, 15, 20])
        un = a + (n - 1) * d
        return {
            "id": None,
            "topic_code": "PURE-SEQ",
            "difficulty": difficulty,
            "question_type": "numeric",
            "prompt_latex": rf"\text{{An arithmetic sequence has }} a = {a}, \; d = {d}. \text{{ Find }} u_{{{n}}}.",
            "correct_expr": str(un),
            "answer_format_hint": "Enter an integer",
            "hints": ["Use u_n = a + (n - 1)d.", f"Compute {a} + ({n - 1})({d})."],
            "solution_latex": rf"u_{{{n}}} = {a} + ({n - 1})({d}) = {un}.",
            "marks": 2,
            "is_generated": True,
        }

    if difficulty == "Challenge" and random.random() < 0.5:
        # Binomial expansion coefficient of x^2 in (1 + k x)^n
        n_pow = random.choice([4, 5, 6, 7])
        k_val = random.choice([-3, -2, 2, 3, 4])
        coeff = math.comb(n_pow, 2) * (k_val**2)
        sign_k = f"+ {k_val}x" if k_val > 0 else f"- {abs(k_val)}x"
        return {
            "id": None,
            "topic_code": "PURE-SEQ",
            "difficulty": difficulty,
            "question_type": "numeric",
            "prompt_latex": rf"\text{{Find the coefficient of }} x^2 \text{{ in the binomial expansion of }} (1 {sign_k})^{{{n_pow}}}.",
            "correct_expr": str(coeff),
            "answer_format_hint": "Enter an integer",
            "hints": [
                f"The x² term is C({n_pow}, 2) * ({k_val}x)^2.",
                f"C({n_pow}, 2) = {math.comb(n_pow, 2)} and ({k_val})^2 = {k_val**2}.",
            ],
            "solution_latex": rf"\binom{{{n_pow}}}{{2}}({k_val})^2 = {math.comb(n_pow, 2)} \times {k_val**2} = {coeff}.",
            "marks": 3,
            "is_generated": True,
        }

    # Geometric sum to infinity
    r_num, r_den = random.choice([(1, 2), (1, 3), (1, 4), (2, 5), (3, 5)])
    r = sp.Rational(r_num, r_den)
    a = random.choice([6, 12, 15, 20, 24])
    s_inf = sp.simplify(a / (1 - r))
    return {
        "id": None,
        "topic_code": "PURE-SEQ",
        "difficulty": difficulty,
        "question_type": "numeric",
        "prompt_latex": (
            rf"\text{{A geometric series has first term }} a = {a} \text{{ and common ratio }} r = {sp.latex(r)}. "
            rf"\text{{ Find the sum to infinity }} S_{{\infty}}."
        ),
        "correct_expr": str(s_inf),
        "answer_format_hint": "Enter exact fraction or number",
        "hints": ["Since |r| < 1, use S_inf = a / (1 - r).", f"Compute {a} / (1 - {r})."],
        "solution_latex": rf"S_{{\infty}} = \frac{{{a}}}{{1 - {sp.latex(r)}}} = {sp.latex(s_inf)}.",
        "marks": 2,
        "is_generated": True,
    }


def _gen_trig(difficulty: str) -> dict[str, Any]:
    if difficulty == "Easy":
        r = random.choice([4, 6, 8, 10, 12])
        theta = random.choice([0.5, 0.75, 1.0, 1.2, 1.5])
        area = round(0.5 * r**2 * theta, 4)
        return {
            "id": None,
            "topic_code": "PURE-TRIG",
            "difficulty": difficulty,
            "question_type": "numeric",
            "prompt_latex": rf"\text{{A sector has radius }} r = {r}\,\text{{cm and angle }} \theta = {theta}\,\text{{rad. Find its area in cm}}^2.",
            "correct_expr": f"{area:g}",
            "answer_format_hint": "Enter a number",
            "hints": ["Use A = 0.5 * r^2 * theta.", f"Compute 0.5 * {r**2} * {theta}."],
            "solution_latex": rf"A = \frac{{1}}{{2}}({r}^2)({theta}) = {area:g}\,\text{{cm}}^2.",
            "marks": 2,
            "is_generated": True,
        }

    # R sin(x + alpha) amplitude with Pythagorean triples
    a, b, R = random.choice([(3, 4, 5), (5, 12, 13), (6, 8, 10), (8, 15, 17)])
    return {
        "id": None,
        "topic_code": "PURE-TRIG",
        "difficulty": difficulty,
        "question_type": "numeric",
        "prompt_latex": (
            rf"\text{{Express }} {a}\sin x + {b}\cos x \text{{ in the form }} R\sin(x + \alpha) "
            rf"\text{{ with }} R > 0. \text{{ Find }} R."
        ),
        "correct_expr": str(R),
        "answer_format_hint": "Enter a positive integer",
        "hints": ["Use R = sqrt(a^2 + b^2).", f"Compute sqrt({a}^2 + {b}^2)."],
        "solution_latex": rf"R = \sqrt{{{a}^2 + {b}^2}} = \sqrt{{{R**2}}} = {R}.",
        "marks": 2,
        "is_generated": True,
    }


def _gen_explog(difficulty: str) -> dict[str, Any]:
    if difficulty == "Easy":
        base = random.choice([2, 3, 5])
        p1 = random.choice([3, 4, 5])
        p2 = random.choice([1, 2])
        ans = p1 - p2
        return {
            "id": None,
            "topic_code": "PURE-EXPLOG",
            "difficulty": difficulty,
            "question_type": "numeric",
            "prompt_latex": rf"\text{{Evaluate }} \log_{{{base}}}({base**p1}) - \log_{{{base}}}({base**p2}).",
            "correct_expr": str(ans),
            "answer_format_hint": "Enter an integer",
            "hints": ["Use log(A) - log(B) = log(A/B).", f"{base**p1} / {base**p2} = {base**ans}."],
            "solution_latex": rf"\log_{{{base}}}({base**ans}) = {ans}.",
            "marks": 2,
            "is_generated": True,
        }

    k = random.choice([2, 3, 4, 5])
    rhs = random.choice([5, 7, 10, 12, 20])
    exact_expr = f"ln({rhs})/{k}"
    approx = round(math.log(rhs) / k, 3)
    return {
        "id": None,
        "topic_code": "PURE-EXPLOG",
        "difficulty": difficulty,
        "question_type": "numeric",
        "prompt_latex": rf"\text{{Solve }} e^{{{k}x}} = {rhs} \text{{ for }} x \text{{ (exact using }} \ln \text{{ or to 3 s.f.).}}",
        "correct_expr": exact_expr,
        "answer_format_hint": f"Enter ln({rhs})/{k} or decimal to 3 s.f.",
        "hints": [f"Take ln of both sides: {k}x = ln({rhs}).", f"Divide by {k}."],
        "solution_latex": rf"{k}x = \ln({rhs}) \implies x = \frac{{\ln({rhs})}}{{{k}}} \approx {approx}.",
        "marks": 2,
        "is_generated": True,
    }


def _gen_calculus(difficulty: str) -> dict[str, Any]:
    x = sp.Symbol("x")
    c_sym = sp.Symbol("C")

    if difficulty == "Easy":
        a = random.choice([2, 3, 4, 5])
        b = random.choice([-6, -4, -2, 2, 4, 6])
        c = random.choice([-5, -3, 3, 7])
        expr = a * x**3 + b * x**2 + c * x + random.randint(-9, 9)
        deriv = sp.diff(expr, x)
        return {
            "id": None,
            "topic_code": "PURE-CALC",
            "difficulty": difficulty,
            "question_type": "symbolic",
            "prompt_latex": rf"\text{{Differentiate }} y = {sp.latex(expr)} \text{{ with respect to }} x.",
            "correct_expr": str(deriv),
            "answer_format_hint": "Enter an expression in x",
            "hints": ["Apply the power rule to each term.", "Constant terms differentiate to 0."],
            "solution_latex": rf"\frac{{dy}}{{dx}} = {sp.latex(deriv)}.",
            "marks": 2,
            "is_generated": True,
        }

    if difficulty == "Exam-style":
        a = random.choice([3, 6])
        b = random.choice([-4, -2, 2, 4])
        c = random.choice([1, 2, 3])
        low, high = 0, random.choice([2, 3])
        integrand = a * x**2 + b * x + c
        antideriv = sp.integrate(integrand, x)
        val = sp.integrate(integrand, (x, low, high))
        return {
            "id": None,
            "topic_code": "PURE-CALC",
            "difficulty": difficulty,
            "question_type": "numeric",
            "prompt_latex": rf"\text{{Evaluate }} \int_{{{low}}}^{{{high}}} \left({sp.latex(integrand)}\right)\,dx.",
            "correct_expr": str(val),
            "answer_format_hint": "Enter a number",
            "hints": [f"Antiderivative F(x) = {sp.latex(antideriv)}.", f"Compute F({high}) - F({low})."],
            "solution_latex": rf"\Big[{sp.latex(antideriv)}\Big]_{{{low}}}^{{{high}}} = {val}.",
            "marks": 3,
            "is_generated": True,
        }

    if difficulty == "Challenge" and random.random() < 0.5:
        # Chain rule differentiation of (a*x + b)^n
        a_c = random.choice([2, 3, 4, 5])
        b_c = random.choice([-4, -3, -1, 1, 2, 5])
        n_c = random.choice([3, 4, 5])
        expr_c = (a_c * x + b_c) ** n_c
        deriv_c = sp.diff(expr_c, x)
        return {
            "id": None,
            "topic_code": "PURE-CALC",
            "difficulty": difficulty,
            "question_type": "symbolic",
            "prompt_latex": rf"\text{{Use the chain rule to differentiate }} y = {sp.latex(expr_c)} \text{{ with respect to }} x.",
            "correct_expr": str(deriv_c),
            "answer_format_hint": "Enter an expression in x (factored or expanded)",
            "hints": [
                f"Let u = {a_c}x {'+' if b_c >= 0 else '-'} {abs(b_c)} so y = u^{n_c}.",
                f"Multiply n*u^(n-1) by du/dx = {a_c}.",
            ],
            "solution_latex": rf"\frac{{dy}}{{dx}} = {n_c * a_c}({sp.latex(a_c * x + b_c)})^{{{n_c - 1}}}.",
            "marks": 3,
            "is_generated": True,
        }

    a = random.choice([4, 8, 12])
    b = random.choice([-9, -6, 3, 6])
    c = random.choice([-5, -2, 2, 4])
    integrand = a * x**3 + b * x**2 + c
    antideriv = sp.integrate(integrand, x) + c_sym
    return {
        "id": None,
        "topic_code": "PURE-CALC",
        "difficulty": difficulty,
        "question_type": "integral",
        "prompt_latex": rf"\text{{Find }} \int \left({sp.latex(integrand)}\right)\,dx \text{{ (remember }} + C \text{{)}}.",
        "correct_expr": str(antideriv),
        "answer_format_hint": "Include + C in your answer",
        "hints": ["Increase each power by 1 and divide by the new power.", "Include + C."],
        "solution_latex": rf"\int \left({sp.latex(integrand)}\right)\,dx = {sp.latex(antideriv)}.",
        "marks": 3,
        "is_generated": True,
    }


def _gen_numerical(difficulty: str) -> dict[str, Any]:
    # One step of Newton-Raphson on f(x) = x^2 - N starting at x0
    x0 = random.choice([2, 3, 4])
    N = random.choice([x0**2 + 1, x0**2 + 2, x0**2 - 1])
    x1 = sp.Rational(x0) - sp.Rational(x0**2 - N, 2 * x0)
    return {
        "id": None,
        "topic_code": "PURE-NUM",
        "difficulty": difficulty,
        "question_type": "numeric",
        "prompt_latex": (
            rf"\text{{Apply one iteration of Newton-Raphson to }} f(x) = x^2 - {N} "
            rf"\text{{ starting from }} x_0 = {x0}. \text{{ Find }} x_1."
        ),
        "correct_expr": str(x1),
        "answer_format_hint": "Enter exact fraction or decimal",
        "hints": [
            f"f'(x) = 2x, so f({x0}) = {x0**2 - N} and f'({x0}) = {2*x0}.",
            "Use x_1 = x_0 - f(x_0)/f'(x_0).",
        ],
        "solution_latex": rf"x_1 = {x0} - \frac{{{x0**2 - N}}}{{{2*x0}}} = {sp.latex(x1)} \approx {float(x1):.4g}.",
        "marks": 3,
        "is_generated": True,
    }


def _gen_vectors(difficulty: str) -> dict[str, Any]:
    if difficulty == "Easy":
        a, b, mag = random.choice([(3, 4, 5), (5, -12, 13), (-6, 8, 10), (8, 15, 17)])
        return {
            "id": None,
            "topic_code": "PURE-VEC",
            "difficulty": difficulty,
            "question_type": "numeric",
            "prompt_latex": rf"\text{{Find the magnitude of }} \mathbf{{v}} = {a}\mathbf{{i}} {'+' if b >= 0 else '-'} {abs(b)}\mathbf{{j}}.",
            "correct_expr": str(mag),
            "answer_format_hint": "Enter a positive integer",
            "hints": [f"Compute sqrt(({a})^2 + ({b})^2).", f"sqrt({a**2 + b**2}) = {mag}."],
            "solution_latex": rf"|\mathbf{{v}}| = \sqrt{{({a})^2 + ({b})^2}} = {mag}.",
            "marks": 2,
            "is_generated": True,
        }

    # 3D Pythagorean quadruple
    a, b, c, mag = random.choice([(1, 2, 2, 3), (2, -3, 6, 7), (3, 4, 12, 13), (-2, 6, 9, 11)])
    return {
        "id": None,
        "topic_code": "PURE-VEC",
        "difficulty": difficulty,
        "question_type": "numeric",
        "prompt_latex": (
            rf"\text{{Find the magnitude of the 3D vector }} "
            rf"\mathbf{{a}} = {a}\mathbf{{i}} {'+' if b >= 0 else '-'} {abs(b)}\mathbf{{j}} {'+' if c >= 0 else '-'} {abs(c)}\mathbf{{k}}."
        ),
        "correct_expr": str(mag),
        "answer_format_hint": "Enter a positive integer",
        "hints": ["Use |a| = sqrt(x^2 + y^2 + z^2).", f"Compute sqrt({a**2} + {b**2} + {c**2})."],
        "solution_latex": rf"|\mathbf{{a}}| = \sqrt{{{a**2} + {b**2} + {c**2}}} = \sqrt{{{mag**2}}} = {mag}.",
        "marks": 2,
        "is_generated": True,
    }


def _gen_stat_data(difficulty: str) -> dict[str, Any]:
    a = random.choice([2, 4, 5, 10])
    b = random.choice([20, 50, 100])
    y_bar = random.choice([3, 4, 6, 8])
    x_bar = a * y_bar + b
    return {
        "id": None,
        "topic_code": "STAT-DATA",
        "difficulty": difficulty,
        "question_type": "numeric",
        "prompt_latex": (
            rf"\text{{Data }} x \text{{ is coded by }} y = \frac{{x - {b}}}{{{a}}}. "
            rf"\text{{ Given }} \bar{{y}} = {y_bar}, \text{{ find }} \bar{{x}}."
        ),
        "correct_expr": str(x_bar),
        "answer_format_hint": "Enter a number",
        "hints": [f"Rearrange to x = {a}y + {b}.", f"Substitute y_bar = {y_bar}."],
        "solution_latex": rf"\bar{{x}} = {a}({y_bar}) + {b} = {x_bar}.",
        "marks": 2,
        "is_generated": True,
    }


def _gen_statistics(difficulty: str) -> dict[str, Any]:
    if difficulty == "Easy":
        n = random.choice([10, 15, 20, 25, 40])
        p = random.choice([0.2, 0.25, 0.3, 0.4, 0.6])
        mean = round(n * p, 4)
        return {
            "id": None,
            "topic_code": "STAT-DIST",
            "difficulty": difficulty,
            "question_type": "numeric",
            "prompt_latex": rf"\text{{For }} X \sim B({n}, {p}), \text{{ find the expected value }} E(X).",
            "correct_expr": str(mean),
            "answer_format_hint": "Enter a number",
            "hints": ["For X ~ B(n, p), E(X) = np.", f"Multiply {n} × {p}."],
            "solution_latex": rf"E(X) = np = {n} \times {p} = {mean}.",
            "marks": 1,
            "is_generated": True,
        }

    mu = random.choice([40, 50, 60, 80, 100])
    sigma = random.choice([2, 4, 5, 8, 10])
    z = random.choice([-2, -1.5, -1, 1, 1.5, 2, 2.5])
    x_val = mu + z * sigma
    var = sigma**2
    return {
        "id": None,
        "topic_code": "STAT-DIST",
        "difficulty": difficulty,
        "question_type": "numeric",
        "prompt_latex": rf"\text{{Given }} X \sim N({mu}, {var}), \text{{ find the }} z\text{{-score when }} X = {x_val:g}.",
        "correct_expr": f"{z:g}",
        "answer_format_hint": "Enter a decimal or integer",
        "hints": [f"Variance σ² = {var}, so σ = {sigma}.", f"Compute ({x_val:g} - {mu}) / {sigma}."],
        "solution_latex": rf"\sigma = {sigma} \implies z = \frac{{{x_val:g} - {mu}}}{{{sigma}}} = {z:g}.",
        "marks": 2,
        "is_generated": True,
    }


def _gen_hypothesis(difficulty: str) -> dict[str, Any]:
    mu = random.choice([50, 60, 80, 100])
    sigma = random.choice([6, 8, 10, 12, 15])
    n = random.choice([9, 16, 25])
    se = sp.Rational(sigma, int(math.isqrt(n)))
    z = random.choice([1.5, 2, 2.5, -2])
    x_bar = float(mu + z * se)
    return {
        "id": None,
        "topic_code": "STAT-HYP",
        "difficulty": difficulty,
        "question_type": "numeric",
        "prompt_latex": (
            rf"\text{{Given }} X \sim N({mu}, {sigma}^2) \text{{ and sample size }} n = {n} "
            rf"\text{{ with sample mean }} \bar{{x}} = {x_bar:g}, \text{{ find the }} z\text{{-test statistic.}}"
        ),
        "correct_expr": f"{z:g}",
        "answer_format_hint": "Enter a decimal or integer",
        "hints": [
            f"Standard error is σ/√n = {sigma}/{int(math.isqrt(n))} = {float(se):g}.",
            f"Compute z = ({x_bar:g} - {mu}) / {float(se):g}.",
        ],
        "solution_latex": rf"\text{{SE}} = \frac{{{sigma}}}{{\sqrt{{{n}}}}} = {float(se):g} \implies z = \frac{{{x_bar:g} - {mu}}}{{{float(se):g}}} = {z:g}.",
        "marks": 3,
        "is_generated": True,
    }


def _gen_kinematics(difficulty: str) -> dict[str, Any]:
    if difficulty == "Easy":
        u = random.choice([0, 2, 4, 5, 8])
        a = random.choice([1.5, 2, 3, 4])
        t = random.choice([4, 5, 6, 8])
        v = u + a * t
        return {
            "id": None,
            "topic_code": "MECH-KINE",
            "difficulty": difficulty,
            "question_type": "numeric",
            "prompt_latex": (
                rf"\text{{A particle starts with }} u = {u}\,\text{{m s}}^{{-1}} "
                rf"\text{{ and accelerates at }} a = {a}\,\text{{m s}}^{{-2}} \text{{ for }} t = {t}\,\text{{s}}. "
                rf"\text{{ Find }} v \text{{ (in m s}}^{{-1}}\text{{)}}."
            ),
            "correct_expr": f"{v:g}",
            "answer_format_hint": "Enter number only",
            "hints": ["Use v = u + at.", f"Substitute u = {u}, a = {a}, t = {t}."],
            "solution_latex": rf"v = {u} + ({a})({t}) = {v:g}\,\text{{m s}}^{{-1}}.",
            "marks": 2,
            "is_generated": True,
        }

    u = random.choice([2, 4, 6, 10])
    a = random.choice([2, 4, -2])
    t = random.choice([3, 4, 5, 6])
    s = u * t + 0.5 * a * (t**2)
    return {
        "id": None,
        "topic_code": "MECH-KINE",
        "difficulty": difficulty,
        "question_type": "numeric",
        "prompt_latex": (
            rf"\text{{A body moves with }} u = {u}\,\text{{m s}}^{{-1}}, \; "
            rf"a = {a}\,\text{{m s}}^{{-2}} \text{{ for }} t = {t}\,\text{{s}}. "
            rf"\text{{ Find displacement }} s \text{{ in m.}}"
        ),
        "correct_expr": f"{s:g}",
        "answer_format_hint": "Enter number only",
        "hints": ["Use s = ut + ½at².", f"Substitute u = {u}, a = {a}, t = {t}."],
        "solution_latex": rf"s = ({u})({t}) + \frac{{1}}{{2}}({a})({t}^2) = {s:g}\,\text{{m}}.",
        "marks": 2,
        "is_generated": True,
    }


def _gen_forces(difficulty: str) -> dict[str, Any]:
    if difficulty == "Challenge" and random.random() < 0.5:
        # Rough inclined plane (3-4-5 triangle: sin=3/5, cos=4/5) -> acceleration down slope
        mu = random.choice([0.1, 0.2, 0.25, 0.3, 0.5])
        acc = round(9.8 * (0.6 - mu * 0.8), 3)
        return {
            "id": None,
            "topic_code": "MECH-FORCE",
            "difficulty": difficulty,
            "question_type": "numeric",
            "prompt_latex": (
                rf"\text{{A block slides down a rough plane inclined at }} \alpha \; "
                rf"\left(\sin\alpha = \frac{{3}}{{5}}, \; \cos\alpha = \frac{{4}}{{5}}\right) \text{{ with }} \mu = {mu}. "
                rf"\text{{ Taking }} g = 9.8, \text{{ find its acceleration down the slope in m s}}^{{-2}}."
            ),
            "correct_expr": f"{acc:g}",
            "answer_format_hint": "Enter a decimal (m s^-2)",
            "hints": [
                "R = mg cos(α) = 0.8mg and F_max = μR = 0.8μmg.",
                "mg sin(α) - μmg cos(α) = ma -> a = g(0.6 - 0.8μ).",
            ],
            "solution_latex": rf"a = 9.8(0.6 - 0.8 \times {mu}) = {acc:g}\,\text{{m s}}^{{-2}}.",
            "marks": 4,
            "is_generated": True,
        }

    m = random.choice([4, 5, 8, 10, 12])
    mu = random.choice([0.2, 0.25, 0.3, 0.4, 0.5])
    f_max = round(mu * m * 9.8, 3)
    return {
        "id": None,
        "topic_code": "MECH-FORCE",
        "difficulty": difficulty,
        "question_type": "numeric",
        "prompt_latex": (
            rf"\text{{A }} {m}\,\text{{kg box rests on a rough horizontal floor with }} \mu = {mu}. "
            rf"\text{{ Taking }} g = 9.8, \text{{ find the limiting friction force }} F_{{\max}} \text{{ in N.}}"
        ),
        "correct_expr": f"{f_max:g}",
        "answer_format_hint": "Enter a decimal (N)",
        "hints": [f"Normal reaction R = mg = {m} × 9.8 = {m * 9.8:g} N.", f"F_max = μR = {mu} × {m * 9.8:g}."],
        "solution_latex": rf"R = {m}(9.8) = {m*9.8:g}\,\text{{N}} \implies F_{{\max}} = {mu} \times {m*9.8:g} = {f_max:g}\,\text{{N}}.",
        "marks": 2,
        "is_generated": True,
    }


def _gen_moments(difficulty: str) -> dict[str, Any]:
    if difficulty == "Challenge" and random.random() < 0.5:
        # Tilting plank: uniform 6m plank (mass M_p) on supports at C(1m from A) & D(d_b from B) -> max mass at B before tilting about D
        m_plank = random.choice([20, 24, 30, 36, 40])
        overhang = random.choice([1, 2])  # D is at 6 - overhang from A; CoM at 3m -> lever arm from D is (3 - overhang)
        arm_com = 3 - overhang
        m_max = sp.Rational(m_plank * arm_com, overhang)
        return {
            "id": None,
            "topic_code": "MECH-MOM",
            "difficulty": difficulty,
            "question_type": "numeric",
            "prompt_latex": (
                rf"\text{{A uniform }} 6\,\text{{m plank of mass }} {m_plank}\,\text{{kg rests on supports at }} C \; (1\,\text{{m from }} A) "
                rf"\text{{ and }} D \; ({overhang}\,\text{{m from }} B). \text{{ Find the maximum mass (in kg) at }} B \text{{ before tilting about }} D."
            ),
            "correct_expr": str(m_max),
            "answer_format_hint": "Enter a number (kg)",
            "hints": [
                "On the point of tilting about D, R_C = 0.",
                f"Take moments about D: {m_plank}g({arm_com}) = Mg({overhang}).",
            ],
            "solution_latex": rf"{overhang}Mg = {m_plank}g({arm_com}) \implies M = {sp.latex(m_max)}\,\text{{kg}}.",
            "marks": 4,
            "is_generated": True,
        }

    L = random.choice([4, 6, 8])
    W_beam = random.choice([80, 100, 120, 160])
    W_load = random.choice([40, 60, 80])
    d_load = random.choice([1, 2, L - 1])
    # Moments about A: L * R_B = W_beam * (L/2) + W_load * d_load
    rb = round((W_beam * (L / 2) + W_load * d_load) / L, 3)
    return {
        "id": None,
        "topic_code": "MECH-MOM",
        "difficulty": difficulty,
        "question_type": "numeric",
        "prompt_latex": (
            rf"\text{{A uniform }} {L}\,\text{{m beam of weight }} {W_beam}\,\text{{N rests on supports at ends }} A \text{{ and }} B. "
            rf"\text{{ A }} {W_load}\,\text{{N weight sits }} {d_load}\,\text{{m from }} A. \text{{ Find }} R_B \text{{ in N.}}"
        ),
        "correct_expr": f"{rb:g}",
        "answer_format_hint": "Enter number only (N)",
        "hints": [
            f"Take moments about A: {L} R_B = {W_beam}({L/2:g}) + {W_load}({d_load}).",
            f"Divide total clockwise moment by {L}.",
        ],
        "solution_latex": rf"{L} R_B = {W_beam}({L/2:g}) + {W_load}({d_load}) \implies R_B = {rb:g}\,\text{{N}}.",
        "marks": 3,
        "is_generated": True,
    }
