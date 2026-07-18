import "server-only";
import { cookies } from "next/headers";

const BACKEND_INTERNAL_URL = process.env.BACKEND_INTERNAL_URL ?? "http://backend:8000";

// Server Component/서버 사이드에서 Caddy를 거치지 않고 backend 컨테이너를 직접 호출한다.
// 브라우저 쿠키를 그대로 전달해 세션을 검증한다.
export async function serverFetch<T>(path: string, init: RequestInit = {}): Promise<T | null> {
  const cookieStore = await cookies();
  const cookieHeader = cookieStore
    .getAll()
    .map((c) => `${c.name}=${c.value}`)
    .join("; ");

  const response = await fetch(`${BACKEND_INTERNAL_URL}${path}`, {
    ...init,
    headers: {
      ...init.headers,
      cookie: cookieHeader,
    },
    cache: "no-store",
  });

  if (response.status === 401 || response.status === 403) {
    return null;
  }

  if (!response.ok) {
    throw new Error(`백엔드 요청 실패: ${response.status}`);
  }

  if (response.status === 204) {
    return null;
  }

  return (await response.json()) as T;
}
