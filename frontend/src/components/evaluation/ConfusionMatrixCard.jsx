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
import {
  CHART_AXIS_TICK,
  CHART_COLORS,
  CHART_GRID_STROKE,
  CHART_TOOLTIP_STYLE,
} from '../../utils/chartTheme';
import { Card } from '../ui';
import { formatNumber } from '../../utils/formatters';

export function ConfusionMatrixCard({ matrix, modelName }) {
  if (!matrix) return null;

  const { tp, fp, fn, tn } = matrix;
  const chartData = [
    { label: 'True Positive', count: tp, color: CHART_COLORS.teal },
    { label: 'True Negative', count: tn, color: CHART_COLORS.blue },
    { label: 'False Positive', count: fp, color: CHART_COLORS.warning },
    { label: 'False Negative', count: fn, color: CHART_COLORS.danger },
  ];

  return (
    <Card
      title={`Confusion Matrix — ${modelName}`}
      subtitle="Actual vs. Predicted churn outcomes on test split"
    >
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* 2x2 Matrix Grid */}
        <div className="space-y-2">
          <div className="grid grid-cols-3 gap-2 text-center text-[11px] font-semibold text-[#94A3B8]">
            <div />
            <div>Predicted: Churn</div>
            <div>Predicted: Retain</div>
          </div>

          <div className="grid grid-cols-3 items-stretch gap-2">
            <div className="flex items-center justify-end pr-2 text-[11px] font-semibold text-[#94A3B8]">
              Actual: Churn
            </div>
            <div className="rounded-xl border border-[#22C1C3]/30 bg-[#22C1C3]/10 p-3 text-center">
              <p className="text-[11px] font-medium text-[#22C1C3]">
                True Positive (TP)
              </p>
              <p className="tabular-nums mt-1 text-xl font-semibold text-[#F1F5F9]">
                {formatNumber(tp)}
              </p>
            </div>
            <div className="rounded-xl border border-[#EF4444]/30 bg-[#EF4444]/10 p-3 text-center">
              <p className="text-[11px] font-medium text-[#F87171]">
                False Negative (FN)
              </p>
              <p className="tabular-nums mt-1 text-xl font-semibold text-[#F1F5F9]">
                {formatNumber(fn)}
              </p>
            </div>
          </div>

          <div className="grid grid-cols-3 items-stretch gap-2">
            <div className="flex items-center justify-end pr-2 text-[11px] font-semibold text-[#94A3B8]">
              Actual: Retain
            </div>
            <div className="rounded-xl border border-[#EAB308]/30 bg-[#EAB308]/10 p-3 text-center">
              <p className="text-[11px] font-medium text-[#FACC15]">
                False Positive (FP)
              </p>
              <p className="tabular-nums mt-1 text-xl font-semibold text-[#F1F5F9]">
                {formatNumber(fp)}
              </p>
            </div>
            <div className="rounded-xl border border-[#3B82F6]/30 bg-[#3B82F6]/10 p-3 text-center">
              <p className="text-[11px] font-medium text-[#60A5FA]">
                True Negative (TN)
              </p>
              <p className="tabular-nums mt-1 text-xl font-semibold text-[#F1F5F9]">
                {formatNumber(tn)}
              </p>
            </div>
          </div>
        </div>

        {/* Recharts Confusion Matrix Breakdown */}
        <div className="h-56 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID_STROKE} />
              <XAxis dataKey="label" tick={CHART_AXIS_TICK} />
              <YAxis tick={CHART_AXIS_TICK} />
              <Tooltip {...CHART_TOOLTIP_STYLE} />
              <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                {chartData.map((entry) => (
                  <Cell key={entry.label} fill={entry.color} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </Card>
  );
}
