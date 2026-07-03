export type FabricType = "handkerchief" | "tshirt";
export type ClothState = "WET" | "DRY";
export type PredictionMethod =
  | "insufficient_data"
  | "logistic_fit"
  | "rate_based"
  | "late_linear"
  | "fallback_linear";

export interface PredictionDetail {
  remaining_min: number | null;
  total_min: number | null;
  std_min: number | null;
  method: PredictionMethod;
  predicted_at: string;
  elapsed_min: number;
}

export interface PredictionResponse {
  session_id: string | null;
  fabric_type: FabricType;
  elapsed_min: number | null;
  current_wetness: number | null;
  current_state: ClothState | null;
  prediction: PredictionDetail | null;
  readings_count: number;
  last_updated: string | null;
}

export interface SensorReading {
  elapsed_min: number;
  wetness: number;
  temperature: number;
  humidity: number;
  state: ClothState;
  session_id?: string;
}

export interface SessionResponse {
  session_id: string | null;
  fabric_type: FabricType;
  readings_count: number;
  current_state: ClothState | null;
  current_wetness: number | null;
  latest_readings: SensorReading[];
}

export interface StatusResponse {
  status: "ok";
  mqtt_connected: boolean;
  model_loaded: boolean;
  session_id: string | null;
  readings_count: number;
  last_updated: string | null;
}
