export type PlatformAlertSeverity = "info" | "warning" | "danger";
export type PlatformAlertCategory =
  | "high_risk_shipment"
  | "failed_notification"
  | "registration_lead"
  | "tenant_activation"
  | "urgent_shipment";

export type PlatformAlertAction =
  | "open_shipment_intel"
  | "review_registration"
  | "approve_tenant"
  | "review_failed_delivery"
  | "monitor_urgent_fleet";

export interface PlatformAlertItem {
  id: string;
  category: PlatformAlertCategory;
  severity: PlatformAlertSeverity;
  action: PlatformAlertAction;
  title: string;
  message: string;
  href: string;
  tenant_id?: string | null;
  tenant_name?: string | null;
  shipment_id?: string | null;
  tracking_number?: string | null;
  lead_id?: string | null;
  notification_id?: string | null;
  created_at?: string | null;
}

export interface PlatformAlertsResponse {
  unread_count: number;
  alerts: PlatformAlertItem[];
  generated_at: string;
}
