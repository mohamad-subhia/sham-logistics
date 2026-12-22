// ===== USER & AUTH TYPES =====
/**
 * Canonical roles aligned with backend `UserRole`.
 * `super_admin`, `admin`, and `manufacturer` are legacy aliases still used in parts of the UI until Phase 2 route work lands.
 */
export type UserRole =
  | "platform_admin"
  | "org_admin"
  | "logistics_manager"
  | "warehouse_manager"
  | "warehouse_staff"
  | "dispatch_manager"
  | "dispatcher"
  | "sales_manager"
  | "sales_agent"
  | "driver"
  | "customer"
  /** @deprecated Prefer `platform_admin` where applicable */
  | "super_admin"
  /** @deprecated Prefer `org_admin` for tenant administrators */
  | "admin"
  | "manufacturer";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  /** Null for standalone recipient (portal) accounts — UI uses `/customer`. */
  tenant_id?: string | null;
  is_active: boolean;
  is_verified: boolean;
  /** True when company registration awaits sales/platform approval. */
  pending_activation?: boolean;
  avatar_url?: string;
  created_at: string;
}

export interface AuthTokens {
  access_token: string;
  refresh_token: string;
  token_type: string;
  pending_activation?: boolean;
  user?: Pick<
    User,
    "id" | "email" | "full_name" | "role" | "tenant_id" | "pending_activation"
  >;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest {
  email: string;
  password: string;
  full_name: string;
  company_name?: string;
}

// ===== TENANT TYPES =====
export interface Tenant {
  id: string;
  name: string;
  slug: string;
  plan: BillingPlan;
  is_active: boolean;
  created_at: string;
}

// ===== SHIPMENT TYPES =====
export type ShipmentStatus =
  | "created"
  | "assigned"
  | "picked_up"
  | "in_transit"
  | "delivered"
  | "delayed"
  | "cancelled";

export interface Location {
  lat: number;
  lng: number;
  address: string;
  city?: string;
  country?: string;
}

export interface Shipment {
  id: string;
  tenant_id: string;
  tracking_number: string;
  status: ShipmentStatus;
  origin: Location;
  destination: Location;
  current_location?: Location;
  driver_id?: string;
  /** Populated when backend joins warehouse on shipment responses. */
  warehouse_id?: string | null;
  warehouse_name?: string | null;
  customer_id: string;
  estimated_delivery: string;
  actual_delivery?: string;
  pickup_time?: string;
  ai_risk_score: number;
  ai_delay_probability: number;
  weight_kg: number;
  package_type: string;
  description: string;
  base_price: number;
  total_price: number;
  currency: string;
  notes?: string;
  is_urgent: boolean;
  notification_email?: string | null;
  notification_phone_e164?: string | null;
  mobile_notify_preference?: string | null;
  notify_on_location_updates?: boolean;
  ai_risk_factors?: unknown;
  created_at: string;
  updated_at: string;
}

// ===== TRACKING TYPES =====
export interface TrackingEvent {
  id: string;
  shipment_id: string;
  tenant_id: string;
  status: ShipmentStatus;
  location: Location;
  /** Omitted or null when coordinates are not present (e.g. partial public payload). */
  latitude: number | null;
  longitude: number | null;
  speed?: number;
  heading?: number;
  altitude?: number;
  notes?: string;
  event_type: string;
  source?: string;
  created_at: string;
  event_time?: string;
  /** Present on public tracking history when AI is enabled for the carrier. */
  delivery_insight?: import("@/types/publicTracking").PublicDeliveryInsight;
}

export interface TrackingHistory {
  shipment_id: string;
  current_status: ShipmentStatus;
  current_location: Location;
  events: TrackingEvent[];
  total_events: number;
  current_delivery_insight?: import("@/types/publicTracking").PublicDeliveryInsight;
}

export interface LiveTrackingUpdate {
  shipment_id: string;
  lat: number;
  lng: number;
  status: ShipmentStatus;
  speed?: number;
  heading?: number;
  timestamp: string;
}

// ===== BILLING TYPES =====
export type BillingPlan = "free" | "pro" | "enterprise";

export interface Subscription {
  id: string;
  tenant_id: string;
  plan: BillingPlan;
  status: "active" | "canceled" | "past_due";
  current_period_start: string;
  current_period_end: string;
  monthly_price: number;
  auto_renew: boolean;
  stripe_subscription_id?: string;
  created_at: string;
  updated_at: string;
}

export interface UsageMetrics {
  shipments_count: number;
  ai_requests_count: number;
  shipments_limit: number;
  ai_requests_limit: number;
  usage_percentage: number;
}

export interface PricingTier {
  name: BillingPlan;
  price: number;
  features: string[];
  limits: {
    shipments_per_month: number;
    ai_requests_per_month: number;
    users: number;
    real_time_tracking: boolean;
  };
}

// ===== ANALYTICS TYPES =====
export interface DashboardMetrics {
  total_shipments: number;
  delivered_shipments: number;
  on_time_delivery_rate: number;
  delayed_shipments: number;
  average_ai_risk_score: number;
  average_delay_probability: number;
}

export interface ShipmentAnalytics {
  total_shipments: number;
  status_breakdown: Record<ShipmentStatus, number>;
  average_weight_kg: number;
  total_revenue: number;
}

// ===== WEBSOCKET EVENT TYPES =====
export type WSEventType =
  | "shipment_location_update"
  | "shipment_status_update"
  | "ai_risk_update"
  | "connected"
  | "error";

export interface WSMessage {
  type: WSEventType;
  payload: any;
  timestamp: string;
}

// ===== API RESPONSE TYPES =====
export interface ApiResponse<T> {
  data?: T;
  error?: string;
  message?: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}
