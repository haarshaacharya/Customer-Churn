import { cn } from '../../utils/cn';

const TONE_CLASSES = {
  neutral: 'bg-[#192337] text-[#94A3B8] border-[#263247]',
  info: 'bg-[#3B82F6]/15 text-[#60A5FA] border-[#3B82F6]/30',
  teal: 'bg-[#22C1C3]/15 text-[#22C1C3] border-[#22C1C3]/30',
  purple: 'bg-[#C084FC]/15 text-[#C084FC] border-[#C084FC]/30',
  success: 'bg-[#22C55E]/15 text-[#4ADE80] border-[#22C55E]/30',
  warning: 'bg-[#EAB308]/15 text-[#FACC15] border-[#EAB308]/30',
  danger: 'bg-[#EF4444]/15 text-[#F87171] border-[#EF4444]/30',
};

export function Badge({ children, tone = 'neutral', className = '' }) {
  return (
    <span
      className={cn(
        'inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium whitespace-nowrap',
        TONE_CLASSES[tone] || TONE_CLASSES.neutral,
        className
      )}
    >
      {children}
    </span>
  );
}
