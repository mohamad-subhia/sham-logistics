export interface AIAnalysisRecord {
  id: string;
  shipment_id: string;
  analysis_type: string;
  provider: string;
  model_name: string | null;
  risk_score: number;
  delay_probability: number;
  anomaly_score: number;
  confidence_score: number;
  explanation: string | null;
  factors: unknown;
  analyzed_at: string | null;
}

export interface AIAnalysisListResult {
  items: AIAnalysisRecord[];
  total: number;
}
