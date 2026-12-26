import { useNavigate } from 'react-router-dom';
import { ArrowRight, CheckCircle2 } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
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
  EmptyState,
  ErrorState,
  LoadingSpinner,
  Table,
} from '../components/ui';
import { formatPercent } from '../utils/formatters';

export function ModelComparisonPage() {
  const navigate = useNavigate();
  const { activeDataset, activeModel, setActiveModel, markStageComplete } =
    useWorkflow();
  const { data, loading, error, unauthorized, refetch } = useAsync(
    () => churnApi.getModelEvaluation(activeDataset?.id),
    [activeDataset?.id]
  );

  if (loading) return <LoadingSpinner label="Comparing candidate models..." />;
  if (error) {
    return (
      <ErrorState
        unauthorized={unauthorized}
        message={error}
        onRetry={refetch}
      />
    );
  }

  const models = data?.models || [];
  if (models.length === 0) {
    return (
      <EmptyState
        title="No evaluated models available"
        description="Run model training or select a validated dataset to compare churn models."
      />
    );
  }

  const chartData = models.map((m) => ({
    name: m.name,
    Accuracy: Number((m.accuracy * 100).toFixed(1)),
    Precision: Number((m.precision * 100).toFixed(1)),
    Recall: Number((m.recall * 100).toFixed(1)),
    F1: Number((m.f1Score * 100).toFixed(1)),
    ROC_AUC: Number((m.rocAuc * 100).toFixed(1)),
  }));

  const columns = [
    { key: 'name', label: 'Model Name' },
    {
      key: 'accuracy',
      label: 'Accuracy',
      render: (row) => <span className="tabular-nums">{formatPercent(row.accuracy)}</span>,
    },
    {
      key: 'precision',
      label: 'Precision',
      render: (row) => <span className="tabular-nums">{formatPercent(row.precision)}</span>,
    },
    {
      key: 'recall',
      label: 'Recall',
      render: (row) => <span className="tabular-nums">{formatPercent(row.recall)}</span>,
    },
    {
      key: 'f1Score',
      label: 'F1-Score',
      render: (row) => <span className="tabular-nums">{formatPercent(row.f1Score)}</span>,
    },
    {
      key: 'rocAuc',
      label: 'ROC-AUC',
      render: (row) => <span className="tabular-nums">{formatPercent(row.rocAuc)}</span>,
    },
    {
      key: 'status',
      label: 'Tier',
      render: (row) => (
        <Badge tone={row.status === 'Recommended' ? 'teal' : 'neutral'}>
          {row.status}
        </Badge>
      ),
    },
    {
      key: 'select',
      label: 'Action',
      render: (row) => {
        const isSelected = activeModel?.id === row.id;
        return (
          <Button
            size="sm"
            variant={isSelected ? 'secondary' : 'primary'}
            onClick={() => {
              setActiveModel(row);
              markStageComplete('model-evaluation');
            }}
          >
            {isSelected ? (
              <>
                <CheckCircle2 className="h-3.5 w-3.5 text-[#22C1C3]" />
                Active
              </>
            ) : (
              'Select'
            )}
          </Button>
        );
      },
    },
  ];

  return (
    <div className="space-y-6">
      <Card
        title="Candidate Model Comparison"
        subtitle={`Cross-validation metrics on ${activeDataset?.name}`}
        actions={
          <div className="flex items-center gap-2">
            <Badge tone="warning">Simulated Model Results</Badge>
            <Button size="sm" onClick={() => navigate('/model-evaluation')}>
              Open AI Report Card
              <ArrowRight className="h-3.5 w-3.5" />
            </Button>
          </div>
        }
      >
        <Table columns={columns} data={models} keyField="id" />
      </Card>

      <Card
        title="Model Performance Comparison (%)"
        subtitle="Side-by-side comparison across Accuracy, Precision, Recall, F1-Score, and ROC-AUC"
      >
        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID_STROKE} />
              <XAxis dataKey="name" tick={CHART_AXIS_TICK} />
              <YAxis domain={[0, 100]} tick={CHART_AXIS_TICK} />
              <Tooltip {...CHART_TOOLTIP_STYLE} />
              <Legend wrapperStyle={{ fontSize: '11px', color: '#94A3B8' }} />
              <Bar dataKey="Accuracy" fill={CHART_COLORS.blue} radius={[4, 4, 0, 0]} />
              <Bar dataKey="Precision" fill={CHART_COLORS.teal} radius={[4, 4, 0, 0]} />
              <Bar dataKey="Recall" fill={CHART_COLORS.warning} radius={[4, 4, 0, 0]} />
              <Bar dataKey="F1" fill={CHART_COLORS.purple} radius={[4, 4, 0, 0]} />
              <Bar dataKey="ROC_AUC" name="ROC-AUC" fill={CHART_COLORS.success} radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Card>
    </div>
  );
}
