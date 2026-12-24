import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from backend.db import get_connection
from backend.schemas import UserOut
from backend.security import decode_access_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

UNAUTHORIZED = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Invalid or expired token",
    headers={"WWW-Authenticate": "Bearer"},
)


def get_current_user(token: str = Depends(oauth2_scheme)) -> UserOut:
    """Read the token from the request, verify it, load the user from DB."""
    try:
        payload = decode_access_token(token)
    except jwt.PyJWTError:
        raise UNAUTHORIZED
    username = payload.get("sub")
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, username, role FROM users WHERE username = %s",
                (username,),
            )
            row = cur.fetchone()
    if row is None:
        raise UNAUTHORIZED
    return UserOut(id=row[0], username=row[1], role=row[2])


def require_role(*allowed_roles: str):
    """Build a dependency that allows only the given roles (else 403)."""

    def checker(user: UserOut = Depends(get_current_user)) -> UserOut:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires role: {', '.join(allowed_roles)}",
            )
        return user

    return checker
