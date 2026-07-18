from fastapi import FastAPI
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.api.admin_users import router as admin_users_router
from app.api.auth import router as auth_router
from app.api.devices import router as devices_router
from app.core.middleware import CsrfMiddleware, SecurityHeadersMiddleware
from app.core.rate_limit import limiter

app = FastAPI(title="사내 장비 원격 제어 시스템 API")

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(CsrfMiddleware)
app.add_middleware(SecurityHeadersMiddleware)

app.include_router(auth_router)
app.include_router(devices_router)
app.include_router(admin_users_router)


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
