import { Navigate, Route, Routes } from 'react-router-dom';
import { AdminRoute } from '@/components/auth/AdminRoute';
import { DocumentReviewRoute } from '@/components/auth/DocumentReviewRoute';
import { ProtectedRoute } from '@/components/auth/ProtectedRoute';
import { PublicRoute } from '@/components/auth/PublicRoute';
import { AppLayout } from '@/components/layout/AppLayout';
import Dashboard from '@/pages/Dashboard';
import LegalCorpus from '@/pages/LegalCorpus';
import FeatureAnalysis from '@/pages/FeatureAnalysis';
import AnalysisResult from '@/pages/AnalysisResult';
import EvidenceExplorer from '@/pages/EvidenceExplorer';
import ConflictMatrix from '@/pages/ConflictMatrix';
import ArchitectureDesigner from '@/pages/ArchitectureDesigner';
import CompliancePolicies from '@/pages/CompliancePolicies';
import AmendmentSimulator from '@/pages/AmendmentSimulator';
import Reports from '@/pages/Reports';
import Settings from '@/pages/Settings';
import AdminApprovals from '@/pages/AdminApprovals';
import Assistant from '@/pages/Assistant';
import Login from '@/pages/Login';
import Signup from '@/pages/Signup';
import VerifyEmail from '@/pages/VerifyEmail';
import RegistrationPending from '@/pages/RegistrationPending';
import ForgotPassword from '@/pages/ForgotPassword';
import ResetPassword from '@/pages/ResetPassword';
import { EmptyState } from '@/components/common/States';

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<PublicRoute />}>
        <Route path="/login" element={<Login />} />
        <Route path="/signup" element={<Signup />} />
        <Route path="/verify-email" element={<VerifyEmail />} />
        <Route path="/registration-pending" element={<RegistrationPending />} />
        <Route path="/forgot-password" element={<ForgotPassword />} />
        <Route path="/reset-password" element={<ResetPassword />} />
      </Route>

      <Route element={<ProtectedRoute />}>
        <Route element={<AppLayout />}>
          <Route index element={<Navigate to="/dashboard" replace />} />
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/legal-corpus" element={<LegalCorpus />} />
          <Route path="/feature-analysis" element={<FeatureAnalysis />} />
          <Route path="/assistant" element={<Assistant />} />
          <Route path="/feature-analysis/result/:id" element={<AnalysisResult />} />
          <Route path="/evidence" element={<EvidenceExplorer />} />
          <Route path="/conflicts" element={<ConflictMatrix />} />
          <Route path="/architecture" element={<ArchitectureDesigner />} />
          <Route path="/policies" element={<CompliancePolicies />} />
          <Route path="/amendments" element={<AmendmentSimulator />} />
          <Route path="/reports" element={<Reports />} />
          <Route path="/settings" element={<Settings />} />

          <Route element={<AdminRoute />}>
            <Route path="/admin/approvals" element={<AdminApprovals />} />
          </Route>
          <Route element={<DocumentReviewRoute />}>
            <Route path="/admin/documents" element={<LegalCorpus />} />
          </Route>

          <Route path="*" element={<EmptyState title="Page not found" description="Use the sidebar to open a LexForge page." />} />
        </Route>
      </Route>
    </Routes>
  );
}
