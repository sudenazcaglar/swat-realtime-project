export type TrendPoint = {
  ts: number; // timestamp (ms)
  value: number;
};

// Dashboard'da gösterilen sensörlerin veri modeli
export interface SensorData {
  id: string;
  name: string;
  value: number;
  unit: string;
  trend: TrendPoint[];
  status: "normal" | "warning" | "critical";
}

// Event logunda gösterilen anomali kaydı
export interface AnomalyEvent {
  id: string;
  timestamp: Date;
  severity: "low" | "medium" | "high";
  message: string;
  sensor: string;
  value?: number;
}

// Heatmap'de kullanılan tek bir hücre verisi
export interface HeatmapData {
  sensor: string;
  time: string;
  value: number;
  anomaly: boolean;
  zScore?: number;
  flag?: "normal" | "warning" | "critical";
}

export type NavigationItem = "overview" | "control" | "logs" | "heatmap";
