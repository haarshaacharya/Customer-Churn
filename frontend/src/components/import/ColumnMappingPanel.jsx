import { AlertTriangle, Sparkles } from 'lucide-react';
import {
  TARGET_FIELD_OPTIONS,
  autoMapColumns,
  getMissingRequiredRoles,
} from '../../utils/csvProcessor';
import { Badge, Button, Select, Table } from '../ui';

const STATUS_TONE = {
  'Auto-Mapped': 'teal',
  Mapped: 'success',
  Unmapped: 'neutral',
};

export function ColumnMappingPanel({ dataset, mappings, onChangeMappings }) {
  const missingRequired = getMissingRequiredRoles(mappings);

  const handleRoleChange = (sourceColumn, newRole) => {
    const updated = mappings.map((row) =>
      row.sourceColumn === sourceColumn
        ? {
            ...row,
            mappedRole: newRole,
            status: newRole === 'unmapped' ? 'Unmapped' : 'Mapped',
          }
        : row
    );
    onChangeMappings(updated);
  };

  const handleAutoMap = () => {
    const cols =
      dataset?.availableColumns ||
      (dataset?.previewRows?.[0] ? Object.keys(dataset.previewRows[0]) : []);
    onChangeMappings(autoMapColumns(cols));
  };

  const columns = [
    { key: 'sourceColumn', label: 'Source Column' },
    { key: 'dataType', label: 'Detected Type' },
    {
      key: 'mappedRole',
      label: 'Target Pipeline Field',
      render: (row) => (
        <div className="min-w-[200px]">
          <Select
            aria-label={`Target field for ${row.sourceColumn}`}
            value={row.mappedRole}
            onChange={(e) => handleRoleChange(row.sourceColumn, e.target.value)}
            options={TARGET_FIELD_OPTIONS}
          />
        </div>
      ),
    },
    {
      key: 'status',
      label: 'Mapping Status',
      render: (row) => (
        <Badge tone={STATUS_TONE[row.status] || 'neutral'}>
          {row.status}
        </Badge>
      ),
    },
  ];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs text-[#94A3B8]">
          Assign each source column to a pipeline role or mark unused columns as{' '}
          <strong className="text-[#F1F5F9]">Ignore / Unmapped</strong>.
        </p>
        <Button variant="secondary" size="sm" onClick={handleAutoMap}>
          <Sparkles className="h-3.5 w-3.5 text-[#22C1C3]" />
          Auto-Map Columns
        </Button>
      </div>

      {missingRequired.length > 0 && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-xl border border-[#EAB308]/30 bg-[#EAB308]/10 px-3.5 py-2.5 text-xs text-[#FACC15]"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <div>
            <span className="font-semibold">Missing required mapping:</span>{' '}
            Please map{' '}
            {missingRequired
              .map((r) =>
                r === 'customer_id' ? 'Customer ID' : 'Churn Target'
              )
              .join(' and ')}{' '}
            before proceeding.
          </div>
        </div>
      )}

      <Table columns={columns} data={mappings} keyField="sourceColumn" />
    </div>
  );
}
