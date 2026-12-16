import { api } from './api';
import type {
  Alert,
  AppNotification,
  Asset,
  AssetListResponse,
  AssetSensorSummary,
  BulkIngestResult,
  DashboardSummary,
  FailureRiskBucket,
  HealthDistributionBucket,
  HealthTrendPoint,
  MaintenanceActivityPoint,
  MaintenanceRecord,
  Prediction,
  PredictionHistoryPoint,
  RejectedReading,
  SensorConfig,
  SensorReading,
  SimulatorStatus,
  TokenResponse,
  User,
  WorkOrder,
} from '../types';

export const authService = {
  login: async (email: string, password: string): Promise<TokenResponse> => {
    const { data } = await api.post<TokenResponse>('/auth/login', { email, password });
    return data;
  },
  register: async (payload: {
    email: string;
    full_name: string;
    password: string;
    department?: string;
  }): Promise<User> => {
    const { data } = await api.post<User>('/auth/register', { ...payload, role: 'technician' });
    return data;
  },
  logout: async (): Promise<void> => {
    await api.post('/auth/logout');
  },
  me: async (): Promise<User> => {
    const { data } = await api.get<User>('/auth/me');
    return data;
  },
};

export const dashboardService = {
  getSummary: async (): Promise<DashboardSummary> => (await api.get('/dashboard/summary')).data,
  getHealthDistribution: async (): Promise<HealthDistributionBucket[]> =>
    (await api.get('/dashboard/health-distribution')).data,
  getHealthTrends: async (days = 14): Promise<HealthTrendPoint[]> =>
    (await api.get('/dashboard/health-trends', { params: { days } })).data,
  getFailureRiskDistribution: async (): Promise<FailureRiskBucket[]> =>
    (await api.get('/dashboard/failure-risk-distribution')).data,
  getMaintenanceActivity: async (days = 14): Promise<MaintenanceActivityPoint[]> =>
    (await api.get('/dashboard/maintenance-activity', { params: { days } })).data,
};

export const assetService = {
  list: async (params?: {
    search?: string;
    asset_type?: string;
    health_status?: string;
    page?: number;
    page_size?: number;
  }): Promise<AssetListResponse> => (await api.get('/assets', { params })).data,
  get: async (id: number): Promise<Asset> => (await api.get(`/assets/${id}`)).data,
  create: async (payload: Partial<Asset>): Promise<Asset> => (await api.post('/assets', payload)).data,
  update: async (id: number, payload: Partial<Asset>): Promise<Asset> =>
    (await api.put(`/assets/${id}`, payload)).data,
  remove: async (id: number): Promise<void> => {
    await api.delete(`/assets/${id}`);
  },
  getMaintenanceHistory: async (id: number): Promise<MaintenanceRecord[]> =>
    (await api.get(`/assets/${id}/maintenance-history`)).data,
};

export const sensorService = {
  getSummary: async (assetId: number): Promise<AssetSensorSummary> =>
    (await api.get(`/sensors/${assetId}`)).data,
  getHistory: async (
    assetId: number,
    params?: { sensor_type?: string; start_time?: string; end_time?: string; limit?: number }
  ): Promise<SensorReading[]> => (await api.get(`/sensors/${assetId}/history`, { params })).data,
  ingestSingle: async (payload: {
    asset_id: number;
    sensor_type: string;
    value: number;
    timestamp?: string;
  }): Promise<SensorReading> => (await api.post('/sensors/ingest', payload)).data,
  uploadCsv: async (file: File): Promise<BulkIngestResult> => {
    const form = new FormData();
    form.append('file', file);
    return (
      await api.post('/sensors/upload-csv', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
    ).data;
  },
  getConfigs: async (): Promise<SensorConfig[]> => (await api.get('/sensors/configs')).data,
  updateConfig: async (id: number, payload: Partial<SensorConfig>): Promise<SensorConfig> =>
    (await api.put(`/sensors/configs/${id}`, payload)).data,
  getRejected: async (assetId?: number): Promise<RejectedReading[]> =>
    (await api.get('/sensors/rejected', { params: assetId ? { asset_id: assetId } : undefined })).data,
};

export const predictionService = {
  listAll: async (): Promise<Prediction[]> => (await api.get('/predictions')).data,
  getForAsset: async (assetId: number): Promise<Prediction> =>
    (await api.get(`/predictions/${assetId}`)).data,
  getHistory: async (assetId: number): Promise<PredictionHistoryPoint[]> =>
    (await api.get(`/predictions/${assetId}/history`)).data,
  runForAsset: async (assetId: number): Promise<Prediction> =>
    (await api.post(`/predictions/${assetId}/run`)).data,
  getModelMetrics: async (): Promise<Record<string, unknown>> =>
    (await api.get('/predictions/model-metrics')).data,
};

export const notificationService = {
  list: async (unreadOnly = false): Promise<AppNotification[]> =>
    (await api.get('/notifications', { params: { unread_only: unreadOnly } })).data,
  markRead: async (id: number): Promise<AppNotification> =>
    (await api.post(`/notifications/${id}/read`)).data,
  markAllRead: async (): Promise<{ marked_read: number }> =>
    (await api.post('/notifications/read-all')).data,
};

export const alertService = {
  list: async (params?: { status?: string; severity?: string; asset_id?: number }): Promise<Alert[]> =>
    (await api.get('/alerts', { params })).data,
  acknowledge: async (id: number): Promise<Alert> => (await api.post(`/alerts/${id}/acknowledge`)).data,
  resolve: async (id: number): Promise<Alert> => (await api.post(`/alerts/${id}/resolve`)).data,
};

export const workOrderService = {
  list: async (params?: {
    status?: string;
    priority?: string;
    asset_id?: number;
    assigned_to_me?: boolean;
  }): Promise<WorkOrder[]> => (await api.get('/work-orders', { params })).data,
  create: async (payload: {
    asset_id: number;
    title: string;
    description: string;
    priority: string;
    assigned_technician_id?: number | null;
    due_date?: string | null;
    maintenance_notes?: string;
  }): Promise<WorkOrder> => (await api.post('/work-orders', payload)).data,
  update: async (id: number, payload: Record<string, unknown>): Promise<WorkOrder> =>
    (await api.put(`/work-orders/${id}`, payload)).data,
  assign: async (id: number, payload: { technician_id: number; notes?: string }): Promise<WorkOrder> =>
    (await api.post(`/work-orders/${id}/assign`, payload)).data,
  complete: async (
    id: number,
    payload: {
      completion_report: string;
      maintenance_notes?: string;
      parts_replaced?: string;
      downtime_hours: number;
      maintenance_type?: string;
      resolve_related_alert?: boolean;
      version?: number;
    }
  ): Promise<WorkOrder> => (await api.post(`/work-orders/${id}/complete`, payload)).data,
  listMaintenanceHistory: async (assetId?: number): Promise<MaintenanceRecord[]> =>
    (
      await api.get('/work-orders/maintenance-history', {
        params: assetId ? { asset_id: assetId } : undefined,
      })
    ).data,
};

export const userService = {
  list: async (role?: string): Promise<User[]> =>
    (await api.get('/users', { params: role ? { role } : undefined })).data,
  create: async (payload: {
    email: string;
    full_name: string;
    password: string;
    role: string;
    department?: string;
    phone?: string;
  }): Promise<User> => (await api.post('/users', payload)).data,
  update: async (id: number, payload: Partial<User> & { password?: string }): Promise<User> =>
    (await api.put(`/users/${id}`, payload)).data,
};

export const simulatorService = {
  status: async (): Promise<SimulatorStatus> => (await api.get('/simulator/status')).data,
  start: async (intervalSeconds = 15): Promise<SimulatorStatus> =>
    (await api.post('/simulator/start', { interval_seconds: intervalSeconds })).data,
  stop: async (): Promise<SimulatorStatus> => (await api.post('/simulator/stop')).data,
  runOnce: async (): Promise<{ message: string; readings_generated: number; status: SimulatorStatus }> =>
    (await api.post('/simulator/run-once')).data,
};
