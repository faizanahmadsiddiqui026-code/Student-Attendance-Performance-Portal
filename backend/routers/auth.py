"""FR-1, FR-2, FR-5: login, logout, session refresh, change password."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, get_token_payload
from ..models import User
from ..schemas import ChangePasswordIn, LoginIn
from ..security import REVOKED_TOKENS, create_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


def user_info(u: User) -> dict:
    return {"id": u.id, "username": u.username, "name": u.name, "role": u.role,
            "email": u.email, "roll_no": u.roll_no, "semester": u.semester,
            "employee_id": u.employee_id, "department": u.department}


@router.post("/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.query(User).filter_by(username=body.username.strip()).first()
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "Invalid credentials")
    if not user.active:
        raise HTTPException(403, "Account is inactive")
    return {"token": create_token(user.id, user.role), "user": user_info(user)}


@router.post("/refresh")
def refresh(user: User = Depends(get_current_user), payload: dict = Depends(get_token_payload)):
    """Called by the browser while the user is active, to extend the 15-minute session."""
    REVOKED_TOKENS.add(payload["jti"])
    return {"token": create_token(user.id, user.role)}


@router.post("/logout")
def logout(payload: dict = Depends(get_token_payload)):
    REVOKED_TOKENS.add(payload["jti"])
    return {"message": "Logged out"}


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return user_info(user)


@router.post("/change-password")
def change_password(body: ChangePasswordIn, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    if not verify_password(body.old_password, user.password_hash):
        raise HTTPException(400, "Old password is incorrect")
    user.password_hash = hash_password(body.new_password)
    db.commit()
    return {"message": "Password changed"}
