import { Routes, Route, Navigate } from 'react-router-dom';
import { Box } from '@mui/material';
import LoginPage from './pages/LoginPage';
import DashboardPage from './pages/DashboardPage';
import AdminDashboardPage from './pages/admin/AdminDashboardPage';
import UserManagementPage from './pages/admin/UserManagementPage';
import OperationalMetricsPage from './pages/admin/OperationalMetricsPage';
import AIRecommendationsPage from './pages/ai/AIRecommendationsPage';
import NLQueryPage from './pages/ai/NLQueryPage';
import ReportsPage from './pages/ai/ReportsPage';
import ProtectedRoute from './components/ProtectedRoute';

function App() {
  return (
    <Box sx={{ minHeight: '100vh' }}>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route
          path="/dashboard"
          element={
            <ProtectedRoute>
              <DashboardPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/admin/dashboard"
          element={
            <ProtectedRoute allowedRoles={['Administrator', 'Hospital_Owner']}>
              <AdminDashboardPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/admin/users"
          element={
            <ProtectedRoute allowedRoles={['Administrator', 'Hospital_Owner']}>
              <UserManagementPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/admin/metrics"
          element={
            <ProtectedRoute allowedRoles={['Administrator', 'Hospital_Owner']}>
              <OperationalMetricsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/doctor/*"
          element={
            <ProtectedRoute allowedRoles={['Doctor']}>
              <DashboardPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/billing/*"
          element={
            <ProtectedRoute allowedRoles={['Billing_Staff']}>
              <DashboardPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/inventory/*"
          element={
            <ProtectedRoute allowedRoles={['Inventory_Manager', 'Pharmacy_Staff']}>
              <DashboardPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/ai/recommendations"
          element={
            <ProtectedRoute allowedRoles={['Administrator', 'Hospital_Owner']}>
              <AIRecommendationsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/ai/query"
          element={
            <ProtectedRoute>
              <NLQueryPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/ai/reports"
          element={
            <ProtectedRoute allowedRoles={['Administrator', 'Hospital_Owner']}>
              <ReportsPage />
            </ProtectedRoute>
          }
        />
        <Route path="/" element={<Navigate to="/dashboard" replace />} />
      </Routes>
    </Box>
  );
}

export default App;
