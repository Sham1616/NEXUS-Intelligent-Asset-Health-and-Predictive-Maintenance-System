import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './contexts/AuthContext';
import { ToastProvider } from './contexts/ToastContext';
import { AppLayout } from './layouts/AppLayout';
import { AlertsPage } from './pages/AlertsPage';
import { AssetDetailPage } from './pages/AssetDetailPage';
import { AssetsPage } from './pages/AssetsPage';
import { DashboardPage } from './pages/DashboardPage';
import { LoginPage } from './pages/LoginPage';
import { MaintenanceHistoryPage } from './pages/MaintenanceHistoryPage';
import { PredictionDetailPage } from './pages/PredictionDetailPage';
import { PredictionsPage } from './pages/PredictionsPage';
import { RegisterPage } from './pages/RegisterPage';
import { SensorMonitoringPage } from './pages/SensorMonitoringPage';
import { SettingsPage } from './pages/SettingsPage';
import { TechnicianPortalPage } from './pages/TechnicianPortalPage';
import { UsersPage } from './pages/UsersPage';
import { WorkOrdersPage } from './pages/WorkOrdersPage';
import { LoadingState } from './components/ui/States';

const ProtectedRoute: React.FC<{
  children: React.ReactNode;
  roles?: Array<'admin' | 'maintenance_manager' | 'technician'>;
}> = ({ children, roles }) => {
  const { user, loading } = useAuth();
  if (loading) return <LoadingState message="Verifying session..." />;
  if (!user) return <Navigate to="/login" replace />;
  if (roles && !roles.includes(user.role)) {
    return <Navigate to={user.role === 'technician' ? '/technician' : '/dashboard'} replace />;
  }
  return <>{children}</>;
};

const RootRedirect: React.FC = () => {
  const { user, loading } = useAuth();
  if (loading) return <LoadingState />;
  if (!user) return <Navigate to="/login" replace />;
  return <Navigate to={user.role === 'technician' ? '/technician' : '/dashboard'} replace />;
};

export function App() {
  return (
    <ToastProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />

            <Route
              element={
                <ProtectedRoute>
                  <AppLayout />
                </ProtectedRoute>
              }
            >
              <Route
                path="/dashboard"
                element={
                  <ProtectedRoute roles={['admin', 'maintenance_manager']}>
                    <DashboardPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/technician"
                element={
                  <ProtectedRoute roles={['technician']}>
                    <TechnicianPortalPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/assets"
                element={
                  <ProtectedRoute roles={['admin', 'maintenance_manager']}>
                    <AssetsPage />
                  </ProtectedRoute>
                }
              />
              <Route path="/assets/:id" element={<AssetDetailPage />} />
              <Route
                path="/sensors"
                element={
                  <ProtectedRoute roles={['admin', 'maintenance_manager']}>
                    <SensorMonitoringPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/predictions"
                element={
                  <ProtectedRoute roles={['admin', 'maintenance_manager']}>
                    <PredictionsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/predictions/:assetId"
                element={
                  <ProtectedRoute roles={['admin', 'maintenance_manager']}>
                    <PredictionDetailPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/alerts"
                element={
                  <ProtectedRoute roles={['admin', 'maintenance_manager']}>
                    <AlertsPage />
                  </ProtectedRoute>
                }
              />
              <Route path="/work-orders" element={<WorkOrdersPage />} />
              <Route path="/maintenance-history" element={<MaintenanceHistoryPage />} />
              <Route
                path="/users"
                element={
                  <ProtectedRoute roles={['admin']}>
                    <UsersPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/settings"
                element={
                  <ProtectedRoute roles={['admin', 'maintenance_manager']}>
                    <SettingsPage />
                  </ProtectedRoute>
                }
              />
            </Route>

            <Route path="/" element={<RootRedirect />} />
            <Route path="*" element={<RootRedirect />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </ToastProvider>
  );
}

export default App;
