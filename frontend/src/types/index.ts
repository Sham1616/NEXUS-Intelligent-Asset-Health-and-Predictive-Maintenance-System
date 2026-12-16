export type UserRole = 'admin' | 'maintenance_manager' | 'technician';
export type AssetType = 'Pump' | 'Chiller' | 'Generator' | 'AHU' | 'Elevator';
export type OperationalStatus = 'Operational' | 'Maintenance' | 'Degraded' | 'Critical' | 'Offline';
export type SimulationProfile = 'healthy' | 'degrading' | 'critical';
export type SensorType = 'temperature' | 'vibration' | 'pressure' | 'power_consumption' | 'runtime_hours';
export type AlertSeverity = 'Low' | 'Medium' | 'High' | 'Critical';
export type AlertStatus = 'Open' | 'Acknowledged' | 'Resolved';
export type WorkOrderPriority = 'Low' | 'Medium' | 'High' | 'Critical';
export type WorkOrderStatus =
  | 'Open'
  | 'Assigned'
  | 'In Progress'
  | 'Waiting for Parts'
  | 'Completed'
  | 'Cancelled';

export interface AppNotification {
  id: number;
  user_id: number;
  notification_type: string;
  title: string;
  message: string;
  entity_type?: string | null;
  entity_id?: number | null;
  is_read: boolean;
  created_at: string;
}

export interface PredictionHistoryPoint {
  id: number;
  health_score: number;
  failure_probability: number;
  predicted_rul_days: number;
  health_status: string;
  predicted_at: string;
}

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: UserRole;
  department?: string | null;
  phone?: string | null;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface Asset {
  id: number;
  asset_code: string;
  name: string;
  asset_type: AssetType;
  description?: string | null;
  location: string;
  building: string;
  manufacturer: string;
  model_number: string;
  serial_number: string;
  installation_date: string;
  last_maintenance_date?: string | null;
  operational_status: OperationalStatus;
  health_score?: number | null;
  failure_probability?: number | null;
  predicted_rul_days?: number | null;
  prediction_status: 'ready' | 'insufficient_data' | 'stale_data';
  last_sensor_at?: string | null;
  simulation_profile: SimulationProfile;
  created_at: string;
  updated_at: string;
}

export interface AssetListResponse {
  items: Asset[];
  total: number;
  page: number;
  page_size: number;
}

export interface SensorReading {
  id: number;
  asset_id: number;
  sensor_type: SensorType;
  value: number;
  unit: string;
  timestamp: string;
  data_source: string;
  is_anomaly: boolean;
  is_late: boolean;
  created_at: string;
}

export interface RejectedReading {
  id: number;
  asset_id?: number | null;
  asset_code?: string | null;
  sensor_type: string;
  raw_value: string;
  unit?: string | null;
  timestamp?: string | null;
  data_source: string;
  rejection_reason: string;
  created_at: string;
}

export interface BulkIngestResult {
  accepted_count: number;
  rejected_count: number;
  duplicate_count: number;
  late_count: number;
  accepted: SensorReading[];
  errors: Array<Record<string, unknown>>;
  predictions_triggered: number;
}

export interface AssetSensorSummary {
  asset_id: number;
  asset_code: string;
  asset_type: string;
  last_sensor_at?: string | null;
  is_stale: boolean;
  stale_reason?: string | null;
  latest_readings: Record<string, SensorReading>;
  missing_core_sensors: string[];
  rejected_recent_count: number;
}

export interface SensorConfig {
  id: number;
  asset_type: AssetType;
  sensor_type: SensorType;
  unit: string;
  min_valid: number;
  max_valid: number;
  normal_min: number;
  normal_max: number;
  warning_max: number;
  critical_max: number;
  stale_threshold_minutes: number;
  updated_at: string;
}

export interface ContributingFactor {
  feature: string;
  sensor_type?: string | null;
  impact: number;
  direction: 'risk_increasing' | 'healthy_indicator' | string;
  description: string;
  current_value?: number | null;
  normal_range?: string | null;
}

export interface Prediction {
  id?: number | null;
  asset_id: number;
  asset_code?: string | null;
  asset_name?: string | null;
  asset_type?: string | null;
  status: 'ready' | 'insufficient_data' | 'stale_data';
  status_message?: string | null;
  health_score?: number | null;
  health_status?: string | null;
  failure_probability?: number | null;
  failure_risk_label?: string | null;
  predicted_rul_days?: number | null;
  rul_disclaimer: string;
  model_version?: string | null;
  explanation_method?: string | null;
  contributing_factors: ContributingFactor[];
  recommendation_text?: string | null;
  recommendation_source?: string | null;
  data_window_count: number;
  is_stale: boolean;
  last_sensor_at?: string | null;
  predicted_at?: string | null;
}

export interface Alert {
  id: number;
  asset_id: number;
  asset_code?: string | null;
  asset_name?: string | null;
  alert_type: string;
  issue_key: string;
  severity: AlertSeverity;
  title: string;
  description: string;
  triggering_sensor?: Record<string, unknown> | null;
  occurrence_count: number;
  status: AlertStatus;
  acknowledged_by_id?: number | null;
  acknowledged_at?: string | null;
  resolved_by_id?: number | null;
  resolved_at?: string | null;
  last_triggered_at: string;
  created_at: string;
}

export interface WorkOrder {
  id: number;
  work_order_number: string;
  asset_id: number;
  asset_code?: string | null;
  asset_name?: string | null;
  asset_type?: string | null;
  alert_id?: number | null;
  title: string;
  description: string;
  priority: WorkOrderPriority;
  assigned_technician_id?: number | null;
  assigned_technician_name?: string | null;
  created_by_id?: number | null;
  status: WorkOrderStatus;
  due_date?: string | null;
  maintenance_notes?: string | null;
  completion_report?: string | null;
  completed_at?: string | null;
  version: number;
  created_at: string;
  updated_at: string;
}

export interface MaintenanceRecord {
  id: number;
  asset_id: number;
  asset_code?: string | null;
  asset_name?: string | null;
  work_order_id?: number | null;
  performed_by_id?: number | null;
  performed_by_name?: string | null;
  maintenance_type: string;
  summary: string;
  parts_replaced?: string | null;
  downtime_hours: number;
  performed_at: string;
  created_at: string;
}

export interface DashboardSummary {
  total_assets: number;
  healthy_assets: number;
  watch_assets: number;
  critical_assets: number;
  insufficient_data_assets: number;
  active_alerts: number;
  critical_alerts: number;
  open_work_orders: number;
  in_progress_work_orders: number;
  completed_work_orders_30d: number;
  average_health_score?: number | null;
}

export interface HealthDistributionBucket {
  label: string;
  count: number;
  color: string;
}

export interface HealthTrendPoint {
  timestamp: string;
  avg_health_score: number;
  avg_failure_probability: number;
  predictions_count: number;
}

export interface FailureRiskBucket {
  risk_level: string;
  count: number;
}

export interface MaintenanceActivityPoint {
  period: string;
  work_orders_completed: number;
  alerts_resolved: number;
}

export interface SimulatorStatus {
  running: boolean;
  interval_seconds: number;
  cycles_completed: number;
  last_run_at?: string | null;
  last_readings_generated: number;
  active_assets_count: number;
}
