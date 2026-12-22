import { http } from "@/lib/api/http";

/** GET /api/v1/notifications — tenant delivery history. */
export const NOTIFICATION_API_AVAILABLE = true;

/** POST /notifications/{id}/retry — resend failed notifications. */
export const NOTIFICATION_RETRY_AVAILABLE = true;

export type NotificationChannel = "email" | "whatsapp" | "sms" | "mobile";
export type NotificationStatus = "sent" | "failed" | "pending" | "mock_sent";

export interface NotificationDto {
  id: string;
  shipment_id?: string | null;
  channel: string;
  recipient: string;
  subject?: string | null;
  body_preview?: string | null;
  body?: string | null;
  status: string;
  error_message?: string | null;
  sent_at?: string | null;
  created_at: string;
  tracking_number?: string | null;
}

export interface NotificationListParams {
  skip?: number;
  limit?: number;
  status?: string;
  channel?: string;
  shipment_id?: string;
  tracking_number?: string;
}

export interface NotificationListResponse {
  items: NotificationDto[];
  total: number;
  skip: number;
  limit: number;
}

export interface NotificationStatsResponse {
  total: number;
  failed: number;
  sent: number;
  mock_sent: number;
}

export interface NotificationRetryResponse {
  ok: boolean;
  notification: NotificationDto;
}

export async function listNotifications(
  params: NotificationListParams = {},
): Promise<NotificationListResponse> {
  if (!NOTIFICATION_API_AVAILABLE) {
    return {
      items: [],
      total: 0,
      skip: params.skip ?? 0,
      limit: params.limit ?? 50,
    };
  }
  const response = await http.get<NotificationListResponse>("/notifications", {
    params,
  });
  const data = response.data;
  return {
    items: data?.items ?? [],
    total: data?.total ?? 0,
    skip: data?.skip ?? params.skip ?? 0,
    limit: data?.limit ?? params.limit ?? 50,
  };
}

export async function getNotification(id: string): Promise<NotificationDto> {
  const response = await http.get<NotificationDto>(
    `/notifications/${encodeURIComponent(id)}`,
  );
  return response.data;
}

export async function getNotificationStats(): Promise<NotificationStatsResponse> {
  const response = await http.get<NotificationStatsResponse>(
    "/notifications/stats",
  );
  return response.data;
}

export async function retryNotification(
  id: string,
): Promise<NotificationRetryResponse> {
  if (!NOTIFICATION_RETRY_AVAILABLE) {
    throw new Error("Notification retry is not available");
  }
  const response = await http.post<NotificationRetryResponse>(
    `/notifications/${encodeURIComponent(id)}/retry`,
  );
  return response.data;
}

export const notificationApi = {
  NOTIFICATION_API_AVAILABLE,
  NOTIFICATION_RETRY_AVAILABLE,
  listNotifications,
  getNotification,
  getNotificationStats,
  retryNotification,
};
