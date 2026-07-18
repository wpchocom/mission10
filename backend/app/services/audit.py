import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditLog


async def record_audit_log(
    db: AsyncSession,
    *,
    action_type: str,
    result_status: str,
    actor_user_id: uuid.UUID | None = None,
    actor_username_snapshot: str | None = None,
    target_device_id: uuid.UUID | None = None,
    target_device_name_snapshot: str | None = None,
    command: str | None = None,
    request_summary: dict | None = None,
    response_summary: dict | None = None,
    source_ip: str | None = None,
    user_agent: str | None = None,
    duration_ms: int | None = None,
) -> None:
    db.add(
        AuditLog(
            action_type=action_type,
            result_status=result_status,
            actor_user_id=actor_user_id,
            actor_username_snapshot=actor_username_snapshot,
            target_device_id=target_device_id,
            target_device_name_snapshot=target_device_name_snapshot,
            command=command,
            request_summary=request_summary,
            response_summary=response_summary,
            source_ip=source_ip,
            user_agent=user_agent,
            duration_ms=duration_ms,
        )
    )
    await db.commit()
