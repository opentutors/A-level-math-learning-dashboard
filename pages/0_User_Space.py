"""Page 0: Personal User Space — Profile, Study Goals, Private Revision Notes, Activity & Security."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pandas as pd
import streamlit as st

from core.analytics import get_student_evaluation
from core.auth import change_user_password, render_sidebar_account
from core.database import Attempt, Topic, User, UserNote, get_session

st.set_page_config(page_title="My User Space | A-Level Maths", page_icon="👤", layout="wide")
session_user = render_sidebar_account()

with get_session() as session:
    db_user = session.get(User, session_user["id"])
    topics = session.query(Topic).order_by(Topic.id).all()
    week_ago = datetime.now(timezone.utc) - timedelta(days=7)
    weekly_attempts = (
        session.query(Attempt)
        .filter(Attempt.user_id == session_user["id"], Attempt.created_at >= week_ago)
        .count()
    )
    recent_attempts = (
        session.query(Attempt)
        .filter(Attempt.user_id == session_user["id"])
        .order_by(Attempt.created_at.desc())
        .limit(50)
        .all()
    )
    user_notes = (
        session.query(UserNote)
        .filter(UserNote.user_id == session_user["id"])
        .order_by(UserNote.updated_at.desc())
        .all()
    )

if db_user is None:
    st.error("Account not found. Please sign in again.")
    st.stop()

eval_data = get_student_evaluation(db_user.id)
topic_titles_by_id = {t.id: t.title for t in topics}

# Top Profile Banner
st.title(f"👤 {db_user.display_name}'s User Space")
role_label = "Teacher" if db_user.role == "teacher" else "Student"
verified_badge = "✅ Email Verified" if db_user.is_verified else "⏳ Pending Verification"
member_since = db_user.created_at.strftime("%Y-%m-%d") if db_user.created_at else "Today"
st.caption(
    f"{verified_badge} · **{role_label}** · `{db_user.email}` · "
    f"Exam Board: **{db_user.target_exam_board}** · Target Grade: **{db_user.target_grade}** · "
    f"Member since {member_since}"
)
if db_user.study_bio:
    st.markdown(f"*{db_user.study_bio}*")

# Weekly Goal + Key Stats
goal = max(1, int(db_user.weekly_goal or 15))
k1, k2, k3, k4 = st.columns(4)
k1.metric("Weekly Practice Goal", f"{weekly_attempts} / {goal}")
k2.metric("Overall Accuracy", f"{eval_data['overall_accuracy']}%")
k3.metric("Saved Study Notes", len(user_notes))
k4.metric("Assessments Completed", eval_data["assessments_count"])

st.progress(min(1.0, weekly_attempts / goal), text=f"Weekly goal progress: {min(100, int((weekly_attempts / goal) * 100))}%")

st.divider()

tab_notes, tab_activity, tab_profile, tab_security = st.tabs(
    ["📝 My Study Notes", "📊 My Recent Activity", "⚙️ Profile & Goals", "🔒 Password & Security"]
)

with tab_notes:
    st.subheader("Personal Revision Notes & Formula Scratchpad")
    st.caption("Private to your account. Supports Markdown and LaTeX math (`$...$` and `$$...$$`).")

    topic_choices = {"General / All Topics": None, **{f"{t.title} ({t.strand})": t.id for t in topics}}
    with st.form("add_note_form", clear_on_submit=True):
        n_col1, n_col2 = st.columns([2, 1.5])
        note_title = n_col1.text_input("Note Title", placeholder="e.g. Integration by Parts Formula & Tips")
        note_topic_label = n_col2.selectbox("Linked Topic", list(topic_choices.keys()))
        note_content = st.text_area(
            "Note Content (Markdown & LaTeX supported)",
            placeholder=r"Remember: $\int u \frac{dv}{dx}\,dx = uv - \int v \frac{du}{dx}\,dx$ (LIATE rule).",
            height=110,
        )
        if st.form_submit_button("💾 Save Note", type="primary"):
            if not note_title.strip():
                st.error("Please enter a note title.")
            else:
                with get_session() as session:
                    session.add(
                        UserNote(
                            user_id=db_user.id,
                            topic_id=topic_choices[note_topic_label],
                            title=note_title.strip(),
                            content=note_content.strip(),
                            updated_at=datetime.now(timezone.utc),
                        )
                    )
                    session.commit()
                st.success("Note saved to your User Space!")
                st.rerun()

    if not user_notes:
        st.info("No saved notes yet — add your first formula card or revision reminder above.")
    else:
        for note in user_notes:
            linked = topic_titles_by_id.get(note.topic_id, "General") if note.topic_id else "General"
            ts = note.updated_at.strftime("%Y-%m-%d %H:%M") if note.updated_at else ""
            with st.container(border=True):
                h1, h2 = st.columns([5, 1])
                h1.markdown(f"**{note.title}** &nbsp; `{linked}` · *{ts}*")
                if h2.button("🗑️ Delete", key=f"del_note_{note.id}", use_container_width=True):
                    with get_session() as session:
                        db_n = session.get(UserNote, note.id)
                        if db_n and db_n.user_id == db_user.id:
                            session.delete(db_n)
                            session.commit()
                    st.rerun()
                if note.content:
                    st.markdown(note.content)

with tab_activity:
    st.subheader("Your Recent Practice Activity")
    if not recent_attempts:
        st.info("No practice attempts recorded yet.")
        st.page_link("pages/2_Practice.py", label="Start Online Practice →")
    else:
        rows = [
            {
                "Date": a.created_at.strftime("%Y-%m-%d %H:%M") if a.created_at else "",
                "Topic": topic_titles_by_id.get(a.topic_id, str(a.topic_id)),
                "Your Answer": a.student_answer,
                "Result": "✅ Correct" if a.is_correct else "❌ Incorrect",
                "Hints Used": a.hints_used,
                "Time (s)": a.time_seconds,
            }
            for a in recent_attempts
        ]
        act_df = pd.DataFrame(rows)
        st.dataframe(act_df, use_container_width=True, hide_index=True)

        csv_bytes = act_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            "⬇️ Export My Practice History (CSV)",
            data=csv_bytes,
            file_name="my_alevel_maths_history.csv",
            mime="text/csv",
        )

    st.divider()
    st.subheader("🎯 Your Top Revision Recommendations")
    for rec in eval_data["recommendations"][:3]:
        st.markdown(f"- {rec}")

with tab_profile:
    st.subheader("Profile & Study Preferences")
    exam_boards = ["General A-Level", "Edexcel", "AQA", "OCR", "OCR MEI", "CIE (Cambridge International)"]
    grades = ["A*", "A", "B", "C", "Pass / Explore"]

    with st.form("update_profile_form"):
        new_name = st.text_input("Display Name", value=db_user.display_name)
        p1, p2, p3 = st.columns(3)
        board_idx = exam_boards.index(db_user.target_exam_board) if db_user.target_exam_board in exam_boards else 0
        grade_idx = grades.index(db_user.target_grade) if db_user.target_grade in grades else 0
        new_board = p1.selectbox("Target Exam Board", exam_boards, index=board_idx)
        new_grade = p2.selectbox("Target Grade", grades, index=grade_idx)
        new_goal = p3.number_input("Weekly Practice Goal (questions)", min_value=1, max_value=200, value=int(db_user.weekly_goal or 15))
        new_bio = st.text_area("Study Focus / Bio", value=db_user.study_bio or "", placeholder="e.g. Focusing on Year 13 Integration & Mechanics for June exams.")

        if st.form_submit_button("💾 Save Profile", type="primary"):
            if not new_name.strip():
                st.error("Display name cannot be empty.")
            else:
                with get_session() as session:
                    u = session.get(User, db_user.id)
                    if u:
                        u.display_name = new_name.strip()
                        u.target_exam_board = new_board
                        u.target_grade = new_grade
                        u.weekly_goal = int(new_goal)
                        u.study_bio = new_bio.strip()
                        session.commit()
                st.session_state["user"]["display_name"] = new_name.strip()
                st.success("Profile updated!")
                st.rerun()

with tab_security:
    st.subheader("Change Password")
    st.caption(
        "Password requirements: **≥ 6 characters**, at least **1 uppercase letter (A-Z)**, "
        "**1 lowercase letter (a-z)**, and **1 number (0-9)**."
    )
    with st.form("change_pw_form", clear_on_submit=True):
        cur_pw = st.text_input("Current Password", type="password")
        new_pw = st.text_input("New Password", type="password")
        conf_pw = st.text_input("Confirm New Password", type="password")
        if st.form_submit_button("🔑 Update Password", type="primary"):
            ok, msg = change_user_password(db_user.id, cur_pw, new_pw, conf_pw)
            if ok:
                st.success(msg)
            else:
                st.error(msg)
