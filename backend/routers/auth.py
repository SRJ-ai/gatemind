from fastapi import APIRouter, Depends, HTTPException, Response, Request
from sqlalchemy.orm import Session
from pydantic import BaseModel
from database import get_db, UserDB, AuthSessionDB
from auth import verify_password, create_session, get_current_user

router = APIRouter()


class LoginInput(BaseModel):
    email: str
    password: str


@router.post("/login")
def login(body: LoginInput, response: Response, db: Session = Depends(get_db)):
    user = db.query(UserDB).filter(UserDB.email == body.email).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    session_id = create_session(db, user.id)
    response.set_cookie(
        key="session_id", value=session_id,
        httponly=True, samesite="lax", max_age=86400
    )
    return {"user_id": user.id, "email": user.email, "name": user.name, "role": user.role}


@router.post("/logout")
def logout(response: Response, request: Request = None, db: Session = Depends(get_db)):
    session_id = request.cookies.get("session_id") if request else None
    if session_id:
        db.query(AuthSessionDB).filter(AuthSessionDB.session_id == session_id).delete()
        db.commit()
    response.delete_cookie("session_id")
    return {"ok": True}


@router.get("/me")
def me(user: UserDB = Depends(get_current_user)):
    return {"user_id": user.id, "email": user.email, "name": user.name, "role": user.role}
