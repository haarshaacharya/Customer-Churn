import { Card } from './Card';
import { cn } from '../../utils/cn';

export function StatCard({
  label,
  value,
  hint,
  icon: Icon,
  tone = 'neutral',
}) {
  const toneClasses = {
    neutral: 'bg-[#192337] text-[#94A3B8] border border-[#263247]',
    info: 'bg-[#3B82F6]/15 text-[#60A5FA] border border-[#3B82F6]/25',
    teal: 'bg-[#22C1C3]/15 text-[#22C1C3] border border-[#22C1C3]/25',
    purple: 'bg-[#C084FC]/15 text-[#C084FC] border border-[#C084FC]/25',
    danger: 'bg-[#EF4444]/15 text-[#F87171] border border-[#EF4444]/25',
    success: 'bg-[#22C55E]/15 text-[#4ADE80] border border-[#22C55E]/25',
    warning: 'bg-[#EAB308]/15 text-[#FACC15] border border-[#EAB308]/25',
  };

  return (
    <Card>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-xs font-medium text-[#94A3B8]">{label}</p>
          <p className="tabular-nums mt-1.5 text-2xl font-semibold tracking-tight text-[#F1F5F9]">
            {value}
          </p>
          {hint && <p className="mt-1 text-xs text-[#64748B]">{hint}</p>}
        </div>
        {Icon && (
          <div
            className={cn(
              'flex h-9 w-9 shrink-0 items-center justify-center rounded-xl',
              toneClasses[tone] || toneClasses.neutral
            )}
          >
            <Icon className="h-4 w-4" />
          </div>
        )}
      </div>
    </Card>
  );
}
