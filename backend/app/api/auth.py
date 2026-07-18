import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_provisional_session, get_provisional_user
from app.core.config import get_settings
from app.core.rate_limit import limiter
from app.core.security import (
    decrypt_secret,
    encrypt_secret,
    generate_backup_codes,
    generate_session_token,
    hash_backup_codes,
    hash_password,
    hash_token,
    verify_and_consume_backup_code,
    verify_password,
)
from app.db.session import get_db
from app.models.session import Session as SessionModel
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    LoginResponse,
    MeResponse,
    SetupPasswordRequest,
    TotpConfirmRequest,
    TotpConfirmResponse,
    TotpEnrollResponse,
    VerifyTotpRequest,
)
from app.services import totp as totp_service
from app.services.audit import record_audit_log

settings = get_settings()
router = APIRouter(prefix="/api/auth", tags=["auth"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def _set_session_cookies(response: Response, raw_token: str, csrf_value: str, max_age: int) -> None:
    cookie_domain = None if settings.cookie_domain in ("localhost", "") else settings.cookie_domain
    response.set_cookie(
        key="session_token",
        value=raw_token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
        domain=cookie_domain,
        max_age=max_age,
        path="/",
    )
    response.set_cookie(
        key="csrf_token",
        value=csrf_value,
        httponly=False,
        secure=settings.cookie_secure,
        samesite="strict",
        domain=cookie_domain,
        max_age=max_age,
        path="/",
    )


def _clear_session_cookies(response: Response) -> None:
    response.delete_cookie("session_token", path="/")
    response.delete_cookie("csrf_token", path="/")


def _reissue_session_cookies(request: Request, response: Response) -> None:
    """세션이 서버 측에서 연장될 때, 짧은 Max-Age로 발급됐던 쿠키를 같은 값으로 재발급한다."""
    raw_token = request.cookies.get("session_token")
    csrf_value = request.cookies.get("csrf_token")
    if not raw_token or not csrf_value:
        return
    max_age = int(timedelta(days=settings.session_absolute_timeout_days).total_seconds())
    _set_session_cookies(response, raw_token, csrf_value, max_age)


async def _issue_session(
    db: AsyncSession, user: User, *, is_provisional: bool, ttl: timedelta, request: Request
) -> tuple[str, str, SessionModel]:
    raw_token = generate_session_token()
    csrf_value = secrets.token_urlsafe(24)
    now = datetime.now(timezone.utc)
    session = SessionModel(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        is_provisional=is_provisional,
        expires_at=now + ttl,
        ip_address=_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return raw_token, csrf_value, session


@router.post("/login", response_model=LoginResponse)
@limiter.limit("10/minute")
async def login(
    request: Request,
    response: Response,
    body: LoginRequest,
    db: AsyncSession = Depends(get_db),
) -> LoginResponse:
    ip = _client_ip(request)
    user_agent = request.headers.get("user-agent")
    now = datetime.now(timezone.utc)

    result = await db.execute(select(User).where(User.username == body.username))
    user = result.scalar_one_or_none()

    if user is None or not user.is_active:
        await record_audit_log(
            db,
            action_type="login_failed",
            result_status="failure",
            actor_username_snapshot=body.username,
            source_ip=ip,
            user_agent=user_agent,
        )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="아이디 또는 비밀번호가 올바르지 않습니다.")

    if user.locked_until and user.locked_until > now:
        await record_audit_log(
            db,
            action_type="login_locked",
            result_status="failure",
            actor_user_id=user.id,
            actor_username_snapshot=user.username,
            source_ip=ip,
            user_agent=user_agent,
        )
        raise HTTPException(status_code=status.HTTP_423_LOCKED, detail="계정이 잠겨 있습니다. 잠시 후 다시 시도해주세요.")

    if not verify_password(body.password, user.password_hash):
        user.failed_login_count += 1
        action = "login_failed"
        if user.failed_login_count >= settings.login_max_attempts:
            user.locked_until = now + timedelta(minutes=settings.login_lockout_minutes)
            action = "login_locked"
        await db.commit()
        await record_audit_log(
            db,
            action_type=action,
            result_status="failure",
            actor_user_id=user.id,
            actor_username_snapshot=user.username,
            source_ip=ip,
            user_agent=user_agent,
        )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="아이디 또는 비밀번호가 올바르지 않습니다.")

    user.failed_login_count = 0
    user.locked_until = None
    await db.commit()

    needs_setup = user.must_change_password or not user.totp_confirmed
    ttl = (
        timedelta(days=settings.session_absolute_timeout_days)
        if needs_setup
        else timedelta(minutes=settings.totp_pending_ttl_minutes)
    )
    raw_token, csrf_value, _session = await _issue_session(db, user, is_provisional=True, ttl=ttl, request=request)
    _set_session_cookies(response, raw_token, csrf_value, int(ttl.total_seconds()))

    await record_audit_log(
        db,
        action_type="login_success",
        result_status="success",
        actor_user_id=user.id,
        actor_username_snapshot=user.username,
        source_ip=ip,
        user_agent=user_agent,
    )

    return LoginResponse(next_step="setup_required" if needs_setup else "totp_required")


@router.put("/setup/password", status_code=status.HTTP_204_NO_CONTENT)
async def setup_password(
    body: SetupPasswordRequest,
    user: User = Depends(get_provisional_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    if not user.must_change_password:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="이미 비밀번호가 설정되었습니다.")
    user.password_hash = hash_password(body.new_password)
    user.must_change_password = False
    await db.commit()


@router.post("/setup/totp/init", response_model=TotpEnrollResponse)
async def setup_totp_init(
    user: User = Depends(get_provisional_user),
    db: AsyncSession = Depends(get_db),
) -> TotpEnrollResponse:
    if user.must_change_password:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="비밀번호를 먼저 변경해주세요.")
    if user.totp_confirmed:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="TOTP가 이미 등록되어 있습니다.")

    secret = totp_service.generate_secret()
    user.totp_secret_encrypted = encrypt_secret(secret)
    await db.commit()

    uri = totp_service.provisioning_uri(secret, user.username)
    return TotpEnrollResponse(
        qr_code_data_uri=totp_service.generate_qr_code_data_uri(uri),
        manual_entry_key=secret,
    )


@router.post("/setup/totp/confirm", response_model=TotpConfirmResponse)
async def setup_totp_confirm(
    request: Request,
    response: Response,
    body: TotpConfirmRequest,
    user: User = Depends(get_provisional_user),
    session: SessionModel = Depends(get_provisional_session),
    db: AsyncSession = Depends(get_db),
) -> TotpConfirmResponse:
    if not user.totp_secret_encrypted:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="TOTP 등록을 먼저 시작해주세요.")

    secret = decrypt_secret(user.totp_secret_encrypted)
    if not totp_service.verify_code(secret, body.code):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="인증 코드가 올바르지 않습니다.")

    backup_codes = generate_backup_codes()
    user.backup_codes_hash = hash_backup_codes(backup_codes)
    user.totp_confirmed = True
    await db.commit()

    now = datetime.now(timezone.utc)
    session.is_provisional = False
    session.expires_at = now + timedelta(days=settings.session_absolute_timeout_days)
    await db.commit()

    # 세션은 연장됐지만 브라우저 쿠키의 Max-Age는 로그인 시점의 짧은 값(설정 단계용)으로
    # 남아있으므로, 쿠키도 함께 재발급해 실제 세션 수명과 맞춘다.
    _reissue_session_cookies(request, response)

    await record_audit_log(
        db,
        action_type="totp_enrolled",
        result_status="success",
        actor_user_id=user.id,
        actor_username_snapshot=user.username,
        source_ip=_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )

    return TotpConfirmResponse(backup_codes=backup_codes)


@router.post("/verify-totp", response_model=MeResponse)
@limiter.limit("10/minute")
async def verify_totp(
    request: Request,
    response: Response,
    body: VerifyTotpRequest,
    session: SessionModel = Depends(get_provisional_session),
    user: User = Depends(get_provisional_user),
    db: AsyncSession = Depends(get_db),
) -> MeResponse:
    ip = _client_ip(request)
    user_agent = request.headers.get("user-agent")

    if not user.totp_confirmed or not user.totp_secret_encrypted:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="TOTP가 설정되지 않은 계정입니다.")

    secret = decrypt_secret(user.totp_secret_encrypted)
    code_ok = totp_service.verify_code(secret, body.code)

    if not code_ok and user.backup_codes_hash:
        remaining = verify_and_consume_backup_code(body.code, user.backup_codes_hash)
        if remaining is not None:
            user.backup_codes_hash = remaining
            code_ok = True

    if not code_ok:
        await record_audit_log(
            db,
            action_type="login_failed",
            result_status="failure",
            actor_user_id=user.id,
            actor_username_snapshot=user.username,
            source_ip=ip,
            user_agent=user_agent,
        )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="인증 코드가 올바르지 않습니다.")

    now = datetime.now(timezone.utc)
    session.is_provisional = False
    session.expires_at = now + timedelta(days=settings.session_absolute_timeout_days)
    await db.commit()

    # login()에서 발급한 세션 쿠키는 TOTP 대기용 짧은 Max-Age였으므로 재발급한다.
    _reissue_session_cookies(request, response)

    await record_audit_log(
        db,
        action_type="login_success",
        result_status="success",
        actor_user_id=user.id,
        actor_username_snapshot=user.username,
        source_ip=ip,
        user_agent=user_agent,
    )

    return MeResponse(
        username=user.username,
        role=user.role,
        must_change_password=user.must_change_password,
        totp_confirmed=user.totp_confirmed,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    response: Response,
    session: SessionModel = Depends(get_provisional_session),
    db: AsyncSession = Depends(get_db),
) -> None:
    session.revoked_at = datetime.now(timezone.utc)
    await db.commit()
    _clear_session_cookies(response)


@router.get("/me", response_model=MeResponse)
async def me(user: User = Depends(get_current_user)) -> MeResponse:
    return MeResponse(
        username=user.username,
        role=user.role,
        must_change_password=user.must_change_password,
        totp_confirmed=user.totp_confirmed,
    )
