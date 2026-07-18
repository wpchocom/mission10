import "server-only";
import { cache } from "react";
import { redirect } from "next/navigation";

import { serverFetch } from "@/lib/server-api";

export type CurrentUser = {
  username: string;
  role: "admin" | "operator";
  must_change_password: boolean;
  totp_confirmed: boolean;
};

// React cache로 하나의 렌더 패스 동안 중복 호출을 방지한다.
export const getCurrentUser = cache(async (): Promise<CurrentUser | null> => {
  return serverFetch<CurrentUser>("/api/auth/me");
});

export async function requireUser(): Promise<CurrentUser> {
  const user = await getCurrentUser();
  if (!user) {
    redirect("/login");
  }
  if (user.must_change_password || !user.totp_confirmed) {
    redirect("/setup-account");
  }
  return user;
}

export async function requireAdmin(): Promise<CurrentUser> {
  const user = await requireUser();
  if (user.role !== "admin") {
    redirect("/devices");
  }
  return user;
}
