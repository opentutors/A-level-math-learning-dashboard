"""High-accuracy Neuro-Symbolic A-Level Mathematics AI Tutor.

Combines:
1. Deterministic SymPy + SciPy pre-verification & error diagnostics (`core.symbolic_solver`)
2. Live Gemini automatic function-calling tools (`sympy_compute`, `stats_probability`, `suvat_solve`, `verify_student_step`)
3. Local A-Level Syllabus RAG (worked examples & examiner tips from `content/syllabus.json`)
4. Low-temperature (`0.1`) high-budget (`2500` tokens) generation + offline CAS fallback
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func

from core.database import TutorMessage, get_session, load_syllabus_json
from core.symbolic_solver import GEMINI_MATH_TOOLS, SymbolicAnalysis, analyze_math_query

BASE_TUTOR_PROMPT = """You are an expert, mathematically rigorous UK A-Level Mathematics examiner and tutor.

CRITICAL ACCURACY & VERIFICATION RULES:
1. NEVER guess arithmetic, algebraic manipulation, derivatives, integrals, roots, normal/binomial probabilities, or SUVAT values in your head.
2. ALWAYS call your mathematical tools (`sympy_compute`, `stats_probability`, `suvat_solve`, `verify_student_step`) OR rely on the `[VERIFIED_CAS_GROUND_TRUTH]` block provided in context before stating any mathematical result or judging a student's step.
3. Enforce UK A-Level conventions strictly:
   - In $N(\\mu, \\sigma^2)$, the second number is the VARIANCE $\\sigma^2$; always use standard deviation $\\sigma = \\sqrt{\\sigma^2}$ when computing $z$-scores.
   - Calculus on $\\sin x, \\cos x, \\tan x$ requires $x$ in RADIANS.
   - Indefinite integrals MUST include the constant of integration $+ C$.
   - Use $g = 9.8\\,\\text{m s}^{-2}$ in Mechanics unless the question states otherwise.
   - Give exact values (fractions, surds, $\\ln$, $\\pi$) where appropriate, or round non-exact decimals to 3 significant figures (3 s.f.).
4. Format mathematics cleanly with LaTeX ($...$ inline, $$...$$ display).
5. Stay strictly focused on A-Level Mathematics. Politely redirect off-topic queries.
"""

STYLE_INSTRUCTIONS = {
    "socratic": (
        "PEDAGOGICAL MODE — SOCRATIC STEP-BY-STEP:\n"
        "- Guide the student step-by-step using clear hints and targeted questions rather than handing out the final answer immediately (unless they explicitly ask for the full worked solution).\n"
        "- When the student shares working or an answer, verify every line with tools/CAS ground truth, praise what is right, and pinpoint the exact error."
    ),
    "worked_solution": (
        "PEDAGOGICAL MODE — FULL EXAM WORKED SOLUTION:\n"
        "- Present a complete, crystal-clear, mark-scheme-style step-by-step solution (Method marks + Accuracy marks), stating every formula used and ending with the verified final answer and a brief Examiner Tip."
    ),
}


def get_daily_limit() -> int:
    try:
        return max(1, int(os.getenv("TUTOR_DAILY_LIMIT", "40")))
    except ValueError:
        return 40


def get_today_message_count(user_id: int, database_url: str | None = None) -> int:
    """Count how many tutor messages this student has sent today (UTC)."""
    start_of_day = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    with get_session(database_url) as session:
        count = (
            session.query(func.count(TutorMessage.id))
            .filter(
                TutorMessage.user_id == user_id,
                TutorMessage.sender == "user",
                TutorMessage.created_at >= start_of_day,
            )
            .scalar()
        )
    return int(count or 0)


def save_tutor_message(
    user_id: int,
    sender: str,
    content: str,
    topic_id: int | None = None,
    database_url: str | None = None,
) -> None:
    with get_session(database_url) as session:
        session.add(
            TutorMessage(
                user_id=user_id,
                topic_id=topic_id,
                sender=sender,
                content=content,
            )
        )
        session.commit()


def get_recent_messages(
    user_id: int,
    limit: int = 20,
    database_url: str | None = None,
) -> list[TutorMessage]:
    with get_session(database_url) as session:
        rows = (
            session.query(TutorMessage)
            .filter(TutorMessage.user_id == user_id)
            .order_by(TutorMessage.created_at.desc())
            .limit(limit)
            .all()
        )
    return list(reversed(rows))


def clear_tutor_history(user_id: int, database_url: str | None = None) -> None:
    with get_session(database_url) as session:
        session.query(TutorMessage).filter(TutorMessage.user_id == user_id).delete()
        session.commit()


def retrieve_syllabus_context(topic_title: str | None, user_message: str) -> str:
    """Retrieve matching UK A-Level syllabus worked examples & examiner tips (lightweight local RAG)."""
    try:
        syllabus = load_syllabus_json()
    except Exception:
        return ""

    topics = syllabus.get("topics", [])
    matched_topic = None
    if topic_title and topic_title != "General A-Level Maths":
        matched_topic = next((t for t in topics if t["title"].lower() == topic_title.lower()), None)

    if matched_topic is None:
        msg_words = set(user_message.lower().split())
        best_score = 0
        for t in topics:
            hay = f"{t['title']} {t['description']}".lower()
            score = sum(1 for w in msg_words if len(w) > 3 and w in hay)
            if score > best_score:
                best_score = score
                matched_topic = t

    if not matched_topic:
        return ""

    lines = [
        f"Topic Syllabus Reference: {matched_topic['title']} ({matched_topic['strand']}, {matched_topic['year_level']})",
        f"Scope: {matched_topic['description']}",
    ]
    topic_examples = matched_topic.get("examples", [])
    msg_tokens = {w for w in user_message.lower().split() if len(w) > 2}

    def _ex_relevance(ex: dict[str, Any]) -> int:
        hay = f"{ex.get('title', '')} {ex.get('subtopic', '')} {ex.get('exam_tip', '')}".lower()
        return sum(1 for tok in msg_tokens if tok in hay)

    ranked_examples = sorted(topic_examples, key=_ex_relevance, reverse=True)
    for ex in ranked_examples[:2]:
        lvl = f" [{ex['level']}]" if ex.get("level") else ""
        lines.append(f"Reference Example ({ex['title']}{lvl}): {ex['problem_latex']}")
        if ex.get("exam_tip"):
            lines.append(f"Key Examiner Tip: {ex['exam_tip']}")
        if ex.get("common_pitfall"):
            lines.append(f"Common Pitfall: {ex['common_pitfall']}")
    return "\n".join(lines)


def generate_tutor_reply(
    user_id: int,
    user_message: str,
    topic_title: str | None = None,
    question_context: dict[str, Any] | None = None,
    history: list[dict[str, str]] | None = None,
    api_key_override: str | None = None,
    tutor_style: str = "worked_solution",
    model_override: str | None = None,
    database_url: str | None = None,
) -> tuple[str, str]:
    """Generate a high-accuracy verified tutor reply.

    Returns (reply_text, mode) where mode is 'gemini' | 'offline_demo' | 'rate_limited'.
    Privacy: Never includes student name, email, or user_id in prompts sent to Gemini.
    """
    limit = get_daily_limit()
    used_today = get_today_message_count(user_id, database_url=database_url)
    if used_today >= limit:
        return (
            f"You've reached your daily tutor limit ({limit} messages today). "
            "Review your worked examples or practice hints, and your quota resets tomorrow!",
            "rate_limited",
        )

    # Auto-switch to worked_solution if student explicitly asks for full solution/answer
    lower = user_message.lower()
    effective_style = (
        "worked_solution"
        if tutor_style == "worked_solution" or any(p in lower for p in ("full solution", "worked solution", "show solution", "give me the answer"))
        else "socratic"
    )

    # Step 1: Run deterministic SymPy/SciPy solver & verifier BEFORE calling LLM
    cas_analysis = analyze_math_query(user_message, question_context=question_context)
    rag_context = retrieve_syllabus_context(topic_title, user_message)

    api_key = (api_key_override or os.getenv("GEMINI_API_KEY", "")).strip()
    model_name = (model_override or os.getenv("GEMINI_MODEL", "gemini-2.5-flash")).strip() or "gemini-2.5-flash"

    if api_key:
        try:
            reply = _call_gemini(
                api_key=api_key,
                model_name=model_name,
                user_message=user_message,
                topic_title=topic_title,
                question_context=question_context,
                cas_analysis=cas_analysis,
                rag_context=rag_context,
                tutor_style=effective_style,
                history=history or [],
            )
            if cas_analysis.matched and cas_analysis.tool_badge:
                reply += f"\n\n---\n*🔬 Verified with **{cas_analysis.tool_badge}** + Gemini ({model_name})*"
            else:
                reply += f"\n\n---\n*🤖 Powered by Gemini ({model_name}) with SymPy/SciPy tool verification*"
            return reply, "gemini"
        except Exception as exc:
            fallback = _offline_reply(user_message, topic_title, question_context, cas_analysis, effective_style)
            return (
                f"*(Gemini API unavailable: `{type(exc).__name__}` — switched to verified local SymPy/SciPy engine)*\n\n"
                + fallback,
                "offline_demo",
            )

    return _offline_reply(user_message, topic_title, question_context, cas_analysis, effective_style), "offline_demo"


def _call_gemini(
    api_key: str,
    model_name: str,
    user_message: str,
    topic_title: str | None,
    question_context: dict[str, Any] | None,
    cas_analysis: SymbolicAnalysis,
    rag_context: str,
    tutor_style: str,
    history: list[dict[str, str]],
) -> str:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)

    sections = [
        BASE_TUTOR_PROMPT,
        STYLE_INSTRUCTIONS.get(tutor_style, STYLE_INSTRUCTIONS["socratic"]),
    ]

    if rag_context:
        sections.append(f"[SYLLABUS_REFERENCE]\n{rag_context}")

    if question_context:
        q_lines = [f"Active Question (LaTeX): {question_context.get('prompt_latex', '')}"]
        if question_context.get("correct_expr"):
            q_lines.append(f"Verified Mark-Scheme Answer: {question_context['correct_expr']}")
        if question_context.get("solution_latex"):
            q_lines.append(f"Verified Mark-Scheme Working: {question_context['solution_latex']}")
        sections.append("[ACTIVE_PRACTICE_QUESTION]\n" + "\n".join(q_lines))

    if cas_analysis.matched and cas_analysis.summary_for_llm:
        sections.append(
            f"[VERIFIED_CAS_GROUND_TRUTH ({cas_analysis.tool_badge})]\n"
            f"{cas_analysis.summary_for_llm}\n"
            f"(Treat these symbolic/numeric values as 100% exact ground truth.)"
        )

    system_instruction = "\n\n".join(sections)

    contents: list[types.Content] = []
    for msg in history[-10:]:
        role = "user" if msg.get("role") == "user" else "model"
        # Strip verification footer badges from prior assistant turns
        clean_text = msg.get("content", "").split("\n\n---\n*")[0]
        contents.append(types.Content(role=role, parts=[types.Part.from_text(text=clean_text)]))
    contents.append(types.Content(role="user", parts=[types.Part.from_text(text=user_message)]))

    response = client.models.generate_content(
        model=model_name,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            tools=GEMINI_MATH_TOOLS,
            temperature=0.1,
            max_output_tokens=2500,
        ),
    )
    return (response.text or "").strip() or "Could you share your equation or first line of working so I can verify it?"


def _offline_reply(
    user_message: str,
    topic_title: str | None,
    question_context: dict[str, Any] | None,
    cas_analysis: SymbolicAnalysis,
    tutor_style: str,
) -> str:
    """High-accuracy offline SymPy/SciPy tutor when no Gemini API key is configured."""
    if cas_analysis.matched:
        body = cas_analysis.worked_reply if tutor_style == "worked_solution" else cas_analysis.socratic_reply
        return f"{body}\n\n---\n*🔬 Verified deterministically by **{cas_analysis.tool_badge}***"

    lower = user_message.lower()

    # Context-aware hints/solutions when launched from Practice
    if question_context:
        sol = question_context.get("solution_latex", "")
        hints = question_context.get("hints") or []
        if tutor_style == "worked_solution" and sol:
            return (
                f"**Verified Mark-Scheme Solution:**\n\n$${sol}$$\n\n"
                f"Expected expression: `{question_context.get('correct_expr', '')}`\n\n"
                f"---\n*🔬 Verified from Curated A-Level Mark Scheme*"
            )
        if hints:
            hint_bullets = "\n".join(f"- **Hint {i+1}:** {h}" for i, h in enumerate(hints))
            return (
                f"Let's solve this question step by step:\n\n{hint_bullets}\n\n"
                f"Type your candidate answer (e.g. `my answer is ...`) and I will check it symbolically and diagnose any sign or constant errors!"
            )

    # Topic-tailored guidance across all 15 A-Level topics + concrete syntax examples for exact CAS solving
    topic_key = (topic_title or "").lower()
    if "proof" in topic_key or "factor theorem" in lower or "partial fraction" in lower:
        return (
            "Let's work on **Proof & Algebraic Methods**:\n\n"
            "- **Factor Theorem:** $(x - a)$ divides $f(x)$ iff $f(a) = 0$.\n"
            "- **Try exact symbolic solving right here:**\n"
            "  - `factorise x^3 - 4x^2 + x + 6`\n"
            "  - `partial fractions (5x + 1)/((x - 1)(x + 2))`"
        )
    if "quad" in topic_key or "discriminant" in lower or "square" in lower:
        return (
            "Let's work on **Quadratics & Functions**:\n\n"
            "- Discriminant $\\Delta = b^2 - 4ac$ ($>0$: 2 real roots, $=0$: 1 repeated root, $<0$: no real roots).\n"
            "- Completed square $a(x + p)^2 + q$ gives vertex $(-p, q)$.\n"
            "- **Try exact solving:** `complete the square 2x^2 - 12x + 11` or `solve 2x^2 - 5x - 3 = 0`."
        )
    if "coord" in topic_key or "circle" in lower or "perpendicular" in lower:
        return (
            "Let's work through **Coordinate Geometry & Circles**:\n\n"
            "- Perpendicular gradients satisfy $m_1 m_2 = -1$.\n"
            "- Circle $(x - a)^2 + (y - b)^2 = r^2$ has centre $(a, b)$ and radius $r$, with radius $\\perp$ tangent."
        )
    if "seq" in topic_key or "series" in lower or "binomial" in lower or "geometric" in lower:
        return (
            "Let's inspect **Sequences, Series & Binomial Expansion**:\n\n"
            "- Arithmetic: $u_n = a + (n-1)d$, $S_n = \\frac{n}{2}(2a + (n-1)d)$.\n"
            "- Geometric: $u_n = ar^{n-1}$, $S_\\infty = \\frac{a}{1-r}$ for $|r| < 1$.\n"
            "- **Try exact expansion:** `expand (1 + 3x)^5`."
        )
    if "trig" in topic_key or "radian" in lower or "sin" in lower or "cos" in lower:
        return (
            "Let's tackle **Trigonometry**:\n\n"
            "- Radians: arc $l = r\\theta$, sector area $A = \\frac{1}{2}r^2\\theta$.\n"
            "- Identities: $\\sin^2\\theta + \\cos^2\\theta = 1$, $\\sin(2\\theta) = 2\\sin\\theta\\cos\\theta$, $R = \\sqrt{a^2 + b^2}$."
        )
    if "exp" in topic_key or "log" in lower or "ln" in lower:
        return (
            "Let's work on **Exponentials & Logarithms**:\n\n"
            "1. Isolate the exponential term before taking $\\ln$ of both sides.\n"
            "2. **Try exact equation solving:** `solve exp(2x) = 7`."
        )
    if "calc" in topic_key or "deriv" in lower or "integr" in lower or "tangent" in lower:
        return (
            "Let's work through **Calculus** with exact SymPy verification — try asking:\n\n"
            "- `differentiate (3x + 2)^4`\n"
            "- `tangent to y = x^3 - 3x^2 + 2x + 5 at x = 2`\n"
            "- `stationary points of x^3 - 3x^2 - 9x + 5`\n"
            "- `integrate 3x^2 - 4x + 2 from 1 to 3`"
        )
    if "num" in topic_key or "newton" in lower or "trapezium" in lower or "iteration" in lower:
        return (
            "Let's check your **Numerical Methods** setup:\n\n"
            "- **Sign change:** Evaluate $f(a)$ and $f(b)$ and state continuity $\\implies$ root in $(a, b)$.\n"
            "- **Newton-Raphson:** $x_{n+1} = x_n - \\frac{f(x_n)}{f'(x_n)}$ (fails near $f'(x_n) = 0$)."
        )
    if "vec" in topic_key or "vector" in lower or "magnitude" in lower:
        return (
            "Let's solve **Vectors (2D & 3D)**:\n\n"
            "- Displacement $\\overrightarrow{AB} = \\mathbf{b} - \\mathbf{a}$, magnitude $|\\mathbf{a}| = \\sqrt{x^2 + y^2 + z^2}$, unit vector $\\hat{\\mathbf{a}} = \\mathbf{a}/|\\mathbf{a}|$."
        )
    if "hyp" in topic_key or "hypothesis" in lower or "critical" in lower or "tail" in lower:
        return (
            "Let's structure your **Hypothesis Test** (4 marks checklist):\n\n"
            "1. State $H_0$ and $H_1$ clearly (1-tailed vs 2-tailed).\n"
            "2. Under $H_0$, sample mean $\\bar{X} \\sim N(\\mu, \\sigma^2/n)$ with standard error $\\sigma/\\sqrt{n}$.\n"
            "3. Compare test statistic / $p$-value against $\\alpha$, then write conclusion **in context**."
        )
    if "stat" in topic_key or "normal" in lower or "binomial" in lower or "z-score" in lower or "coding" in lower or "pmcc" in lower:
        return (
            "Let's solve your **Statistics** problem exactly — try typing:\n\n"
            "- `X ~ N(50, 4^2), find P(X > 56)`\n"
            "- `X ~ B(10, 0.3), find P(X <= 2)`\n"
            "- Linear coding $y = (x - b)/a$: $\\bar{x} = a\\bar{y} + b$ and $\\sigma_x = |a|\\sigma_y$."
        )
    if "force" in topic_key or "friction" in lower or "inclined" in lower or "newton" in lower:
        return (
            "Let's resolve **Forces & Friction**:\n\n"
            "1. Perpendicular to slope: $R = mg\\cos\\theta$.\n"
            "2. Limiting friction: $F_{\\max} = \\mu R$.\n"
            "3. Parallel to motion: $F_{\\text{net}} = ma$ ($g = 9.8\\,\\text{m s}^{-2}$)."
        )
    if "mom" in topic_key or "moment" in lower or "beam" in lower or "tilt" in lower:
        return (
            "Let's solve **Moments & Static Equilibrium**:\n\n"
            "1. Moment $= F d\\sin\\theta$; take moments about a support to eliminate its unknown reaction.\n"
            "2. On the point of tilting about support $B$, reaction at the other support is $0$."
        )
    if "mech" in topic_key or "suvat" in lower or "kinemat" in lower or "velocity" in lower:
        return (
            "Let's solve **Kinematics (SUVAT)** — pass any 3 known values and I'll solve the rest:\n\n"
            "- Example: `u = 4, a = 3, t = 6` or `u = 30, v = 0, s = 225`."
        )

    return (
        "Share the exact equation or values you're working on and my **SymPy + SciPy engine** will compute and verify every step! Examples:\n"
        "- `tangent to y = x^3 - 3x^2 + 2x + 5 at x = 2`\n"
        "- `integrate 3x^2 - 4x + 2 from 1 to 3`\n"
        "- `complete the square 2x^2 - 12x + 11`\n"
        "- `X ~ N(50, 4^2), find P(X > 56)`\n"
        "- `u = 4, a = 3, t = 6`\n\n"
        "*(Add a `GEMINI_API_KEY` in the sidebar or `.env` anytime to pair this symbolic engine with live conversational Gemini reasoning.)*"
    )
