"use client";

import { useState, type FormEvent } from "react";

import { apiFetch, ApiError } from "@/lib/api-client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

type CommandResponse = {
  status: "success" | "failure";
  detail: string | null;
};

export default function DeviceCommandPanel({
  deviceId,
  deviceName,
}: {
  deviceId: string;
  deviceName: string;
}) {
  const [command, setCommand] = useState("");
  const [result, setResult] = useState<CommandResponse | null>(null);
  const [pending, setPending] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setPending(true);
    setResult(null);
    try {
      const response = await apiFetch<CommandResponse>(`/devices/${deviceId}/commands`, {
        method: "POST",
        body: JSON.stringify({ command }),
      });
      setResult(response);
    } catch (err) {
      setResult({
        status: "failure",
        detail: err instanceof ApiError ? err.detail : "명령 전송에 실패했습니다.",
      });
    } finally {
      setPending(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">{deviceName}</CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="flex gap-2">
          <Input
            value={command}
            onChange={(e) => setCommand(e.target.value)}
            placeholder="명령어 입력"
            required
          />
          <Button type="submit" disabled={pending}>
            전송
          </Button>
        </form>
        {result && (
          <p
            className={`mt-2 text-sm ${
              result.status === "success" ? "text-green-600" : "text-red-600"
            }`}
          >
            {result.status === "success" ? "성공" : "실패"}
            {result.detail ? `: ${result.detail}` : ""}
          </p>
        )}
      </CardContent>
    </Card>
  );
}
