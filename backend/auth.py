# ════════════════════════════════════════════
#  auth.py  —  JWT + password hashing
# ════════════════════════════════════════════
#
#  ▸ Install dependencies:
#    pip install passlib[bcrypt] python-jose[cryptography]
#
#  ▸ Generate a strong SECRET_KEY:
#    python -c "import secrets; print(secrets.token_hex(32))"

from datetime import datetime, timedelta
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

import models
from database import get_db

# ── Config ─────────────────────────────────
SECRET_KEY  = "REPLACE_WITH_A_STRONG_RANDOM_SECRET_KEY_64_CHARS"
ALGORITHM   = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 24 hours

# ── Bcrypt ─────────────────────────────────
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# ── OAuth2 scheme ──────────────────────────
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/login")


# ── Helpers ────────────────────────────────
def hash_password(plain: str) -> str:
    return pwd_context.hash(plain)

def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    payload = data.copy()
    expire  = datetime.utcnow() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    payload.update({"exp": expire})
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


# ── Dependency: get current user ───────────
def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
) -> models.User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: int = payload.get("sub")
        if user_id is not None:
              user_id=int(user_id)
    except JWTError:
        raise credentials_exception

    user = db.query(models.User).filter(models.User.id == user_id).first()
    if user is None:
        raise credentials_exception
    if user.status == "inactive":
        raise HTTPException(status_code=403, detail="Account is inactive.")
    return user


# ── Role guards ────────────────────────────
def require_role(*roles: str):
    def checker(current_user: models.User = Depends(get_current_user)):
        if current_user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required role(s): {', '.join(roles)}"
            )
        return current_user
    return checker

def require_student(user=Depends(get_current_user)):
    return require_role("student")(user)

def require_teacher(user=Depends(get_current_user)):
    return require_role("teacher")(user)

def require_admin(user=Depends(get_current_user)):
    return require_role("admin")(user)

def require_teacher_or_admin(user=Depends(get_current_user)):
    return require_role("teacher", "admin")(user)