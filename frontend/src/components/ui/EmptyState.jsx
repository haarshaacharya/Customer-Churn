import { Inbox } from 'lucide-react';

export function EmptyState({
  title = 'No data available',
  description = 'Try adjusting your filters or importing a dataset.',
  action,
  icon: Icon = Inbox,
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-[#263247] bg-[#141B2B]/60 px-6 py-12 text-center">
      <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-full border border-[#263247] bg-[#192337] text-[#94A3B8]">
        <Icon className="h-5 w-5" />
      </div>
      <h3 className="text-sm font-semibold text-[#F1F5F9]">{title}</h3>
      <p className="mt-1 max-w-sm text-xs text-[#94A3B8]">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
