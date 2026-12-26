import { useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, ShieldAlert } from 'lucide-react';
import { churnApi } from '../services/churnApi';
import { useAsync } from '../hooks/useAsync';
import { ShapExplanationPanel } from '../components/retention/ShapExplanationPanel';
import { WhatIfSimulator } from '../components/retention/WhatIfSimulator';
import {
  Badge,
  Button,
  Card,
  ErrorState,
  LoadingSpinner,
  StatCard,
} from '../components/ui';
import { formatCurrency, formatPercent } from '../utils/formatters';

const RISK_TONE = {
  High: 'danger',
  Medium: 'warning',
  Low: 'success',
};

export function CustomerDetailsPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const targetId = id || 'CUST-7590';

  const { data: customer, loading, error, unauthorized, refetch } = useAsync(
    () => churnApi.getCustomerDetails(targetId),
    [targetId]
  );

  if (loading) return <LoadingSpinner label="Loading customer profile..." />;
  if (error) {
    return (
      <ErrorState
        unauthorized={unauthorized}
        message={error}
        onRetry={refetch}
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Button
            variant="secondary"
            size="sm"
            onClick={() => navigate('/customer-risk')}
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Risk Ranking
          </Button>
          <div>
            <h2 className="text-base font-semibold text-[#F1F5F9]">
              {customer.name}
            </h2>
            <p className="text-xs text-[#94A3B8]">
              {customer.id} · {customer.segment} · {customer.contract} · Status:{' '}
              {customer.status}
            </p>
          </div>
        </div>
        <Badge tone={RISK_TONE[customer.riskTier] || 'neutral'}>
          {customer.riskTier} Risk
        </Badge>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Churn Probability"
          value={formatPercent(customer.churnProbability)}
          icon={ShieldAlert}
          tone={customer.riskTier === 'High' ? 'danger' : 'warning'}
        />
        <StatCard
          label="Monthly Charges"
          value={formatCurrency(customer.monthlyRevenue)}
          tone="teal"
        />
        <StatCard
          label="Annual Revenue at Risk"
          value={formatCurrency(customer.revenueAtRisk)}
          tone="danger"
        />
        <StatCard
          label="Tenure & Tickets"
          value={`${customer.tenureMonths} mos`}
          hint={`90d Tickets: ${customer.supportTickets90d} · NPS: ${customer.npsScore}/10`}
          tone="purple"
        />
      </div>

      <Card
        title="Recommended Retention Action"
        subtitle={`Current Status: ${customer.retentionAction}`}
        actions={
          <Button size="sm" onClick={() => navigate('/retention-actions')}>
            View Retention Reports
          </Button>
        }
      >
        <p className="text-sm font-medium text-[#F1F5F9]">
          {customer.recommendedPlaybook}
        </p>
      </Card>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <ShapExplanationPanel factors={customer.shapFactors || []} />
        <WhatIfSimulator customer={customer} />
      </div>
    </div>
  );
}
