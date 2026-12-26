import { cn } from '../../utils/cn';

export function Select({
  label,
  id,
  options = [],
  error,
  className = '',
  ...props
}) {
  return (
    <div className="w-full">
      {label && (
        <label
          htmlFor={id}
          className="mb-1.5 block text-xs font-medium text-[#94A3B8]"
        >
          {label}
        </label>
      )}
      <select
        id={id}
        className={cn(
          'w-full rounded-xl border bg-[#0B0F19] px-3 py-2 text-sm text-[#F1F5F9] transition-colors focus:border-[#3B82F6] focus:outline-none focus:ring-2 focus:ring-[#3B82F6]/25 disabled:bg-[#141B2B] disabled:text-[#64748B]',
          error ? 'border-[#EF4444]' : 'border-[#263247]',
          className
        )}
        {...props}
      >
        {options.map((option) => (
          <option key={option.value} value={option.value} className="bg-[#141B2B] text-[#F1F5F9]">
            {option.label}
          </option>
        ))}
      </select>
      {error && <p className="mt-1 text-xs text-[#EF4444]">{error}</p>}
    </div>
  );
}
