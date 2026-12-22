import { http } from "@/lib/api/http";

export interface GeocodeCandidate {
  latitude: number;
  longitude: number;
  display_name: string;
}

export interface GeocodeResolveResponse {
  latitude: number;
  longitude: number;
  display_name: string;
  source: string;
  alternatives: GeocodeCandidate[];
}

const SEARCH_CACHE_TTL_MS = 10 * 60 * 1000;
const DEBOUNCE_MS = 500;
const responseCache = new Map<
  string,
  { value: GeocodeResolveResponse; expiresAt: number }
>();
const inFlight = new Map<string, Promise<GeocodeResolveResponse>>();

function normalizeQueryPart(value: string): string {
  return value
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[،]/g, ",")
    .replace(/[^\w\s,.-]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function buildKey(body: {
  address?: string;
  city?: string;
  country?: string;
}): string {
  return JSON.stringify({
    address: normalizeQueryPart(body.address ?? ""),
    city: normalizeQueryPart(body.city ?? ""),
    country: normalizeQueryPart(body.country ?? ""),
  });
}

export async function resolveLocation(body: {
  address?: string;
  city?: string;
  country?: string;
}): Promise<GeocodeResolveResponse> {
  const key = buildKey(body);
  const now = Date.now();
  const cached = responseCache.get(key);
  if (cached && cached.expiresAt > now) {
    return cached.value;
  }
  const pending = inFlight.get(key);
  if (pending) {
    return pending;
  }
  const promise = new Promise<GeocodeResolveResponse>((resolve, reject) => {
    const timer = setTimeout(async () => {
      try {
        const { data } = await http.post<GeocodeResolveResponse>(
          "/geocoding/resolve",
          body,
        );
        responseCache.set(key, {
          value: data,
          expiresAt: Date.now() + SEARCH_CACHE_TTL_MS,
        });
        resolve(data);
      } catch (error) {
        reject(error);
      } finally {
        inFlight.delete(key);
      }
    }, DEBOUNCE_MS);
    // Preserve cleanup even if promise is abandoned.
    void timer;
  });
  inFlight.set(key, promise);
  return promise;
}

export const geocodingApi = {
  resolveLocation,
};
