import axios, { type AxiosResponse } from "axios";

import { formatApiErrorDetail } from "@/lib/api/errors";

/** Parse FastAPI JSON error bodies returned with `responseType: 'blob'`. */
export async function readApiErrorFromBlobResponse(
  response: AxiosResponse<Blob>,
): Promise<string | null> {
  const blob = response.data;
  if (!(blob instanceof Blob) || blob.size === 0) {
    return null;
  }

  try {
    const text = await blob.text();
    const parsed = JSON.parse(text) as { detail?: unknown; message?: string };
    const fromDetail = formatApiErrorDetail(parsed.detail);
    if (fromDetail) return fromDetail;
    if (typeof parsed.message === "string" && parsed.message.trim()) {
      return parsed.message.trim();
    }
  } catch {
    return null;
  }

  return null;
}

/** Re-throw axios blob failures with a readable API message when possible. */
export async function rethrowBlobAxiosError(error: unknown): Promise<never> {
  if (axios.isAxiosError(error) && error.response?.data instanceof Blob) {
    const message = await readApiErrorFromBlobResponse(error.response);
    if (message) {
      throw new Error(message);
    }
  }
  throw error;
}
