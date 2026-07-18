import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

// Next.js 16부터 middleware.ts는 proxy.ts로 이름이 바뀌었다(동작은 동일).
// 여기서는 세션 쿠키의 "존재 여부"만 확인하는 낙관적(optimistic) 체크만 수행한다.
// 실제 세션 유효성 검증은 각 서버 컴포넌트에서 backend(/api/auth/me)를 호출하는
// requireUser()/requireAdmin() (src/lib/session.ts)에서 이루어진다.

const PUBLIC_PATHS = ["/login", "/login/totp"];

export function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const hasSession = request.cookies.has("session_token");

  const isPublic = PUBLIC_PATHS.some((path) => pathname === path || pathname.startsWith(`${path}/`));

  if (!hasSession && !isPublic) {
    return NextResponse.redirect(new URL("/login", request.url));
  }

  if (hasSession && isPublic) {
    return NextResponse.redirect(new URL("/devices", request.url));
  }

  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!api|_next/static|_next/image|favicon.ico).*)"],
};
