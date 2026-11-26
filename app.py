"""Main entry point for the A-Level Mathematics Online Teaching Platform."""

from __future__ import annotations

import streamlit as st

from core.analytics import get_student_evaluation
from core.auth import render_sidebar_account
from core.database import Topic, get_session, load_syllabus_json

st.set_page_config(
    page_title="A-Level Maths Hub",
    page_icon="📐",
    layout="wide",
    initial_sidebar_state="expanded",
)

user = render_sidebar_account()
syllabus = load_syllabus_json()
eval_data = get_student_evaluation(user["id"])

st.title("📐 A-Level Mathematics Teaching & Learning Hub")
head_l, head_r = st.columns([4, 1.2])
head_l.caption(f"Welcome back, **{user['display_name']}** · Aligned with **{syllabus['exam_board']}**")
head_r.page_link("pages/0_User_Space.py", label="👤 Open My User Space", use_container_width=True)

# Top KPI Row
c1, c2, c3, c4 = st.columns(4)
c1.metric("Practice Attempts", eval_data["total_attempts"])
c2.metric("Overall Accuracy", f"{eval_data['overall_accuracy']}%")
c3.metric("Assessments Taken", eval_data["assessments_count"])
c4.metric(
    "Avg. Assessment Score",
    f"{eval_data['avg_assessment_pct']}%" if eval_data["assessments_count"] else "—",
)

st.divider()

# Quick-Launch Navigation Cards
st.subheader("🚀 Start Learning")
col_a, col_b, col_c, col_d, col_e = st.columns(5)

with col_a:
    st.markdown("#### 📖 Examples")
    st.write("Step-by-step LaTeX derivations & interactive Plotly graphs.")
    st.page_link("pages/1_Examples.py", label="Open Examples →", use_container_width=True)

with col_b:
    st.markdown("#### ✏️ Practice")
    st.write("SymPy-graded problems, progressive hints & infinite variants.")
    st.page_link("pages/2_Practice.py", label="Start Practice →", use_container_width=True)

with col_c:
    st.markdown("#### 📝 Assessment")
    st.write("Timed topic quizzes and mixed mock papers with auto-marking.")
    st.page_link("pages/3_Assessment.py", label="Take Quiz →", use_container_width=True)

with col_d:
    st.markdown("#### 📊 Evaluation")
    st.write("Topic mastery heatmap, score trends & revision priorities.")
    st.page_link("pages/4_Evaluation.py", label="View Progress →", use_container_width=True)

with col_e:
    st.markdown("#### 🤖 AI Tutor")
    st.write("Socratic A-Level Maths tutor powered by the Gemini API.")
    st.page_link("pages/5_AI_Tutor.py", label="Ask Tutor →", use_container_width=True)

st.divider()

# Syllabus & Mastery Snapshot grouped by A-Level Strand
st.subheader("📚 Complete A-Level Syllabus Overview")
with get_session() as session:
    topics = session.query(Topic).order_by(Topic.id).all()

mastery_by_code = {m.code: m for m in eval_data["mastery"]}
status_colors = {
    "Strong": "🟢",
    "Developing": "🟡",
    "Needs Revision": "🔴",
    "Not Started": "⚪",
}

strands = ["Pure Mathematics", "Statistics", "Mechanics"]
strand_tabs = st.tabs([
    f"Pure Mathematics ({sum(1 for t in topics if t.strand == 'Pure Mathematics')})",
    f"Statistics ({sum(1 for t in topics if t.strand == 'Statistics')})",
    f"Mechanics ({sum(1 for t in topics if t.strand == 'Mechanics')})",
])

for tab, strand_name in zip(strand_tabs, strands):
    with tab:
        strand_topics = [t for t in topics if t.strand == strand_name]
        cols = st.columns(3)
        for idx, t in enumerate(strand_topics):
            m = mastery_by_code.get(t.code)
            badge = status_colors.get(m.status, "⚪") if m else "⚪"
            acc_txt = f"{m.accuracy_pct}% ({m.correct}/{m.attempts})" if m and m.attempts else "No attempts yet"
            with cols[idx % 3]:
                with st.container(border=True):
                    st.markdown(f"**{t.title}**")
                    st.caption(f"`{t.year_level}` · {t.description}")
                    st.markdown(f"{badge} **{m.status if m else 'Not Started'}** · {acc_txt}")

# Personalized Recommendation Banner
st.divider()
st.subheader("🎯 Recommended Next Step")
for rec in eval_data["recommendations"][:2]:
    st.info(rec)
