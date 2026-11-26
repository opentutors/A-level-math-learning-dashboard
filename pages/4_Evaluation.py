"""Page 4: Learning Evaluation Dashboard — Topic Mastery, Trends & Recommendations."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from core.analytics import get_student_evaluation
from core.auth import render_sidebar_account
from core.database import seed_demo_progress_for_user

st.set_page_config(page_title="Learning Evaluation | A-Level Maths", page_icon="📊", layout="wide")
user = render_sidebar_account()

st.title("📊 Learning Evaluation & Mastery Analytics")
st.caption(f"Personal progress report for **{user['display_name']}**")

eval_data = get_student_evaluation(user["id"])

if eval_data["total_attempts"] == 0:
    st.info(
        "You haven't completed any practice questions or assessments yet. "
        "Start practicing—or click below to load realistic sample data so you can explore the evaluation charts immediately."
    )
    col_a, col_b = st.columns([1, 1])
    if col_a.button("✨ Load Sample Progress Data", type="primary", use_container_width=True):
        seed_demo_progress_for_user(user["id"])
        st.rerun()
    col_b.page_link("pages/2_Practice.py", label="Go to Online Practice →", use_container_width=True)
    st.stop()

# KPI Summary Row
k1, k2, k3, k4 = st.columns(4)
k1.metric("Questions Attempted", eval_data["total_attempts"])
k2.metric("Overall Accuracy", f"{eval_data['overall_accuracy']}%")
k3.metric("Assessments Completed", eval_data["assessments_count"])
k4.metric("Active Study Days", eval_data["active_days"])

st.divider()

# Charts Row: Mastery Bar Chart + Accuracy Trend
col_left, col_right = st.columns(2)

mastery_df = pd.DataFrame(
    [
        {
            "Topic": m.title,
            "Strand": m.strand,
            "Attempts": m.attempts,
            "Correct": m.correct,
            "Accuracy (%)": m.accuracy_pct,
            "Avg Time (s)": m.avg_time_sec,
            "Avg Hints": m.avg_hints,
            "Status": m.status,
        }
        for m in eval_data["mastery"]
    ]
)

color_map = {
    "Strong": "#2ecc71",
    "Developing": "#f39c12",
    "Needs Revision": "#e74c3c",
    "Not Started": "#95a5a6",
}

with col_left:
    st.subheader("🎯 Topic Mastery Breakdown")
    strand_view = st.selectbox("Filter by Strand", ["All Strands", "Pure Mathematics", "Statistics", "Mechanics"], key="eval_strand")
    plot_df = mastery_df if strand_view == "All Strands" else mastery_df[mastery_df["Strand"] == strand_view]
    fig_mastery = px.bar(
        plot_df,
        x="Accuracy (%)",
        y="Topic",
        orientation="h",
        color="Status",
        color_discrete_map=color_map,
        text="Accuracy (%)",
        range_x=[0, 108],
    )
    fig_mastery.update_traces(texttemplate="%{text:.0f}%", textposition="outside")
    fig_mastery.update_layout(
        height=max(360, len(plot_df) * 32),
        margin=dict(l=10, r=20, t=20, b=20),
        yaxis={"categoryorder": "total ascending"},
    )
    st.plotly_chart(fig_mastery, use_container_width=True)

with col_right:
    st.subheader("📈 Accuracy Trend Over Time")
    trend_df = eval_data["trend_df"]
    if not trend_df.empty:
        fig_trend = px.line(
            trend_df,
            x="Date",
            y="Accuracy (%)",
            markers=True,
            range_y=[0, 105],
            hover_data=["Attempts", "Correct"],
        )
        fig_trend.update_traces(line=dict(width=3))
        fig_trend.update_layout(height=340, margin=dict(l=10, r=20, t=20, b=20))
        st.plotly_chart(fig_trend, use_container_width=True)
    else:
        st.info("Complete practice across multiple days to see your trend.")

st.divider()

# Actionable Recommendations
st.subheader("🧭 Personalized Revision Plan")
for rec in eval_data["recommendations"]:
    st.markdown(f"- {rec}")

st.divider()

# Detailed Tables
tab_topics, tab_assess = st.tabs(["Topic Mastery Details", "Assessment History"])

with tab_topics:
    st.dataframe(mastery_df, use_container_width=True, hide_index=True)

with tab_assess:
    assessments = eval_data["assessments"]
    if assessments:
        a_df = pd.DataFrame(
            [
                {
                    "Assessment": a.title,
                    "Score": f"{a.score}/{a.max_score}",
                    "Percentage (%)": round((a.score / a.max_score) * 100, 1) if a.max_score else 0.0,
                    "Duration (min)": max(1, round(a.duration_seconds / 60, 1)),
                    "Completed": a.completed_at.strftime("%Y-%m-%d %H:%M") if a.completed_at else "",
                }
                for a in assessments
            ]
        )
        st.dataframe(a_df, use_container_width=True, hide_index=True)
    else:
        st.info("No timed assessments completed yet.")
