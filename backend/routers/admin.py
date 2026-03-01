from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database import get_db, QuestionDB, QuizAttemptDB, UserDB
from auth import require_admin
from pydantic import BaseModel
from typing import Optional

router = APIRouter()


class QuestionInput(BaseModel):
    subject: str
    year: Optional[int] = None
    difficulty: str = "medium"
    question_text: str
    option_a: str
    option_b: str
    option_c: str
    option_d: str
    correct_answer: str
    explanation: str = ""
    concept_ref: Optional[str] = None


@router.get("/questions")
def list_questions(subject: str = None, difficulty: str = None, year: int = None,
                   db: Session = Depends(get_db), user: UserDB = Depends(require_admin)):
    q = db.query(QuestionDB)
    if subject:
        q = q.filter(QuestionDB.subject == subject)
    if difficulty:
        q = q.filter(QuestionDB.difficulty == difficulty)
    if year:
        q = q.filter(QuestionDB.year == year)
    return [
        {
            "id": r.id, "subject": r.subject, "year": r.year,
            "difficulty": r.difficulty, "question_text": r.question_text,
            "option_a": r.option_a, "option_b": r.option_b,
            "option_c": r.option_c, "option_d": r.option_d,
            "correct_answer": r.correct_answer,
            "explanation": r.explanation, "concept_ref": r.concept_ref
        }
        for r in q.all()
    ]


@router.post("/questions")
def add_question(body: QuestionInput, db: Session = Depends(get_db),
                 user: UserDB = Depends(require_admin)):
    q = QuestionDB(**body.dict(), created_by=user.id)
    db.add(q)
    db.commit()
    db.refresh(q)
    return {"id": q.id, "status": "created"}


@router.put("/questions/{qid}")
def edit_question(qid: int, body: QuestionInput, db: Session = Depends(get_db),
                  user: UserDB = Depends(require_admin)):
    q = db.query(QuestionDB).filter(QuestionDB.id == qid).first()
    if not q:
        raise HTTPException(404, "Question not found")
    for k, v in body.dict().items():
        setattr(q, k, v)
    db.commit()
    return {"id": q.id, "status": "updated"}


@router.delete("/questions/{qid}")
def delete_question(qid: int, db: Session = Depends(get_db),
                    user: UserDB = Depends(require_admin)):
    q = db.query(QuestionDB).filter(QuestionDB.id == qid).first()
    if not q:
        raise HTTPException(404, "Question not found")
    db.delete(q)
    db.commit()
    return {"status": "deleted"}


@router.get("/analytics")
def admin_analytics(db: Session = Depends(get_db),
                    user: UserDB = Depends(require_admin)):
    from sqlalchemy import func
    attempts = db.query(QuizAttemptDB).all()
    total = len(attempts)
    by_subject = (
        db.query(QuizAttemptDB.subject, func.avg(QuizAttemptDB.accuracy_pct))
        .group_by(QuizAttemptDB.subject)
        .all()
    )
    return {
        "total_attempts": total,
        "by_subject": [{"subject": s, "avg_accuracy": round(a, 1)} for s, a in by_subject],
        "total_questions": db.query(QuestionDB).count(),
        "total_students": db.query(UserDB).filter(UserDB.role == "student").count(),
    }


class GeneratePYQInput(BaseModel):
    subject: str = "all"
    count: int = 10


SUBJECT_MAP = {
    "os": "OS", "toc": "TOC", "dsa": "DSA", "dm": "DM",
    "math": "Math", "cn": "CN", "coa": "COA", "dbms": "DBMS",
    "cd": "CD", "aptitude": "Aptitude",
    "operating systems": "OS", "data structures": "DSA",
    "computer networks": "CN", "compiler design": "CD",
    "discrete math": "DM", "computer organization": "COA",
    "all": "all",
}

ALL_SUBJECTS = ["OS", "TOC", "DSA", "DM", "Math", "CN", "COA", "DBMS", "CD", "Aptitude"]


@router.post("/generate-pyqs")
async def generate_pyqs(body: GeneratePYQInput, db: Session = Depends(get_db)):
    """Auto-generate GATE PYQ-style questions using Gemini and insert them into the DB."""
    import os, json, re
    from llm import generate_text

    api_key = os.getenv("NVIDIA_API_KEY", "")
    if not api_key:
        raise HTTPException(500, "NVIDIA_API_KEY not set")

    normalized = SUBJECT_MAP.get(body.subject.lower(), body.subject)
    subjects = ALL_SUBJECTS if normalized == "all" else [normalized]
    per_subject = max(1, body.count // len(subjects))
    added = 0

    for subject in subjects:
        # Get existing questions to avoid duplicates
        existing = db.query(QuestionDB.question_text).filter(
            QuestionDB.subject == subject
        ).all()
        existing_texts = {q[0][:50].lower() for q in existing}

        prompt = (
            f"Generate exactly {per_subject} GATE CSE Previous Year Question (PYQ) style "
            f"multiple choice questions on: {subject}.\n"
            f"Make them realistic GATE-level difficulty with proper technical depth.\n"
            f"Vary difficulty (easy/medium/hard) and cover different subtopics.\n"
            f"Include a realistic year (2018-2024) for each question.\n"
            f"Return a JSON array only, no markdown, no explanation:\n"
            f'[{{"subject": "{subject}", "year": 2023, "difficulty": "medium", '
            f'"question_text": "...", "option_a": "...", "option_b": "...", '
            f'"option_c": "...", "option_d": "...", "correct_answer": "A", '
            f'"explanation": "concise explanation", "concept_ref": "Topic — Subtopic"}}]'
        )

        try:
            text = generate_text(prompt)
            text = text.strip()
            text = re.sub(r'^```(?:json)?\s*|\s*```$', '', text, flags=re.MULTILINE).strip()
            questions = json.loads(text)

            for q_data in questions[:per_subject]:
                # Skip duplicates
                if q_data.get("question_text", "")[:50].lower() in existing_texts:
                    continue

                q = QuestionDB(
                    subject=subject,
                    year=q_data.get("year"),
                    difficulty=q_data.get("difficulty", "medium"),
                    question_text=q_data.get("question_text", ""),
                    option_a=q_data.get("option_a", ""),
                    option_b=q_data.get("option_b", ""),
                    option_c=q_data.get("option_c", ""),
                    option_d=q_data.get("option_d", ""),
                    correct_answer=q_data.get("correct_answer", "A"),
                    explanation=q_data.get("explanation", ""),
                    concept_ref=q_data.get("concept_ref", ""),
                    created_by=0,  # System-generated
                )
                db.add(q)
                added += 1
        except Exception as e:
            print(f"[PYQ GEN] Error for {subject}: {e}")
            continue

    db.commit()
    total = db.query(QuestionDB).count()

    return {
        "subject": normalized,
        "added": added,
        "total": total,
        "message": f"Generated {added} PYQ-style questions"
    }
