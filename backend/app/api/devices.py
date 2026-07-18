import time
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_device_access
from app.core.security import decrypt_secret
from app.db.session import get_db
from app.models.device import Device
from app.models.device_access import DeviceAccess
from app.models.user import User
from app.schemas.device import CommandRequest, CommandResponse, DeviceOut
from app.services.audit import record_audit_log
from app.services.device_client import send_command

router = APIRouter(prefix="/api/devices", tags=["devices"])


@router.get("", response_model=list[DeviceOut])
async def list_devices(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[Device]:
    if user.role == "admin":
        result = await db.execute(select(Device).where(Device.is_active.is_(True)))
    else:
        result = await db.execute(
            select(Device)
            .join(DeviceAccess, DeviceAccess.device_id == Device.id)
            .where(DeviceAccess.user_id == user.id, Device.is_active.is_(True))
        )
    return list(result.scalars().all())


@router.post("/{device_id}/commands", response_model=CommandResponse)
async def send_device_command(
    device_id: uuid.UUID,
    body: CommandRequest,
    request: Request,
    user: User = Depends(require_device_access),
    db: AsyncSession = Depends(get_db),
) -> CommandResponse:
    device = await db.get(Device, device_id)
    if device is None or not device.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="장비를 찾을 수 없습니다.")

    api_key = decrypt_secret(device.api_key_encrypted) if device.api_key_encrypted else None

    started = time.monotonic()
    result = await send_command(device.base_url, api_key, body.command)
    duration_ms = int((time.monotonic() - started) * 1000)

    await record_audit_log(
        db,
        action_type="device_command",
        result_status="success" if result.success else "failure",
        actor_user_id=user.id,
        actor_username_snapshot=user.username,
        target_device_id=device.id,
        target_device_name_snapshot=device.name,
        command=body.command,
        response_summary={"detail": result.detail[:500]},
        source_ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        duration_ms=duration_ms,
    )

    return CommandResponse(status="success" if result.success else "failure", detail=result.detail)
