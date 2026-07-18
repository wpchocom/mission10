import { requireAdmin } from "@/lib/session";
import { serverFetch } from "@/lib/server-api";
import CreateUserForm from "@/components/create-user-form";

type AdminUser = {
  id: string;
  username: string;
  role: string;
  is_active: boolean;
  totp_confirmed: boolean;
};

export default async function AdminUsersPage() {
  await requireAdmin();
  const users = (await serverFetch<AdminUser[]>("/api/admin/users")) ?? [];

  return (
    <div className="mx-auto max-w-2xl space-y-6 p-6">
      <h1 className="text-2xl font-semibold">사용자 관리</h1>
      <CreateUserForm />
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b text-left">
            <th className="py-2">아이디</th>
            <th className="py-2">역할</th>
            <th className="py-2">TOTP</th>
            <th className="py-2">상태</th>
          </tr>
        </thead>
        <tbody>
          {users.map((u) => (
            <tr key={u.id} className="border-b">
              <td className="py-2">{u.username}</td>
              <td className="py-2">{u.role === "admin" ? "관리자" : "운영자"}</td>
              <td className="py-2">{u.totp_confirmed ? "등록됨" : "미등록"}</td>
              <td className="py-2">{u.is_active ? "활성" : "비활성"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
