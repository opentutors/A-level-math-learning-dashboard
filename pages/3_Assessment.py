"""Page 3: Timed Assessments & Automated Exam-Style Marking."""

from __future__ import annotations

import json
import random
import time

import streamlit as st

from core.auth import render_sidebar_account
from core.database import Assessment, AssessmentItem, Attempt, Question, Topic, get_session
from core.math_grader import grade_answer, preview_latex

st.set_page_config(page_title="Assessments | A-Level Maths", page_icon="📝", layout="wide")
user = render_sidebar_account()

st.title("📝 Timed Assessments & Mock Quizzes")
st.caption("Test your exam readiness under timed conditions with automatic SymPy marking.")

with get_session() as session:
    topics = session.query(Topic).order_by(Topic.id).all()

# Setup Panel when no active quiz is running
if "active_quiz" not in st.session_state:
    with st.container(border=True):
        st.subheader("Configure New Assessment")
        strand_papers = [
            "Mixed Full A-Level Paper (All 15 Topics)",
            "Pure Mathematics Paper (All Pure Topics)",
            "Statistics Paper (All Statistics Topics)",
            "Mechanics Paper (All Mechanics Topics)",
        ]
        scope_options = strand_papers + [f"{t.title} ({t.strand})" for t in topics]
        col1, col2, col3 = st.columns([2, 1, 1])
        chosen_scope = col1.selectbox("Assessment Scope", scope_options)
        num_qs = col2.slider("Number of Questions", 3, 15, 6)
        time_limit_min = col3.slider("Time Limit (minutes)", 5, 45, 15)

        if st.button("🚀 Start Timed Assessment", type="primary"):
            with get_session() as session:
                query = session.query(Question)
                if chosen_scope == strand_papers[1]:
                    ids = [t.id for t in topics if t.strand == "Pure Mathematics"]
                    query = query.filter(Question.topic_id.in_(ids))
                elif chosen_scope == strand_papers[2]:
                    ids = [t.id for t in topics if t.strand == "Statistics"]
                    query = query.filter(Question.topic_id.in_(ids))
                elif chosen_scope == strand_papers[3]:
                    ids = [t.id for t in topics if t.strand == "Mechanics"]
                    query = query.filter(Question.topic_id.in_(ids))
                elif chosen_scope not in strand_papers:
                    topic_match = next(t for t in topics if f"{t.title} ({t.strand})" == chosen_scope)
                    query = query.filter(Question.topic_id == topic_match.id)
                pool = query.all()

            if not pool:
                st.error("No questions available for the selected scope.")
            else:
                selected = random.sample(pool, min(num_qs, len(pool)))
                st.session_state["active_quiz"] = {
                    "title": chosen_scope,
                    "start_ts": time.time(),
                    "time_limit_sec": time_limit_min * 60,
                    "submitted": False,
                    "questions": [
                        {
                            "id": q.id,
                            "topic_id": q.topic_id,
                            "difficulty": q.difficulty,
                            "question_type": q.question_type,
                            "prompt_latex": q.prompt_latex,
                            "correct_expr": q.correct_expr,
                            "answer_format_hint": q.answer_format_hint,
                            "choices": json.loads(q.choices_json) if q.choices_json else None,
                            "solution_latex": q.solution_latex,
                            "marks": q.marks,
                        }
                        for q in selected
                    ],
                }
                st.rerun()

    # Recent Assessments History
    with get_session() as session:
        past = (
            session.query(Assessment)
            .filter(Assessment.user_id == user["id"])
            .order_by(Assessment.completed_at.desc())
            .limit(8)
            .all()
        )
    if past:
        st.divider()
        st.subheader("🗂️ Your Recent Assessments")
        for a in past:
            pct = round((a.score / a.max_score) * 100, 1) if a.max_score else 0.0
            mins = max(1, round(a.duration_seconds / 60, 1))
            st.markdown(
                f"- **{a.title}** — **{a.score}/{a.max_score}** ({pct}%) · {mins} min · "
                f"*{a.completed_at.strftime('%Y-%m-%d %H:%M') if a.completed_at else ''}*"
            )
    st.stop()

# Active Quiz View
quiz = st.session_state["active_quiz"]
elapsed_sec = int(time.time() - quiz["start_ts"])
remaining_sec = max(0, quiz["time_limit_sec"] - elapsed_sec)

if not quiz["submitted"]:
    top_l, top_r = st.columns([3, 1])
    top_l.subheader(f"Active Assessment: {quiz['title']}")
    mins_rem, secs_rem = divmod(remaining_sec, 60)
    if remaining_sec == 0:
        top_r.error("⏰ Time is up! Please submit.")
    else:
        top_r.info(f"⏱️ Remaining: **{mins_rem:02d}:{secs_rem:02d}**")

    answers: dict[int, str] = {}
    for idx, q in enumerate(quiz["questions"], start=1):
        with st.container(border=True):
            st.markdown(f"**Question {idx}** · `{q['difficulty']}` · `{q['marks']} marks`")
            st.latex(q["prompt_latex"])
            if q["question_type"] == "mcq" and q.get("choices"):
                ans = st.radio("Choose one:", q["choices"], key=f"quiz_q_{q['id']}_{idx}")
            else:
                ans = st.text_input(
                    "Answer",
                    key=f"quiz_q_{q['id']}_{idx}",
                    placeholder=q.get("answer_format_hint", "Enter your answer"),
                )
                if ans and ans.strip():
                    tex = preview_latex(ans)
                    if tex:
                        st.latex(tex)
            answers[q["id"]] = ans or ""

    c_sub, c_cancel = st.columns([1, 1])
    if c_sub.button("✅ Submit Assessment for Marking", type="primary", use_container_width=True):
        total_score = 0
        total_max = 0
        graded_rows = []
        duration = max(1, int(time.time() - quiz["start_ts"]))

        with get_session() as session:
            assessment = Assessment(
                user_id=user["id"],
                title=quiz["title"],
                score=0,
                max_score=0,
                duration_seconds=duration,
            )
            session.add(assessment)
            session.flush()

            for q in quiz["questions"]:
                student_ans = answers.get(q["id"], "")
                res = grade_answer(student_ans, q["correct_expr"], q["question_type"])
                awarded = q["marks"] if res.is_correct else 0
                total_score += awarded
                total_max += q["marks"]

                session.add(
                    AssessmentItem(
                        assessment_id=assessment.id,
                        question_id=q["id"],
                        student_answer=student_ans,
                        is_correct=res.is_correct,
                        marks_awarded=awarded,
                        max_marks=q["marks"],
                    )
                )
                session.add(
                    Attempt(
                        user_id=user["id"],
                        question_id=q["id"],
                        topic_id=q["topic_id"],
                        student_answer=student_ans,
                        is_correct=res.is_correct,
                        hints_used=0,
                        time_seconds=max(1, duration // len(quiz["questions"])),
                    )
                )
                graded_rows.append({"question": q, "student_answer": student_ans, "result": res, "awarded": awarded})

            assessment.score = total_score
            assessment.max_score = total_max
            session.commit()

        quiz["submitted"] = True
        quiz["score"] = total_score
        quiz["max_score"] = total_max
        quiz["duration"] = duration
        quiz["graded_rows"] = graded_rows
        st.rerun()

    if c_cancel.button("Cancel Assessment", use_container_width=True):
        del st.session_state["active_quiz"]
        st.rerun()
else:
    # Graded Results & Mark-Scheme Review
    pct = round((quiz["score"] / quiz["max_score"]) * 100, 1) if quiz["max_score"] else 0.0
    st.subheader(f"📊 Assessment Results: {quiz['title']}")
    m1, m2, m3 = st.columns(3)
    m1.metric("Final Score", f"{quiz['score']} / {quiz['max_score']}")
    m2.metric("Percentage", f"{pct}%")
    m3.metric("Time Taken", f"{quiz['duration'] // 60}m {quiz['duration'] % 60}s")

    if pct >= 80:
        st.success("🌟 Strong exam-ready performance! Check your updated Evaluation Dashboard.")
    elif pct >= 50:
        st.warning("👍 Solid progress — review the missed mark schemes below to push past 80%.")
    else:
        st.error("📚 Good diagnostic run — revisit the worked examples for the missed topics and ask the AI Tutor.")

    for idx, row in enumerate(quiz["graded_rows"], start=1):
        q = row["question"]
        res = row["result"]
        icon = "✅" if res.is_correct else "❌"
        with st.expander(f"{icon} Question {idx} — {row['awarded']}/{q['marks']} marks", expanded=not res.is_correct):
            st.latex(q["prompt_latex"])
            st.markdown(f"**Your answer:** `{row['student_answer'] or '(blank)'}`")
            st.markdown(f"**Feedback:** {res.feedback}")
            st.markdown("**Mark Scheme Solution:**")
            st.latex(q["solution_latex"])

    c1, c2 = st.columns(2)
    if c1.button("Take Another Assessment", type="primary", use_container_width=True):
        del st.session_state["active_quiz"]
        st.rerun()
    c2.page_link("pages/4_Evaluation.py", label="View Learning Evaluation →", use_container_width=True)
