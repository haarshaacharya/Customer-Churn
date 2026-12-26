import { NavLink } from 'react-router-dom';
import { Check, ChevronRight } from 'lucide-react';
import { WORKFLOW_STAGES } from '../../data/mockData';
import { useWorkflow } from '../../context/WorkflowContext';
import { cn } from '../../utils/cn';

export function WorkflowStepper() {
  const { completedStages } = useWorkflow();

  return (
    <nav
      aria-label="Workflow stages"
      className="rounded-2xl border border-[#263247] bg-[#141B2B] p-2"
    >
      <ol className="grid grid-cols-1 gap-1.5 sm:grid-cols-2 lg:grid-cols-4">
        {WORKFLOW_STAGES.map((stage, idx) => {
          const isCompleted = completedStages.includes(stage.id);
          return (
            <li key={stage.id} className="flex items-center">
              <NavLink
                to={stage.path}
                className={({ isActive }) =>
                  cn(
                    'flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left transition-colors',
                    isActive
                      ? 'bg-[#192337] text-[#F1F5F9] ring-1 ring-[#3B82F6]/50'
                      : 'text-[#94A3B8] hover:bg-[#192337]/60 hover:text-[#F1F5F9]'
                  )
                }
              >
                {({ isActive }) => (
                  <>
                    <span
                      className={cn(
                        'flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-semibold tabular-nums',
                        isActive
                          ? 'bg-[#3B82F6] text-white'
                          : isCompleted
                          ? 'bg-[#22C1C3]/20 text-[#22C1C3] border border-[#22C1C3]/30'
                          : 'bg-[#192337] text-[#94A3B8] border border-[#263247]'
                      )}
                    >
                      {isCompleted && !isActive ? (
                        <Check className="h-3.5 w-3.5" />
                      ) : (
                        stage.step
                      )}
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-xs font-semibold">
                        {stage.label}
                      </p>
                      <p className="truncate text-[11px] text-[#64748B]">
                        Stage {stage.step} of 4
                      </p>
                    </div>
                    {idx < WORKFLOW_STAGES.length - 1 && (
                      <ChevronRight className="hidden h-4 w-4 shrink-0 text-[#263247] lg:block" />
                    )}
                  </>
                )}
              </NavLink>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
