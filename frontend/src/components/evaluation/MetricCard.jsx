import { Card } from '../ui';
import { formatPercent } from '../../utils/formatters';

export function MetricCard({
  name,
  score,
  baselineScore,
  explanation,
}) {
  const pctValue = Math.min(100, Math.max(0, Number(score) * 100));
  const deltaPct =
    baselineScore !== undefined
      ? (Number(score) - Number(baselineScore)) * 100
      : null;

  return (
    <Card>
      <div className="flex items-start justify-between gap-2">
        <p className="text-xs font-semibold text-[#94A3B8]">{name}</p>
        {deltaPct !== null && (
          <span
            className={`tabular-nums rounded-full border px-2 py-0.5 text-[11px] font-medium ${
              deltaPct >= 0
                ? 'border-[#22C55E]/30 bg-[#22C55E]/15 text-[#4ADE80]'
                : 'border-[#EF4444]/30 bg-[#EF4444]/15 text-[#F87171]'
            }`}
          >
            {deltaPct >= 0 ? '+' : ''}
            {deltaPct.toFixed(1)}% vs base
          </span>
        )}
      </div>

      <p className="tabular-nums mt-2 text-2xl font-semibold tracking-tight text-[#F1F5F9]">
        {formatPercent(score)}
      </p>

      <div className="mt-2.5 h-1.5 w-full overflow-hidden rounded-full bg-[#192337]">
        <div
          className="h-full rounded-full bg-[#22C1C3] transition-all"
          style={{ width: `${pctValue}%` }}
        />
      </div>

      <p className="mt-2.5 text-xs text-[#94A3B8]">{explanation}</p>
    </Card>
  );
}
