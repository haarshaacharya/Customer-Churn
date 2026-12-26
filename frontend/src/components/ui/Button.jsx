import { cn } from '../../utils/cn';

const VARIANT_CLASSES = {
  primary: 'bg-[#3B82F6] text-white hover:bg-[#2563EB] border-transparent shadow-xs',
  secondary: 'bg-[#192337] text-[#F1F5F9] hover:bg-[#22304A] border-[#263247]',
  ghost: 'bg-transparent text-[#94A3B8] hover:bg-[#192337] hover:text-[#F1F5F9] border-transparent',
  danger: 'bg-[#EF4444] text-white hover:bg-[#DC2626] border-transparent shadow-xs',
};

const SIZE_CLASSES = {
  sm: 'px-3 py-1.5 text-xs',
  md: 'px-4 py-2 text-sm',
  lg: 'px-5 py-2.5 text-sm',
};

export function Button({
  children,
  variant = 'primary',
  size = 'md',
  type = 'button',
  disabled = false,
  className = '',
  ...props
}) {
  return (
    <button
      type={type}
      disabled={disabled}
      className={cn(
        'inline-flex items-center justify-center gap-2 rounded-xl border font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-[#3B82F6]/40 disabled:cursor-not-allowed disabled:opacity-50',
        VARIANT_CLASSES[variant] || VARIANT_CLASSES.primary,
        SIZE_CLASSES[size] || SIZE_CLASSES.md,
        className
      )}
      {...props}
    >
      {children}
    </button>
  );
}
