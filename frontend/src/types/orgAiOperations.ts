import type {
  LogisticsMapData,
  TopRiskShipment,
} from "@/types/aiCommandCenter";
import type { ShipmentIntelligence } from "@/types/aiCommandCenter";

export interface WarehouseIntelItem {
  warehouse_id: string;
  name: string;
  load_percent: number;
  inbound_today: number;
  outbound_today: number;
  avg_processing_minutes: number;
  queue_length: number;
  ai_note?: string | null;
}

export interface FleetIntelSummary {
  drivers_online: number;
  drivers_total: number;
  vehicles_active: number;
  vehicles_idle: number;
  vehicles_delayed: number;
  avg_route_efficiency: number;
  fuel_efficiency_score: number;
  optimization_hint: string;
}

export interface OrgAiOperationsOverview {
  active_shipments: number;
  delivered_today: number;
  delayed_shipments: number;
  drivers_online: number;
  warehouses_active: number;
  notifications_today: number;
  operations_health_score: number;
  eta_accuracy_percent: number;
  ai_prediction_accuracy_percent: number;
  ai_analyses_today: number;
  ai_cost_today_usd: number;
  average_confidence: number;
  top_priority_shipments: TopRiskShipment[];
  daily_briefing: string;
  fleet: FleetIntelSummary;
  warehouses: WarehouseIntelItem[];
  generated_at: string;
}

export interface NotificationStatusSummary {
  email_sent: boolean;
  sms_sent: boolean;
  whatsapp_sent: boolean;
  last_notification_at?: string | null;
}

export interface OrgShipmentIntelligence extends ShipmentIntelligence {
  driver_name?: string | null;
  driver_id?: string | null;
  customer_sla_at_risk: boolean;
  customer_satisfaction_score: number;
  notifications: NotificationStatusSummary;
  warehouse_intel?: WarehouseIntelItem | null;
  fleet_note?: string | null;
}

export type { LogisticsMapData };
