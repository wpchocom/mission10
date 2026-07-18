import uuid
from datetime import datetime, timedelta, timezone

from fastapi import Cookie, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import hash_token
from app.db.session import get_db
from app.models.device_access import DeviceAccess
from app.models.session import Session as SessionModel
from app.models.user import User

settings = get_settings()


async def _load_valid_session(session_token: str | None, db: AsyncSession) -> SessionModel:
    if not session_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="로그인이 필요합니다.")

    token_hash = hash_token(session_token)
    result = await db.execute(select(SessionModel).where(SessionModel.token_hash == token_hash))
    session = result.scalar_one_or_none()

    now = datetime.now(timezone.utc)
    idle_cutoff = now - timedelta(minutes=settings.session_idle_timeout_minutes)

    if (
        session is None
        or session.revoked_at is not None
        or session.expires_at < now
        or session.last_seen_at < idle_cutoff
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="세션이 만료되었습니다. 다시 로그인해주세요."
        )

    session.last_seen_at = now
    await db.commit()
    return session


async def get_provisional_session(
    session_token: str | None = Cookie(default=None, alias="session_token"),
    db: AsyncSession = Depends(get_db),
) -> SessionModel:
    return await _load_valid_session(session_token, db)


async def get_provisional_user(
    session: SessionModel = Depends(get_provisional_session),
    db: AsyncSession = Depends(get_db),
) -> User:
    user = await db.get(User, session.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="계정을 사용할 수 없습니다.")
    return user


async def get_full_session(
    session_token: str | None = Cookie(default=None, alias="session_token"),
    db: AsyncSession = Depends(get_db),
) -> SessionModel:
    session = await _load_valid_session(session_token, db)
    if session.is_provisional:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="계정 설정을 먼저 완료해야 합니다.")
    return session


async def get_current_user(
    session: SessionModel = Depends(get_full_session),
    db: AsyncSession = Depends(get_db),
) -> User:
    user = await db.get(User, session.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="계정을 사용할 수 없습니다.")
    return user


def require_role(*roles: str):
    async def _check(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="권한이 없습니다.")
        return user

    return _check


async def require_device_access(
    device_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> User:
    if user.role == "admin":
        return user
    result = await db.execute(
        select(DeviceAccess).where(DeviceAccess.user_id == user.id, DeviceAccess.device_id == device_id)
    )
    if result.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="이 장비에 대한 접근 권한이 없습니다.")
    return user
