import { useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  AlertTriangle,
  ChevronLeft,
  ChevronRight,
  DollarSign,
  Eye,
  ShieldAlert,
  Users,
} from 'lucide-react';
import { churnApi } from '../services/churnApi';
import { useAsync } from '../hooks/useAsync';
import { useWorkflow } from '../context/WorkflowContext';
import {
  CHART_AXIS_TICK,
  CHART_COLORS,
  CHART_GRID_STROKE,
  CHART_TOOLTIP_STYLE,
} from '../utils/chartTheme';
import { CustomerDetailsDrawer } from '../components/retention/CustomerDetailsDrawer';
import {
  Badge,
  Button,
  Card,
  ErrorState,
  Input,
  LoadingSpinner,
  Select,
  StatCard,
  Table,
} from '../components/ui';
import { formatCurrency, formatNumber, formatPercent } from '../utils/formatters';

const RISK_TONE = {
  High: 'danger',
  Medium: 'warning',
  Low: 'success',
};

const RISK_BAR_COLOR = {
  High: 'bg-[#EF4444]',
  Medium: 'bg-[#EAB308]',
  Low: 'bg-[#22C55E]',
};

const PRIORITY_TONE = {
  High: 'danger',
  Medium: 'warning',
  Low: 'neutral',
};

const PAGE_SIZE = 5;

export function CustomerRiskPage() {
  const [searchParams] = useSearchParams();
  const { activeModel, markStageComplete } = useWorkflow();
  const { data, setData, loading, error, unauthorized, refetch } = useAsync(
    () => churnApi.getCustomersRisk(activeModel?.id),
    [activeModel?.id]
  );

  const [searchQuery, setSearchQuery] = useState(searchParams.get('q') || '');
  const [riskFilter, setRiskFilter] = useState('ALL');
  const [contractFilter, setContractFilter] = useState('ALL');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [sortBy, setSortBy] = useState('churn_desc');
  const [page, setPage] = useState(1);
  const [drawerCustomerId, setDrawerCustomerId] = useState(null);

  useEffect(() => {
    const q = searchParams.get('q');
    if (q !== null) {
      setSearchQuery(q);
      setPage(1);
    }
  }, [searchParams]);

  const customers = data?.customers || [];

  const filteredAndSorted = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    const filtered = customers.filter((c) => {
      const matchesQuery =
        !query ||
        c.id.toLowerCase().includes(query) ||
        c.name.toLowerCase().includes(query);
      const matchesRisk = riskFilter === 'ALL' || c.riskTier === riskFilter;
      const matchesContract =
        contractFilter === 'ALL' || c.contract === contractFilter;
      const matchesStatus = statusFilter === 'ALL' || c.status === statusFilter;
      return matchesQuery && matchesRisk && matchesContract && matchesStatus;
    });

    return [...filtered].sort((a, b) => {
      if (sortBy === 'churn_desc') return b.churnProbability - a.churnProbability;
      if (sortBy === 'churn_asc') return a.churnProbability - b.churnProbability;
      if (sortBy === 'revenue_desc') return b.revenueAtRisk - a.revenueAtRisk;
      if (sortBy === 'revenue_asc') return a.revenueAtRisk - b.revenueAtRisk;
      return 0;
    });
  }, [customers, searchQuery, riskFilter, contractFilter, statusFilter, sortBy]);

  const totalPages = Math.max(1, Math.ceil(filteredAndSorted.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const paginatedCustomers = filteredAndSorted.slice(
    (safePage - 1) * PAGE_SIZE,
    safePage * PAGE_SIZE
  );

  const drawerCustomer = useMemo(
    () => customers.find((c) => c.id === drawerCustomerId) || null,
    [customers, drawerCustomerId]
  );

  const handleAssignAction = (customerId, action) => {
    setData((prev) => ({
      ...prev,
      customers: (prev?.customers || []).map((c) =>
        c.id === customerId ? { ...c, retentionAction: action } : c
      ),
    }));
    markStageComplete('customer-risk');
  };

  if (loading) return <LoadingSpinner label="Scoring customer churn risk..." />;
  if (error) {
    return (
      <ErrorState
        unauthorized={unauthorized}
        message={error}
        onRetry={refetch}
      />
    );
  }

  const highRiskCount = customers.filter((c) => c.riskTier === 'High').length;
  const mediumRiskCount = customers.filter((c) => c.riskTier === 'Medium').length;
  const totalRevenueAtRisk = customers
    .filter((c) => c.riskTier !== 'Low')
    .reduce((sum, c) => sum + c.revenueAtRisk, 0);

  // Reference 2 table hierarchy: Customer & ID grouped, Plan badge, MRR, Risk Score + Progress Bar, Tenure, Revenue at Risk, Action
  const columns = [
    {
      key: 'customer',
      label: 'Customer',
      render: (row) => (
        <div>
          <p className="font-semibold text-[#F1F5F9]">{row.name}</p>
          <p className="text-xs text-[#94A3B8]">
            {row.id} · {row.segment}
          </p>
        </div>
      ),
    },
    {
      key: 'contract',
      label: 'Plan / Contract',
      render: (row) => <Badge tone="purple">{row.contract}</Badge>,
    },
    {
      key: 'monthlyRevenue',
      label: 'MRR',
      render: (row) => (
        <span className="tabular-nums font-medium text-[#F1F5F9]">
          {formatCurrency(row.monthlyRevenue)}
        </span>
      ),
    },
    {
      key: 'churnProbability',
      label: 'Risk Score',
      render: (row) => {
        const pct = Math.round(row.churnProbability * 100);
        return (
          <div className="min-w-[130px] space-y-1.5">
            <div className="flex items-center justify-between gap-2 text-xs">
              <span className="tabular-nums font-semibold text-[#F1F5F9]">
                {formatPercent(row.churnProbability)}
              </span>
              <Badge tone={RISK_TONE[row.riskTier] || 'neutral'}>
                {row.riskTier}
              </Badge>
            </div>
            <div className="h-1.5 w-full overflow-hidden rounded-full bg-[#192337]">
              <div
                className={`h-full rounded-full ${RISK_BAR_COLOR[row.riskTier] || 'bg-[#3B82F6]'}`}
                style={{ width: `${pct}%` }}
              />
            </div>
          </div>
        );
      },
    },
    {
      key: 'tenureMonths',
      label: 'Tenure',
      render: (row) => (
        <span className="tabular-nums text-[#94A3B8]">{row.tenureMonths} mos</span>
      ),
    },
    {
      key: 'revenueAtRisk',
      label: 'Revenue at Risk',
      render: (row) => (
        <span className="tabular-nums font-semibold text-[#F87171]">
          {formatCurrency(row.revenueAtRisk)}
        </span>
      ),
    },
    {
      key: 'retentionAction',
      label: 'Action Status',
      render: (row) => (
        <span className="text-xs text-[#94A3B8]">{row.retentionAction}</span>
      ),
    },
    {
      key: 'inspect',
      label: 'Details',
      render: (row) => (
        <Button
          size="sm"
          variant="secondary"
          onClick={() => setDrawerCustomerId(row.id)}
        >
          <Eye className="h-3.5 w-3.5 text-[#22C1C3]" />
          Details &amp; SHAP
        </Button>
      ),
    },
  ];

  const playbookColumns = [
    { key: 'action', label: 'Recommended Action' },
    { key: 'reason', label: 'Reason' },
    { key: 'targetSegment', label: 'Target Segment' },
    { key: 'expectedImpact', label: 'Expected Impact' },
    {
      key: 'priority',
      label: 'Priority',
      render: (row) => (
        <Badge tone={PRIORITY_TONE[row.priority] || 'neutral'}>
          {row.priority}
        </Badge>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      {/* KPI Summary */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Scored Customers"
          value={formatNumber(customers.length)}
          icon={Users}
          tone="teal"
        />
        <StatCard
          label="High-Risk Accounts"
          value={formatNumber(highRiskCount)}
          icon={AlertTriangle}
          tone="danger"
        />
        <StatCard
          label="Medium-Risk Accounts"
          value={formatNumber(mediumRiskCount)}
          icon={ShieldAlert}
          tone="warning"
        />
        <StatCard
          label="Annual Revenue at Risk"
          value={formatCurrency(totalRevenueAtRisk)}
          hint="High & Medium risk cohorts"
          icon={DollarSign}
          tone="danger"
        />
      </div>

      {/* Customer Risk Ranking Table */}
      <Card
        title="Customer Risk Ranking"
        subtitle={`Predictions generated with ${activeModel?.name} · Click Details & SHAP to inspect individual drivers`}
        actions={<Badge tone="warning">Simulated Risk Scores</Badge>}
      >
        <div className="mb-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <Input
            id="customer-search"
            label="Search Customer ID / Name"
            placeholder="e.g. CUST-7590"
            value={searchQuery}
            onChange={(e) => {
              setSearchQuery(e.target.value);
              setPage(1);
            }}
          />
          <Select
            id="risk-tier-filter"
            label="Risk Category"
            value={riskFilter}
            onChange={(e) => {
              setRiskFilter(e.target.value);
              setPage(1);
            }}
            options={[
              { value: 'ALL', label: 'All Risk Tiers' },
              { value: 'High', label: 'High Risk' },
              { value: 'Medium', label: 'Medium Risk' },
              { value: 'Low', label: 'Low Risk' },
            ]}
          />
          <Select
            id="contract-filter"
            label="Contract Type"
            value={contractFilter}
            onChange={(e) => {
              setContractFilter(e.target.value);
              setPage(1);
            }}
            options={[
              { value: 'ALL', label: 'All Contracts' },
              { value: 'Month-to-month', label: 'Month-to-month' },
              { value: 'One year', label: 'One year' },
              { value: 'Two year', label: 'Two year' },
            ]}
          />
          <Select
            id="status-filter"
            label="Customer Status"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
            options={[
              { value: 'ALL', label: 'All Statuses' },
              { value: 'At Risk', label: 'At Risk' },
              { value: 'Active', label: 'Active' },
              { value: 'Retained', label: 'Retained' },
            ]}
          />
          <Select
            id="sort-select"
            label="Sort By"
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
            options={[
              { value: 'churn_desc', label: 'Churn Probability (High → Low)' },
              { value: 'churn_asc', label: 'Churn Probability (Low → High)' },
              { value: 'revenue_desc', label: 'Revenue at Risk (High → Low)' },
              { value: 'revenue_asc', label: 'Revenue at Risk (Low → High)' },
            ]}
          />
        </div>

        <Table
          columns={columns}
          data={paginatedCustomers}
          keyField="id"
          emptyTitle="No matching customers"
          emptyDescription="Adjust your search query or filters to view customer risk records."
        />

        {/* Pagination */}
        <div className="mt-4 flex flex-wrap items-center justify-between gap-2 text-xs text-[#94A3B8]">
          <span className="tabular-nums">
            Showing {paginatedCustomers.length} of {filteredAndSorted.length}{' '}
            customers (Page {safePage} of {totalPages})
          </span>
          <div className="flex items-center gap-2">
            <Button
              size="sm"
              variant="secondary"
              disabled={safePage <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
            >
              <ChevronLeft className="h-3.5 w-3.5" />
              Previous
            </Button>
            <Button
              size="sm"
              variant="secondary"
              disabled={safePage >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            >
              Next
              <ChevronRight className="h-3.5 w-3.5" />
            </Button>
          </div>
        </div>
      </Card>

      {/* Global SHAP Feature Importance & Retention Playbooks */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
        <Card
          className="lg:col-span-2"
          title="Global SHAP Feature Importance"
          subtitle="Most influential features across scored customers (Simulated)"
        >
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={data?.featureImportance || []}
                layout="vertical"
                margin={{ left: 30, right: 15 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID_STROKE} />
                <XAxis type="number" tick={CHART_AXIS_TICK} />
                <YAxis
                  type="category"
                  dataKey="feature"
                  width={150}
                  tick={CHART_AXIS_TICK}
                />
                <Tooltip {...CHART_TOOLTIP_STYLE} />
                <Bar dataKey="importance" fill={CHART_COLORS.teal} radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card
          className="lg:col-span-3"
          title="Retention Playbooks"
          subtitle="Recommended interventions by customer segment and priority"
        >
          <Table
            columns={playbookColumns}
            data={data?.playbooks || []}
            keyField="id"
          />
        </Card>
      </div>

      {/* Customer Details Side Drawer */}
      <CustomerDetailsDrawer
        customer={drawerCustomer}
        isOpen={Boolean(drawerCustomer)}
        onClose={() => setDrawerCustomerId(null)}
        onAssignAction={handleAssignAction}
      />
    </div>
  );
}
