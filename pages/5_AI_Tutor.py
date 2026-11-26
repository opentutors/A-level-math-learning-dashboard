"""Page 5: High-Accuracy Neuro-Symbolic AI Tutor (Gemini Tool-Calling + SymPy/SciPy Engine)."""

from __future__ import annotations

import importlib
import os

import streamlit as st

import core.symbolic_solver
import core.tutor_service
from core.auth import render_sidebar_account
from core.database import Topic, get_session

# Hot-reload solver & tutor modules so running Streamlit sessions always use latest code
importlib.reload(core.symbolic_solver)
importlib.reload(core.tutor_service)

from core.tutor_service import (  # noqa: E402
    clear_tutor_history,
    generate_tutor_reply,
    get_daily_limit,
    get_recent_messages,
    get_today_message_count,
    save_tutor_message,
)

st.set_page_config(page_title="AI Tutor | A-Level Maths", page_icon="🤖", layout="wide")
user = render_sidebar_account()

st.title("🤖 High-Precision A-Level Mathematics AI Tutor")
st.caption(
    "Neuro-symbolic tutoring: combines **SymPy & SciPy exact computation** with **Gemini tool-calling** "
    "to verify algebra, calculus, distributions, and mechanics step by step."
)

with get_session() as session:
    topics = session.query(Topic).order_by(Topic.id).all()

# Sidebar Tutor Configuration
with st.sidebar:
    st.markdown("#### ⚙️ AI Tutor Controls")
    tutor_style_label = st.radio(
        "Response Style",
        ["📘 Full Worked Solution", "🧭 Hints Only (Socratic)"],
        index=0,
        help="Full Worked Solution shows every step and the final answer; Hints Only guides you without spoiling the answer.",
    )
    tutor_style = "worked_solution" if "Worked" in tutor_style_label else "socratic"

    model_choice = st.selectbox(
        "Gemini Model",
        ["gemini-2.5-flash", "gemini-2.5-pro"],
        index=0,
        help="gemini-2.5-pro provides deeper multi-step reasoning for Year 13 proofs & differential equations.",
    )

    session_api_key = st.text_input(
        "Gemini API Key (optional override)",
        type="password",
        value=st.session_state.get("session_gemini_key", ""),
        help="Leave blank to use GEMINI_API_KEY from .env or run the deterministic SymPy/SciPy engine offline.",
    )
    st.session_state["session_gemini_key"] = session_api_key

    active_key = (session_api_key or os.getenv("GEMINI_API_KEY", "")).strip()
    if active_key:
        st.success(f"🟢 **Gemini ({model_choice})** + **SymPy/SciPy Tools**")
    else:
        st.info(
            "🔬 **Offline Symbolic Engine Active** (SymPy + SciPy)\n"
            "Add a `GEMINI_API_KEY` above or in `.env` for natural-language Gemini reasoning."
        )

    used = get_today_message_count(user["id"])
    limit = get_daily_limit()
    st.progress(min(1.0, used / limit), text=f"Daily usage: {used} / {limit} messages")
    st.caption("🔒 Privacy: Your name and email are never sent to external AI models.")

    if st.button("🗑️ Clear Chat History", use_container_width=True):
        clear_tutor_history(user["id"])
        st.rerun()

# Active Question Context (if launched from Practice page)
tutor_ctx = st.session_state.get("tutor_context")
topic_names = ["General A-Level Maths"] + [t.title for t in topics]
default_topic_idx = 0
if tutor_ctx and tutor_ctx.get("topic_title") in topic_names:
    default_topic_idx = topic_names.index(tutor_ctx["topic_title"])

selected_topic_name = st.selectbox("Focus Topic", topic_names, index=default_topic_idx)
selected_topic_obj = next((t for t in topics if t.title == selected_topic_name), None)

if tutor_ctx:
    with st.container(border=True):
        c1, c2 = st.columns([4, 1])
        c1.markdown(f"**Active Practice Question ({tutor_ctx.get('topic_title', '')}):**")
        if c2.button("Clear Context", use_container_width=True):
            del st.session_state["tutor_context"]
            st.rerun()
        st.latex(tutor_ctx["prompt_latex"])
        st.caption("Tip: Type `my answer is ...` to have SymPy check your expression and diagnose any sign or constant errors!")

# Quick Verified Prompt Chips
st.caption("Try verified math queries:")
q1, q2, q3, q4 = st.columns(4)
quick_prompt = None
if q1.button("Tangent to x³ - 3x² + 2x + 5 at x=2", use_container_width=True):
    quick_prompt = "tangent to y = x^3 - 3x^2 + 2x + 5 at x = 2"
if q2.button("∫₁³ (3x² - 4x + 2) dx", use_container_width=True):
    quick_prompt = "integrate 3x^2 - 4x + 2 from 1 to 3"
if q3.button("X ~ N(50, 4²), find P(X > 56)", use_container_width=True):
    quick_prompt = "Given X ~ N(50, 4^2), find P(X > 56)"
if q4.button("Complete square: 2x² - 12x + 11", use_container_width=True):
    quick_prompt = "complete the square 2x^2 - 12x + 11"

# Display Chat History
recent = get_recent_messages(user["id"], limit=30)
if not recent:
    with st.chat_message("assistant"):
        st.markdown(
            "Hello! I'm your **Neuro-Symbolic A-Level Mathematics Tutor**. "
            "Every algebra, calculus, probability, and kinematics calculation is verified with **SymPy & SciPy**.\n\n"
            "Paste a problem, ask for a step-by-step hint, or share your working to check for sign/method errors!"
        )

for msg in recent:
    with st.chat_message("user" if msg.sender == "user" else "assistant"):
        st.markdown(msg.content)

# Chat Input
typed_prompt = st.chat_input("Ask an A-Level Maths problem or paste your working (e.g. 'solve 2x^2 - 5x - 3 = 0')...")
prompt = quick_prompt or typed_prompt

if prompt:
    with st.chat_message("user"):
        st.markdown(prompt)

    history_payload = [
        {"role": "user" if m.sender == "user" else "assistant", "content": m.content}
        for m in recent[-10:]
    ]

    reply, mode = generate_tutor_reply(
        user_id=user["id"],
        user_message=prompt,
        topic_title=selected_topic_name,
        question_context=tutor_ctx,
        history=history_payload,
        api_key_override=active_key or None,
        tutor_style=tutor_style,
        model_override=model_choice,
    )

    with st.chat_message("assistant"):
        st.markdown(reply)

    if mode != "rate_limited":
        topic_id = selected_topic_obj.id if selected_topic_obj else None
        save_tutor_message(user["id"], "user", prompt, topic_id=topic_id)
        save_tutor_message(user["id"], "assistant", reply, topic_id=topic_id)
        st.rerun()
