"""Learning analytics, topic mastery scoring, and weak-area recommendations."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any

import pandas as pd

from core.database import Assessment, Attempt, IssueReport, Topic, User, get_session


@dataclass
class TopicMastery:
    topic_id: int
    code: str
    strand: str
    title: str
    attempts: int
    correct: int
    accuracy_pct: float
    avg_time_sec: float
    avg_hints: float
    status: str  # Strong | Developing | Needs Revision | Not Started


def classify_mastery(attempts: int, accuracy_pct: float) -> str:
    if attempts == 0:
        return "Not Started"
    if accuracy_pct >= 80.0:
        return "Strong"
    if accuracy_pct >= 50.0:
        return "Developing"
    return "Needs Revision"


def get_student_evaluation(user_id: int, database_url: str | None = None) -> dict[str, Any]:
    """Compute full learning evaluation metrics for a student."""
    with get_session(database_url) as session:
        topics = session.query(Topic).order_by(Topic.id).all()
        attempts = (
            session.query(Attempt)
            .filter(Attempt.user_id == user_id)
            .order_by(Attempt.created_at.asc())
            .all()
        )
        assessments = (
            session.query(Assessment)
            .filter(Assessment.user_id == user_id)
            .order_by(Assessment.completed_at.desc())
            .all()
        )

    total_attempts = len(attempts)
    total_correct = sum(1 for a in attempts if a.is_correct)
    overall_accuracy = round((total_correct / total_attempts) * 100, 1) if total_attempts else 0.0

    assess_scores = [
        (a.score / a.max_score) * 100 for a in assessments if a.max_score and a.max_score > 0
    ]
    avg_assessment_pct = round(sum(assess_scores) / len(assess_scores), 1) if assess_scores else 0.0

    by_topic: dict[int, list[Attempt]] = defaultdict(list)
    for a in attempts:
        by_topic[a.topic_id].append(a)

    mastery_list: list[TopicMastery] = []
    for t in topics:
        t_attempts = by_topic.get(t.id, [])
        n = len(t_attempts)
        c = sum(1 for a in t_attempts if a.is_correct)
        acc = round((c / n) * 100, 1) if n else 0.0
        avg_t = round(sum(a.time_seconds for a in t_attempts) / n, 1) if n else 0.0
        avg_h = round(sum(a.hints_used for a in t_attempts) / n, 2) if n else 0.0
        mastery_list.append(
            TopicMastery(
                topic_id=t.id,
                code=t.code,
                strand=t.strand,
                title=t.title,
                attempts=n,
                correct=c,
                accuracy_pct=acc,
                avg_time_sec=avg_t,
                avg_hints=avg_h,
                status=classify_mastery(n, acc),
            )
        )

    # Daily accuracy trend DataFrame
    trend_rows = []
    by_day: dict[str, list[Attempt]] = defaultdict(list)
    for a in attempts:
        day_str = a.created_at.strftime("%Y-%m-%d") if a.created_at else "Today"
        by_day[day_str].append(a)
    for day, day_attempts in sorted(by_day.items()):
        c = sum(1 for a in day_attempts if a.is_correct)
        trend_rows.append(
            {
                "Date": day,
                "Attempts": len(day_attempts),
                "Correct": c,
                "Accuracy (%)": round((c / len(day_attempts)) * 100, 1),
            }
        )
    trend_df = pd.DataFrame(trend_rows)

    # Actionable recommendations ordered by highest priority
    recommendations = build_recommendations(mastery_list)

    return {
        "total_attempts": total_attempts,
        "total_correct": total_correct,
        "overall_accuracy": overall_accuracy,
        "assessments_count": len(assessments),
        "avg_assessment_pct": avg_assessment_pct,
        "active_days": len(by_day),
        "mastery": mastery_list,
        "trend_df": trend_df,
        "assessments": assessments,
        "recommendations": recommendations,
    }


def build_recommendations(mastery_list: list[TopicMastery]) -> list[str]:
    """Generate personalized study recommendations from topic mastery data."""
    recs: list[str] = []
    needs_rev = sorted(
        [m for m in mastery_list if m.status == "Needs Revision"],
        key=lambda m: m.accuracy_pct,
    )
    developing = sorted(
        [m for m in mastery_list if m.status == "Developing"],
        key=lambda m: m.accuracy_pct,
    )
    not_started = [m for m in mastery_list if m.status == "Not Started"]

    for m in needs_rev:
        recs.append(
            f"**Priority Revision — {m.title}** ({m.accuracy_pct}% accuracy): "
            f"Revisit the worked examples and try 3–5 Easy/Exam-style practice questions with the AI Tutor."
        )
    for m in developing:
        recs.append(
            f"**Consolidate — {m.title}** ({m.accuracy_pct}% accuracy): "
            f"Practice Exam-style and Challenge problems to push mastery above 80%."
        )
    for m in not_started[:2]:
        recs.append(
            f"**Start Next — {m.title} ({m.strand})**: "
            f"Explore the interactive demonstration before attempting your first practice set."
        )

    if not recs:
        recs.append(
            "**Excellent Mastery!** All covered topics are above 80%. Take a mixed timed assessment to test exam readiness."
        )
    return recs


def get_class_overview(database_url: str | None = None) -> dict[str, Any]:
    """Aggregate student performance across all students for the Teacher/Admin view."""
    with get_session(database_url) as session:
        students = session.query(User).filter(User.role == "student").order_by(User.display_name).all()
        topics = session.query(Topic).order_by(Topic.id).all()
        attempts = session.query(Attempt).all()
        assessments = session.query(Assessment).all()
        reports = session.query(IssueReport).order_by(IssueReport.created_at.desc()).all()

    student_rows = []
    for s in students:
        s_att = [a for a in attempts if a.user_id == s.id]
        s_ok = sum(1 for a in s_att if a.is_correct)
        s_acc = round((s_ok / len(s_att)) * 100, 1) if s_att else 0.0
        s_ass = [a for a in assessments if a.user_id == s.id]
        student_rows.append(
            {
                "Student": s.display_name,
                "Email": s.email,
                "Practice Attempts": len(s_att),
                "Accuracy (%)": s_acc,
                "Assessments Taken": len(s_ass),
            }
        )

    topic_rows = []
    for t in topics:
        t_att = [a for a in attempts if a.topic_id == t.id]
        t_ok = sum(1 for a in t_att if a.is_correct)
        topic_rows.append(
            {
                "Topic": t.title,
                "Strand": t.strand,
                "Total Attempts": len(t_att),
                "Class Accuracy (%)": round((t_ok / len(t_att)) * 100, 1) if t_att else 0.0,
            }
        )

    return {
        "students_df": pd.DataFrame(student_rows),
        "topics_df": pd.DataFrame(topic_rows),
        "reports": reports,
        "total_students": len(students),
        "total_attempts": len(attempts),
        "total_assessments": len(assessments),
    }
