export interface TopRiskShipment {
  shipment_id: string;
  tracking_number: string;
  tenant_id: string;
  tenant_name: string;
  status: string;
  risk_score: number;
  delay_probability: number;
  confidence_score: number;
  is_urgent: boolean;
}

export interface TenantAiComparison {
  tenant_id: string;
  tenant_name: string;
  active_shipments: number;
  analyses_count: number;
  total_cost_usd: number;
  avg_risk_score: number;
  avg_delay_probability: number;
}

export interface AiCommandCenterOverview {
  active_shipments: number;
  ai_analyses_today: number;
  ai_cost_today_usd: number;
  ai_cost_month_usd: number;
  average_confidence: number;
  delay_prediction_accuracy: number;
  top_risk_shipments: TopRiskShipment[];
  tenant_comparison: TenantAiComparison[];
  generated_at: string;
}

export interface LogisticsMapPoint {
  id: string;
  kind: string;
  label: string;
  lat: number;
  lng: number;
  tenant_id?: string;
  tenant_name?: string;
  shipment_id?: string;
  status?: string;
  risk_score: number;
  delay_probability: number;
  is_urgent: boolean;
}

export interface LogisticsRoute {
  shipment_id: string;
  tracking_number: string;
  origin: { lat: number; lng: number };
  destination: { lat: number; lng: number };
  current: { lat: number; lng: number };
  risk_score: number;
  delay_probability: number;
}

export interface LogisticsMapData {
  points: LogisticsMapPoint[];
  routes: LogisticsRoute[];
  total_shipments: number;
  generated_at: string;
}

export interface DelayContributor {
  key: string;
  label: string;
  percent: number;
}

export interface RiskRadar {
  operational: number;
  weather: number;
  traffic: number;
  security: number;
  border: number;
  driver: number;
}

export interface ShipmentIntelligence {
  shipment_id: string;
  tracking_number: string;
  tenant_id: string;
  tenant_name: string;
  status: string;
  customer_name?: string | null;
  origin: Record<string, unknown>;
  destination: Record<string, unknown>;
  current_location?: Record<string, unknown> | null;
  current_lat?: number | null;
  current_lng?: number | null;
  original_eta?: string | null;
  current_eta?: string | null;
  eta_delta_minutes?: number | null;
  risk_score: number;
  delay_probability: number;
  confidence_score: number;
  delay_contributors: DelayContributor[];
  risk_radar: RiskRadar;
  ai_narrative: string;
  recommendations: string[];
  recent_analyses: Array<Record<string, unknown>>;
  performance_30d: Record<string, number>;
}
