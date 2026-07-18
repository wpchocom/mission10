from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}

# 세션 쿠키가 아직 없는 로그인 단계 엔드포인트는 CSRF 검사에서 제외
_CSRF_EXEMPT_PATHS = {"/api/auth/login", "/api/auth/verify-totp"}
_CSRF_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        for key, value in _SECURITY_HEADERS.items():
            response.headers[key] = value
        return response


class CsrfMiddleware(BaseHTTPMiddleware):
    """Double-submit 패턴: csrf_token 쿠키 값과 X-CSRF-Token 헤더 값이 일치해야 상태 변경 요청을 허용."""

    async def dispatch(self, request: Request, call_next):
        if request.method not in _CSRF_SAFE_METHODS and request.url.path not in _CSRF_EXEMPT_PATHS:
            cookie_token = request.cookies.get("csrf_token")
            header_token = request.headers.get("x-csrf-token")
            if not cookie_token or not header_token or cookie_token != header_token:
                return JSONResponse(status_code=403, content={"detail": "CSRF 토큰이 유효하지 않습니다."})
        return await call_next(request)
