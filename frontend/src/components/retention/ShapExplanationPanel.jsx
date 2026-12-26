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
import { ArrowDownRight, ArrowUpRight } from 'lucide-react';
import {
  CHART_AXIS_TICK,
  CHART_COLORS,
  CHART_GRID_STROKE,
  CHART_TOOLTIP_STYLE,
} from '../../utils/chartTheme';
import { Badge } from '../ui';

export function ShapExplanationPanel({ factors = [] }) {
  const increasing = factors.filter((f) => f.impact > 0);
  const decreasing = factors.filter((f) => f.impact < 0);

  return (
    <div className="space-y-4 rounded-2xl border border-[#263247] bg-[#192337]/50 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h4 className="text-xs font-semibold uppercase tracking-wide text-[#F1F5F9]">
            Individual SHAP Explanation
          </h4>
          <p className="text-[11px] text-[#94A3B8]">
            Feature-level drivers pushing predicted churn risk up or down
          </p>
        </div>
        <Badge tone="warning">Mock SHAP Explanation (Simulated)</Badge>
      </div>

      {/* SHAP Impact Bar Chart */}
      <div className="h-44 w-full rounded-xl border border-[#263247] bg-[#0B0F19] p-2">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart
            data={factors}
            layout="vertical"
            margin={{ left: 20, right: 15 }}
          >
            <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID_STROKE} />
            <XAxis
              type="number"
              domain={[-0.35, 0.35]}
              tick={CHART_AXIS_TICK}
            />
            <YAxis
              type="category"
              dataKey="feature"
              width={145}
              tick={CHART_AXIS_TICK}
            />
            <Tooltip {...CHART_TOOLTIP_STYLE} />
            <Bar dataKey="impact" radius={[0, 4, 4, 0]}>
              {factors.map((entry) => (
                <Cell
                  key={entry.feature}
                  fill={entry.impact >= 0 ? CHART_COLORS.danger : CHART_COLORS.teal}
                />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>

      {/* Plain-English Explanations */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <div className="space-y-1.5 rounded-xl border border-[#EF4444]/30 bg-[#141B2B] p-3">
          <p className="flex items-center gap-1 text-[11px] font-semibold text-[#F87171]">
            <ArrowUpRight className="h-3.5 w-3.5" />
            Increasing Churn Risk
          </p>
          {increasing.length === 0 ? (
            <p className="text-xs text-[#64748B]">No major risk-increasing factors.</p>
          ) : (
            increasing.map((f) => (
              <p key={f.feature} className="text-xs text-[#E2E8F0]">
                • {f.explanation}
              </p>
            ))
          )}
        </div>

        <div className="space-y-1.5 rounded-xl border border-[#22C1C3]/30 bg-[#141B2B] p-3">
          <p className="flex items-center gap-1 text-[11px] font-semibold text-[#22C1C3]">
            <ArrowDownRight className="h-3.5 w-3.5" />
            Decreasing Churn Risk
          </p>
          {decreasing.length === 0 ? (
            <p className="text-xs text-[#64748B]">No major protective factors.</p>
          ) : (
            decreasing.map((f) => (
              <p key={f.feature} className="text-xs text-[#E2E8F0]">
                • {f.explanation}
              </p>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
