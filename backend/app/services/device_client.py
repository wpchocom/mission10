import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.core.config import get_settings

settings = get_settings()

_RETRYABLE_EXCEPTIONS = (httpx.ConnectError, httpx.ConnectTimeout, httpx.ReadTimeout, httpx.WriteTimeout)


class DeviceCommandResult:
    def __init__(self, success: bool, status_code: int | None, detail: str) -> None:
        self.success = success
        self.status_code = status_code
        self.detail = detail


@retry(
    reraise=True,
    stop=stop_after_attempt(settings.device_request_max_retries + 1),
    wait=wait_exponential(multiplier=0.5, min=0.5, max=4),
    retry=retry_if_exception_type(_RETRYABLE_EXCEPTIONS),
)
async def _send_request(
    client: httpx.AsyncClient, base_url: str, api_key: str | None, command: str
) -> httpx.Response:
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    return await client.post(f"{base_url.rstrip('/')}/commands", json={"command": command}, headers=headers)


async def send_command(base_url: str, api_key: str | None, command: str) -> DeviceCommandResult:
    """장비 서버에 명령을 전송한다.

    연결/타임아웃 오류만 제한적으로 재시도하며, 4xx/5xx 응답(장비가 명령을 받아
    처리하다 실패한 경우)은 재시도하지 않는다 — 명령이 비멱등적일 수 있으므로
    중복 실행 위험을 피하기 위함.
    """
    timeout = httpx.Timeout(
        connect=settings.device_request_timeout_connect,
        read=settings.device_request_timeout_read,
        write=settings.device_request_timeout_write,
        pool=settings.device_request_timeout_connect,
    )
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await _send_request(client, base_url, api_key, command)
    except _RETRYABLE_EXCEPTIONS as exc:
        return DeviceCommandResult(success=False, status_code=None, detail=f"장비 연결 실패: {exc}")
    except httpx.HTTPError as exc:
        return DeviceCommandResult(success=False, status_code=None, detail=f"장비 요청 오류: {exc}")

    if response.status_code >= 400:
        return DeviceCommandResult(success=False, status_code=response.status_code, detail=response.text[:500])

    return DeviceCommandResult(success=True, status_code=response.status_code, detail=response.text[:500])
