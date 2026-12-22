import { http } from "@/lib/api/http";
import type { User, UserRole } from "@/types/index";

export async function inviteTenantMember(payload: {
  email: string;
  full_name: string;
  password: string;
  role: UserRole;
}): Promise<User> {
  const response = await http.post<User>("/tenants/me/members", payload);
  return response.data;
}

export async function createTenantUser(payload: {
  email: string;
  full_name: string;
  password: string;
  role: UserRole;
  phone_number?: string;
}): Promise<User> {
  const response = await http.post<User>("/tenants/me/users", payload);
  return response.data;
}

export async function updateTenantMember(
  userId: string,
  payload: {
    full_name?: string;
    email?: string;
    phone_number?: string;
    role?: UserRole;
  },
): Promise<User> {
  const response = await http.patch<User>(
    `/tenants/me/members/${userId}`,
    payload,
  );
  return response.data;
}

export async function resetTenantMemberPassword(
  userId: string,
  new_password: string,
): Promise<User> {
  const response = await http.post<User>(
    `/tenants/me/members/${userId}/reset-password`,
    { new_password },
  );
  return response.data;
}

export async function setTenantMemberStatus(
  userId: string,
  is_active: boolean,
  reason?: string,
): Promise<User> {
  const response = await http.patch<User>(
    `/tenants/me/members/${userId}/status`,
    {
      is_active,
      reason,
    },
  );
  return response.data;
}

export async function getMyTenant(): Promise<any> {
  const response = await http.get("/tenants/me");
  return response.data;
}

export async function updateMyTenant(data: {
  name?: string;
  website?: string;
  logo_url?: string;
  ai_enabled?: boolean;
  real_time_tracking?: boolean;
  features?: Record<string, any>;
}): Promise<any> {
  const response = await http.patch("/tenants/me", data);
  return response.data;
}

export async function uploadTenantLogo(file: File): Promise<any> {
  const form = new FormData();
  form.append("file", file);
  const response = await http.post("/tenants/me/logo", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return response.data;
}

export async function listTenantMembers(role?: string): Promise<any> {
  const response = await http.get("/tenants/me/members", {
    params: role ? { role } : {},
  });
  return response.data;
}

export const tenantApi = {
  inviteTenantMember,
  createTenantUser,
  updateTenantMember,
  resetTenantMemberPassword,
  setTenantMemberStatus,
  getMyTenant,
  updateMyTenant,
  uploadTenantLogo,
  listTenantMembers,
};
