import "./axiosConfig";
import axios from "axios";
import { getTokens, setTokens, clearTokens } from "@/lib/auth";
import type { AuthTokens } from "@/types/index";
import { AppHttpError } from "@/lib/api/errors";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

/** One in-flight refresh for parallel 401s (e.g. React Strict Mode double mount). */
let refreshInFlight: Promise<AuthTokens> | null = null;

export async function refreshAccessToken(
  refresh_token: string,
): Promise<AuthTokens> {
  if (!refreshInFlight) {
    refreshInFlight = axios
      .post<AuthTokens>(
        `${API_BASE_URL}/auth/refresh`,
        { refresh_token },
        {
          headers: { "Content-Type": "application/json" },
        },
      )
      .then((res) => {
        setTokens(res.data);
        return res.data;
      })
      .finally(() => {
        refreshInFlight = null;
      });
  }
  return refreshInFlight;
}

function redirectToLoginIfNeeded() {
  if (typeof window === "undefined") return;
  const path = window.location.pathname || "";
  if (path.startsWith("/login")) return;
  window.location.assign("/login");
}

function sessionTerminatedError(): AppHttpError {
  return new AppHttpError(
    "Your session has expired. Please sign in again.",
    "unauthorized",
    401,
  );
}

export const http = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
});

http.interceptors.request.use(
  (config) => {
    if (config.skipAuthRefresh) {
      return config;
    }
    const tokens = getTokens();
    if (tokens?.access_token) {
      config.headers.Authorization = `Bearer ${tokens.access_token}`;
    }
    return config;
  },
  (error) => Promise.reject(error),
);

http.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config as typeof error.config & {
      skipAuthRefresh?: boolean;
      _retry?: boolean;
    };

    if (!originalRequest) {
      return Promise.reject(error);
    }

    if (error.response?.status === 401 && originalRequest.skipAuthRefresh) {
      return Promise.reject(error);
    }

    if (error.response?.status === 401 && !originalRequest._retry) {
      originalRequest._retry = true;
      const tokens = getTokens();

      if (tokens?.refresh_token) {
        try {
          const newTokens = await refreshAccessToken(tokens.refresh_token);
          if (originalRequest.headers) {
            originalRequest.headers.Authorization = `Bearer ${newTokens.access_token}`;
          }
          return http(originalRequest);
        } catch {
          clearTokens();
          redirectToLoginIfNeeded();
          return Promise.reject(sessionTerminatedError());
        }
      }

      clearTokens();
      redirectToLoginIfNeeded();
      return Promise.reject(sessionTerminatedError());
    }

    return Promise.reject(error);
  },
);
