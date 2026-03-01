import bcrypt
import uuid
from datetime import datetime, timedelta
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session
from database import get_db, UserDB, AuthSessionDB


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode(), hashed.encode())


def create_session(db: Session, user_id: int) -> str:
    session_id = str(uuid.uuid4())
    expires = (datetime.utcnow() + timedelta(hours=24)).isoformat()
    db.add(AuthSessionDB(session_id=session_id, user_id=user_id, expires_at=expires))
    db.commit()
    return session_id


def get_current_user(request: Request, db: Session = Depends(get_db)):
    session_id = request.cookies.get("session_id")
    if not session_id:
        raise HTTPException(status_code=401, detail="Not authenticated")
    auth = db.query(AuthSessionDB).filter(AuthSessionDB.session_id == session_id).first()
    if not auth or auth.expires_at < datetime.utcnow().isoformat():
        raise HTTPException(status_code=401, detail="Session expired")
    user = db.query(UserDB).filter(UserDB.id == auth.user_id).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user


def require_admin(user: UserDB = Depends(get_current_user)):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


def seed_users(db: Session):
    if db.query(UserDB).count() > 0:
        return
    accounts = [
        ("admin@gatemind.com", "admin@123", "Admin", "admin"),
        ("student1@gatemind.com", "student@123", "Student One", "student"),
        ("student2@gatemind.com", "student@123", "Student Two", "student"),
        ("topper@gatemind.com", "topper@123", "Topper", "student"),
    ]
    for email, pwd, name, role in accounts:
        db.add(UserDB(email=email, password_hash=hash_password(pwd), name=name, role=role))
    db.commit()
    print(f"[SEED] Created {len(accounts)} user accounts")
