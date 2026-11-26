"""Page 2: Online Practice with SymPy Grading, Live LaTeX Preview, Hints & Random Generator."""

from __future__ import annotations

import json
import time

import streamlit as st

from core.auth import render_sidebar_account
from core.database import Attempt, IssueReport, Question, Topic, get_session
from core.math_grader import grade_answer, preview_latex
from core.question_gen import generate_random_question

st.set_page_config(page_title="Online Practice | A-Level Maths", page_icon="✏️", layout="wide")
user = render_sidebar_account()

st.title("✏️ Online Practice")
st.caption("Practice curated exam-style A/A* questions and infinite SymPy-verified variants with live LaTeX preview & hints.")

with get_session() as session:
    all_topics = session.query(Topic).order_by(Topic.id).all()
    all_q_rows = session.query(Question.topic_id, Question.difficulty).all()
    user_attempts = session.query(Attempt.topic_id, Attempt.is_correct).filter(Attempt.user_id == user["id"]).all()

q_count_by_topic: dict[int, int] = {}
diff_counts_all = {"Easy": 0, "Exam-style": 0, "Challenge": 0}
for tid, diff_val in all_q_rows:
    q_count_by_topic[tid] = q_count_by_topic.get(tid, 0) + 1
    if diff_val in diff_counts_all:
        diff_counts_all[diff_val] += 1

k1, k2, k3, k4 = st.columns(4)
k1.metric("Curated Question Bank", len(all_q_rows))
k2.metric("Easy / Core", diff_counts_all["Easy"])
k3.metric("Exam-style (Grade A)", diff_counts_all["Exam-style"])
k4.metric("Challenge (Grade A*)", diff_counts_all["Challenge"])

st.divider()

c_strand, c_top, c_diff, c_mode = st.columns([1.15, 2.2, 1.0, 1.35])
strand_filter = c_strand.selectbox("Strand", ["All Strands", "Pure Mathematics", "Statistics", "Mechanics"])
topics = all_topics if strand_filter == "All Strands" else [t for t in all_topics if t.strand == strand_filter]
topic_options = {
    f"{t.title} ({t.year_level}) · {q_count_by_topic.get(t.id, 0)} Qs": t
    for t in topics
}
selected_topic = topic_options[c_top.selectbox("Topic", list(topic_options.keys()))]
difficulty = c_diff.selectbox("Difficulty", ["All", "Easy", "Exam-style", "Challenge"])
mode = c_mode.radio("Question Source", ["Curated Bank", "Infinite Generator"], horizontal=True)

topic_attempts = [ok for tid, ok in user_attempts if tid == selected_topic.id]
if topic_attempts:
    acc = round(100.0 * sum(1 for ok in topic_attempts if ok) / len(topic_attempts), 1)
    st.caption(f"Your progress in **{selected_topic.title}**: {len(topic_attempts)} attempts · {acc}% accuracy")


def _reset_question_state(key_prefix: str) -> None:
    st.session_state[f"{key_prefix}_hints"] = 0
    st.session_state[f"{key_prefix}_show_sol"] = False
    st.session_state[f"{key_prefix}_start_ts"] = time.time()
    st.session_state[f"{key_prefix}_result"] = None


def _nav_q(key: str, delta: int, max_idx: int) -> None:
    st.session_state[key] = max(0, min(max_idx, st.session_state.get(key, 0) + delta))


# Build active question dict
active_q: dict | None = None
q_key_prefix = ""

if mode == "Curated Bank":
    with get_session() as session:
        query = session.query(Question).filter(Question.topic_id == selected_topic.id)
        if difficulty != "All":
            query = query.filter(Question.difficulty == difficulty)
        questions = query.order_by(Question.id).all()

    if not questions:
        st.info("No curated questions match this filter. Try selecting 'All' difficulties or switch to Infinite Generator.")
        st.stop()

    idx_key = f"prac_idx_{selected_topic.code}_{difficulty}"
    if idx_key not in st.session_state or st.session_state[idx_key] >= len(questions):
        st.session_state[idx_key] = 0

    nav1, nav2, nav3 = st.columns([0.9, 3.6, 0.9])
    nav1.button(
        "← Previous",
        disabled=st.session_state[idx_key] <= 0,
        use_container_width=True,
        on_click=_nav_q,
        args=(idx_key, -1, len(questions) - 1),
    )

    def _fmt_q(pos: int) -> str:
        item = questions[pos]
        return f"Question {pos + 1} of {len(questions)} [{item.difficulty} · {item.marks} marks · {item.question_type}]"

    sel_q_pos = nav2.selectbox(
        "Jump to Question",
        range(len(questions)),
        format_func=_fmt_q,
        key=idx_key,
        label_visibility="collapsed",
    )
    nav3.button(
        "Next →",
        disabled=st.session_state[idx_key] >= len(questions) - 1,
        use_container_width=True,
        on_click=_nav_q,
        args=(idx_key, 1, len(questions) - 1),
    )

    q_obj = questions[sel_q_pos]
    active_q = {
        "id": q_obj.id,
        "topic_id": selected_topic.id,
        "topic_title": selected_topic.title,
        "difficulty": q_obj.difficulty,
        "question_type": q_obj.question_type,
        "prompt_latex": q_obj.prompt_latex,
        "correct_expr": q_obj.correct_expr,
        "answer_format_hint": q_obj.answer_format_hint,
        "choices": json.loads(q_obj.choices_json) if q_obj.choices_json else None,
        "hints": json.loads(q_obj.hints_json) if q_obj.hints_json else [],
        "solution_latex": q_obj.solution_latex,
        "marks": q_obj.marks,
    }
    q_key_prefix = f"cur_{q_obj.id}"
else:
    gen_diff = "Exam-style" if difficulty == "All" else difficulty
    gen_state_key = f"gen_q_{selected_topic.code}_{gen_diff}"
    if gen_state_key not in st.session_state or st.button("🎲 Generate New Problem"):
        st.session_state[gen_state_key] = generate_random_question(selected_topic.code, gen_diff)
        st.session_state[f"{gen_state_key}_seq"] = st.session_state.get(f"{gen_state_key}_seq", 0) + 1
    active_q = dict(st.session_state[gen_state_key])
    active_q["topic_id"] = selected_topic.id
    active_q["topic_title"] = selected_topic.title
    q_key_prefix = f"gen_{selected_topic.code}_{st.session_state.get(f'{gen_state_key}_seq', 0)}"

if f"{q_key_prefix}_start_ts" not in st.session_state:
    _reset_question_state(q_key_prefix)

# Render Question Card
with st.container(border=True):
    header_l, header_m, header_r = st.columns([2.6, 1.1, 1.1])
    header_l.markdown(f"**{selected_topic.title}** · `{active_q['difficulty']}` · `{active_q['marks']} marks`")
    header_m.page_link("pages/1_Examples.py", label="📖 Worked Examples", use_container_width=True)
    if header_r.button("🤖 Ask AI Tutor", key=f"tutor_{q_key_prefix}", use_container_width=True):
        st.session_state["tutor_context"] = {
            "topic_id": selected_topic.id,
            "topic_title": selected_topic.title,
            "question_type": active_q["question_type"],
            "prompt_latex": active_q["prompt_latex"],
            "correct_expr": active_q["correct_expr"],
            "hints": active_q.get("hints", []),
            "solution_latex": active_q.get("solution_latex", ""),
        }
        st.switch_page("pages/5_AI_Tutor.py")

    st.latex(active_q["prompt_latex"])

    # Answer Input
    if active_q["question_type"] == "mcq" and active_q.get("choices"):
        student_input = st.radio(
            "Select your answer:",
            active_q["choices"],
            key=f"ans_{q_key_prefix}",
        )
    else:
        student_input = st.text_input(
            "Your Answer",
            key=f"ans_{q_key_prefix}",
            placeholder=active_q.get("answer_format_hint", "Type your mathematical expression..."),
        )
        if student_input and student_input.strip():
            tex_preview = preview_latex(student_input)
            if tex_preview:
                st.caption("Parsed math preview:")
                st.latex(tex_preview)
            else:
                st.caption("⚠️ Check syntax (use `^` for powers, e.g. `2x^2 - 3x + 1`).")

    b1, b2, b3 = st.columns([1.2, 1, 1])
    submit_clicked = b1.button("✅ Check Answer", type="primary", use_container_width=True, key=f"sub_{q_key_prefix}")
    hints = active_q.get("hints", [])
    hints_shown = st.session_state.get(f"{q_key_prefix}_hints", 0)
    if b2.button(
        f"💡 Hint ({hints_shown}/{len(hints)})",
        disabled=hints_shown >= len(hints),
        use_container_width=True,
        key=f"hint_{q_key_prefix}",
    ):
        st.session_state[f"{q_key_prefix}_hints"] = hints_shown + 1
        st.rerun()

    if b3.button("📘 Show Solution", use_container_width=True, key=f"sol_{q_key_prefix}"):
        st.session_state[f"{q_key_prefix}_show_sol"] = True

    if submit_clicked:
        res = grade_answer(student_input or "", active_q["correct_expr"], active_q["question_type"])
        st.session_state[f"{q_key_prefix}_result"] = res
        if not res.parse_error:
            elapsed = max(1, int(time.time() - st.session_state[f"{q_key_prefix}_start_ts"]))
            with get_session() as session:
                session.add(
                    Attempt(
                        user_id=user["id"],
                        question_id=active_q["id"],
                        topic_id=selected_topic.id,
                        student_answer=student_input or "",
                        is_correct=res.is_correct,
                        hints_used=st.session_state.get(f"{q_key_prefix}_hints", 0),
                        time_seconds=min(elapsed, 900),
                    )
                )
                session.commit()

    # Feedback & Hints display
    res = st.session_state.get(f"{q_key_prefix}_result")
    if res is not None:
        if res.is_correct:
            st.success(f"🎉 {res.feedback}")
        else:
            st.error(f"❌ {res.feedback}")

    for i in range(st.session_state.get(f"{q_key_prefix}_hints", 0)):
        st.info(f"**Hint {i + 1}:** {hints[i]}")

    if st.session_state.get(f"{q_key_prefix}_show_sol"):
        st.markdown("#### Worked Solution")
        st.latex(active_q["solution_latex"])

# Issue Reporting Footer
with st.expander("🚩 Report an issue with this question"):
    issue_text = st.text_area(
        "Describe any typo, unclear wording, or grading issue:",
        key=f"issue_{q_key_prefix}",
        height=80,
    )
    if st.button("Submit Report", key=f"send_issue_{q_key_prefix}"):
        if issue_text.strip():
            with get_session() as session:
                session.add(
                    IssueReport(
                        user_id=user["id"],
                        question_id=active_q["id"],
                        description=issue_text.strip(),
                    )
                )
                session.commit()
            st.success("Thank you! Your report has been logged for the teacher.")
        else:
            st.warning("Please enter a short description first.")
