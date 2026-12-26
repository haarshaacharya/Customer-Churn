import { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, CheckCircle2, Database, Layers } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { churnApi } from '../services/churnApi';
import { useAsync } from '../hooks/useAsync';
import { useWorkflow } from '../context/WorkflowContext';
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
  Input,
  LoadingSpinner,
  StatCard,
  Table,
} from '../components/ui';
import { formatNumber, formatPercent } from '../utils/formatters';

export function DataHealthPage() {
  const navigate = useNavigate();
  const { activeDataset, markStageComplete } = useWorkflow();
  const [columnQuery, setColumnQuery] = useState('');

  const { data: health, loading, error, unauthorized, refetch } = useAsync(
    () => churnApi.getDataHealth(activeDataset),
    [activeDataset?.id]
  );

  const filteredColumns = useMemo(() => {
    const list = health?.columnHealth || [];
    if (!columnQuery.trim()) return list;
    return list.filter((col) =>
      col.column.toLowerCase().includes(columnQuery.trim().toLowerCase())
    );
  }, [health, columnQuery]);

  const handleProceed = () => {
    markStageComplete('data-health');
    navigate('/model-comparison');
  };

  if (loading) return <LoadingSpinner label="Generating data health & EDA report..." />;
  if (error) {
    return (
      <ErrorState
        unauthorized={unauthorized}
        message={error}
        onRetry={refetch}
      />
    );
  }

  const columnTableHeaders = [
    { key: 'column', label: 'Column' },
    { key: 'type', label: 'Type' },
    { key: 'missing', label: 'Missing' },
    {
      key: 'unique',
      label: 'Unique',
      render: (row) => <span className="tabular-nums">{formatNumber(row.unique)}</span>,
    },
    { key: 'mean', label: 'Mean' },
    { key: 'min', label: 'Min' },
    { key: 'max', label: 'Max' },
    {
      key: 'status',
      label: 'Status',
      render: (row) => (
        <Badge tone={row.status === 'Healthy' ? 'success' : 'warning'}>
          {row.status}
        </Badge>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold text-[#F1F5F9]">
            Data Health &amp; Exploratory Analysis — {activeDataset?.name}
          </h2>
          <p className="text-xs text-[#94A3B8]">
            Completeness metrics, missingness, feature distributions, and churn correlations.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {health.isSimulated && (
            <Badge tone="warning">Simulated EDA Metrics</Badge>
          )}
          <Button size="sm" onClick={handleProceed}>
            Proceed to Model Comparison
            <ArrowRight className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>

      {/* Dataset Summary & Completeness KPIs */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <StatCard
          label="Completeness Score"
          value={formatPercent(health.summary.completenessScore, false, 1)}
          icon={CheckCircle2}
          tone="success"
        />
        <StatCard
          label="Total Rows"
          value={formatNumber(health.summary.totalRows)}
          icon={Database}
          tone="teal"
        />
        <StatCard
          label="Total Features"
          value={formatNumber(health.summary.totalFeatures)}
          icon={Layers}
          tone="purple"
        />
        <StatCard
          label="Missing Values"
          value={formatPercent(health.summary.missingPercentage, false, 2)}
          tone="warning"
        />
        <StatCard
          label="Duplicate Records"
          value={formatNumber(health.summary.duplicateRows)}
          tone="warning"
        />
      </div>

      {/* Row 1 of EDA Charts */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card title="Churn Distribution" subtitle="Target class balance">
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={health.classDistribution}>
                <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID_STROKE} />
                <XAxis dataKey="name" tick={CHART_AXIS_TICK} />
                <YAxis tick={CHART_AXIS_TICK} />
                <Tooltip {...CHART_TOOLTIP_STYLE} />
                <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                  <Cell fill={CHART_COLORS.teal} />
                  <Cell fill={CHART_COLORS.purple} />
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card
          title="Missing Values by Column"
          subtitle="Columns with highest null counts"
        >
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={health.missingByColumn} layout="vertical" margin={{ left: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID_STROKE} />
                <XAxis type="number" tick={CHART_AXIS_TICK} />
                <YAxis
                  type="category"
                  dataKey="column"
                  width={100}
                  tick={CHART_AXIS_TICK}
                />
                <Tooltip {...CHART_TOOLTIP_STYLE} />
                <Bar dataKey="missing" fill={CHART_COLORS.warning} radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card
          title="Data Type Distribution"
          subtitle="Detected column types across dataset"
        >
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={health.dataTypeDistribution}>
                <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID_STROKE} />
                <XAxis dataKey="type" tick={CHART_AXIS_TICK} />
                <YAxis tick={CHART_AXIS_TICK} />
                <Tooltip {...CHART_TOOLTIP_STYLE} />
                <Bar dataKey="count" fill={CHART_COLORS.blue} radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Row 2 of EDA Charts */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card
          title="Numerical Distribution (Tenure)"
          subtitle="Customer count by tenure bucket"
        >
          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={health.numericalDistribution}>
                <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID_STROKE} />
                <XAxis dataKey="bucket" tick={CHART_AXIS_TICK} />
                <YAxis tick={CHART_AXIS_TICK} />
                <Tooltip {...CHART_TOOLTIP_STYLE} />
                <Bar dataKey="customers" fill={CHART_COLORS.teal} radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card
          title="Categorical Churn Breakdown"
          subtitle="Retained vs. Churned by Contract Type"
        >
          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={health.categoricalDistribution}>
                <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID_STROKE} />
                <XAxis dataKey="category" tick={CHART_AXIS_TICK} />
                <YAxis tick={CHART_AXIS_TICK} />
                <Tooltip {...CHART_TOOLTIP_STYLE} />
                <Legend wrapperStyle={{ fontSize: '11px', color: '#94A3B8' }} />
                <Bar dataKey="retained" name="Retained" fill={CHART_COLORS.teal} radius={[4, 4, 0, 0]} />
                <Bar dataKey="churned" name="Churned" fill={CHART_COLORS.purple} radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card
          title="Feature Correlation with Churn"
          subtitle="Pearson correlation direction & strength"
        >
          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={health.featureCorrelations}
                layout="vertical"
                margin={{ left: 30, right: 10 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID_STROKE} />
                <XAxis
                  type="number"
                  domain={[-0.5, 0.5]}
                  tick={CHART_AXIS_TICK}
                />
                <YAxis
                  type="category"
                  dataKey="feature"
                  width={130}
                  tick={{ fontSize: 10, fill: '#94A3B8' }}
                />
                <Tooltip {...CHART_TOOLTIP_STYLE} />
                <Bar dataKey="correlation" radius={[0, 4, 4, 0]}>
                  {health.featureCorrelations.map((entry) => (
                    <Cell
                      key={entry.feature}
                      fill={entry.correlation >= 0 ? CHART_COLORS.purple : CHART_COLORS.teal}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Column Statistics Table */}
      <Card
        title="Column Statistics & Quality Inspection"
        subtitle="Summary statistics, missingness, and health status per column"
        actions={
          <div className="w-56">
            <Input
              id="column-search"
              placeholder="Filter columns..."
              value={columnQuery}
              onChange={(e) => setColumnQuery(e.target.value)}
            />
          </div>
        }
      >
        <Table
          columns={columnTableHeaders}
          data={filteredColumns}
          keyField="column"
          emptyTitle="No matching columns"
          emptyDescription="Clear the column filter to view all schema statistics."
        />
      </Card>
    </div>
  );
}
