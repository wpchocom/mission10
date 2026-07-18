import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.core.security import generate_temp_password, hash_password
from app.db.session import get_db
from app.models.session import Session as SessionModel
from app.models.user import User
from app.schemas.user import CreateUserRequest, CreateUserResponse, UserOut
from app.services.audit import record_audit_log

router = APIRouter(prefix="/api/admin/users", tags=["admin"])


@router.get("", response_model=list[UserOut])
async def list_users(
    _admin: User = Depends(require_role("admin")),
    db: AsyncSession = Depends(get_db),
) -> list[User]:
    result = await db.execute(select(User))
    return list(result.scalars().all())


@router.post("", response_model=CreateUserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(
    body: CreateUserRequest,
    request: Request,
    admin: User = Depends(require_role("admin")),
    db: AsyncSession = Depends(get_db),
) -> CreateUserResponse:
    existing = await db.execute(select(User).where(User.username == body.username))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="이미 존재하는 아이디입니다.")

    temp_password = generate_temp_password()
    user = User(
        username=body.username,
        password_hash=hash_password(temp_password),
        role=body.role,
        must_change_password=True,
    )
    db.add(user)
    await db.commit()

    await record_audit_log(
        db,
        action_type="admin_user_created",
        result_status="success",
        actor_user_id=admin.id,
        actor_username_snapshot=admin.username,
        request_summary={"created_username": body.username, "role": body.role},
        source_ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )

    return CreateUserResponse(username=body.username, temporary_password=temp_password)


@router.post("/{user_id}/unlock", status_code=status.HTTP_204_NO_CONTENT)
async def unlock_user(
    user_id: uuid.UUID,
    request: Request,
    admin: User = Depends(require_role("admin")),
    db: AsyncSession = Depends(get_db),
) -> None:
    target = await db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="사용자를 찾을 수 없습니다.")
    target.locked_until = None
    target.failed_login_count = 0
    await db.commit()

    await record_audit_log(
        db,
        action_type="admin_user_unlocked",
        result_status="success",
        actor_user_id=admin.id,
        actor_username_snapshot=admin.username,
        request_summary={"target_username": target.username},
        source_ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


@router.post("/{user_id}/reset-totp", status_code=status.HTTP_204_NO_CONTENT)
async def reset_totp(
    user_id: uuid.UUID,
    request: Request,
    admin: User = Depends(require_role("admin")),
    db: AsyncSession = Depends(get_db),
) -> None:
    target = await db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="사용자를 찾을 수 없습니다.")
    target.totp_secret_encrypted = None
    target.totp_confirmed = False
    target.backup_codes_hash = None
    await db.commit()

    await record_audit_log(
        db,
        action_type="totp_reset_by_admin",
        result_status="success",
        actor_user_id=admin.id,
        actor_username_snapshot=admin.username,
        request_summary={"target_username": target.username},
        source_ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


@router.post("/{user_id}/revoke-sessions", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_sessions(
    user_id: uuid.UUID,
    request: Request,
    admin: User = Depends(require_role("admin")),
    db: AsyncSession = Depends(get_db),
) -> None:
    target = await db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="사용자를 찾을 수 없습니다.")

    now = datetime.now(timezone.utc)
    result = await db.execute(
        select(SessionModel).where(SessionModel.user_id == user_id, SessionModel.revoked_at.is_(None))
    )
    for session in result.scalars().all():
        session.revoked_at = now
    await db.commit()

    await record_audit_log(
        db,
        action_type="session_revoked",
        result_status="success",
        actor_user_id=admin.id,
        actor_username_snapshot=admin.username,
        request_summary={"target_username": target.username},
        source_ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
