"use client";

import { useState, type FormEvent } from "react";

import { apiFetch, ApiError } from "@/lib/api-client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, AlertDescription } from "@/components/ui/alert";

type CreateUserResponse = {
  username: string;
  temporary_password: string;
};

export default function CreateUserForm() {
  const [username, setUsername] = useState("");
  const [role, setRole] = useState<"operator" | "admin">("operator");
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<CreateUserResponse | null>(null);
  const [pending, setPending] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setPending(true);
    try {
      const result = await apiFetch<CreateUserResponse>("/admin/users", {
        method: "POST",
        body: JSON.stringify({ username, role }),
      });
      setCreated(result);
      setUsername("");
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "계정 생성에 실패했습니다.");
    } finally {
      setPending(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">신규 계정 발급</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {error && (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}
        {created && (
          <Alert>
            <AlertDescription>
              <strong>{created.username}</strong> 계정 생성됨. 임시 비밀번호:{" "}
              <code>{created.temporary_password}</code> (이 화면을 벗어나면 다시 확인할 수 없습니다)
            </AlertDescription>
          </Alert>
        )}
        <form onSubmit={handleSubmit} className="flex flex-wrap items-end gap-2">
          <div className="space-y-2">
            <Label htmlFor="new-username">아이디</Label>
            <Input
              id="new-username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="new-role">역할</Label>
            <select
              id="new-role"
              value={role}
              onChange={(e) => setRole(e.target.value as "operator" | "admin")}
              className="border-input h-9 rounded-md border bg-transparent px-3 text-sm"
            >
              <option value="operator">운영자</option>
              <option value="admin">관리자</option>
            </select>
          </div>
          <Button type="submit" disabled={pending}>
            발급
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
