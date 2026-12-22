import "./axiosConfig";
import { http } from "@/lib/api/http";

export async function listShipments(
  params: {
    skip?: number;
    limit?: number;
    status_filter?: string;
    is_urgent?: boolean;
    driver_id?: string;
  } = {},
): Promise<any> {
  const cleaned = Object.fromEntries(
    Object.entries(params).filter(([, v]) => v !== undefined && v !== ""),
  );
  const response = await http.get("/shipments", { params: cleaned });
  return response.data;
}

export async function createShipment(data: any): Promise<any> {
  const response = await http.post("/shipments", data);
  return response.data;
}

export async function getShipment(id: string): Promise<any> {
  const response = await http.get(`/shipments/${encodeURIComponent(id)}`);
  return response.data;
}

export async function updateShipment(
  id: string,
  data: {
    notes?: string;
    driver_id?: string;
    notification_email?: string | null;
    notification_phone_e164?: string | null;
    mobile_notify_preference?: string | null;
    notify_on_location_updates?: boolean;
  },
): Promise<any> {
  const response = await http.put(`/shipments/${encodeURIComponent(id)}`, data);
  return response.data;
}

export async function updateShipmentStatus(
  id: string,
  status: string,
  notes?: string,
): Promise<any> {
  const response = await http.patch(
    `/shipments/${encodeURIComponent(id)}/status`,
    {
      status,
      notes,
    },
  );
  return response.data;
}

export async function assignDriver(
  shipment_id: string,
  driver_id: string,
): Promise<any> {
  const response = await http.post(
    `/shipments/${encodeURIComponent(shipment_id)}/assign-driver`,
    null,
    { params: { driver_id } },
  );
  return response.data;
}

export async function getShipmentTracking(shipment_id: string): Promise<any> {
  const response = await http.get(
    `/shipments/${encodeURIComponent(shipment_id)}/tracking`,
  );
  return response.data;
}

export async function getPublicShipment(trackingNumber: string): Promise<any> {
  const response = await http.get(
    `/public/track/${encodeURIComponent(trackingNumber)}`,
    {
      skipAuthRefresh: true,
    },
  );
  return response.data;
}

export async function getPublicTrackingHistory(
  trackingNumber: string,
): Promise<any> {
  const response = await http.get(
    `/public/track/${encodeURIComponent(trackingNumber)}/history`,
    { skipAuthRefresh: true },
  );
  return response.data;
}

export async function getShipmentTrackingQrBlob(
  shipmentId: string,
): Promise<Blob> {
  const response = await http.get(
    `/shipments/${encodeURIComponent(shipmentId)}/tracking-qr.png`,
    {
      responseType: "blob",
    },
  );
  return response.data as Blob;
}

export async function notifyShipmentTracking(
  shipmentId: string,
  body: {
    send_email?: boolean;
    send_whatsapp?: boolean;
    send_mobile?: boolean;
    whatsapp_phone_e164?: string | null;
  },
): Promise<any> {
  const response = await http.post(
    `/shipments/${encodeURIComponent(shipmentId)}/notify`,
    body,
  );
  return response.data;
}

export const shipmentApi = {
  listShipments,
  createShipment,
  getShipment,
  updateShipment,
  updateShipmentStatus,
  assignDriver,
  getShipmentTracking,
  getPublicShipment,
  getPublicTrackingHistory,
  getShipmentTrackingQrBlob,
  notifyShipmentTracking,
};
