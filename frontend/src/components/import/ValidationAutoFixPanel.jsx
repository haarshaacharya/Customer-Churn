import { useMemo } from 'react';
import { CheckCircle2, ShieldCheck, Wrench } from 'lucide-react';
import {
  applyAcceptedFixes,
  buildValidationSummary,
} from '../../utils/csvProcessor';
import { Badge, Button, Card, StatCard, Table } from '../ui';
import { formatNumber } from '../../utils/formatters';

export function ValidationAutoFixPanel({
  dataset,
  acceptedFixes,
  onChangeAcceptedFixes,
  isConfirmed,
  onConfirmDataset,
}) {
  const summary = useMemo(() => buildValidationSummary(dataset), [dataset]);

  const cleanedPreviewRows = useMemo(
    () => applyAcceptedFixes(dataset?.previewRows || [], acceptedFixes),
    [dataset, acceptedFixes]
  );

  const toggleFix = (fixId) => {
    if (acceptedFixes.includes(fixId)) {
      onChangeAcceptedFixes(acceptedFixes.filter((id) => id !== fixId));
    } else {
      onChangeAcceptedFixes([...acceptedFixes, fixId]);
    }
  };

  const breakdownColumns = [
    { key: 'category', label: 'Validation Check' },
    {
      key: 'count',
      label: 'Issues Found',
      render: (row) => <span className="tabular-nums">{formatNumber(row.count)}</span>,
    },
    {
      key: 'severity',
      label: 'Status',
      render: (row) => (
        <Badge tone={row.severity === 'Passed' ? 'success' : 'warning'}>
          {row.severity}
        </Badge>
      ),
    },
    { key: 'description', label: 'Details' },
  ];

  const previewColumns =
    cleanedPreviewRows.length > 0
      ? Object.keys(cleanedPreviewRows[0]).map((key) => ({
          key,
          label: key,
          render: (row) =>
            row[key] === '' || row[key] === null || row[key] === undefined ? (
              <span className="italic text-[#EAB308]">(missing)</span>
            ) : (
              String(row[key])
            ),
        }))
      : [];

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        <StatCard label="Total Rows" value={formatNumber(summary.totalRows)} />
        <StatCard
          label="Valid Rows"
          value={formatNumber(summary.validRows)}
          tone="success"
        />
        <StatCard
          label="Invalid Rows"
          value={formatNumber(summary.invalidRows)}
          tone={summary.invalidRows > 0 ? 'warning' : 'success'}
        />
        <StatCard
          label="Missing Values"
          value={formatNumber(summary.missingValues)}
        />
        <StatCard
          label="Duplicates"
          value={formatNumber(summary.duplicateRecords)}
        />
        <StatCard
          label="Type Errors"
          value={formatNumber(summary.incorrectTypes)}
        />
      </div>

      <Card
        title="Validation Error Breakdown"
        subtitle="Summary of schema, completeness, and duplicate checks"
      >
        <Table
          columns={breakdownColumns}
          data={summary.breakdown}
          keyField="id"
        />
      </Card>

      <Card
        title="Auto-Fix Confirmation"
        subtitle="Review each proposed correction. Nothing is modified until you accept and confirm."
        actions={
          <Button
            size="sm"
            variant={isConfirmed ? 'secondary' : 'primary'}
            onClick={onConfirmDataset}
          >
            {isConfirmed ? (
              <>
                <CheckCircle2 className="h-3.5 w-3.5 text-[#22C55E]" />
                Cleaned Dataset Confirmed
              </>
            ) : (
              <>
                <ShieldCheck className="h-3.5 w-3.5" />
                Confirm Cleaned Dataset
              </>
            )}
          </Button>
        }
      >
        {summary.proposedFixes.length === 0 ? (
          <div className="rounded-xl border border-[#22C55E]/30 bg-[#22C55E]/10 px-4 py-3 text-xs font-medium text-[#4ADE80]">
            No data quality issues detected. Dataset is ready for health exploration.
          </div>
        ) : (
          <div className="space-y-3">
            {summary.proposedFixes.map((fix) => {
              const accepted = acceptedFixes.includes(fix.id);
              return (
                <div
                  key={fix.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#263247] bg-[#192337]/50 p-3.5"
                >
                  <div className="flex items-start gap-2.5">
                    <Wrench className="mt-0.5 h-4 w-4 shrink-0 text-[#22C1C3]" />
                    <div>
                      <p className="text-xs font-semibold text-[#F1F5F9]">
                        {fix.issue} — <span className="text-[#94A3B8]">{fix.impact}</span>
                      </p>
                      <p className="mt-0.5 text-xs text-[#64748B]">
                        Proposed fix: {fix.proposal}
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge tone={accepted ? 'success' : 'neutral'}>
                      {accepted ? 'Accepted' : 'Rejected'}
                    </Badge>
                    <Button
                      size="sm"
                      variant={accepted ? 'secondary' : 'primary'}
                      onClick={() => toggleFix(fix.id)}
                    >
                      {accepted ? 'Reject Fix' : 'Accept Fix'}
                    </Button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </Card>

      <Card
        title="Cleaned Records Preview"
        subtitle={`Showing ${cleanedPreviewRows.length} sample rows with ${acceptedFixes.length} accepted fix(es) applied`}
      >
        <Table
          columns={previewColumns}
          data={cleanedPreviewRows}
          keyField={previewColumns[0]?.key || 'id'}
        />
      </Card>
    </div>
  );
}
