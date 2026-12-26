import { useNavigate } from 'react-router-dom';
import { ArrowRight } from 'lucide-react';
import { useWorkflow } from '../context/WorkflowContext';
import { getMissingRequiredRoles } from '../utils/csvProcessor';
import { ColumnMappingPanel } from '../components/import/ColumnMappingPanel';
import { Button, Card } from '../components/ui';

export function ColumnMappingPage() {
  const navigate = useNavigate();
  const { activeDataset, columnMappings, setColumnMappings, markStageComplete } =
    useWorkflow();
  const missingRequired = getMissingRequiredRoles(columnMappings);

  return (
    <Card
      title={`Column Mapping — ${activeDataset?.name || ''}`}
      subtitle="Automatically or manually map source columns to target churn pipeline fields."
      actions={
        <Button
          size="sm"
          disabled={missingRequired.length > 0}
          onClick={() => {
            markStageComplete('data-import');
            navigate('/data-validation');
          }}
        >
          Continue to Validation
          <ArrowRight className="h-3.5 w-3.5" />
        </Button>
      }
    >
      <ColumnMappingPanel
        dataset={activeDataset}
        mappings={columnMappings}
        onChangeMappings={setColumnMappings}
      />
    </Card>
  );
}
