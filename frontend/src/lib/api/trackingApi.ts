import { http } from "@/lib/api/http";

export async function getTrackingHistory(shipment_id: string): Promise<any> {
  const response = await http.get(
    `/tracking/shipment/${encodeURIComponent(shipment_id)}`,
  );
  return response.data;
}

/** Payload aligned with backend `TrackingEventCreate` (no extra fields). */
export async function updateLocation(payload: {
  shipment_id: string;
  status: string;
  latitude: number;
  longitude: number;
  location: { lat: number; lng: number; address: string };
  speed?: number;
  heading?: number;
  altitude?: number;
  notes?: string;
  event_type?: string;
  source?: string;
}): Promise<any> {
  const response = await http.post("/tracking/location", payload);
  return response.data;
}

export const trackingApi = {
  getTrackingHistory,
  updateLocation,
};
