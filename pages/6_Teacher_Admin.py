"""Page 6: Teacher & Admin Overview — Class Analytics, Question Authoring & Issue Reports."""

from __future__ import annotations

import json

import pandas as pd
import plotly.express as px
import streamlit as st
from sqlalchemy import text

from core.analytics import get_class_overview
from core.auth import render_sidebar_account
from core.database import IssueReport, Question, Topic, get_engine, get_session

st.set_page_config(page_title="Teacher Dashboard | A-Level Maths", page_icon="👩‍🏫", layout="wide")
user = render_sidebar_account()

st.title("👩‍🏫 Teacher & Admin Dashboard")

if user["role"] != "teacher":
    st.warning(
        "This page is restricted to **Teachers**. Click **Sign Out** in the left sidebar and sign in "
        "with a Teacher account (or click **Try Demo Teacher**)."
    )
    st.stop()

overview = get_class_overview()

# Top KPIs
c1, c2, c3, c4 = st.columns(4)
c1.metric("Registered Students", overview["total_students"])
c2.metric("Total Practice Attempts", overview["total_attempts"])
c3.metric("Assessments Completed", overview["total_assessments"])
open_reports = [r for r in overview["reports"] if r.status == "open"]
c4.metric("Open Issue Reports", len(open_reports))

st.divider()

tab_class, tab_author, tab_issues, tab_db = st.tabs(
    ["📊 Class Mastery", "➕ Add Question", "🚩 Issue Reports", "🗄️ Database Explorer"]
)

with tab_class:
    col1, col2 = st.columns([1.2, 1])
    with col1:
        st.subheader("Student Progress Summary")
        if not overview["students_df"].empty:
            st.dataframe(overview["students_df"], use_container_width=True, hide_index=True)
        else:
            st.info("No students registered yet.")

    with col2:
        st.subheader("Class Accuracy by Topic")
        topics_df = overview["topics_df"]
        if not topics_df.empty:
            fig = px.bar(
                topics_df,
                x="Topic",
                y="Class Accuracy (%)",
                color="Strand",
                range_y=[0, 105],
                text="Class Accuracy (%)",
            )
            fig.update_traces(texttemplate="%{text:.0f}%", textposition="outside")
            fig.update_layout(height=340, margin=dict(l=10, r=10, t=20, b=20))
            st.plotly_chart(fig, use_container_width=True)

with tab_author:
    st.subheader("Add a New Curated Question")
    with get_session() as session:
        topics = session.query(Topic).order_by(Topic.id).all()

    topic_map = {f"{t.title} ({t.strand})": t.id for t in topics}
    with st.form("add_question_form", clear_on_submit=True):
        f1, f2, f3, f4 = st.columns([2, 1, 1, 1])
        t_label = f1.selectbox("Topic", list(topic_map.keys()))
        diff = f2.selectbox("Difficulty", ["Easy", "Exam-style", "Challenge"])
        qtype = f3.selectbox("Grading Type", ["symbolic", "numeric", "integral", "mcq"])
        marks = f4.number_input("Marks", min_value=1, max_value=10, value=2)

        prompt_latex = st.text_area(
            "Question Prompt (LaTeX)",
            placeholder=r"\text{Differentiate } y = 5x^3 - 2x \text{ with respect to } x.",
        )
        correct_expr = st.text_input("Expected Answer (SymPy expression or MCQ text)", placeholder="15*x**2 - 2")
        format_hint = st.text_input("Answer Format Hint", placeholder="Enter an expression in x")
        hint_1 = st.text_input("Hint 1", placeholder="Apply the power rule to each term.")
        hint_2 = st.text_input("Hint 2 (optional)")
        solution_latex = st.text_area("Worked Solution (LaTeX)", placeholder=r"\frac{dy}{dx} = 15x^2 - 2")
        choices_raw = st.text_input("MCQ Choices (comma-separated, only if Grading Type = mcq)")

        submitted = st.form_submit_button("💾 Save Question to Bank", type="primary")
        if submitted:
            if not prompt_latex.strip() or not correct_expr.strip():
                st.error("Prompt and Expected Answer are required.")
            else:
                hints_list = [h.strip() for h in [hint_1, hint_2] if h.strip()]
                choices_list = [c.strip() for c in choices_raw.split(",") if c.strip()] if qtype == "mcq" else None
                with get_session() as session:
                    session.add(
                        Question(
                            topic_id=topic_map[t_label],
                            difficulty=diff,
                            question_type=qtype,
                            prompt_latex=prompt_latex.strip(),
                            correct_expr=correct_expr.strip(),
                            answer_format_hint=format_hint.strip(),
                            choices_json=json.dumps(choices_list) if choices_list else None,
                            hints_json=json.dumps(hints_list),
                            solution_latex=solution_latex.strip(),
                            marks=int(marks),
                        )
                    )
                    session.commit()
                st.success("Question added to the practice & assessment bank!")

with tab_issues:
    st.subheader("Student-Reported Issues")
    reports = overview["reports"]
    if not reports:
        st.success("No issue reports logged.")
    else:
        for r in reports:
            with st.container(border=True):
                left, right = st.columns([4, 1])
                badge = "🔴 Open" if r.status == "open" else "🟢 Resolved"
                left.markdown(
                    f"{badge} · **Report #{r.id}** (Question ID: `{r.question_id or 'Generated'}`) · "
                    f"*{r.created_at.strftime('%Y-%m-%d %H:%M') if r.created_at else ''}*"
                )
                left.write(r.description)
                if r.status == "open":
                    if right.button("Mark Resolved", key=f"resolve_{r.id}", use_container_width=True):
                        with get_session() as session:
                            db_r = session.get(IssueReport, r.id)
                            if db_r:
                                db_r.status = "resolved"
                                session.commit()
                        st.rerun()

with tab_db:
    st.subheader("🗄️ Database Explorer & CSV Export")
    st.caption("Inspect live database tables safely (password hashes are automatically excluded).")

    ALLOWED_TABLES = [
        "users",
        "topics",
        "questions",
        "attempts",
        "assessments",
        "assessment_items",
        "tutor_messages",
        "issue_reports",
    ]
    selected_table = st.selectbox("Select Table", ALLOWED_TABLES)
    row_limit = st.slider("Max rows to preview", 10, 500, 100, 10)

    engine = get_engine()
    with engine.connect() as conn:
        df = pd.read_sql_query(text(f"SELECT * FROM {selected_table} ORDER BY id DESC LIMIT :lim"), conn, params={"lim": row_limit})

    for sensitive_col in ("password_hash", "verification_token"):
        if sensitive_col in df.columns:
            df = df.drop(columns=[sensitive_col])

    st.caption(f"Showing **{len(df)}** row(s) from `{selected_table}`")
    st.dataframe(df, use_container_width=True, hide_index=True)

    if not df.empty:
        csv_bytes = df.to_csv(index=False).encode("utf-8")
        st.download_button(
            label=f"⬇️ Download {selected_table}.csv",
            data=csv_bytes,
            file_name=f"{selected_table}.csv",
            mime="text/csv",
        )
