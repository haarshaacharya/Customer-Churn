import { Loader2 } from 'lucide-react';

export function LoadingSpinner({ label = 'Loading...', className = '' }) {
  return (
    <div
      className={`flex flex-col items-center justify-center gap-2.5 py-12 text-[#94A3B8] ${className}`}
      role="status"
      aria-live="polite"
    >
      <Loader2 className="h-6 w-6 animate-spin text-[#22C1C3]" />
      {label && <p className="text-sm font-medium">{label}</p>}
    </div>
  );
}
