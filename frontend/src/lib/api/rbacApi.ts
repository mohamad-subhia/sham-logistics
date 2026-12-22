import { http } from "@/lib/api/http";

export async function getPermissionMatrix(): Promise<{
  matrix: Record<string, string[]>;
  current_role: string;
  current_permissions: string[];
}> {
  const response = await http.get("/rbac/matrix");
  return response.data;
}

export async function getMyPermissions(): Promise<{
  role: string;
  permissions: string[];
}> {
  const response = await http.get("/rbac/me");
  return response.data;
}

export const rbacApi = {
  getPermissionMatrix,
  getMyPermissions,
};
