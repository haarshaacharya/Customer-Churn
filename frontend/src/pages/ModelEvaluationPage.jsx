import { useNavigate } from 'react-router-dom';
import { ArrowRight, Award, CheckCircle2 } from 'lucide-react';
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
import { MetricCard } from '../components/evaluation/MetricCard';
import { ConfusionMatrixCard } from '../components/evaluation/ConfusionMatrixCard';
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  LoadingSpinner,
  Table,
} from '../components/ui';
import { formatNumber, formatPercent } from '../utils/formatters';

export function ModelEvaluationPage() {
  const navigate = useNavigate();
  const { activeDataset, activeModel, setActiveModel, markStageComplete } =
    useWorkflow();

  const { data, loading, error, unauthorized, refetch } = useAsync(
    () => churnApi.getModelEvaluation(activeDataset?.id),
    [activeDataset?.id]
  );

  const handleSelectModel = (model) => {
    setActiveModel(model);
    markStageComplete('model-evaluation');
  };

  const handleProceed = () => {
    markStageComplete('model-evaluation');
    navigate('/customer-risk');
  };

  if (loading) return <LoadingSpinner label="Loading AI model report card..." />;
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
        title="No model evaluation results"
        description="Select a validated dataset to inspect model evaluation metrics."
      />
    );
  }

  const evaluationMeta = data?.evaluationMeta || {};
  const selectedModel =
    models.find((m) => m.id === activeModel?.id) || models[0];
  const baselineModel =
    models.find((m) => m.status === 'Baseline') || models[models.length - 1];
  const bestModel =
    models.find((m) => m.id === evaluationMeta.bestModelId) || models[0];

  const metricComparisonData = [
    {
      metric: 'Accuracy',
      Active: Number((selectedModel.accuracy * 100).toFixed(1)),
      Baseline: Number((baselineModel.accuracy * 100).toFixed(1)),
    },
    {
      metric: 'Precision',
      Active: Number((selectedModel.precision * 100).toFixed(1)),
      Baseline: Number((baselineModel.precision * 100).toFixed(1)),
    },
    {
      metric: 'Recall',
      Active: Number((selectedModel.recall * 100).toFixed(1)),
      Baseline: Number((baselineModel.recall * 100).toFixed(1)),
    },
    {
      metric: 'F1-Score',
      Active: Number((selectedModel.f1Score * 100).toFixed(1)),
      Baseline: Number((baselineModel.f1Score * 100).toFixed(1)),
    },
    {
      metric: 'ROC-AUC',
      Active: Number((selectedModel.rocAuc * 100).toFixed(1)),
      Baseline: Number((baselineModel.rocAuc * 100).toFixed(1)),
    },
  ];

  const modelColumns = [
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
      label: 'Status',
      render: (row) => (
        <Badge tone={row.status === 'Recommended' ? 'teal' : 'neutral'}>
          {row.status}
        </Badge>
      ),
    },
    {
      key: 'action',
      label: 'Selection',
      render: (row) => {
        const isSelected = selectedModel.id === row.id;
        return (
          <Button
            size="sm"
            variant={isSelected ? 'secondary' : 'primary'}
            onClick={() => handleSelectModel(row)}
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
      {/* Evaluation Summary */}
      <Card
        title="AI Model Evaluation Summary"
        subtitle={evaluationMeta.summaryText}
        actions={
          <div className="flex items-center gap-2">
            {evaluationMeta.isSimulated && (
              <Badge tone="warning">Simulated Model Results (Mock)</Badge>
            )}
            <Button size="sm" onClick={handleProceed}>
              Proceed to Customer Risk
              <ArrowRight className="h-3.5 w-3.5" />
            </Button>
          </div>
        }
      >
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <div className="rounded-xl border border-[#22C1C3]/30 bg-[#22C1C3]/10 p-3">
            <div className="flex items-center gap-1.5 text-xs font-medium text-[#22C1C3]">
              <Award className="h-3.5 w-3.5" />
              Best-Performing Model
            </div>
            <p className="mt-1 text-sm font-semibold text-[#F1F5F9]">
              {bestModel.name}
            </p>
          </div>
          <div className="rounded-xl border border-[#263247] bg-[#192337]/50 p-3">
            <p className="text-xs text-[#94A3B8]">Dataset</p>
            <p className="mt-1 truncate text-sm font-semibold text-[#F1F5F9]">
              {activeDataset?.name}
            </p>
          </div>
          <div className="rounded-xl border border-[#263247] bg-[#192337]/50 p-3">
            <p className="text-xs text-[#94A3B8]">Training Records</p>
            <p className="tabular-nums mt-1 text-sm font-semibold text-[#F1F5F9]">
              {formatNumber(evaluationMeta.trainRecords)}
            </p>
          </div>
          <div className="rounded-xl border border-[#263247] bg-[#192337]/50 p-3">
            <p className="text-xs text-[#94A3B8]">Testing Records</p>
            <p className="tabular-nums mt-1 text-sm font-semibold text-[#F1F5F9]">
              {formatNumber(evaluationMeta.testRecords)}
            </p>
          </div>
          <div className="rounded-xl border border-[#263247] bg-[#192337]/50 p-3">
            <p className="text-xs text-[#94A3B8]">Evaluation Status</p>
            <div className="mt-1">
              <Badge tone="success">{evaluationMeta.status}</Badge>
            </div>
          </div>
        </div>
      </Card>

      {/* 5 Individual Metric Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <MetricCard
          name="Accuracy"
          score={selectedModel.accuracy}
          baselineScore={baselineModel.accuracy}
          explanation="Overall share of correct churn and retention predictions."
        />
        <MetricCard
          name="Precision"
          score={selectedModel.precision}
          baselineScore={baselineModel.precision}
          explanation="Proportion of predicted churners who actually churned."
        />
        <MetricCard
          name="Recall"
          score={selectedModel.recall}
          baselineScore={baselineModel.recall}
          explanation="Share of actual churners successfully caught by the model."
        />
        <MetricCard
          name="F1-Score"
          score={selectedModel.f1Score}
          baselineScore={baselineModel.f1Score}
          explanation="Harmonic balance between Precision and Recall."
        />
        <MetricCard
          name="ROC-AUC"
          score={selectedModel.rocAuc}
          baselineScore={baselineModel.rocAuc}
          explanation="Ability to rank high-risk customers above retained accounts."
        />
      </div>

      {/* Model Comparison Table */}
      <Card
        title="Model Comparison"
        subtitle={`Comparing ${models.length} trained candidates · Active: ${selectedModel.name}`}
      >
        <Table columns={modelColumns} data={models} keyField="id" />
      </Card>

      {/* Visual Confusion Matrix */}
      <ConfusionMatrixCard
        matrix={selectedModel.confusionMatrix}
        modelName={selectedModel.name}
      />

      {/* Charts: Active vs Baseline Metric Comparison & Global Feature Importance */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card
          title="Metric Comparison vs. Baseline (%)"
          subtitle={`${selectedModel.name} compared against ${baselineModel.name}`}
        >
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={metricComparisonData}>
                <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID_STROKE} />
                <XAxis dataKey="metric" tick={CHART_AXIS_TICK} />
                <YAxis domain={[0, 100]} tick={CHART_AXIS_TICK} />
                <Tooltip {...CHART_TOOLTIP_STYLE} />
                <Legend wrapperStyle={{ fontSize: '11px', color: '#94A3B8' }} />
                <Bar
                  dataKey="Active"
                  name={selectedModel.name}
                  fill={CHART_COLORS.teal}
                  radius={[4, 4, 0, 0]}
                />
                <Bar
                  dataKey="Baseline"
                  name={baselineModel.name}
                  fill={CHART_COLORS.purple}
                  radius={[4, 4, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card
          title="Top Global Churn Drivers"
          subtitle={`Relative feature importance for ${selectedModel.name}`}
        >
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={data?.featureImportance || []}
                layout="vertical"
                margin={{ left: 40, right: 20 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID_STROKE} />
                <XAxis type="number" tick={CHART_AXIS_TICK} />
                <YAxis
                  type="category"
                  dataKey="feature"
                  width={160}
                  tick={CHART_AXIS_TICK}
                />
                <Tooltip {...CHART_TOOLTIP_STYLE} />
                <Bar dataKey="importance" fill={CHART_COLORS.teal} radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>
    </div>
  );
}
