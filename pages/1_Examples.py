"""Page 1: Interactive Worked Examples & Plotly Mathematical Visualizers for all 15 A-Level topics."""

from __future__ import annotations

import numpy as np
import plotly.graph_objects as go
import scipy.stats as stats
import streamlit as st

from core.auth import render_sidebar_account
from core.database import load_syllabus_json

st.set_page_config(page_title="Example Demonstrations | A-Level Maths", page_icon="📖", layout="wide")
render_sidebar_account()

st.title("📖 Interactive Example Demonstrations")
st.caption(
    "Master A-Level exam technique with step-by-step A/A* worked solutions, examiner tips, "
    "common-pitfall warnings, and live Plotly visualizers across all 15 topics."
)

syllabus = load_syllabus_json()
all_topics = syllabus["topics"]
total_examples_all = sum(len(t.get("examples", [])) for t in all_topics)
total_astar_all = sum(
    1 for t in all_topics for ex in t.get("examples", []) if "A*" in ex.get("level", "")
)
total_exam_all = sum(
    1 for t in all_topics for ex in t.get("examples", []) if "Exam-Standard" in ex.get("level", "")
)

# Top summary bar
k1, k2, k3, k4 = st.columns(4)
k1.metric("Total Worked Examples", total_examples_all)
k2.metric("A-Level Topics Covered", len(all_topics))
k3.metric("Exam-Standard (Grade A)", total_exam_all)
k4.metric("A* Challenge Examples", total_astar_all)

st.divider()

c_strand, c_topic, c_level = st.columns([1.2, 2.2, 1.3])
strand_choice = c_strand.selectbox("Strand", ["All Strands", "Pure Mathematics", "Statistics", "Mechanics"])
filtered_topics = (
    all_topics if strand_choice == "All Strands" else [t for t in all_topics if t["strand"] == strand_choice]
)
topic_map = {
    f"{t['title']} ({t['year_level']}) · {len(t.get('examples', []))} examples": t
    for t in filtered_topics
}
selected_label = c_topic.selectbox("Choose Topic", list(topic_map.keys()))
topic = topic_map[selected_label]

all_topic_examples = topic.get("examples", [])
available_levels = ["All Levels", "Core (Grade B–A)", "Exam-Standard (Grade A)", "A* Challenge"]
level_choice = c_level.selectbox("Target Grade Level", available_levels)

search_col, count_col = st.columns([3, 1.2])
search_query = search_col.text_input(
    "Search examples in this topic",
    placeholder="Filter by keyword or subtopic (e.g. partial fractions, contradiction, ladder, continuity)...",
    label_visibility="collapsed",
)

indexed_examples = list(enumerate(all_topic_examples))
if level_choice != "All Levels":
    indexed_examples = [
        (i, ex) for i, ex in indexed_examples if ex.get("level", "Core (Grade B–A)") == level_choice
    ]
if search_query.strip():
    q_low = search_query.strip().lower()
    indexed_examples = [
        (i, ex)
        for i, ex in indexed_examples
        if q_low in ex.get("title", "").lower()
        or q_low in ex.get("subtopic", "").lower()
        or q_low in ex.get("problem_latex", "").lower()
        or q_low in ex.get("exam_tip", "").lower()
    ]

count_col.markdown(
    f"<div style='padding-top: 0.45rem; text-align: right;'>Showing <b>{len(indexed_examples)}</b> of <b>{len(all_topic_examples)}</b> examples</div>",
    unsafe_allow_html=True,
)
st.markdown(f"*{topic['description']}*")

level_badges = {
    "Core (Grade B–A)": "🟢 Core (Grade B–A)",
    "Exam-Standard (Grade A)": "🔵 Exam-Standard (Grade A)",
    "A* Challenge": "🟣 A* Challenge",
}


def _step_inc(key: str, max_steps: int) -> None:
    st.session_state[key] = min(max_steps, st.session_state.get(key, 1) + 1)


def _step_set(key: str, val: int) -> None:
    st.session_state[key] = val


def _nav_delta(key: str, delta: int, max_idx: int) -> None:
    st.session_state[key] = max(0, min(max_idx, st.session_state.get(key, 0) + delta))


active_example = None
if indexed_examples:
    nav_key = f"ex_nav_{topic['code']}_{level_choice}_{search_query.strip().lower()}"
    if nav_key not in st.session_state or st.session_state[nav_key] >= len(indexed_examples):
        st.session_state[nav_key] = 0

    nav_prev, nav_sel, nav_next = st.columns([0.8, 4.4, 0.8])
    nav_prev.button(
        "← Prev",
        use_container_width=True,
        disabled=st.session_state[nav_key] <= 0,
        on_click=_nav_delta,
        args=(nav_key, -1, len(indexed_examples) - 1),
    )

    def _fmt_example(pos: int) -> str:
        _, ex = indexed_examples[pos]
        lvl = ex.get("level", "Core (Grade B–A)")
        tag = "A*" if "A*" in lvl else ("Grade A" if "Exam" in lvl else "Core")
        marks_str = f" · {ex['marks']}m" if ex.get("marks") else ""
        return f"Example {pos + 1}/{len(indexed_examples)} [{tag}{marks_str}] — {ex['title']}"

    sel_pos = nav_sel.selectbox(
        "Select Worked Example",
        range(len(indexed_examples)),
        format_func=_fmt_example,
        key=nav_key,
        label_visibility="collapsed",
    )
    nav_next.button(
        "Next →",
        use_container_width=True,
        disabled=st.session_state[nav_key] >= len(indexed_examples) - 1,
        on_click=_nav_delta,
        args=(nav_key, 1, len(indexed_examples) - 1),
    )

    orig_idx, example = indexed_examples[sel_pos]
    active_example = example

    with st.container(border=True):
        lvl = example.get("level", "Core (Grade B–A)")
        badge = level_badges.get(lvl, lvl)
        subtopic = example.get("subtopic", topic["title"])
        marks = example.get("marks")
        meta_parts = [badge, f"**Subtopic:** {subtopic}"]
        if marks:
            meta_parts.append(f"📝 **{marks} marks**")
        st.caption(" · ".join(meta_parts))
        st.markdown(f"### {example['title']}")
        st.latex(example["problem_latex"])

        if example.get("key_formula"):
            with st.expander("🔑 Key Formula / Method Reminder (try before revealing steps)", expanded=False):
                st.latex(example["key_formula"])

        step_key = f"ex_step_{topic['code']}_{orig_idx}"
        total_steps = len(example["steps"])
        if step_key not in st.session_state:
            st.session_state[step_key] = 1
        elif st.session_state[step_key] > total_steps:
            st.session_state[step_key] = total_steps

        shown_steps = st.session_state[step_key]
        c1, c2, c3, c4 = st.columns([1.2, 1.2, 1.0, 2.0])
        c1.button(
            "Reveal Next Step",
            disabled=shown_steps >= total_steps,
            use_container_width=True,
            on_click=_step_inc,
            args=(step_key, total_steps),
        )
        c2.button(
            "Show All Steps",
            disabled=shown_steps >= total_steps,
            use_container_width=True,
            on_click=_step_set,
            args=(step_key, total_steps),
        )
        c3.button(
            "Reset Steps",
            disabled=shown_steps <= 1,
            use_container_width=True,
            on_click=_step_set,
            args=(step_key, 1),
        )
        c4.progress(shown_steps / total_steps, text=f"Step {shown_steps} of {total_steps}")

        for step in example["steps"][:shown_steps]:
            st.markdown(f"**{step['heading']}**")
            st.latex(step["latex"])

        if shown_steps >= total_steps:
            if example.get("exam_tip"):
                st.success(f"💡 **Examiner Tip:** {example['exam_tip']}")
            if example.get("common_pitfall"):
                st.warning(f"⚠️ **Common Pitfall to Avoid:** {example['common_pitfall']}")

        act_l, act_r = st.columns(2)
        act_l.page_link("pages/2_Practice.py", label="✏️ Practice this topic →", use_container_width=True)
        act_r.page_link("pages/5_AI_Tutor.py", label="🤖 Ask AI Tutor about this method →", use_container_width=True)

    with st.expander(f"📋 Quick Index: All {len(all_topic_examples)} Examples in {topic['title']}", expanded=False):
        for idx_i, ex_item in enumerate(all_topic_examples, start=1):
            lvl_i = level_badges.get(ex_item.get("level", ""), ex_item.get("level", ""))
            sub_i = ex_item.get("subtopic", "")
            m_i = f" ({ex_item['marks']} marks)" if ex_item.get("marks") else ""
            st.markdown(f"**{idx_i}. {ex_item['title']}** — {lvl_i} · `{sub_i}`{m_i}")
else:
    st.info("No worked examples match your current grade-level or keyword filter. Try selecting **All Levels** or clearing the search box.")

st.divider()
st.subheader("🎛️ Interactive Mathematical Explorer")

viz_type = (
    active_example.get("visualizer")
    if active_example and active_example.get("visualizer")
    else (all_topic_examples[0].get("visualizer", "quadratic") if all_topic_examples else "quadratic")
)

if viz_type == "proof":
    col_ctrl, col_plot = st.columns([1, 2])
    with col_ctrl:
        st.markdown("**Factor Theorem: $f(x) = (x - r_1)(x - r_2)(x - r_3)$**")
        r1 = st.slider("Root r₁", -4.0, 4.0, -1.0, 0.5)
        r2 = st.slider("Root r₂", -4.0, 4.0, 2.0, 0.5)
        r3 = st.slider("Root r₃", -4.0, 4.0, 3.0, 0.5)
        test_x = st.slider("Test value a (check f(a))", -4.5, 4.5, 2.0, 0.5)
        fa = (test_x - r1) * (test_x - r2) * (test_x - r3)
        st.metric(f"Remainder f({test_x:g})", f"{fa:.2f}")
        if np.isclose(fa, 0):
            st.success(f"Since f({test_x:g}) = 0, (x - ({test_x:g})) is a factor!")
        else:
            st.info("Not a root yet—move 'a' onto a root to see f(a) = 0.")
    with col_plot:
        xs = np.linspace(-5, 5, 300)
        ys = (xs - r1) * (xs - r2) * (xs - r3)
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", name="f(x)", line=dict(width=3)))
        fig.add_trace(go.Scatter(x=[r1, r2, r3], y=[0, 0, 0], mode="markers", name="Roots", marker=dict(size=10, color="green")))
        fig.add_trace(go.Scatter(x=[test_x], y=[fa], mode="markers", name="Test point (a, f(a))", marker=dict(size=12, color="crimson")))
        fig.add_hline(y=0, line_dash="dash", line_color="gray")
        fig.update_layout(height=400, margin=dict(l=20, r=20, t=20, b=20), xaxis_title="x", yaxis_title="f(x)")
        st.plotly_chart(fig, use_container_width=True)

elif viz_type == "quadratic":
    col_ctrl, col_plot = st.columns([1, 2])
    with col_ctrl:
        st.markdown("**Adjust $y = ax^2 + bx + c$**")
        a = st.slider("Coefficient a", -3.0, 3.0, 2.0, 0.5)
        if a == 0:
            a = 0.5
        b = st.slider("Coefficient b", -12.0, 12.0, -12.0, 1.0)
        c = st.slider("Constant c", -15.0, 15.0, 11.0, 1.0)
        p = b / (2 * a)
        q = c - a * p**2
        disc = b**2 - 4 * a * c
        st.latex(rf"y = {a:g}(x {'+' if p >= 0 else '-'} {abs(p):.2f})^2 {'+' if q >= 0 else '-'} {abs(q):.2f}")
        st.metric("Discriminant Δ = b² - 4ac", f"{disc:.2f}")
        st.metric("Turning Point", f"({-p:.2f}, {q:.2f})")
    with col_plot:
        xs = np.linspace(-p - 6, -p + 6, 300)
        ys = a * xs**2 + b * xs + c
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", name="y = ax² + bx + c", line=dict(width=3)))
        fig.add_trace(go.Scatter(x=[-p], y=[q], mode="markers", name="Turning Point", marker=dict(size=12, color="red")))
        fig.add_hline(y=0, line_dash="dash", line_color="gray")
        fig.add_vline(x=0, line_dash="dash", line_color="gray")
        fig.update_layout(height=400, margin=dict(l=20, r=20, t=20, b=20), xaxis_title="x", yaxis_title="y")
        st.plotly_chart(fig, use_container_width=True)

elif viz_type == "circle":
    col_ctrl, col_plot = st.columns([1, 2])
    with col_ctrl:
        st.markdown("**Circle $(x - a)^2 + (y - b)^2 = r^2$**")
        cx = st.slider("Centre a", -6.0, 6.0, 3.0, 0.5)
        cy = st.slider("Centre b", -6.0, 6.0, -2.0, 0.5)
        r = st.slider("Radius r", 1.0, 8.0, 5.0, 0.5)
        ang_deg = st.slider("Tangent angle θ (°)", 0, 360, 45, 5)
        ang = np.deg2rad(ang_deg)
        px_pt, py_pt = cx + r * np.cos(ang), cy + r * np.sin(ang)
        st.latex(rf"(x {'-' if cx >= 0 else '+'} {abs(cx):g})^2 + (y {'-' if cy >= 0 else '+'} {abs(cy):g})^2 = {r**2:g}")
        st.metric("Point on Circle", f"({px_pt:.2f}, {py_pt:.2f})")
    with col_plot:
        theta = np.linspace(0, 2 * np.pi, 240)
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=cx + r * np.cos(theta), y=cy + r * np.sin(theta), mode="lines", name="Circle", line=dict(width=3)))
        fig.add_trace(go.Scatter(x=[cx, px_pt], y=[cy, py_pt], mode="lines+markers", name="Radius", line=dict(dash="dot", width=2)))
        # Tangent segment perpendicular to radius
        dx, dy = -np.sin(ang), np.cos(ang)
        fig.add_trace(go.Scatter(x=[px_pt - 3 * dx, px_pt + 3 * dx], y=[py_pt - 3 * dy, py_pt + 3 * dy], mode="lines", name="Tangent", line=dict(color="crimson", width=2.5)))
        fig.update_layout(height=420, margin=dict(l=20, r=20, t=20, b=20), yaxis=dict(scaleanchor="x", scaleratio=1))
        st.plotly_chart(fig, use_container_width=True)

elif viz_type == "series":
    col_ctrl, col_plot = st.columns([1, 2])
    with col_ctrl:
        st.markdown("**Geometric Series Convergence**")
        a0 = st.slider("First term a", 1.0, 20.0, 12.0, 1.0)
        r = st.slider("Common ratio r", -0.9, 1.2, 0.5, 0.05)
        n_terms = st.slider("Number of terms n", 3, 25, 12, 1)
        ks = np.arange(1, n_terms + 1)
        terms = a0 * (r ** (ks - 1))
        partial_sums = np.cumsum(terms)
        st.metric(f"Partial Sum S_{n_terms}", f"{partial_sums[-1]:.3f}")
        if abs(r) < 1:
            s_inf = a0 / (1 - r)
            st.success(f"Converges (|r| < 1): S∞ = {s_inf:.3f}")
        else:
            st.warning("Diverges because |r| ≥ 1.")
    with col_plot:
        fig = go.Figure()
        fig.add_trace(go.Bar(x=ks, y=terms, name="Term u_k", opacity=0.5))
        fig.add_trace(go.Scatter(x=ks, y=partial_sums, mode="lines+markers", name="Partial Sum S_k", line=dict(width=3)))
        if abs(r) < 1:
            fig.add_hline(y=a0 / (1 - r), line_dash="dash", line_color="green", annotation_text="S∞")
        fig.update_layout(height=400, margin=dict(l=20, r=20, t=20, b=20), xaxis_title="Term k", yaxis_title="Value")
        st.plotly_chart(fig, use_container_width=True)

elif viz_type == "trig":
    col_ctrl, col_plot = st.columns([1, 2])
    with col_ctrl:
        st.markdown("**Wave $y = A\\sin(Bx + C) + D$ (Radians)**")
        amp = st.slider("Amplitude A", 0.5, 5.0, 2.0, 0.5)
        freq = st.slider("Frequency B", 0.5, 4.0, 1.0, 0.5)
        phase = st.slider("Phase shift C (rad)", -3.14, 3.14, 0.0, 0.25)
        shift = st.slider("Vertical shift D", -3.0, 3.0, 0.0, 0.5)
        st.metric("Period (radians)", f"{2 * np.pi / freq:.2f}")
    with col_plot:
        xs = np.linspace(-2 * np.pi, 2 * np.pi, 400)
        ys = amp * np.sin(freq * xs + phase) + shift
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", name="A sin(Bx + C) + D", line=dict(width=3)))
        fig.add_trace(go.Scatter(x=xs, y=np.sin(xs), mode="lines", name="sin(x)", line=dict(dash="dot", color="gray")))
        fig.update_layout(height=400, margin=dict(l=20, r=20, t=20, b=20), xaxis_title="x (radians)", yaxis_title="y")
        st.plotly_chart(fig, use_container_width=True)

elif viz_type == "explog":
    col_ctrl, col_plot = st.columns([1, 2])
    with col_ctrl:
        st.markdown("**Exponential $y = a e^{kx}$ & Inverse $\\ln(x)$**")
        a_exp = st.slider("Initial value a", 0.5, 5.0, 1.0, 0.5)
        k_exp = st.slider("Growth/decay rate k", -1.5, 1.5, 0.6, 0.1)
        st.info("Positive k models exponential growth; negative k models exponential decay.")
    with col_plot:
        xs = np.linspace(-3, 4, 250)
        xs_pos = np.linspace(0.05, 6, 200)
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=xs, y=a_exp * np.exp(k_exp * xs), mode="lines", name="a e^(kx)", line=dict(width=3)))
        fig.add_trace(go.Scatter(x=xs_pos, y=np.log(xs_pos), mode="lines", name="ln(x)", line=dict(width=2.5, dash="dash")))
        fig.add_trace(go.Scatter(x=[-3, 6], y=[-3, 6], mode="lines", name="y = x", line=dict(dash="dot", color="gray")))
        fig.update_layout(height=400, yaxis_range=[-4, 10], margin=dict(l=20, r=20, t=20, b=20), xaxis_title="x", yaxis_title="y")
        st.plotly_chart(fig, use_container_width=True)

elif viz_type == "calculus":
    col_ctrl, col_plot = st.columns([1, 2])
    with col_ctrl:
        st.markdown("**Explore $f(x) = x^3 - 3x^2 + 2x + 5$**")
        x0 = st.slider("Tangent point x₀", -1.0, 3.5, 2.0, 0.25)
        a_lim, b_lim = st.slider("Integration interval [a, b]", -1.0, 3.5, (0.5, 2.5), 0.25)
        y0 = x0**3 - 3 * x0**2 + 2 * x0 + 5
        grad = 3 * x0**2 - 6 * x0 + 2
        area = (
            (b_lim**4 / 4 - b_lim**3 + b_lim**2 + 5 * b_lim)
            - (a_lim**4 / 4 - a_lim**3 + a_lim**2 + 5 * a_lim)
        )
        st.metric("Gradient f'(x₀)", f"{grad:.2f}")
        st.metric(f"Definite Integral ∫[{a_lim:g}, {b_lim:g}]", f"{area:.2f}")
    with col_plot:
        xs = np.linspace(-1.2, 3.8, 300)
        ys = xs**3 - 3 * xs**2 + 2 * xs + 5
        tx = np.linspace(x0 - 1.2, x0 + 1.2, 50)
        ty = grad * (tx - x0) + y0
        ax_xs = np.linspace(a_lim, b_lim, 120)
        ax_ys = ax_xs**3 - 3 * ax_xs**2 + 2 * ax_xs + 5
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=ax_xs, y=ax_ys, fill="tozeroy", name="Definite Integral Area", opacity=0.35))
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", name="f(x)", line=dict(width=3)))
        fig.add_trace(go.Scatter(x=tx, y=ty, mode="lines", name="Tangent Line", line=dict(dash="dash", width=2.5, color="crimson")))
        fig.add_trace(go.Scatter(x=[x0], y=[y0], mode="markers", name="(x₀, y₀)", marker=dict(size=10, color="crimson")))
        fig.update_layout(height=400, margin=dict(l=20, r=20, t=20, b=20), xaxis_title="x", yaxis_title="f(x)")
        st.plotly_chart(fig, use_container_width=True)

elif viz_type == "numerical":
    col_ctrl, col_plot = st.columns([1, 2])
    with col_ctrl:
        st.markdown("**Newton-Raphson on $f(x) = x^3 - 2x - 5$**")
        x0 = st.slider("Initial guess x₀", 1.2, 3.5, 2.5, 0.1)
        iters = st.slider("Iterations", 1, 5, 3, 1)
        pts = [x0]
        cur = x0
        for _ in range(iters):
            f_val = cur**3 - 2 * cur - 5
            df_val = 3 * cur**2 - 2
            cur = cur - f_val / df_val
            pts.append(cur)
        for i, val in enumerate(pts):
            st.caption(f"$x_{i} = {val:.6f}$")
    with col_plot:
        xs = np.linspace(1.0, 3.6, 250)
        ys = xs**3 - 2 * xs - 5
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", name="f(x) = x³ - 2x - 5", line=dict(width=3)))
        for i in range(len(pts) - 1):
            xi, xnext = pts[i], pts[i + 1]
            yi = xi**3 - 2 * xi - 5
            fig.add_trace(go.Scatter(x=[xi, xnext], y=[yi, 0], mode="lines+markers", name=f"Tangent {i+1}", line=dict(dash="dash")))
        fig.add_hline(y=0, line_color="gray")
        fig.update_layout(height=400, margin=dict(l=20, r=20, t=20, b=20), xaxis_title="x", yaxis_title="f(x)")
        st.plotly_chart(fig, use_container_width=True)

elif viz_type == "vectors":
    col_ctrl, col_plot = st.columns([1, 2])
    with col_ctrl:
        st.markdown("**2D Vector Addition $\\mathbf{a} + \\mathbf{b}$**")
        ax = st.slider("a_x", -5.0, 5.0, 3.0, 0.5)
        ay = st.slider("a_y", -5.0, 5.0, 2.0, 0.5)
        bx = st.slider("b_x", -5.0, 5.0, -1.0, 0.5)
        by = st.slider("b_y", -5.0, 5.0, 4.0, 0.5)
        rx, ry = ax + bx, ay + by
        st.metric("Resultant a + b", f"({rx:g}, {ry:g})")
        st.metric("Magnitude |a + b|", f"{np.hypot(rx, ry):.2f}")
    with col_plot:
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=[0, ax], y=[0, ay], mode="lines+markers", name="a", line=dict(width=3, color="#2563EB")))
        fig.add_trace(go.Scatter(x=[ax, rx], y=[ay, ry], mode="lines+markers", name="b (placed at tip of a)", line=dict(width=3, color="#16A34A")))
        fig.add_trace(go.Scatter(x=[0, rx], y=[0, ry], mode="lines+markers", name="a + b", line=dict(width=4, dash="dash", color="crimson")))
        fig.update_layout(height=400, margin=dict(l=20, r=20, t=20, b=20), yaxis=dict(scaleanchor="x", scaleratio=1))
        st.plotly_chart(fig, use_container_width=True)

elif viz_type == "correlation":
    col_ctrl, col_plot = st.columns([1, 2])
    with col_ctrl:
        st.markdown("**PMCC Correlation & Regression Line**")
        slope = st.slider("True slope", -2.0, 2.0, 1.2, 0.2)
        noise = st.slider("Data scatter (noise σ)", 0.2, 6.0, 1.5, 0.2)
        rng = np.random.default_rng(42)
        xs = np.linspace(1, 10, 30)
        ys = 2.0 + slope * xs + rng.normal(0, noise, size=len(xs))
        r_val, _ = stats.pearsonr(xs, ys)
        fit_m, fit_c = np.polyfit(xs, ys, 1)
        st.metric("Pearson PMCC (r)", f"{r_val:.3f}")
        st.latex(rf"\hat{{y}} = {fit_m:.2f}x {'+' if fit_c >= 0 else '-'} {abs(fit_c):.2f}")
    with col_plot:
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="markers", name="Data points", marker=dict(size=9)))
        fig.add_trace(go.Scatter(x=xs, y=fit_m * xs + fit_c, mode="lines", name="Regression Line", line=dict(width=3, color="crimson")))
        fig.update_layout(height=400, margin=dict(l=20, r=20, t=20, b=20), xaxis_title="x", yaxis_title="y")
        st.plotly_chart(fig, use_container_width=True)

elif viz_type == "normal":
    col_ctrl, col_plot = st.columns([1, 2])
    with col_ctrl:
        st.markdown("**Explore $X \\sim N(\\mu, \\sigma^2)$**")
        mu = st.slider("Mean μ", 0.0, 100.0, 50.0, 5.0)
        sigma = st.slider("Standard deviation σ", 1.0, 20.0, 4.0, 1.0)
        x_cut = st.slider("Cutoff value x", mu - 3.5 * sigma, mu + 3.5 * sigma, mu + 1.5 * sigma, 0.5)
        z = (x_cut - mu) / sigma
        p_less = stats.norm.cdf(x_cut, loc=mu, scale=sigma)
        st.metric("Standardized z-score", f"{z:.2f}")
        st.metric("P(X < x)", f"{p_less:.4f}")
        st.metric("P(X > x)", f"{1.0 - p_less:.4f}")
    with col_plot:
        xs = np.linspace(mu - 4 * sigma, mu + 4 * sigma, 300)
        ys = stats.norm.pdf(xs, loc=mu, scale=sigma)
        shade_x = xs[xs <= x_cut]
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=shade_x, y=stats.norm.pdf(shade_x, loc=mu, scale=sigma), fill="tozeroy", name="P(X < x)", opacity=0.4))
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", name="Normal PDF", line=dict(width=3)))
        fig.add_vline(x=x_cut, line_dash="dash", line_color="crimson")
        fig.update_layout(height=400, margin=dict(l=20, r=20, t=20, b=20), xaxis_title="X", yaxis_title="Density")
        st.plotly_chart(fig, use_container_width=True)

elif viz_type == "hypothesis":
    col_ctrl, col_plot = st.columns([1, 2])
    with col_ctrl:
        st.markdown("**Normal Mean Hypothesis Test ($H_0: \\mu = 50$)**")
        alpha = st.selectbox("Significance level α", [0.10, 0.05, 0.01], index=1)
        tail = st.radio("Test type", ["One-tailed (upper)", "Two-tailed"], horizontal=True)
        z_obs = st.slider("Observed z-test statistic", -3.5, 3.5, 2.0, 0.1)
        z_crit = stats.norm.ppf(1 - alpha) if tail.startswith("One") else stats.norm.ppf(1 - alpha / 2)
        reject = (z_obs >= z_crit) if tail.startswith("One") else (abs(z_obs) >= z_crit)
        st.metric("Critical z value", f"±{z_crit:.3f}" if tail.startswith("Two") else f"+{z_crit:.3f}")
        if reject:
            st.error("In Critical Region → Reject H₀")
        else:
            st.success("Outside Critical Region → Do not reject H₀")
    with col_plot:
        zs = np.linspace(-4, 4, 300)
        pdf = stats.norm.pdf(zs)
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=zs, y=pdf, mode="lines", name="Standard Normal Z", line=dict(width=3)))
        hi = zs[zs >= z_crit]
        fig.add_trace(go.Scatter(x=hi, y=stats.norm.pdf(hi), fill="tozeroy", name="Critical Region", fillcolor="rgba(220,38,38,0.35)", line=dict(color="crimson")))
        if tail.startswith("Two"):
            lo = zs[zs <= -z_crit]
            fig.add_trace(go.Scatter(x=lo, y=stats.norm.pdf(lo), fill="tozeroy", name="Lower Critical Region", fillcolor="rgba(220,38,38,0.35)", line=dict(color="crimson")))
        fig.add_vline(x=z_obs, line_dash="dash", line_color="#2563EB", annotation_text="z_obs")
        fig.update_layout(height=400, margin=dict(l=20, r=20, t=20, b=20), xaxis_title="z", yaxis_title="Density")
        st.plotly_chart(fig, use_container_width=True)

elif viz_type == "kinematics":
    col_ctrl, col_plot = st.columns([1, 2])
    with col_ctrl:
        st.markdown("**Explore SUVAT Constant Acceleration**")
        u = st.slider("Initial velocity u (m/s)", 0.0, 30.0, 4.0, 1.0)
        a = st.slider("Acceleration a (m/s²)", -10.0, 10.0, 3.0, 0.5)
        t_max = st.slider("Time t (s)", 1.0, 15.0, 6.0, 0.5)
        st.metric("Final Velocity v = u + at", f"{u + a * t_max:.2f} m/s")
        st.metric("Displacement s = ut + ½at²", f"{u * t_max + 0.5 * a * t_max**2:.2f} m")
    with col_plot:
        ts = np.linspace(0, t_max, 150)
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=ts, y=u + a * ts, fill="tozeroy", name="Velocity v(t)", opacity=0.3, line=dict(width=3)))
        fig.add_trace(go.Scatter(x=ts, y=u * ts + 0.5 * a * ts**2, mode="lines", name="Displacement s(t)", line=dict(width=2.5, dash="dot")))
        fig.update_layout(height=400, margin=dict(l=20, r=20, t=20, b=20), xaxis_title="Time t (s)", yaxis_title="Value")
        st.plotly_chart(fig, use_container_width=True)

elif viz_type == "forces":
    col_ctrl, col_plot = st.columns([1, 2])
    with col_ctrl:
        st.markdown("**Rough Inclined Plane ($g = 9.8\\,\\text{m s}^{-2}$)**")
        mass = st.slider("Mass m (kg)", 1.0, 20.0, 5.0, 1.0)
        angle = st.slider("Slope angle θ (°)", 5, 60, 30, 5)
        mu = st.slider("Coefficient of friction μ", 0.0, 1.0, 0.2, 0.05)
        rad = np.deg2rad(angle)
        w_par = mass * 9.8 * np.sin(rad)
        r_norm = mass * 9.8 * np.cos(rad)
        f_max = mu * r_norm
        acc = max(0.0, (w_par - f_max) / mass)
        st.metric("Normal Reaction R", f"{r_norm:.2f} N")
        st.metric("Max Friction μR", f"{f_max:.2f} N")
        st.metric("Acceleration Down Slope", f"{acc:.2f} m/s²")
    with col_plot:
        fig = go.Figure(
            data=[
                go.Bar(
                    x=["mg sin(θ) (Down Slope)", "Limiting Friction μR", "Normal Reaction R"],
                    y=[w_par, f_max, r_norm],
                    marker_color=["#2563EB", "#DC2626", "#16A34A"],
                    text=[f"{w_par:.1f} N", f"{f_max:.1f} N", f"{r_norm:.1f} N"],
                    textposition="outside",
                )
            ]
        )
        fig.update_layout(height=400, margin=dict(l=20, r=20, t=30, b=20), yaxis_title="Force (N)")
        st.plotly_chart(fig, use_container_width=True)

elif viz_type == "moments":
    col_ctrl, col_plot = st.columns([1, 2])
    with col_ctrl:
        st.markdown("**Uniform Beam on Supports A (x=0) & B (x=L)**")
        L = st.slider("Beam length L (m)", 4.0, 10.0, 6.0, 1.0)
        w_beam = st.slider("Beam weight (N)", 40.0, 200.0, 120.0, 20.0)
        w_load = st.slider("Extra load (N)", 0.0, 160.0, 60.0, 10.0)
        x_load = st.slider("Load distance from A (m)", 0.0, L, 2.0, 0.5)
        rb = (w_beam * (L / 2) + w_load * x_load) / L
        ra = w_beam + w_load - rb
        st.metric("Reaction R_A", f"{ra:.1f} N")
        st.metric("Reaction R_B", f"{rb:.1f} N")
    with col_plot:
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=[0, L], y=[0, 0], mode="lines", name="Beam AB", line=dict(width=10, color="#374151")))
        fig.add_trace(go.Bar(x=[0, L], y=[ra, rb], width=0.25, name="Upward Reactions R_A, R_B", marker_color="#16A34A"))
        fig.add_trace(go.Bar(x=[L / 2, x_load], y=[-w_beam, -w_load], width=0.25, name="Downward Weights", marker_color="#DC2626"))
        fig.update_layout(height=400, margin=dict(l=20, r=20, t=20, b=20), xaxis_title="Position along beam (m)", yaxis_title="Vertical Force (N)")
        st.plotly_chart(fig, use_container_width=True)
