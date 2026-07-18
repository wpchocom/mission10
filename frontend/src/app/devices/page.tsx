import { requireUser } from "@/lib/session";
import { serverFetch } from "@/lib/server-api";
import DeviceCommandPanel from "@/components/device-command-panel";

type Device = {
  id: string;
  name: string;
  is_active: boolean;
};

export default async function DevicesPage() {
  const user = await requireUser();
  const devices = (await serverFetch<Device[]>("/api/devices")) ?? [];

  return (
    <div className="mx-auto max-w-2xl p-6">
      <h1 className="mb-1 text-2xl font-semibold">장비 목록</h1>
      <p className="text-muted-foreground mb-6 text-sm">
        {user.username}님 ({user.role === "admin" ? "관리자" : "운영자"})으로 로그인됨
      </p>
      {devices.length === 0 ? (
        <p className="text-muted-foreground text-sm">접근 가능한 장비가 없습니다.</p>
      ) : (
        <ul className="space-y-3">
          {devices.map((device) => (
            <li key={device.id}>
              <DeviceCommandPanel deviceId={device.id} deviceName={device.name} />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
