import { useNavigate } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  BarChart3,
  Database,
  DollarSign,
  ShieldCheck,
  TrendingDown,
  Users,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { churnApi } from '../services/churnApi';
import { useAsync } from '../hooks/useAsync';
import { useWorkflow } from '../context/WorkflowContext';
import { WORKFLOW_STAGES } from '../data/mockData';
import {
  CHART_AXIS_TICK,
  CHART_COLORS,
  CHART_GRID_STROKE,
  CHART_TOOLTIP_STYLE,
} from '../utils/chartTheme';
import {
  Badge,
  Button,
  Card,
  ErrorState,
  LoadingSpinner,
  StatCard,
} from '../components/ui';
import { formatCurrency, formatNumber, formatPercent } from '../utils/formatters';

const TIER_COLORS = [CHART_COLORS.teal, CHART_COLORS.purple, CHART_COLORS.danger];

const STAGE_ICONS = {
  'data-import': Database,
  'data-health': Activity,
  'model-evaluation': BarChart3,
  'customer-risk': Users,
};

export function DashboardPage() {
  const navigate = useNavigate();
  const { activeDataset, activeModel } = useWorkflow();
  const { data, loading, error, unauthorized, refetch } = useAsync(
    () => churnApi.getDashboardSummary(),
    []
  );

  if (loading) return <LoadingSpinner label="Loading dashboard metrics..." />;
  if (error) {
    return (
      <ErrorState
        unauthorized={unauthorized}
        message={error}
        onRetry={refetch}
      />
    );
  }

  const { kpis, churnDistribution, recentActivities, isSimulated } = data;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-[#F1F5F9]">
            Executive Retention Overview
          </h2>
          <p className="text-xs text-[#94A3B8]">
            Dataset: <span className="text-[#F1F5F9]">{activeDataset?.name}</span> · Active Model:{' '}
            <span className="text-[#22C1C3]">{activeModel?.name}</span>
          </p>
        </div>
        {isSimulated && (
          <Badge tone="warning">Simulated Metrics (Mock Data)</Badge>
        )}
      </div>

      {/* 5 KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <StatCard
          label="Total Customers"
          value={formatNumber(kpis.totalCustomers)}
          hint="Active scored accounts"
          icon={Users}
          tone="teal"
        />
        <StatCard
          label="High-Risk Customers"
          value={formatNumber(kpis.highRiskCustomers)}
          hint="Immediate outreach tier"
          icon={AlertTriangle}
          tone="danger"
        />
        <StatCard
          label="Predicted Churn Rate"
          value={formatPercent(kpis.predictedChurnRate)}
          hint="Baseline 30-day risk"
          icon={TrendingDown}
          tone="purple"
        />
        <StatCard
          label="Revenue at Risk"
          value={formatCurrency(kpis.revenueAtRisk)}
          hint="Monthly recurring exposure"
          icon={DollarSign}
          tone="warning"
        />
        <StatCard
          label="Saved Revenue"
          value={formatCurrency(kpis.savedRevenue)}
          hint="Retained MRR (simulated)"
          icon={ShieldCheck}
          tone="success"
        />
      </div>

      {/* Quick Navigation to the 4 Workflow Stages */}
      <Card
        title="Four-Stage Workflow"
        subtitle="Jump directly to any stage of the churn prediction pipeline"
      >
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {WORKFLOW_STAGES.map((stage) => {
            const Icon = STAGE_ICONS[stage.id] || Database;
            return (
              <button
                key={stage.id}
                type="button"
                onClick={() => navigate(stage.path)}
                className="group flex flex-col justify-between rounded-xl border border-[#263247] bg-[#192337]/60 p-4 text-left transition-colors hover:border-[#3B82F6] hover:bg-[#192337]"
              >
                <div className="flex items-center justify-between">
                  <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-[#263247] bg-[#141B2B] text-[#22C1C3]">
                    <Icon className="h-4 w-4" />
                  </span>
                  <ArrowRight className="h-4 w-4 text-[#64748B] transition-transform group-hover:translate-x-0.5 group-hover:text-[#3B82F6]" />
                </div>
                <div className="mt-3">
                  <p className="text-xs font-semibold text-[#F1F5F9]">
                    {stage.step}. {stage.label}
                  </p>
                  <p className="mt-1 text-xs text-[#94A3B8]">
                    {stage.description}
                  </p>
                </div>
              </button>
            );
          })}
        </div>
      </Card>

      {/* Churn Distribution & Recent Activities */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
        <Card
          className="lg:col-span-3"
          title="Churn Risk Distribution"
          subtitle="Customer count segmented by predicted risk tier"
          actions={
            <Button
              size="sm"
              variant="secondary"
              onClick={() => navigate('/customer-risk')}
            >
              View Risk Ranking
            </Button>
          }
        >
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={churnDistribution}>
                <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID_STROKE} />
                <XAxis dataKey="tier" tick={CHART_AXIS_TICK} />
                <YAxis tick={CHART_AXIS_TICK} />
                <Tooltip {...CHART_TOOLTIP_STYLE} />
                <Bar dataKey="customers" radius={[6, 6, 0, 0]}>
                  {churnDistribution.map((entry, idx) => (
                    <Cell
                      key={entry.tier}
                      fill={TIER_COLORS[idx % TIER_COLORS.length]}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card
          className="lg:col-span-2"
          title="Recent Activities"
          subtitle="Latest pipeline & retention events"
        >
          <ul className="divide-y divide-[#263247]">
            {recentActivities.map((activity) => (
              <li key={activity.id} className="py-3 first:pt-0 last:pb-0">
                <div className="flex items-start justify-between gap-2">
                  <p className="text-xs font-medium text-[#E2E8F0]">
                    {activity.title}
                  </p>
                  <Badge tone="teal">{activity.stage}</Badge>
                </div>
                <p className="mt-1 text-[11px] text-[#64748B]">
                  {activity.actor} · {activity.timestamp}
                </p>
              </li>
            ))}
          </ul>
        </Card>
      </div>
    </div>
  );
}
