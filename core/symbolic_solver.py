"""Deterministic SymPy & SciPy mathematical solver, step verifier, and Gemini tool functions.

Handles natural-language prompts, copy-pasted KaTeX/browser math (multi-line superscripts),
bare equations (e.g. 'x + 10 = 20'), calculus, quadratics, statistics, vectors, and SUVAT.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any

import scipy.stats as stats
import sympy as sp
from sympy.parsing.sympy_parser import parse_expr

from core.math_grader import SAFE_LOCALS, TRANSFORMATIONS, grade_answer, parse_math_input


@dataclass
class SymbolicAnalysis:
    matched: bool
    tool_badge: str = ""
    summary_for_llm: str = ""
    socratic_reply: str = ""
    worked_reply: str = ""


def normalize_pasted_math(raw: str) -> str:
    """Clean copy-pasted KaTeX / browser math into clean single-line math text.

    Fixes multi-line superscripts such as:
      'Write x \\n2\\n +8x+5 in completed square form (x+p) \\n2\\n +q.'
      -> 'Write x^2 +8x+5 in completed square form (x+p)^2 +q.'
    """
    text = raw.replace("\r\n", "\n")
    # Collapse KaTeX multi-line superscripts: base followed by newline + exponent digit(s) + newline/space
    text = re.sub(r"([a-zA-Z0-9)\]])[ \t]*\n+[ \t]*([+-]?\d+(?:/\d+)?)[ \t]*(?:\n+|$)", r"\1^\2 ", text)
    # Collapse remaining newlines into spaces
    text = re.sub(r"\s*\n+\s*", " ", text)
    # Normalize unicode math characters
    replacements = {
        "−": "-",
        "–": "-",
        "×": "*",
        "·": "*",
        "÷": "/",
        "²": "^2",
        "³": "^3",
        "⁴": "^4",
        "⁵": "^5",
        "½": "(1/2)",
        "¼": "(1/4)",
        "¾": "(3/4)",
        "≤": "<=",
        "≥": ">=",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    # Convert √(expr) or √number -> sqrt(...)
    text = re.sub(r"√\(([^)]+)\)", r"sqrt(\1)", text)
    text = re.sub(r"√(\d+)", r"sqrt(\1)", text)
    return re.sub(r"\s{2,}", " ", text).strip()


def _parse_expr_any(raw: str) -> sp.Expr | None:
    cleaned = normalize_pasted_math(raw).strip().rstrip("?.!,;:")
    if not cleaned:
        return None
    try:
        return parse_expr(cleaned, local_dict=SAFE_LOCALS, transformations=TRANSFORMATIONS)
    except Exception:
        return None


# ==============================================================================
# 1. Callable Tools Exposed Directly to Gemini Automatic Function Calling
# ==============================================================================


def sympy_compute(
    operation: str,
    expression: str,
    variable: str = "x",
    lower_limit: str = "",
    upper_limit: str = "",
    point: str = "",
) -> str:
    """Perform exact symbolic mathematics using SymPy.

    Args:
        operation: One of 'differentiate', 'second_derivative', 'integrate',
            'definite_integral', 'solve', 'complete_square', 'tangent', 'normal',
            'stationary_points', 'factor', 'expand', 'partial_fractions',
            'simplify', or 'evaluate'.
        expression: Mathematical expression or equation (e.g. '2*x^2 - 12*x + 11' or 'x + 10 = 20').
        variable: Symbol name, defaults to 'x'.
        lower_limit: Lower bound for 'definite_integral'.
        upper_limit: Upper bound for 'definite_integral'.
        point: Point value for 'tangent', 'normal', or 'evaluate'.
    """
    var = SAFE_LOCALS.get(variable, sp.Symbol(variable))
    op = operation.strip().lower()
    expression = normalize_pasted_math(expression)

    try:
        if "=" in expression and op == "solve":
            lhs_s, rhs_s = expression.split("=", 1)
            lhs = _parse_expr_any(lhs_s)
            rhs = _parse_expr_any(rhs_s)
            if lhs is None or rhs is None:
                return "Error: Could not parse equation sides."
            sols = sp.solve(sp.Eq(lhs, rhs), var)
            return f"Exact solutions for {variable}: {[str(s) for s in sols]} | LaTeX: {[sp.latex(s) for s in sols]}"

        expr_clean = re.sub(r"^(?:y|f\(x\))\s*=\s*", "", expression.strip(), flags=re.IGNORECASE)
        expr = _parse_expr_any(expr_clean)
        if expr is None:
            return f"Error: Could not parse expression '{expression}'."

        if op == "differentiate":
            res = sp.diff(expr, var)
            return f"Derivative: {res} | Factored: {sp.factor(res)} | LaTeX: {sp.latex(res)}"
        if op == "second_derivative":
            res = sp.diff(expr, var, 2)
            return f"Second derivative: {res} | LaTeX: {sp.latex(res)}"
        if op == "integrate":
            res = sp.integrate(expr, var)
            return f"Indefinite integral: {res} + C | LaTeX: {sp.latex(res)} + C"
        if op == "definite_integral":
            lo = _parse_expr_any(lower_limit)
            hi = _parse_expr_any(upper_limit)
            if lo is None or hi is None:
                return "Error: Valid lower_limit and upper_limit required."
            anti = sp.integrate(expr, var)
            val = sp.integrate(expr, (var, lo, hi))
            return (
                f"Antiderivative F({variable}) = {anti} | "
                f"Exact value = {val} (approx {float(val.evalf()):.6g}) | LaTeX: {sp.latex(val)}"
            )
        if op == "solve":
            sols = sp.solve(expr, var)
            return f"Exact roots for {variable}: {[str(s) for s in sols]} | LaTeX: {[sp.latex(s) for s in sols]}"
        if op == "complete_square":
            poly = sp.Poly(sp.expand(expr), var)
            if poly.degree() != 2:
                return "Error: Expression is not quadratic."
            a, b, c = poly.all_coeffs()
            p = sp.Rational(b, 2 * a) if a.is_rational and b.is_rational else b / (2 * a)
            q = sp.simplify(c - a * p**2)
            disc = sp.simplify(b**2 - 4 * a * c)
            cs_form = a * (var + p) ** 2 + q
            nature = "Minimum" if float(a.evalf()) > 0 else "Maximum"
            return (
                f"Completed square: {cs_form} | LaTeX: {sp.latex(cs_form)} | "
                f"{nature} turning point: ({-p}, {q}) | Discriminant: {disc}"
            )
        if op in ("tangent", "normal"):
            x0 = _parse_expr_any(point)
            if x0 is None:
                return "Error: Valid point required."
            y0 = sp.simplify(expr.subs(var, x0))
            deriv = sp.diff(expr, var)
            m_tan = sp.simplify(deriv.subs(var, x0))
            if op == "tangent":
                line = sp.simplify(m_tan * (var - x0) + y0)
                return f"Point: ({x0}, {y0}) | dy/dx = {deriv} | Gradient m = {m_tan} | Tangent: y = {line} (LaTeX: y = {sp.latex(line)})"
            if m_tan == 0:
                return f"Point: ({x0}, {y0}) | Tangent is horizontal (m=0), so Normal is vertical line x = {x0}."
            m_norm = sp.simplify(-1 / m_tan)
            line = sp.simplify(m_norm * (var - x0) + y0)
            return f"Point: ({x0}, {y0}) | Tangent m = {m_tan} | Normal m = {m_norm} | Normal: y = {line} (LaTeX: y = {sp.latex(line)})"
        if op == "stationary_points":
            d1 = sp.diff(expr, var)
            d2 = sp.diff(expr, var, 2)
            crit = sp.solve(d1, var)
            details = []
            for cx in crit:
                if not cx.is_real:
                    continue
                cy = sp.simplify(expr.subs(var, cx))
                sec = sp.simplify(d2.subs(var, cx))
                sec_val = float(sec.evalf())
                kind = "Local Minimum" if sec_val > 0 else ("Local Maximum" if sec_val < 0 else "Further check needed (f''=0)")
                details.append(f"({cx}, {cy}): f''={sec} -> {kind}")
            return f"f'({variable}) = {d1} | f''({variable}) = {d2} | Stationary points: {details}"
        if op == "factor":
            res = sp.factor(expr)
            return f"Factored: {res} | LaTeX: {sp.latex(res)}"
        if op == "expand":
            res = sp.expand(expr)
            return f"Expanded: {res} | LaTeX: {sp.latex(res)}"
        if op == "partial_fractions":
            res = sp.apart(expr, var)
            return f"Partial fractions: {res} | LaTeX: {sp.latex(res)}"
        if op == "evaluate":
            x0 = _parse_expr_any(point)
            if x0 is None:
                return "Error: Valid point required."
            val = sp.simplify(expr.subs(var, x0))
            return f"Value at {variable}={x0}: {val} (approx {float(val.evalf()):.6g})"
        res = sp.simplify(expr)
        return f"Simplified: {res} | LaTeX: {sp.latex(res)}"
    except Exception as exc:
        return f"SymPy error ({type(exc).__name__}): {exc}"


def stats_probability(
    distribution: str,
    param1: float,
    param2: float,
    relation: str,
    x_val: float,
    x_upper: float = 0.0,
) -> str:
    """Compute exact A-Level Statistics probabilities using SciPy."""
    dist = distribution.strip().lower()
    rel = relation.strip().lower()

    try:
        if dist == "normal":
            mu, sigma = float(param1), float(param2)
            if sigma <= 0:
                return "Error: Standard deviation sigma must be > 0."
            z1 = (x_val - mu) / sigma
            if rel in ("<", "<="):
                prob = float(stats.norm.cdf(x_val, loc=mu, scale=sigma))
                return f"Normal N({mu}, {sigma}^2): z = {z1:.4f}, P(X < {x_val}) = {prob:.5f} ({prob:.3g} to 3 s.f.)"
            if rel in (">", ">="):
                prob = float(1.0 - stats.norm.cdf(x_val, loc=mu, scale=sigma))
                return f"Normal N({mu}, {sigma}^2): z = {z1:.4f}, P(X > {x_val}) = {prob:.5f} ({prob:.3g} to 3 s.f.)"
            if rel == "between":
                z2 = (x_upper - mu) / sigma
                prob = float(stats.norm.cdf(x_upper, loc=mu, scale=sigma) - stats.norm.cdf(x_val, loc=mu, scale=sigma))
                return f"Normal N({mu}, {sigma}^2): z1={z1:.4f}, z2={z2:.4f}, P({x_val} < X < {x_upper}) = {prob:.5f} ({prob:.3g} to 3 s.f.)"
            return "For continuous Normal distribution, P(X = x) = 0; use '<', '>', or 'between'."

        if dist == "binomial":
            n = int(round(param1))
            p = float(param2)
            if n < 1 or not (0.0 <= p <= 1.0):
                return "Error: Require integer n >= 1 and 0 <= p <= 1."
            k = int(round(x_val))
            mean = n * p
            var = n * p * (1.0 - p)
            if rel == "=":
                prob = float(stats.binom.pmf(k, n, p))
            elif rel == "<=":
                prob = float(stats.binom.cdf(k, n, p))
            elif rel == "<":
                prob = float(stats.binom.cdf(k - 1, n, p))
            elif rel == ">=":
                prob = float(1.0 - stats.binom.cdf(k - 1, n, p))
            elif rel == ">":
                prob = float(1.0 - stats.binom.cdf(k, n, p))
            elif rel == "between":
                k_hi = int(round(x_upper))
                prob = float(stats.binom.cdf(k_hi, n, p) - stats.binom.cdf(k - 1, n, p))
            else:
                return f"Unsupported relation '{relation}'."
            return f"Binomial B({n}, {p}): E(X)={mean:.4g}, Var(X)={var:.4g}, Probability = {prob:.5f} ({prob:.3g} to 3 s.f.)"
        return f"Unsupported distribution '{distribution}'."
    except Exception as exc:
        return f"SciPy stats error: {exc}"


def suvat_solve(s: str = "", u: str = "", v: str = "", a: str = "", t: str = "") -> str:
    """Solve constant-acceleration SUVAT kinematics given any 3 known numerical values."""
    vals: dict[str, float] = {}
    for k, raw in [("s", s), ("u", u), ("v", v), ("a", a), ("t", t)]:
        if raw is not None and str(raw).strip() != "":
            try:
                vals[k] = float(raw)
            except ValueError:
                return f"Invalid numeric value for {k}: {raw}"

    if len(vals) < 3:
        return "Need at least 3 known SUVAT variables among s, u, v, a, t."

    s_sym, u_sym, v_sym, a_sym, t_sym = sp.symbols("s u v a t", real=True)
    sym_map = {"s": s_sym, "u": u_sym, "v": v_sym, "a": a_sym, "t": t_sym}
    eqs = [
        sp.Eq(v_sym, u_sym + a_sym * t_sym),
        sp.Eq(s_sym, u_sym * t_sym + sp.Rational(1, 2) * a_sym * t_sym**2),
    ]
    subs = {sym_map[k]: sp.nsimplify(val, rational=True) for k, val in vals.items()}
    sols = sp.solve([eq.subs(subs) for eq in eqs], [sym_map[k] for k in sym_map if k not in vals], dict=True)
    if not sols:
        return "No real physical SUVAT solution found for those inputs."
    formatted = []
    for sol in sols:
        if t_sym in sol and float(sol[t_sym].evalf()) < 0 and len(sols) > 1:
            continue
        formatted.append({str(k): round(float(val.evalf()), 4) for k, val in sol.items()})
    return f"Known: {vals} | Solved SUVAT values: {formatted}"


def verify_student_step(student_expr: str, expected_expr: str, question_type: str = "symbolic") -> str:
    """Verify whether a student's expression/answer matches the expected answer and diagnose common A-Level errors."""
    student_expr = normalize_pasted_math(student_expr)
    res = grade_answer(student_expr, expected_expr, question_type)
    if res.is_correct:
        return f"CORRECT: Student answer '{student_expr}' is mathematically equivalent to '{expected_expr}'."

    s_parsed, s_err = parse_math_input(student_expr)
    e_parsed, e_err = parse_math_input(expected_expr)
    if s_err or e_err or s_parsed is None or e_parsed is None:
        return f"INCORRECT: {res.feedback}"

    x = SAFE_LOCALS["x"]
    diagnostics = [f"INCORRECT ({res.feedback})"]
    try:
        if sp.simplify(s_parsed + e_parsed) == 0:
            diagnostics.append("Diagnosis: Exact SIGN ERROR (student's answer is -1 times the correct expression).")
        diff = sp.simplify(s_parsed - e_parsed)
        if diff.is_number and diff != 0:
            diagnostics.append(f"Diagnosis: Constant term error — off by constant {diff} (variable terms are right!).")
        if sp.simplify(sp.diff(s_parsed, x) - e_parsed) == 0:
            diagnostics.append("Diagnosis: Student INTEGRATED instead of differentiating (or forgot to differentiate).")
        if sp.simplify(s_parsed - sp.diff(e_parsed, x)) == 0 and question_type == "integral":
            diagnostics.append("Diagnosis: Student DIFFERENTIATED instead of integrating.")
    except Exception:
        pass
    return " | ".join(diagnostics)


GEMINI_MATH_TOOLS = [sympy_compute, stats_probability, suvat_solve, verify_student_step]


# ==============================================================================
# 2. Natural-Language & Copy-Pasted Math Analyzer + Step-by-Step Solver
# ==============================================================================


def _build_complete_square_analysis(expr: sp.Expr) -> SymbolicAnalysis | None:
    x = SAFE_LOCALS["x"]
    try:
        poly = sp.Poly(sp.expand(expr), x)
        if poly.degree() != 2:
            return None
        a, b, c = poly.all_coeffs()
        p = sp.simplify(b / (2 * a))
        q = sp.simplify(c - a * p**2)
        disc = sp.simplify(b**2 - 4 * a * c)
        cs_expr = a * (x + p) ** 2 + q
        nature = "Minimum" if float(a.evalf()) > 0 else "Maximum"
        summary = sympy_compute("complete_square", str(expr))

        step1 = (
            f"1. Factor out $a = {sp.latex(a)}$ from the first two terms: "
            f"$${sp.latex(a)}\\left(x^2 {'+' if float((b/a).evalf()) >= 0 else '-'} {sp.latex(abs(b/a))}x\\right) {'+' if float(c.evalf()) >= 0 else '-'} {sp.latex(abs(c))}$$\n"
            if a != 1
            else f"1. Coefficient of $x^2$ is $1$, and coefficient of $x$ is ${sp.latex(b)}$.\n"
        )
        worked = (
            f"**Worked Solution — Completing the Square for $${sp.latex(sp.expand(expr))}$$:**\n\n"
            f"{step1}"
            f"2. Halve the $x$-coefficient inside the bracket to get ${sp.latex(p)}$, giving $\\left(x {'+' if float(p.evalf()) >= 0 else '-'} {sp.latex(abs(p))}\\right)^2 - {sp.latex(p**2)}$.\n"
            f"3. Substitute back and combine constants:\n"
            f"$$\\mathbf{{{sp.latex(sp.expand(expr))} = {sp.latex(cs_expr)}}}$$\n"
            f"- **{nature} Turning Point:** $\\left({sp.latex(-p)}, \\; {sp.latex(q)}\\right)$\n"
            f"- **Discriminant:** $\\Delta = b^2 - 4ac = ({sp.latex(b)})^2 - 4({sp.latex(a)})({sp.latex(c)}) = {sp.latex(disc)}$"
        )
        socratic = (
            f"Let's complete the square for $${sp.latex(sp.expand(expr))}$$:\n\n"
            f"{step1}"
            f"2. Halve the $x$-coefficient inside the bracket to form $\\left(x {'+' if float(p.evalf()) >= 0 else '-'} {sp.latex(abs(p))}\\right)^2$, then subtract ${sp.latex(p**2)}$ (multiplied by ${sp.latex(a)}$) and add ${sp.latex(c)}$.\n\n"
            f"*(Switch Response Style to **Full Worked Solution** anytime to see the final form $${sp.latex(cs_expr)}$$.)*"
        )
        return SymbolicAnalysis(True, "SymPy Quadratic Solver", summary, socratic, worked)
    except Exception:
        return None


def _build_equation_analysis(lhs: sp.Expr, rhs: sp.Expr) -> SymbolicAnalysis | None:
    free = sorted(lhs.free_symbols.union(rhs.free_symbols), key=lambda s: s.name)
    if not free:
        return None
    var = SAFE_LOCALS["x"] if SAFE_LOCALS["x"] in free else free[0]
    try:
        rearranged = sp.simplify(lhs - rhs)
        factored = sp.factor(rearranged)
        sols = sp.solve(sp.Eq(lhs, rhs), var)
        summary = sympy_compute("solve", f"{lhs} = {rhs}", variable=str(var))
        sol_tex = ", \\quad ".join(f"{sp.latex(var)} = {sp.latex(s)}" for s in sols) or "\\text{No symbolic/real solutions}"

        steps = [f"1. **Given equation:** $${sp.latex(lhs)} = {sp.latex(rhs)}$$"]
        if rearranged != lhs:
            steps.append(f"2. **Rearrange terms:** $${sp.latex(rearranged)} = 0$$")
        if factored != rearranged and sp.Poly(rearranged, var).degree() >= 2 if rearranged.is_polynomial(var) else False:
            steps.append(f"3. **Factorise:** $${sp.latex(factored)} = 0$$")
        steps.append(f"**Final Solution:**\n$$\\mathbf{{{sol_tex}}}$$")
        worked = "**Worked Solution — Equation Solver:**\n\n" + "\n\n".join(steps)

        socratic = (
            f"Let's solve $${sp.latex(lhs)} = {sp.latex(rhs)}$$ for ${sp.latex(var)}$:\n\n"
            f"1. Rearrange so all terms are on one side (or isolate ${sp.latex(var)}$): $${sp.latex(rearranged)} = 0$$\n"
            f"2. Solve for ${sp.latex(var)}$ — what value(s) do you get?"
        )
        return SymbolicAnalysis(True, "SymPy Equation Solver", summary, socratic, worked)
    except Exception:
        return None


def analyze_math_query(
    user_message: str,
    question_context: dict[str, Any] | None = None,
) -> SymbolicAnalysis:
    """Detect mathematical structure in user_message (including pasted math & bare equations) and solve."""
    text = normalize_pasted_math(user_message)
    lower = text.lower()

    # 1. Explicit student answer check ("my answer is ...", "is it ...", "check ...") when Practice context active
    if question_context and question_context.get("correct_expr"):
        cand_match = re.search(
            r"^(?:is\s+it|my\s+answer\s+is|i\s+got|check\s+my\s+answer:?)\s+([^?.!]+)",
            text,
            flags=re.IGNORECASE,
        )
        if cand_match:
            candidate = cand_match.group(1).strip()
            expected = question_context["correct_expr"]
            qtype = question_context.get("question_type", "symbolic")
            diag = verify_student_step(candidate, expected, qtype)
            res = grade_answer(candidate, expected, qtype)
            if res.is_correct:
                msg = f"✅ **Verified Correct!** Your answer $${res.parsed_latex or candidate}$$ matches the mark scheme."
                return SymbolicAnalysis(True, "SymPy Step Verifier", diag, msg, msg)
            sol_tex = question_context.get("solution_latex", "")
            socratic = f"🔍 **Checked your answer (`{candidate}`):**\n\n- {diag}"
            worked = socratic + (f"\n\n**Full Worked Solution:**\n$${sol_tex}$$" if sol_tex else "")
            return SymbolicAnalysis(True, "SymPy Error Diagnostics", diag, socratic, worked)

    # 2. Completing the Square / Completed Square Form / Turning Point / Discriminant
    # Handles: "Write x^2 + 8x + 5 in completed square form (x+p)^2 + q."
    # and "Express f(x) = 2x^2 - 12x + 11 in the form a(x+p)^2 + q"
    cs_phrased = re.search(
        r"(?:write|express|put)\s+(?:f\(x\)\s*=\s*|y\s*=\s*)?(.+?)\s+in\s+(?:the\s+)?(?:completed\s+square\s+form|form\s+[a-z0-9()*+\-\s^]+)",
        text,
        flags=re.IGNORECASE,
    )
    cs_direct = re.search(
        r"(?:complete\s+the\s+square|completed\s+square|turning\s+point|vertex|discriminant)\s+(?:for\s+|of\s+)?(?:y\s*=\s*|f\(x\)\s*=\s*)?(.+)",
        text,
        flags=re.IGNORECASE,
    )
    if cs_phrased or cs_direct:
        raw_q = (cs_phrased.group(1) if cs_phrased else cs_direct.group(1)).strip()
        # Strip trailing "= 0" or "and state/find..." clauses
        raw_q = re.split(r"\s+(?:and\s+(?:state|find|hence)|in\s+(?:the\s+)?form)\b", raw_q, flags=re.IGNORECASE)[0]
        raw_q = re.sub(r"\s*=\s*0\s*$", "", raw_q.strip())
        expr = _parse_expr_any(raw_q)
        if expr is not None:
            cs_res = _build_complete_square_analysis(expr)
            if cs_res is not None:
                return cs_res

    # 3. Tangent or Normal line at x = a, OR Gradient at x = a
    tan_match = re.search(
        r"(tangent|normal|gradient)\s+(?:line\s+)?(?:to\s+|of\s+)?(?:the\s+curve\s+)?(?:y\s*=\s*|f\(x\)\s*=\s*)?(.+?)\s+at\s+(?:the\s+point\s+where\s+)?x\s*=\s*([-+]?\d+(?:\.\d+)?(?:/\d+)?)",
        text,
        flags=re.IGNORECASE,
    )
    if tan_match:
        kind = tan_match.group(1).lower()
        expr = _parse_expr_any(tan_match.group(2))
        x0 = _parse_expr_any(tan_match.group(3))
        if expr is not None and x0 is not None:
            x = SAFE_LOCALS["x"]
            y0 = sp.simplify(expr.subs(x, x0))
            deriv = sp.diff(expr, x)
            m_tan = sp.simplify(deriv.subs(x, x0))
            if kind == "gradient":
                worked = (
                    f"**Worked Solution — Gradient at $x = {sp.latex(x0)}$:**\n\n"
                    f"1. Differentiate $y = {sp.latex(expr)}$:\n$$\\frac{{dy}}{{dx}} = {sp.latex(deriv)}$$\n"
                    f"2. Substitute $x = {sp.latex(x0)}$:\n$$\\mathbf{{\\frac{{dy}}{{dx}}\\Big|_{{x={sp.latex(x0)}}} = {sp.latex(m_tan)}}}$$"
                )
                socratic = f"First differentiate $y = {sp.latex(expr)}$ to get $\\frac{{dy}}{{dx}} = {sp.latex(deriv)}$, then substitute $x = {sp.latex(x0)}$!"
                return SymbolicAnalysis(True, "SymPy Calculus Engine", f"Gradient at x={x0} is {m_tan}", socratic, worked)
            if kind == "tangent":
                line = sp.simplify(m_tan * (x - x0) + y0)
                summary = sympy_compute("tangent", str(expr), point=str(x0))
                worked = (
                    f"**Worked Solution — Tangent to $y = {sp.latex(expr)}$ at $x = {sp.latex(x0)}$:**\n\n"
                    f"1. $y({sp.latex(x0)}) = {sp.latex(y0)} \\implies$ point $({sp.latex(x0)}, {sp.latex(y0)})$.\n"
                    f"2. $\\frac{{dy}}{{dx}} = {sp.latex(deriv)} \\implies m = {sp.latex(m_tan)}$ at $x = {sp.latex(x0)}$.\n"
                    f"3. Tangent equation $y - ({sp.latex(y0)}) = {sp.latex(m_tan)}(x - ({sp.latex(x0)}))$:\n"
                    f"$$\\mathbf{{y = {sp.latex(line)}}}$$"
                )
                socratic = (
                    f"Let's find the tangent to $y = {sp.latex(expr)}$ at $x = {sp.latex(x0)}$:\n"
                    f"1. Point: $({sp.latex(x0)}, {sp.latex(y0)})$.\n"
                    f"2. $\\frac{{dy}}{{dx}} = {sp.latex(deriv)} \\implies m = {sp.latex(m_tan)}$. Now apply $y - y_1 = m(x - x_1)$!"
                )
                return SymbolicAnalysis(True, "SymPy Calculus Engine", summary, socratic, worked)
            if m_tan != 0:
                m_norm = sp.simplify(-1 / m_tan)
                line = sp.simplify(m_norm * (x - x0) + y0)
                summary = sympy_compute("normal", str(expr), point=str(x0))
                worked = (
                    f"**Worked Solution — Normal to $y = {sp.latex(expr)}$ at $x = {sp.latex(x0)}$:**\n\n"
                    f"1. Point: $({sp.latex(x0)}, {sp.latex(y0)})$.\n"
                    f"2. $\\frac{{dy}}{{dx}} = {sp.latex(deriv)} \\implies m_T = {sp.latex(m_tan)} \\implies m_N = -\\frac{{1}}{{m_T}} = {sp.latex(m_norm)}$.\n"
                    f"3. Normal equation:\n$$\\mathbf{{y = {sp.latex(line)}}}$$"
                )
                socratic = f"Tangent gradient is $m_T = {sp.latex(m_tan)}$, so normal gradient is $m_N = {sp.latex(m_norm)}$ through $({sp.latex(x0)}, {sp.latex(y0)})$."
                return SymbolicAnalysis(True, "SymPy Calculus Engine", summary, socratic, worked)

    # 4. Definite Integral: "integrate <expr> from <a> to <b>"
    def_int = re.search(
        r"integrat(?:e|ion\s+of)\s+(.+?)\s+(?:from|between)\s+([-+]?\w+(?:/\w+)?)\s+(?:to|and)\s+([-+]?\w+(?:/\w+)?)",
        text,
        flags=re.IGNORECASE,
    )
    if def_int:
        expr = _parse_expr_any(re.sub(r"\s*dx\s*$", "", def_int.group(1), flags=re.IGNORECASE))
        lo = _parse_expr_any(def_int.group(2))
        hi = _parse_expr_any(def_int.group(3))
        if expr is not None and lo is not None and hi is not None:
            x = SAFE_LOCALS["x"]
            anti = sp.integrate(expr, x)
            f_hi = sp.simplify(anti.subs(x, hi))
            f_lo = sp.simplify(anti.subs(x, lo))
            val = sp.simplify(f_hi - f_lo)
            summary = sympy_compute("definite_integral", str(expr), lower_limit=str(lo), upper_limit=str(hi))
            worked = (
                f"**Worked Solution — Definite Integral:**\n\n"
                f"1. Find the antiderivative term-by-term:\n"
                f"$$\\int \\left({sp.latex(expr)}\\right)\\,dx = {sp.latex(anti)}$$\n"
                f"2. Evaluate between limits $x = {sp.latex(lo)}$ and $x = {sp.latex(hi)}$:\n"
                f"$$\\Big[{sp.latex(anti)}\\Big]_{{{sp.latex(lo)}}}^{{{sp.latex(hi)}}} = \\left({sp.latex(f_hi)}\\right) - \\left({sp.latex(f_lo)}\\right) = \\mathbf{{{sp.latex(val)}}}$$"
            )
            socratic = (
                f"1. Antiderivative: $F(x) = {sp.latex(anti)}$.\n"
                f"2. Compute $F({sp.latex(hi)}) - F({sp.latex(lo)})$!"
            )
            return SymbolicAnalysis(True, "SymPy Definite Integral", summary, socratic, worked)

    # 5. Indefinite Integral: "integrate <expr>" or "∫ <expr> dx"
    indef_int = re.search(r"(?:(?:^|\b)integrat(?:e|ion\s+of)|∫)\s+(.+)", text, flags=re.IGNORECASE)
    if indef_int:
        raw_e = re.sub(r"\s*(?:with\s+respect\s+to\s+x|\(?include\s*\+\s*c\)?|dx).*$", "", indef_int.group(1), flags=re.IGNORECASE)
        expr = _parse_expr_any(raw_e)
        if expr is not None:
            x = SAFE_LOCALS["x"]
            anti = sp.integrate(expr, x)
            summary = sympy_compute("integrate", str(expr))
            worked = (
                f"**Worked Solution — Indefinite Integral:**\n\n"
                f"Increase each power of $x$ by $1$, divide by the new power, and add the constant of integration $+ C$:\n"
                f"$$\\int \\left({sp.latex(expr)}\\right)\\,dx = \\mathbf{{{sp.latex(anti)} + C}}$$"
            )
            socratic = (
                f"Increase each power of $x$ in $${sp.latex(expr)}$$ by $1$, divide by the new power, and include $+ C$!"
            )
            return SymbolicAnalysis(True, "SymPy Symbolic Integrator", summary, socratic, worked)

    # 6. Differentiation: "differentiate <expr>" / "derivative of <expr>"
    diff_m = re.search(r"(?:differentiate|derivative\s+of|d/dx\s+of|find\s+dy/dx\s+(?:of|for))\s+(.+)", text, flags=re.IGNORECASE)
    if diff_m:
        raw_e = re.sub(r"\s+with\s+respect\s+to\s+x.*$", "", diff_m.group(1), flags=re.IGNORECASE)
        raw_e = re.sub(r"^(?:y|f\(x\))\s*=\s*", "", raw_e.strip(), flags=re.IGNORECASE)
        expr = _parse_expr_any(raw_e)
        if expr is not None:
            x = SAFE_LOCALS["x"]
            deriv = sp.diff(expr, x)
            factored = sp.factor(deriv)
            summary = sympy_compute("differentiate", str(expr))
            extra = f" = {sp.latex(factored)}" if factored != deriv else ""
            worked = (
                f"**Worked Solution — Differentiation:**\n\n"
                f"Differentiating $y = {sp.latex(expr)}$ with respect to $x$:\n"
                f"$$\\mathbf{{\\frac{{dy}}{{dx}} = {sp.latex(deriv)}{extra}}}$$"
            )
            socratic = f"Apply $\\frac{{d}}{{dx}}(ax^n) = anx^{{n-1}}$ (or chain/product rule) to $y = {sp.latex(expr)}$."
            return SymbolicAnalysis(True, "SymPy Differentiation", summary, socratic, worked)

    # 7. Stationary Points
    stat_pt = re.search(r"stationary\s+points?\s+(?:of\s+)?(?:y\s*=\s*|f\(x\)\s*=\s*)?(.+)", text, flags=re.IGNORECASE)
    if stat_pt:
        expr = _parse_expr_any(stat_pt.group(1))
        if expr is not None:
            x = SAFE_LOCALS["x"]
            d1 = sp.diff(expr, x)
            d2 = sp.diff(expr, x, 2)
            crit = [c for c in sp.solve(d1, x) if c.is_real]
            summary = sympy_compute("stationary_points", str(expr))
            lines = []
            for cx in crit:
                cy = sp.simplify(expr.subs(x, cx))
                sec = sp.simplify(d2.subs(x, cx))
                kind = "Local Minimum" if float(sec.evalf()) > 0 else ("Local Maximum" if float(sec.evalf()) < 0 else "Check sign of f'")
                lines.append(f"- At $x = {sp.latex(cx)}$: $y = {sp.latex(cy)}$, $f''({sp.latex(cx)}) = {sp.latex(sec)} \\implies$ **{kind}** at $\\mathbf{{({sp.latex(cx)}, {sp.latex(cy)})}}$")
            worked = (
                f"**Worked Solution — Stationary Points of $y = {sp.latex(expr)}$:**\n\n"
                f"1. $\\frac{{dy}}{{dx}} = {sp.latex(d1)} = 0 \\implies x \\in \\{{{', '.join(sp.latex(c) for c in crit)}\\}}$.\n"
                f"2. Second derivative $\\frac{{d^2y}}{{dx^2}} = {sp.latex(d2)}$:\n" + "\n".join(lines)
            )
            socratic = f"Solve $\\frac{{dy}}{{dx}} = {sp.latex(d1)} = 0$, then classify with $f''(x) = {sp.latex(d2)}$."
            return SymbolicAnalysis(True, "SymPy Stationary Points", summary, socratic, worked)

    # 8. Partial Fractions / Expand / Factorise
    pf_match = re.search(r"partial\s+fractions?\s+(?:of\s+|for\s+)?(.+)", text, flags=re.IGNORECASE)
    if pf_match:
        expr = _parse_expr_any(pf_match.group(1))
        if expr is not None:
            apart = sp.apart(expr, SAFE_LOCALS["x"])
            summary = sympy_compute("partial_fractions", str(expr))
            worked = f"**Worked Solution — Partial Fractions:**\n\n$${sp.latex(expr)} \\equiv \\mathbf{{{sp.latex(apart)}}}$$"
            socratic = f"Factorise the denominator (`{sp.factor(sp.denom(expr))}`) and equate numerators to find the constants."
            return SymbolicAnalysis(True, "SymPy Partial Fractions", summary, socratic, worked)

    exp_match = re.search(r"(?:^|\b)expand\s+(.+)", text, flags=re.IGNORECASE)
    if exp_match:
        expr = _parse_expr_any(exp_match.group(1))
        if expr is not None:
            expanded = sp.expand(expr)
            summary = sympy_compute("expand", str(expr))
            worked = f"**Worked Solution — Algebraic / Binomial Expansion:**\n\n$${sp.latex(expr)} = \\mathbf{{{sp.latex(expanded)}}}$$"
            socratic = f"Apply binomial coefficients $\\binom{{n}}{{r}} a^{{n-r}} b^r$ term-by-term to $${sp.latex(expr)}$$."
            return SymbolicAnalysis(True, "SymPy Algebraic Expansion", summary, socratic, worked)

    fac_match = re.search(r"factor(?:ise|ize)?\s+(.+)", text, flags=re.IGNORECASE)
    if fac_match:
        expr = _parse_expr_any(fac_match.group(1))
        if expr is not None:
            factored = sp.factor(expr)
            summary = sympy_compute("factor", str(expr))
            worked = f"**Worked Solution — Factorisation:**\n\n$${sp.latex(expr)} = \\mathbf{{{sp.latex(factored)}}}$$"
            socratic = f"Check common factors or test integer roots $f(a) = 0$ on $${sp.latex(expr)}$$."
            return SymbolicAnalysis(True, "SymPy Factorisation", summary, socratic, worked)

    # 9. Normal & Binomial Distributions (before bare equation check because P(X = 2) contains '=')
    norm_m = re.search(r"N\(\s*([-+]?\d+(?:\.\d+)?)\s*,\s*([0-9.+*/^\s]+)\)", text)
    if norm_m:
        mu = float(norm_m.group(1))
        var_raw = norm_m.group(2).strip()
        sq_m = re.match(r"^(\d+(?:\.\d+)?)\s*(?:\^|\*\*)\s*2$", var_raw)
        if sq_m:
            sigma = float(sq_m.group(1))
            var_val = sigma**2
        else:
            var_expr = _parse_expr_any(var_raw)
            var_val = float(var_expr.evalf()) if var_expr is not None else 1.0
            sigma = math.sqrt(var_val)

        between_m = re.search(r"P\(\s*([-+]?\d+(?:\.\d+)?)\s*<=?\s*X\s*<=?\s*([-+]?\d+(?:\.\d+)?)\s*\)", text, flags=re.IGNORECASE)
        ineq_m = re.search(r"P\(\s*X\s*([<>]=?)\s*([-+]?\d+(?:\.\d+)?)\s*\)", text, flags=re.IGNORECASE)
        if between_m:
            a_v, b_v = float(between_m.group(1)), float(between_m.group(2))
            z1, z2 = (a_v - mu) / sigma, (b_v - mu) / sigma
            prob = float(stats.norm.cdf(b_v, mu, sigma) - stats.norm.cdf(a_v, mu, sigma))
            summary = stats_probability("normal", mu, sigma, "between", a_v, b_v)
            socratic = f"Standardize both bounds with $\\mu = {mu:g}, \\sigma = {sigma:g}$: $z_1 = {z1:.3f}, z_2 = {z2:.3f}$."
            worked = (
                f"**Worked Solution — Normal Distribution:**\n\n"
                f"1. Mean $\\mu = {mu:g}$, standard deviation $\\sigma = \\sqrt{{{var_val:g}}} = {sigma:g}$.\n"
                f"2. Standardize: $z_1 = \\frac{{{a_v:g}-{mu:g}}}{{{sigma:g}}} = {z1:.4f}$, $z_2 = \\frac{{{b_v:g}-{mu:g}}}{{{sigma:g}}} = {z2:.4f}$.\n"
                f"3. $$\\mathbf{{P({a_v:g} < X < {b_v:g}) = {prob:.4f} \\approx {prob:.3g} \\text{{ (3 s.f.)}}}}$$"
            )
            return SymbolicAnalysis(True, "SciPy Normal Distribution", summary, socratic, worked)
        if ineq_m:
            rel, xv = ineq_m.group(1), float(ineq_m.group(2))
            z = (xv - mu) / sigma
            prob = float(stats.norm.cdf(xv, mu, sigma)) if "<" in rel else float(1.0 - stats.norm.cdf(xv, mu, sigma))
            summary = stats_probability("normal", mu, sigma, rel, xv)
            socratic = (
                f"For $X \\sim N({mu:g}, {var_val:g})$, note $\\mu = {mu:g}$ and $\\sigma = {sigma:g}$:\n"
                f"1. Standardize: $z = \\frac{{{xv:g} - {mu:g}}}{{{sigma:g}}} = {z:.4f}$."
            )
            worked = (
                f"**Worked Solution — Normal Distribution:**\n\n"
                f"1. Mean $\\mu = {mu:g}$, standard deviation $\\sigma = {sigma:g}$.\n"
                f"2. Standardize: $$z = \\frac{{{xv:g} - {mu:g}}}{{{sigma:g}}} = {z:.4f}$$\n"
                f"3. $$\\mathbf{{P(X {rel} {xv:g}) = {prob:.4f} \\approx {prob:.3g} \\text{{ (3 s.f.)}}}}$$"
            )
            return SymbolicAnalysis(True, "SciPy Normal Distribution", summary, socratic, worked)

    bin_m = re.search(r"B\(\s*(\d+)\s*,\s*(0?\.\d+|\d+/\d+)\s*\)", text)
    if bin_m:
        n_val = int(bin_m.group(1))
        p_expr = _parse_expr_any(bin_m.group(2))
        p_val = float(p_expr.evalf()) if p_expr is not None else 0.5
        p_ineq = re.search(r"P\(\s*X\s*(=|<=|>=|<|>)\s*(\d+)\s*\)", text, flags=re.IGNORECASE)
        if p_ineq:
            rel, k_val = p_ineq.group(1), int(p_ineq.group(2))
            summary = stats_probability("binomial", n_val, p_val, rel, k_val)
            prob_m = re.search(r"Probability = ([0-9.]+)", summary)
            prob_str = prob_m.group(1) if prob_m else "0"
            socratic = f"For $X \\sim B({n_val}, {p_val:g})$, use binomial PMF/CDF with $n = {n_val}, p = {p_val:g}$."
            worked = (
                f"**Worked Solution — Binomial Distribution $B({n_val}, {p_val:g})$:**\n\n"
                f"- $E(X) = np = {n_val * p_val:g}$, $\\text{{Var}}(X) = np(1-p) = {n_val * p_val * (1 - p_val):g}$.\n"
                f"- $$\\mathbf{{P(X {rel} {k_val}) = {prob_str} \\approx {float(prob_str):.3g} \\text{{ (3 s.f.)}}}}$$"
            )
            return SymbolicAnalysis(True, "SciPy Binomial Engine", summary, socratic, worked)

    # 10. SUVAT Kinematics: >= 3 known SUVAT assignments
    suvat_pairs = re.findall(r"\b([suvat])\s*=\s*([-+]?\d+(?:\.\d+)?)", text, flags=re.IGNORECASE)
    known = {k.lower(): v for k, v in suvat_pairs}
    if len(known) >= 3:
        summary = suvat_solve(**known)
        socratic = f"Known SUVAT values: `{known}`. Choose the formula omitting the unused variable!"
        worked = f"**Worked Solution — SUVAT Kinematics:**\n\n- {summary}"
        return SymbolicAnalysis(True, "SymPy SUVAT Solver", summary, socratic, worked)

    # 11. Explicit "solve <eq>" OR Bare Equation like "x + 10 = 20" or "solve 10+x=20"
    solve_match = re.search(r"(?:^|\b)solve\s+(.+)", text, flags=re.IGNORECASE)
    eq_candidate = re.sub(r"\s+for\s+[a-zA-Z]\s*$", "", solve_match.group(1).strip()) if solve_match else (
        text if "=" in text and not any(op in text for op in ("<=", ">=", "!=")) else None
    )
    if eq_candidate:
        # Strip trailing prose after equation if any
        eq_candidate = re.split(r"\s+(?:and\s+find|where|given)\b", eq_candidate, flags=re.IGNORECASE)[0].strip()
        if "=" in eq_candidate:
            lhs_s, rhs_s = eq_candidate.split("=", 1)
            lhs, rhs = _parse_expr_any(lhs_s), _parse_expr_any(rhs_s)
        else:
            lhs, rhs = _parse_expr_any(eq_candidate), sp.Integer(0)
        if lhs is not None and rhs is not None:
            # Handle y = ax^2 + bx + c gracefully if user just wrote y = ...
            eq_res = _build_equation_analysis(lhs, rhs)
            if eq_res is not None:
                return eq_res

    # 12. Bare mathematical / numerical expression: e.g. "27^(2/3) + 16^(-1/2)" or "x^2 + 8x + 5"
    bare_raw = re.sub(r"^(?:evaluate|calculate|simplify|what\s+is|find)\s+", "", text, flags=re.IGNORECASE).strip()
    bare_expr = _parse_expr_any(bare_raw)
    if bare_expr is not None:
        x = SAFE_LOCALS["x"]
        if not bare_expr.free_symbols:
            exact_val = sp.simplify(bare_expr)
            dec_val = float(exact_val.evalf())
            worked = (
                f"**Worked Solution — Exact Evaluation:**\n\n"
                f"$${sp.latex(bare_expr)} = \\mathbf{{{sp.latex(exact_val)}}} \\; (\\approx {dec_val:g})$$"
            )
            return SymbolicAnalysis(True, "SymPy Exact Evaluator", f"{bare_expr} = {exact_val}", worked, worked)
        if bare_expr.is_polynomial(x) and sp.Poly(bare_expr, x).degree() == 2:
            cs_res = _build_complete_square_analysis(bare_expr)
            if cs_res is not None:
                return cs_res
        simplified = sp.simplify(bare_expr)
        factored = sp.factor(bare_expr)
        expanded = sp.expand(bare_expr)
        worked = (
            f"**Worked Solution — Algebraic Analysis of $${sp.latex(bare_expr)}$$:**\n\n"
            f"- **Simplified:** $${sp.latex(simplified)}$$\n"
            f"- **Expanded:** $${sp.latex(expanded)}$$\n"
            f"- **Factorised:** $${sp.latex(factored)}$$"
        )
        return SymbolicAnalysis(True, "SymPy Algebra Engine", f"Simplified={simplified}, Factored={factored}", worked, worked)

    return SymbolicAnalysis(matched=False)
