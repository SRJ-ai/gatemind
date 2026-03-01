"""
Seed realistic demo data for all student accounts.
Only runs if QuizAttemptDB table is empty.
"""
import json
from datetime import datetime, timedelta
from database import (
    QuizAttemptDB, ChatMessageDB, UserProfileDB, TopicDB,
    SessionDB, PlanMetaDB,
)


def seed_demo_data(db):
    """Seed demo data for student accounts."""
    if db.query(QuizAttemptDB).count() > 0:
        return

    now = datetime.utcnow()

    # ── Student 1 (user_id=2) ─────────────────────────────────────────
    # Weak in OS and TOC, average in others
    student1_attempts = [
        ("OS", 2, 5, 40.0),
        ("OS", 3, 5, 60.0),
        ("DSA", 3, 5, 60.0),
        ("DSA", 4, 5, 80.0),
        ("TOC", 1, 5, 20.0),
        ("TOC", 2, 5, 40.0),
        ("Math", 3, 5, 60.0),
        ("CN", 2, 5, 40.0),
    ]
    for i, (subject, score, total, accuracy) in enumerate(student1_attempts):
        db.add(QuizAttemptDB(
            user_id=2, subject=subject, difficulty="mixed",
            score=score, total=total, accuracy_pct=accuracy,
            completed_at=(now - timedelta(days=len(student1_attempts) - i)).isoformat(),
        ))

    # Chat messages for student 1
    s1_chats = [
        ("user", "I'm weak in OS, what should I focus on?"),
        ("assistant", "Based on your quiz history, your OS mastery is at 50%. I recommend focusing on:\n\n• Page replacement algorithms (FIFO, LRU, Optimal)\n• Process scheduling (SJF, Priority, Round Robin)\n• Deadlock concepts (Banker's algorithm)\n\nTry a quiz on these topics to improve!"),
        ("user", "How many days do I have left?"),
        ("assistant", "You have 30 days remaining with 4 hours/day available. That's 120 total study hours. With your current pace, you can cover 6 pending topics. I'd recommend increasing study time to 5 hours on weekends for better coverage."),
        ("user", "/showweakareas"),
        ("assistant", "Your weak areas based on quiz performance:\n\n🔴 OS — 50% accuracy (Needs immediate attention)\n🔴 TOC — 30% accuracy (Critical weakness)\n🟡 CN — 40% accuracy (Below target)\n\nStrong areas: DSA (70%), Math (60%)\n\nRecommendation: Dedicate 2 hours daily to OS and TOC for the next week."),
    ]
    for role, content in s1_chats:
        db.add(ChatMessageDB(user_id=2, role=role, content=content))

    # ── Student 2 (user_id=3) ─────────────────────────────────────────
    # Well-rounded, slightly above average
    student2_attempts = [
        ("Math", 4, 5, 80.0),
        ("Math", 4, 5, 80.0),
        ("Math", 3, 5, 60.0),
        ("DM", 4, 5, 80.0),
        ("DM", 3, 5, 60.0),
        ("CN", 3, 5, 60.0),
        ("CN", 4, 5, 80.0),
        ("CN", 3, 5, 60.0),
        ("OS", 3, 5, 60.0),
        ("DSA", 4, 5, 80.0),
        ("DSA", 3, 5, 60.0),
        ("TOC", 3, 5, 60.0),
    ]
    for i, (subject, score, total, accuracy) in enumerate(student2_attempts):
        db.add(QuizAttemptDB(
            user_id=3, subject=subject, difficulty="mixed",
            score=score, total=total, accuracy_pct=accuracy,
            completed_at=(now - timedelta(days=len(student2_attempts) - i)).isoformat(),
        ))

    s2_chats = [
        ("user", "Give me a study plan for the next 2 weeks"),
        ("assistant", "Here's your optimized 2-week plan:\n\nWeek 1 (Theory Heavy):\n• Mon-Tue: OS (Process management, Memory management)\n• Wed-Thu: DBMS (Normalization, SQL, Transactions)\n• Fri-Sat: DSA (Graph algorithms, DP)\n\nWeek 2 (PYQ Focus):\n• Mon-Tue: TOC (Regular languages, CFG, Turing machines)\n• Wed-Thu: CN (TCP/IP, Subnetting)\n• Fri-Sat: Full mock tests + review\n\nYour current accuracy is 68% — aim for 75%+ by exam day!"),
    ]
    for role, content in s2_chats:
        db.add(ChatMessageDB(user_id=3, role=role, content=content))

    # ── Topper (user_id=4) ────────────────────────────────────────────
    # High performer across all subjects
    topper_subjects = ["OS", "TOC", "DSA", "DM", "Math", "CN", "COA", "DBMS", "CD", "Aptitude"]
    import random
    random.seed(42)  # Deterministic
    for i, subject in enumerate(topper_subjects):
        # 2-3 attempts per subject, mostly 4-5/5
        for j in range(random.choice([2, 3])):
            score = random.choice([4, 4, 5, 5, 5])
            db.add(QuizAttemptDB(
                user_id=4, subject=subject, difficulty="mixed",
                score=score, total=5, accuracy_pct=score * 20.0,
                completed_at=(now - timedelta(days=30 - i * 3 + j)).isoformat(),
            ))

    s4_chats = [
        ("user", "What are my stats?"),
        ("assistant", "Great performance! 📊\n\n• Overall accuracy: 82%\n• Strong in: All subjects above 75%\n• Total quizzes taken: 25\n• Best subject: DSA (95%)\n\nYou're on track for a top score! Focus on mock tests now for time management practice."),
        ("user", "Should I revise anything?"),
        ("assistant", "With your strong foundation, focus on:\n\n1. Previous year questions (last 5 years)\n2. Full-length mock tests (1 every 2 days)\n3. Quick revision of formulas in Math, DM\n4. Edge cases in COA (pipeline hazards) and CD (parsing tables)\n\nYour readiness score is 71/100 — with focused revision, you'll hit 85+ easily!"),
        ("user", "/startquiz COA"),
        ("assistant", "Ready to quiz on COA! Use the Quiz feature from your dashboard to start."),
        ("user", "Give me tips for GATE day"),
        ("assistant", "GATE Day Strategy:\n\n⏰ Time Management:\n• 30 mins for 1-mark Qs (attempt all)\n• 2 hrs for 2-mark Qs (skip if stuck > 3 min)\n• Last 30 min: review flagged Qs\n\n📝 Section Priority:\n• Start with your strongest: DSA, Math\n• Then: OS, DBMS, CN\n• Save TOC, Aptitude for last\n\n🎯 Negative Marking:\n• Only guess if you can eliminate 2 options\n• Leave blank if completely unsure\n\nYou've got this! 🏆"),
    ]
    for role, content in s4_chats:
        db.add(ChatMessageDB(user_id=4, role=role, content=content))

    db.commit()
    print(f"[SEED] Demo data seeded: quiz attempts and chat messages for 3 students")
