import "./axiosConfig";
import { setTokens } from "@/lib/auth";
import { http, refreshAccessToken } from "@/lib/api/http";
import type { AuthTokens, User } from "@/types/index";

export type OAuthIntent = "login" | "customer" | "company";

export interface OAuthProviderInfo {
  id: string;
  implemented: boolean;
  enabled: boolean;
}

export async function listOAuthProviders(): Promise<OAuthProviderInfo[]> {
  const response = await http.get<{ providers: OAuthProviderInfo[] }>(
    "/auth/oauth/providers",
    { skipAuthRefresh: true },
  );
  return response.data.providers;
}

export async function exchangeOAuthTicket(ticket: string): Promise<AuthTokens> {
  const response = await http.post<AuthTokens>(
    "/auth/oauth/exchange",
    { ticket },
    { skipAuthRefresh: true },
  );
  setTokens(response.data);
  return response.data;
}

export async function login(
  email: string,
  password: string,
): Promise<AuthTokens> {
  const response = await http.post<AuthTokens>(
    "/auth/login",
    { email, password },
    { skipAuthRefresh: true },
  );
  setTokens(response.data);
  return response.data;
}

export interface RegisterOptions {
  phone?: string;
  requested_plan?: string;
  billing_cycle?: string;
  message?: string;
}

export async function register(
  email: string,
  password: string,
  full_name: string,
  company_name?: string,
  options?: RegisterOptions,
): Promise<AuthTokens> {
  const response = await http.post<AuthTokens>(
    "/auth/register",
    {
      email,
      password,
      full_name,
      company_name,
      phone: options?.phone,
      requested_plan: options?.requested_plan,
      billing_cycle: options?.billing_cycle,
      message: options?.message,
    },
    { skipAuthRefresh: true },
  );
  setTokens(response.data);
  return response.data;
}

export async function registerPortal(
  email: string,
  password: string,
  full_name: string,
): Promise<AuthTokens> {
  const response = await http.post<AuthTokens>(
    "/auth/register/portal",
    { email, password, full_name },
    { skipAuthRefresh: true },
  );
  setTokens(response.data);
  return response.data;
}

export async function refreshSession(
  refresh_token: string,
): Promise<AuthTokens> {
  return refreshAccessToken(refresh_token);
}

export async function getCurrentUser(): Promise<User> {
  const response = await http.get<User>("/auth/me");
  return response.data;
}

/** Revokes server sessions (204). Safe to call with `skipAuthRefresh` if access token is expired. */
export async function logoutSession(): Promise<void> {
  try {
    await http.post("/auth/logout", null, { skipAuthRefresh: true });
  } catch {
    /* ignore — local logout still proceeds */
  }
}

export interface ActivationStatus {
  pending_activation: boolean;
  activation_status?: string | null;
  requested_plan?: string | null;
  billing_cycle?: string | null;
  rejection_reason?: string | null;
  subscription_status?: string | null;
  documents_count: number;
  lead_status?: string | null;
}

export interface OnboardingDocument {
  id: string;
  file_name: string;
  content_type?: string | null;
  file_size: number;
  created_at: string;
}

export interface SessionInfo {
  id: string;
  device: string;
  browser: string;
  ip_address?: string | null;
  last_seen_at?: string | null;
  created_at: string;
  is_current: boolean;
  expires_at: string;
}

export async function forgotPassword(email: string): Promise<void> {
  await http.post(
    "/auth/forgot-password",
    { email },
    { skipAuthRefresh: true },
  );
}

export async function resetPassword(
  token: string,
  new_password: string,
  confirm_password: string,
): Promise<void> {
  await http.post(
    "/auth/reset-password",
    { token, new_password, confirm_password },
    { skipAuthRefresh: true },
  );
}

export async function changePassword(
  old_password: string,
  new_password: string,
  confirm_password: string,
): Promise<void> {
  await http.post("/auth/change-password", {
    old_password,
    new_password,
    confirm_password,
  });
}

export async function listSessions(): Promise<SessionInfo[]> {
  const response = await http.get<SessionInfo[]>("/auth/sessions");
  return response.data;
}

export async function revokeSession(sessionId: string): Promise<void> {
  await http.delete(`/auth/sessions/${sessionId}`);
}

export async function revokeOtherSessions(): Promise<void> {
  await http.post("/auth/sessions/revoke-others");
}

export async function getActivationStatus(): Promise<ActivationStatus> {
  const response = await http.get<ActivationStatus>("/auth/activation-status");
  return response.data;
}

export async function uploadOnboardingDocument(
  file: File,
): Promise<OnboardingDocument> {
  const form = new FormData();
  form.append("file", file);
  const response = await http.post<OnboardingDocument>(
    "/auth/onboarding/documents",
    form,
    {
      headers: { "Content-Type": "multipart/form-data" },
    },
  );
  return response.data;
}

export const authApi = {
  login,
  register,
  registerPortal,
  refreshSession,
  getCurrentUser,
  logoutSession,
  listOAuthProviders,
  exchangeOAuthTicket,
  getActivationStatus,
  uploadOnboardingDocument,
  forgotPassword,
  resetPassword,
  changePassword,
  listSessions,
  revokeSession,
  revokeOtherSessions,
};
