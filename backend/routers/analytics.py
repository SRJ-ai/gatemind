from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from database import get_db, QuizAttemptDB, TopicDB, UserDB, UserProfileDB, QuestionDB
from auth import get_current_user, require_admin

router = APIRouter()


@router.get("/analytics/{user_id}")
def student_analytics(user_id: int, db: Session = Depends(get_db)):
    """Student-facing analytics."""
    attempts = db.query(QuizAttemptDB).filter(
        QuizAttemptDB.user_id == user_id
    ).order_by(QuizAttemptDB.completed_at.desc()).all()

    # By subject
    by_subject = (
        db.query(QuizAttemptDB.subject, func.avg(QuizAttemptDB.accuracy_pct), func.count(QuizAttemptDB.id))
        .filter(QuizAttemptDB.user_id == user_id)
        .group_by(QuizAttemptDB.subject)
        .all()
    )

    # Mastery levels
    uid_str = str(user_id)
    topics = db.query(TopicDB).filter(TopicDB.user_id == uid_str).all()
    weak_subjects = [t.name for t in topics if t.mastery_level < 0.4]

    # Accuracy trend (last 10)
    last_10 = attempts[:10]
    accuracy_trend = [{"subject": a.subject, "accuracy": a.accuracy_pct, "date": a.completed_at} for a in last_10]

    return {
        "total_attempts": len(attempts),
        "avg_accuracy": round(sum(a.accuracy_pct for a in attempts) / len(attempts), 1) if attempts else 0,
        "by_subject": [{"subject": s, "avg_accuracy": round(a, 1), "attempts": c} for s, a, c in by_subject],
        "weak_subjects": weak_subjects,
        "accuracy_trend": accuracy_trend,
        "attempt_history": [
            {"id": a.id, "subject": a.subject, "score": a.score, "total": a.total,
             "accuracy_pct": a.accuracy_pct, "time_taken": a.time_taken_seconds,
             "completed_at": a.completed_at}
            for a in attempts[:20]
        ]
    }


@router.get("/analytics/admin/overview")
def admin_overview(db: Session = Depends(get_db), user=Depends(require_admin)):
    """Admin analytics overview."""
    # All students
    students = db.query(UserDB).filter(UserDB.role == "student").all()
    student_stats = []
    for s in students:
        attempts = db.query(QuizAttemptDB).filter(QuizAttemptDB.user_id == s.id).all()
        avg_acc = round(sum(a.accuracy_pct for a in attempts) / len(attempts), 1) if attempts else 0
        student_stats.append({
            "user_id": s.id, "name": s.name, "email": s.email,
            "total_attempts": len(attempts), "avg_accuracy": avg_acc
        })

    # Cohort weak subjects
    cohort_by_subject = (
        db.query(QuizAttemptDB.subject, func.avg(QuizAttemptDB.accuracy_pct))
        .group_by(QuizAttemptDB.subject).all()
    )
    weak_subjects = [s for s, a in cohort_by_subject if a < 50]

    # Question stats
    question_counts = (
        db.query(QuestionDB.subject, func.count(QuestionDB.id))
        .group_by(QuestionDB.subject).all()
    )

    return {
        "students": student_stats,
        "cohort_weak_subjects": weak_subjects,
        "question_counts": [{"subject": s, "count": c} for s, c in question_counts],
        "total_questions": db.query(QuestionDB).count(),
        "total_students": len(students)
    }
