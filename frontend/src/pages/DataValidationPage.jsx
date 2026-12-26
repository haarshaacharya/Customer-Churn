import { useNavigate } from 'react-router-dom';
import { ArrowRight } from 'lucide-react';
import { useWorkflow } from '../context/WorkflowContext';
import { ValidationAutoFixPanel } from '../components/import/ValidationAutoFixPanel';
import { Button } from '../components/ui';

export function DataValidationPage() {
  const navigate = useNavigate();
  const {
    activeDataset,
    acceptedFixes,
    setAcceptedFixes,
    datasetConfirmed,
    setDatasetConfirmed,
    markStageComplete,
  } = useWorkflow();

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold text-[#F1F5F9]">
            Validation &amp; Auto-Fix Review — {activeDataset?.name}
          </h2>
          <p className="text-xs text-[#94A3B8]">
            Inspect detected issues, accept or reject proposed fixes, and confirm your cleaned dataset.
          </p>
        </div>
        <Button
          size="sm"
          onClick={() => {
            setDatasetConfirmed(true);
            markStageComplete('data-import');
            navigate('/data-health');
          }}
        >
          Open Data Health Report
          <ArrowRight className="h-3.5 w-3.5" />
        </Button>
      </div>

      <ValidationAutoFixPanel
        dataset={activeDataset}
        acceptedFixes={acceptedFixes}
        onChangeAcceptedFixes={setAcceptedFixes}
        isConfirmed={datasetConfirmed}
        onConfirmDataset={() => {
          setDatasetConfirmed(true);
          markStageComplete('data-import');
        }}
      />
    </div>
  );
}
