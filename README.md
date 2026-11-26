# A-Level Mathematics Online Teaching Platform

A **100% Python** interactive A-Level Mathematics teaching dashboard built with **Streamlit**, **SymPy**, **Plotly**, **SQLAlchemy (SQLite / PostgreSQL)**, and the **Gemini API**.

## Features

- **Example Demonstrations**: Step-by-step LaTeX worked examples with interactive Plotly visualizers (Quadratics, Calculus tangents & area, Normal/Binomial distributions, SUVAT Kinematics).
- **Online Practice**: Topic & difficulty filters, progressive hints, live LaTeX input preview, randomized SymPy question variants, and exact symbolic/numerical grading.
- **Timed Assessments**: Configurable timed quizzes & mixed mock papers with automated marking and detailed review.
- **Learning Evaluation Dashboard**: Topic mastery heatmap, accuracy trends, weak-area detection, and personalized revision recommendations.
- **Socratic AI Tutor**: Context-aware A-Level Maths tutor powered by Gemini API (with an automatic built-in Socratic fallback mode if no API key is configured yet) and per-student daily rate limiting.
- **Teacher / Admin Overview**: Class mastery overview, question bank inspection, and student issue reports.

## Quick Start

```powershell
# 1. Activate virtual environment
.\.venv\Scripts\Activate.ps1

# 2. (Optional) Configure Gemini API key
Copy-Item .env.example .env
# Edit .env and add GEMINI_API_KEY=...

# 3. Run the dashboard
.\.venv\Scripts\python.exe -m streamlit run app.py
```

## Running Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
