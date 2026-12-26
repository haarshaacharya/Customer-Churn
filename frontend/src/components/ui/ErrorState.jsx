import { AlertTriangle, Lock, RefreshCw } from 'lucide-react';
import { Button } from './Button';

export function ErrorState({
  title,
  message = 'Something went wrong while loading this view.',
  unauthorized = false,
  onRetry,
}) {
  const resolvedTitle =
    title || (unauthorized ? 'Unauthorized Access' : 'Unable to Load Data');

  return (
    <div
      className={`flex flex-col items-center justify-center rounded-2xl border px-6 py-10 text-center ${
        unauthorized
          ? 'border-[#EAB308]/30 bg-[#EAB308]/10'
          : 'border-[#EF4444]/30 bg-[#EF4444]/10'
      }`}
      role="alert"
    >
      <div
        className={`mb-3 flex h-11 w-11 items-center justify-center rounded-full ${
          unauthorized
            ? 'bg-[#EAB308]/20 text-[#FACC15]'
            : 'bg-[#EF4444]/20 text-[#F87171]'
        }`}
      >
        {unauthorized ? (
          <Lock className="h-5 w-5" />
        ) : (
          <AlertTriangle className="h-5 w-5" />
        )}
      </div>
      <h3 className="text-sm font-semibold text-[#F1F5F9]">{resolvedTitle}</h3>
      <p className="mt-1 max-w-md text-xs text-[#94A3B8]">{message}</p>
      {onRetry && (
        <Button
          variant="secondary"
          size="sm"
          onClick={onRetry}
          className="mt-4"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Retry
        </Button>
      )}
    </div>
  );
}
