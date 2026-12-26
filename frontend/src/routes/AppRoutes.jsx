import { Navigate, Outlet, Route, Routes } from 'react-router-dom';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { ProtectedRoute } from '../components/auth/ProtectedRoute';
import { LoginPage } from '../pages/auth/LoginPage';
import { RegisterPage } from '../pages/auth/RegisterPage';
import { DashboardPage } from '../pages/DashboardPage';
import { DataImportPage } from '../pages/DataImportPage';
import { ColumnMappingPage } from '../pages/ColumnMappingPage';
import { DataValidationPage } from '../pages/DataValidationPage';
import { DataHealthPage } from '../pages/DataHealthPage';
import { ModelComparisonPage } from '../pages/ModelComparisonPage';
import { ModelEvaluationPage } from '../pages/ModelEvaluationPage';
import { CustomerRiskPage } from '../pages/CustomerRiskPage';
import { CustomerDetailsPage } from '../pages/CustomerDetailsPage';
import { RetentionActionsPage } from '../pages/RetentionActionsPage';
import { ExecutiveBriefPage } from '../pages/ExecutiveBriefPage';
import { UnauthorizedPage } from '../pages/UnauthorizedPage';
import { NotFoundPage } from '../pages/NotFoundPage';

function ProtectedDashboardShell() {
  return (
    <ProtectedRoute>
      <DashboardLayout>
        <Outlet />
      </DashboardLayout>
    </ProtectedRoute>
  );
}

export function AppRoutes() {
  return (
    <Routes>
      {/* Public Authentication Routes */}
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/unauthorized" element={<UnauthorizedPage />} />

      {/* Protected SaaS Dashboard Routes */}
      <Route element={<ProtectedDashboardShell />}>
        <Route path="/" element={<Navigate to="/dashboard" replace />} />
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/data-import" element={<DataImportPage />} />
        <Route path="/column-mapping" element={<ColumnMappingPage />} />
        <Route path="/data-validation" element={<DataValidationPage />} />
        <Route path="/data-health" element={<DataHealthPage />} />
        <Route path="/model-comparison" element={<ModelComparisonPage />} />
        <Route path="/model-evaluation" element={<ModelEvaluationPage />} />
        <Route path="/customer-risk" element={<CustomerRiskPage />} />
        <Route path="/customer-details" element={<CustomerDetailsPage />} />
        <Route path="/customers/:id" element={<CustomerDetailsPage />} />
        <Route path="/retention-actions" element={<RetentionActionsPage />} />
        <Route path="/executive-brief" element={<ExecutiveBriefPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
