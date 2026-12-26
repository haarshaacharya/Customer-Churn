import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowLeft, ArrowRight, Check, CheckCircle2, Database, Trash2 } from 'lucide-react';
import { churnApi } from '../services/churnApi';
import { useAsync } from '../hooks/useAsync';
import { useWorkflow } from '../context/WorkflowContext';
import { getMissingRequiredRoles } from '../utils/csvProcessor';
import { CsvUploadZone } from '../components/import/CsvUploadZone';
import { ColumnMappingPanel } from '../components/import/ColumnMappingPanel';
import { ValidationAutoFixPanel } from '../components/import/ValidationAutoFixPanel';
import {
  Badge,
  Button,
  Card,
  ErrorState,
  LoadingSpinner,
  Table,
} from '../components/ui';
import { formatNumber, formatPercent } from '../utils/formatters';

const WIZARD_STEPS = [
  { step: 1, title: 'Select Dataset / Upload CSV' },
  { step: 2, title: 'Column Mapping' },
  { step: 3, title: 'Validation & Confirmation' },
];

export function DataImportPage() {
  const navigate = useNavigate();
  const {
    activeDataset,
    setActiveDataset,
    columnMappings,
    setColumnMappings,
    acceptedFixes,
    setAcceptedFixes,
    datasetConfirmed,
    setDatasetConfirmed,
    markStageComplete,
  } = useWorkflow();

  const { data: datasets, setData: setDatasets, loading, error, unauthorized, refetch } =
    useAsync(() => churnApi.getDatasets(), []);

  const [wizardStep, setWizardStep] = useState(1);

  if (loading) return <LoadingSpinner label="Loading available datasets..." />;
  if (error) {
    return (
      <ErrorState
        unauthorized={unauthorized}
        message={error}
        onRetry={refetch}
      />
    );
  }

  const handleUploadedDataset = (newDataset) => {
    setDatasets((prev) => [newDataset, ...(prev || [])]);
    setActiveDataset(newDataset);
  };

  const handleRemoveDataset = (datasetId) => {
    const remaining = (datasets || []).filter((d) => d.id !== datasetId);
    setDatasets(remaining);
    if (activeDataset?.id === datasetId && remaining.length > 0) {
      setActiveDataset(remaining[0]);
    }
  };

  const missingRequired = getMissingRequiredRoles(columnMappings);

  const previewColumns =
    activeDataset?.previewRows?.length > 0
      ? Object.keys(activeDataset.previewRows[0]).map((key) => ({
          key,
          label: key,
          render: (row) =>
            row[key] === '' || row[key] === null ? (
              <span className="italic text-[#EAB308]">(missing)</span>
            ) : (
              String(row[key])
            ),
        }))
      : [];

  return (
    <div className="space-y-6">
      {/* Three-Step Wizard Progress Indicator */}
      <Card bodyClassName="p-4">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <ol className="flex flex-wrap items-center gap-3">
            {WIZARD_STEPS.map((item) => {
              const isCurrent = wizardStep === item.step;
              const isDone = wizardStep > item.step;
              return (
                <li key={item.step} className="flex items-center gap-2">
                  <span
                    className={`flex h-7 w-7 items-center justify-center rounded-full text-xs font-semibold tabular-nums ${
                      isCurrent
                        ? 'bg-[#3B82F6] text-white'
                        : isDone
                        ? 'bg-[#22C1C3]/20 text-[#22C1C3] border border-[#22C1C3]/30'
                        : 'bg-[#192337] text-[#94A3B8] border border-[#263247]'
                    }`}
                  >
                    {isDone ? <Check className="h-3.5 w-3.5" /> : item.step}
                  </span>
                  <span
                    className={`text-xs font-semibold ${
                      isCurrent ? 'text-[#F1F5F9]' : 'text-[#94A3B8]'
                    }`}
                  >
                    {item.title}
                  </span>
                </li>
              );
            })}
          </ol>

          <div className="flex items-center gap-2">
            {wizardStep > 1 && (
              <Button
                variant="secondary"
                size="sm"
                onClick={() => setWizardStep((s) => s - 1)}
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                Back
              </Button>
            )}
            {wizardStep < 3 ? (
              <Button
                size="sm"
                disabled={
                  (wizardStep === 1 && !activeDataset) ||
                  (wizardStep === 2 && missingRequired.length > 0)
                }
                onClick={() => setWizardStep((s) => s + 1)}
              >
                Next
                <ArrowRight className="h-3.5 w-3.5" />
              </Button>
            ) : (
              <Button
                size="sm"
                onClick={() => {
                  setDatasetConfirmed(true);
                  markStageComplete('data-import');
                  navigate('/data-health');
                }}
              >
                Go to Data Health Report
                <ArrowRight className="h-3.5 w-3.5" />
              </Button>
            )}
          </div>
        </div>
      </Card>

      {/* Step 1: Select Dataset / Upload CSV */}
      {wizardStep === 1 && (
        <div className="space-y-6">
          <Card
            title="Step 1A: Select a Preloaded Dataset"
            subtitle="Choose a sample customer dataset with mock metadata or upload your own CSV below."
          >
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {(datasets || []).map((ds) => {
                const isSelected = activeDataset?.id === ds.id;
                return (
                  <div
                    key={ds.id}
                    className={`flex flex-col justify-between rounded-2xl border p-4 transition-colors ${
                      isSelected
                        ? 'border-[#3B82F6] bg-[#192337]'
                        : 'border-[#263247] bg-[#0B0F19]/60 hover:border-[#3B82F6]/40'
                    }`}
                  >
                    <div>
                      <div className="flex items-start justify-between gap-2">
                        <div className="flex items-center gap-2.5">
                          <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-[#263247] bg-[#141B2B] text-[#22C1C3]">
                            <Database className="h-4 w-4" />
                          </div>
                          <div>
                            <h3 className="text-sm font-semibold text-[#F1F5F9]">
                              {ds.name}
                            </h3>
                            <p className="text-xs text-[#64748B]">
                              {ds.fileName}
                            </p>
                          </div>
                        </div>
                        <Badge tone={isSelected ? 'teal' : 'success'}>
                          {isSelected ? 'Selected' : ds.status}
                        </Badge>
                      </div>

                      {ds.description && (
                        <p className="mt-2.5 text-xs text-[#94A3B8]">
                          {ds.description}
                        </p>
                      )}

                      <div className="mt-3 grid grid-cols-3 gap-2 border-t border-[#263247] pt-3 text-xs">
                        <div>
                          <p className="text-[#64748B]">Records</p>
                          <p className="tabular-nums font-semibold text-[#F1F5F9]">
                            {formatNumber(ds.rows)}
                          </p>
                        </div>
                        <div>
                          <p className="text-[#64748B]">Columns</p>
                          <p className="tabular-nums font-semibold text-[#F1F5F9]">
                            {ds.columns}
                          </p>
                        </div>
                        <div>
                          <p className="text-[#64748B]">Churn Rate</p>
                          <p className="tabular-nums font-semibold text-[#F1F5F9]">
                            {formatPercent(ds.churnRate)}
                          </p>
                        </div>
                      </div>

                      {ds.availableColumns && (
                        <div className="mt-3 flex flex-wrap gap-1">
                          {ds.availableColumns.slice(0, 6).map((col) => (
                            <span
                              key={col}
                              className="rounded-md border border-[#263247] bg-[#141B2B] px-1.5 py-0.5 text-[11px] text-[#94A3B8]"
                            >
                              {col}
                            </span>
                          ))}
                          {ds.availableColumns.length > 6 && (
                            <span className="text-[11px] text-[#64748B]">
                              +{ds.availableColumns.length - 6} more
                            </span>
                          )}
                        </div>
                      )}
                    </div>

                    <div className="mt-4 flex items-center justify-end gap-2">
                      {(datasets || []).length > 1 && (
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => handleRemoveDataset(ds.id)}
                          aria-label={`Remove ${ds.name}`}
                        >
                          <Trash2 className="h-3.5 w-3.5 text-[#94A3B8]" />
                          Remove
                        </Button>
                      )}
                      <Button
                        size="sm"
                        variant={isSelected ? 'secondary' : 'primary'}
                        onClick={() => setActiveDataset(ds)}
                      >
                        {isSelected ? (
                          <>
                            <CheckCircle2 className="h-3.5 w-3.5 text-[#22C1C3]" />
                            Active Dataset
                          </>
                        ) : (
                          'Use Dataset'
                        )}
                      </Button>
                    </div>
                  </div>
                );
              })}
            </div>
          </Card>

          <Card
            title="Step 1B: Or Upload a Custom CSV"
            subtitle="Client-side CSV parsing, file type/size validation, and instant preview."
          >
            <CsvUploadZone onDatasetUploaded={handleUploadedDataset} />
          </Card>

          <Card
            title={`File Preview — ${activeDataset?.fileName || ''}`}
            subtitle={`Showing sample records from ${activeDataset?.name || ''}`}
          >
            <Table
              columns={previewColumns}
              data={activeDataset?.previewRows || []}
              keyField={previewColumns[0]?.key || 'id'}
            />
          </Card>
        </div>
      )}

      {/* Step 2: Column Mapping */}
      {wizardStep === 2 && (
        <Card
          title={`Step 2: Column Mapping — ${activeDataset?.name || ''}`}
          subtitle="Verify auto-mapped fields or manually adjust target roles."
        >
          <ColumnMappingPanel
            dataset={activeDataset}
            mappings={columnMappings}
            onChangeMappings={setColumnMappings}
          />
        </Card>
      )}

      {/* Step 3: Validation & Auto-Fix Confirmation */}
      {wizardStep === 3 && (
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
      )}
    </div>
  );
}
