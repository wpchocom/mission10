"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";

import { apiFetch, ApiError } from "@/lib/api-client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Alert, AlertDescription } from "@/components/ui/alert";

type Step = "password" | "totp-enroll" | "totp-confirm" | "backup-codes";

type TotpEnrollResponse = {
  qr_code_data_uri: string;
  manual_entry_key: string;
};

type TotpConfirmResponse = {
  backup_codes: string[];
};

export default function SetupAccountPage() {
  const router = useRouter();
  const [step, setStep] = useState<Step>("password");
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [qrCodeDataUri, setQrCodeDataUri] = useState("");
  const [manualEntryKey, setManualEntryKey] = useState("");
  const [totpCode, setTotpCode] = useState("");
  const [backupCodes, setBackupCodes] = useState<string[]>([]);

  async function handlePasswordSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    if (newPassword.length < 12) {
      setError("비밀번호는 12자 이상이어야 합니다.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("비밀번호가 일치하지 않습니다.");
      return;
    }
    setPending(true);
    try {
      await apiFetch("/auth/setup/password", {
        method: "PUT",
        body: JSON.stringify({ new_password: newPassword }),
      });
      const enroll = await apiFetch<TotpEnrollResponse>("/auth/setup/totp/init", { method: "POST" });
      setQrCodeDataUri(enroll.qr_code_data_uri);
      setManualEntryKey(enroll.manual_entry_key);
      setStep("totp-enroll");
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "요청을 처리하지 못했습니다.");
    } finally {
      setPending(false);
    }
  }

  async function handleTotpConfirm(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setPending(true);
    try {
      const result = await apiFetch<TotpConfirmResponse>("/auth/setup/totp/confirm", {
        method: "POST",
        body: JSON.stringify({ code: totpCode }),
      });
      setBackupCodes(result.backup_codes);
      setStep("backup-codes");
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "인증 코드 확인에 실패했습니다.");
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center p-4">
      <Card className="w-full max-w-md">
        <CardHeader>
          <CardTitle>최초 계정 설정</CardTitle>
          <CardDescription>
            {step === "password" && "새 비밀번호를 설정해주세요."}
            {step === "totp-enroll" && "Google Authenticator로 아래 QR 코드를 스캔해주세요."}
            {step === "totp-confirm" && "앱에 표시된 6자리 코드를 입력해주세요."}
            {step === "backup-codes" && "백업 코드를 안전한 곳에 보관해주세요. 다시 표시되지 않습니다."}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {error && (
            <Alert variant="destructive">
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          )}

          {step === "password" && (
            <form onSubmit={handlePasswordSubmit} className="space-y-4">
              <div className="space-y-2">
                <Label htmlFor="new-password">새 비밀번호</Label>
                <Input
                  id="new-password"
                  type="password"
                  minLength={12}
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  required
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="confirm-password">비밀번호 확인</Label>
                <Input
                  id="confirm-password"
                  type="password"
                  minLength={12}
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  required
                />
              </div>
              <Button type="submit" className="w-full" disabled={pending}>
                다음
              </Button>
            </form>
          )}

          {step === "totp-enroll" && (
            <div className="space-y-4">
              {qrCodeDataUri && (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={qrCodeDataUri} alt="TOTP QR 코드" className="mx-auto h-48 w-48" />
              )}
              <p className="text-muted-foreground break-all text-sm">
                수동 입력 키: <code>{manualEntryKey}</code>
              </p>
              <Button className="w-full" onClick={() => setStep("totp-confirm")}>
                스캔 완료, 다음
              </Button>
            </div>
          )}

          {step === "totp-confirm" && (
            <form onSubmit={handleTotpConfirm} className="space-y-4">
              <div className="space-y-2">
                <Label htmlFor="totp-code">인증 코드</Label>
                <Input
                  id="totp-code"
                  inputMode="numeric"
                  pattern="[0-9]{6}"
                  maxLength={6}
                  value={totpCode}
                  onChange={(e) => setTotpCode(e.target.value)}
                  required
                  autoFocus
                />
              </div>
              <Button type="submit" className="w-full" disabled={pending}>
                확인
              </Button>
            </form>
          )}

          {step === "backup-codes" && (
            <div className="space-y-4">
              <ul className="bg-muted grid grid-cols-2 gap-2 rounded-md p-4 font-mono text-sm">
                {backupCodes.map((code) => (
                  <li key={code}>{code}</li>
                ))}
              </ul>
              <Button className="w-full" onClick={() => router.push("/devices")}>
                설정 완료, 계속하기
              </Button>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
