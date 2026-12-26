import { useState } from 'react';
import {
  CheckCircle2,
  DollarSign,
  Download,
  FileText,
  MessageSquarePlus,
  ShieldCheck,
  TrendingUp,
  Users,
} from 'lucide-react';
import { churnApi } from '../services/churnApi';
import { useAsync } from '../hooks/useAsync';
import { useAuth } from '../context/AuthContext';
import {
  MOCK_DATA_HEALTH,
  MOCK_MODELS,
} from '../data/mockData';
import { FollowUpModal } from '../components/reports/FollowUpModal';
import { MondayBriefPanel } from '../components/reports/MondayBriefPanel';
import {
  downloadCsvReport,
  downloadPdfPrintReport,
} from '../utils/reportExporter';
import {
  Badge,
  Button,
  Card,
  ErrorState,
  LoadingSpinner,
  Modal,
  Select,
  StatCard,
  Table,
} from '../components/ui';
import { formatCurrency, formatNumber, formatPercent } from '../utils/formatters';

const STATUS_OPTIONS = [
  { value: 'Pending', label: 'Pending' },
  { value: 'Contacted', label: 'Contacted' },
  { value: 'Saved', label: 'Saved' },
  { value: 'Churned', label: 'Churned' },
];

const STATUS_TONE = {
  Pending: 'neutral',
  Contacted: 'info',
  Saved: 'success',
  Churned: 'danger',
};

export function RetentionActionsPage() {
  const { user } = useAuth();
  const { data, setData, loading, error, unauthorized, refetch } = useAsync(
    () => churnApi.getRetentionReports(),
    []
  );

  const [pendingStatusChange, setPendingStatusChange] = useState(null);
  const [followUpCustomerId, setFollowUpCustomerId] = useState(null);
  const [exportNotice, setExportNotice] = useState('');

  if (loading) return <LoadingSpinner label="Loading retention tracking & reports..." />;
  if (error) {
    return (
      <ErrorState
        unauthorized={unauthorized}
        message={error}
        onRetry={refetch}
      />
    );
  }

  const trackingCustomers = data?.trackingCustomers || [];
  const savedSummary = data?.savedRevenueSummary || {};
  const reports = data?.reports || [];
  const followUpCustomer =
    trackingCustomers.find((c) => c.id === followUpCustomerId) || null;

  const requestStatusChange = (customer, nextStatus) => {
    if (customer.retentionStatus === nextStatus) return;
    setPendingStatusChange({
      customerId: customer.id,
      customerName: customer.name,
      fromStatus: customer.retentionStatus,
      toStatus: nextStatus,
    });
  };

  const confirmStatusChange = async () => {
    if (!pendingStatusChange) return;
    const { customerId, fromStatus, toStatus } = pendingStatusChange;

    await churnApi.updateCustomerRetentionStatus(customerId, {
      status: toStatus,
    });

    const timestamp = new Date().toISOString().slice(0, 16).replace('T', ' ');
    setData((prev) => {
      const targetCustomer = (prev?.trackingCustomers || []).find(
        (c) => c.id === customerId
      );
      const mrr = targetCustomer?.monthlyRevenue || 0;
      const wasSaved = fromStatus === 'Saved';
      const nowSaved = toStatus === 'Saved';
      const customerDelta = !wasSaved && nowSaved ? 1 : wasSaved && !nowSaved ? -1 : 0;
      const revenueDelta = customerDelta * mrr;
      const currentSummary = prev?.savedRevenueSummary || {};

      return {
        ...prev,
        savedRevenueSummary: {
          ...currentSummary,
          totalSavedCustomers: Math.max(
            0,
            (currentSummary.totalSavedCustomers || 0) + customerDelta
          ),
          totalSavedRevenue: Math.max(
            0,
            (currentSummary.totalSavedRevenue || 0) + revenueDelta
          ),
          revenueRecovered: Math.max(
            0,
            (currentSummary.revenueRecovered || 0) + revenueDelta
          ),
        },
        trackingCustomers: (prev?.trackingCustomers || []).map((c) => {
          if (c.id !== customerId) return c;
          return {
            ...c,
            retentionStatus: toStatus,
            history: [
              {
                id: `h-${Date.now()}`,
                type: 'Status',
                detail: `Status changed from ${fromStatus} to ${toStatus}`,
                actor: user?.name || 'Analyst',
                timestamp,
              },
              ...(c.history || []),
            ],
          };
        }),
      };
    });
    setPendingStatusChange(null);
  };

  const handleSaveFollowUp = (
    customerId,
    { assignedMember, followUpDate, newNote, editedNote }
  ) => {
    const timestamp = new Date().toISOString().slice(0, 16).replace('T', ' ');
    const actor = user?.name || 'Analyst';

    setData((prev) => ({
      ...prev,
      trackingCustomers: (prev?.trackingCustomers || []).map((c) => {
        if (c.id !== customerId) return c;
        let updatedNotes = c.notes || [];
        const updatedHistory = [...(c.history || [])];

        if (newNote) {
          updatedNotes = [
            {
              id: `n-${Date.now()}`,
              text: newNote,
              author: actor,
              createdAt: timestamp,
            },
            ...updatedNotes,
          ];
          updatedHistory.unshift({
            id: `h-note-${Date.now()}`,
            type: 'Note',
            detail: `Added follow-up note (${assignedMember}, due ${followUpDate})`,
            actor,
            timestamp,
          });
        }

        if (editedNote) {
          updatedNotes = updatedNotes.map((n) =>
            n.id === editedNote.id ? { ...n, text: editedNote.text } : n
          );
          updatedHistory.unshift({
            id: `h-edit-${Date.now()}`,
            type: 'Note Edit',
            detail: 'Updated follow-up note',
            actor,
            timestamp,
          });
        }

        return {
          ...c,
          assignedMember,
          followUpDate,
          notes: updatedNotes,
          history: updatedHistory,
        };
      }),
    }));
  };

  const handleExport = (reportType, format) => {
    if (reportType === 'customer-risk') {
      const rows = (data?.customers || []).map((c) => ({
        CustomerID: c.id,
        Name: c.name,
        RiskTier: c.riskTier,
        ChurnProbability: formatPercent(c.churnProbability),
        MonthlyRevenue: c.monthlyRevenue,
        RevenueAtRisk: c.revenueAtRisk,
        RetentionAction: c.retentionAction,
      }));
      if (format === 'csv') {
        downloadCsvReport('customer_risk_report.csv', rows);
      } else {
        downloadPdfPrintReport('Customer Risk Report', [
          {
            heading: 'Customer Risk Summary',
            lines: rows.map(
              (r) =>
                `${r.CustomerID} (${r.Name}) — ${r.RiskTier} Risk (${r.ChurnProbability}), MRR $${r.MonthlyRevenue}`
            ),
          },
        ]);
      }
    } else if (reportType === 'model-evaluation') {
      const rows = MOCK_MODELS.map((m) => ({
        Model: m.name,
        Accuracy: formatPercent(m.accuracy),
        Precision: formatPercent(m.precision),
        Recall: formatPercent(m.recall),
        F1Score: formatPercent(m.f1Score),
        ROC_AUC: formatPercent(m.rocAuc),
      }));
      if (format === 'csv') {
        downloadCsvReport('model_evaluation_report.csv', rows);
      } else {
        downloadPdfPrintReport('Model Evaluation Report', [
          {
            heading: 'Model Benchmark Comparison',
            lines: rows.map(
              (r) =>
                `${r.Model}: Accuracy ${r.Accuracy}, Precision ${r.Precision}, Recall ${r.Recall}, F1 ${r.F1Score}, ROC-AUC ${r.ROC_AUC}`
            ),
          },
        ]);
      }
    } else if (reportType === 'data-health') {
      const rows = MOCK_DATA_HEALTH.columnHealth;
      if (format === 'csv') {
        downloadCsvReport('data_health_report.csv', rows);
      } else {
        downloadPdfPrintReport('Data Health Report', [
          {
            heading: 'Dataset Health Summary',
            lines: [
              `Total Rows: ${MOCK_DATA_HEALTH.summary.totalRows}`,
              `Completeness Score: ${MOCK_DATA_HEALTH.summary.completenessScore}%`,
              `Duplicate Rows: ${MOCK_DATA_HEALTH.summary.duplicateRows}`,
            ],
          },
          {
            heading: 'Column Health',
            lines: rows.map(
              (c) => `${c.column} (${c.type}) — Missing: ${c.missing}, Status: ${c.status}`
            ),
          },
        ]);
      }
    } else if (reportType === 'executive-brief') {
      const rows = [
        {
          SavedCustomers: savedSummary.totalSavedCustomers,
          TotalSavedRevenue: savedSummary.totalSavedRevenue,
          RevenueAtRisk: savedSummary.revenueAtRisk,
          RevenueRecovered: savedSummary.revenueRecovered,
          SuccessRate: formatPercent(savedSummary.retentionSuccessRate),
        },
      ];
      if (format === 'csv') {
        downloadCsvReport('monday_executive_brief.csv', rows);
      } else {
        downloadPdfPrintReport('Monday Morning Executive Brief', [
          {
            heading: 'Saved Revenue & Risk Summary',
            lines: [
              `Total Saved Customers: ${savedSummary.totalSavedCustomers}`,
              `Total Saved Revenue: ${formatCurrency(savedSummary.totalSavedRevenue)}`,
              `Revenue at Risk: ${formatCurrency(savedSummary.revenueAtRisk)}`,
              `Revenue Recovered: ${formatCurrency(savedSummary.revenueRecovered)}`,
              `Retention Success Rate: ${formatPercent(savedSummary.retentionSuccessRate)}`,
            ],
          },
        ]);
      }
    }
    setExportNotice(
      `Generated ${reportType.replace('-', ' ')} (${format.toUpperCase()}) in mock mode.`
    );
  };

  const trackingColumns = [
    { key: 'id', label: 'Customer ID' },
    { key: 'name', label: 'Customer' },
    {
      key: 'churnProbability',
      label: 'Risk Score',
      render: (row) => formatPercent(row.churnProbability),
    },
    {
      key: 'retentionStatus',
      label: 'Status',
      render: (row) => (
        <div className="flex items-center gap-2">
          <Badge tone={STATUS_TONE[row.retentionStatus] || 'neutral'}>
            {row.retentionStatus}
          </Badge>
          <div className="w-32">
            <Select
              aria-label={`Update status for ${row.name}`}
              value={row.retentionStatus}
              onChange={(e) => requestStatusChange(row, e.target.value)}
              options={STATUS_OPTIONS}
            />
          </div>
        </div>
      ),
    },
    { key: 'assignedMember', label: 'Assigned To' },
    { key: 'followUpDate', label: 'Follow-Up Date' },
    {
      key: 'notesCount',
      label: 'Notes',
      render: (row) => `${(row.notes || []).length} note(s)`,
    },
    {
      key: 'followUp',
      label: 'Follow-Up',
      render: (row) => (
        <Button
          size="sm"
          variant="secondary"
          onClick={() => setFollowUpCustomerId(row.id)}
        >
          <MessageSquarePlus className="h-3.5 w-3.5" />
          Notes &amp; History
        </Button>
      ),
    },
  ];

  const playbookColumns = [
    { key: 'playbook', label: 'Retention Playbook' },
    {
      key: 'assignedCount',
      label: 'Accounts Assigned',
      render: (row) => formatNumber(row.assignedCount),
    },
    {
      key: 'retainedCount',
      label: 'Retained',
      render: (row) => formatNumber(row.retainedCount),
    },
    {
      key: 'conversionRate',
      label: 'Save Rate',
      render: (row) => formatPercent(row.conversionRate),
    },
    {
      key: 'savedMrr',
      label: 'Saved MRR',
      render: (row) => formatCurrency(row.savedMrr),
    },
  ];

  return (
    <div className="space-y-6">
      {/* Saved Revenue Dashboard */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold text-[#F1F5F9]">
            Saved Revenue &amp; Action Tracking
          </h2>
          <p className="text-xs text-[#94A3B8]">
            Manage outreach statuses, team follow-ups, downloadable reports, and executive briefs.
          </p>
        </div>
        <Badge tone="warning">Simulated Retention Metrics (Mock)</Badge>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <StatCard
          label="Total Saved Customers"
          value={formatNumber(savedSummary.totalSavedCustomers)}
          icon={Users}
          tone="success"
        />
        <StatCard
          label="Total Saved Revenue"
          value={formatCurrency(savedSummary.totalSavedRevenue)}
          icon={ShieldCheck}
          tone="success"
        />
        <StatCard
          label="Revenue at Risk"
          value={formatCurrency(savedSummary.revenueAtRisk)}
          icon={DollarSign}
          tone="danger"
        />
        <StatCard
          label="Revenue Recovered"
          value={formatCurrency(savedSummary.revenueRecovered)}
          icon={CheckCircle2}
          tone="info"
        />
        <StatCard
          label="Retention Success Rate"
          value={formatPercent(savedSummary.retentionSuccessRate)}
          icon={TrendingUp}
          tone="success"
        />
      </div>

      {/* Customer Status & Follow-Up Management */}
      <Card
        title="Customer Retention Status & Follow-Up Queue"
        subtitle="Update status (Pending, Contacted, Saved, Churned) with confirmation and manage team notes."
      >
        <Table
          columns={trackingColumns}
          data={trackingCustomers}
          keyField="id"
        />
      </Card>

      {/* Report Downloads */}
      <Card
        title="Report Downloads"
        subtitle="Export frontend-generated CSV or printable PDF reports (ready for backend export endpoints)."
      >
        {exportNotice && (
          <div className="mb-4 rounded-xl border border-[#22C55E]/30 bg-[#22C55E]/10 px-3 py-2 text-xs font-medium text-[#4ADE80]">
            {exportNotice}
          </div>
        )}
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          {[
            {
              id: 'customer-risk',
              title: 'Customer Risk Report',
              desc: 'Ranked customer scores, revenue exposure, and assigned actions.',
            },
            {
              id: 'model-evaluation',
              title: 'Model Evaluation Report',
              desc: 'Accuracy, Precision, Recall, F1-Score, and ROC-AUC benchmarks.',
            },
            {
              id: 'data-health',
              title: 'Data Health Report',
              desc: 'Completeness score, missingness, and column quality summary.',
            },
          ].map((rep) => (
            <div
              key={rep.id}
              className="flex flex-col justify-between rounded-2xl border border-[#263247] bg-[#0B0F19]/60 p-4"
            >
              <div>
                <h3 className="text-sm font-semibold text-[#F1F5F9]">
                  {rep.title}
                </h3>
                <p className="mt-1 text-xs text-[#94A3B8]">{rep.desc}</p>
              </div>
              <div className="mt-4 flex items-center gap-2">
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => handleExport(rep.id, 'csv')}
                >
                  <Download className="h-3.5 w-3.5" />
                  CSV
                </Button>
                <Button
                  size="sm"
                  onClick={() => handleExport(rep.id, 'pdf')}
                >
                  <FileText className="h-3.5 w-3.5" />
                  PDF
                </Button>
              </div>
            </div>
          ))}
        </div>
      </Card>

      {/* Monday Morning Executive Brief */}
      <MondayBriefPanel
        savedSummary={savedSummary}
        customers={data?.customers || []}
        onExportCsv={() => handleExport('executive-brief', 'csv')}
        onExportPdf={() => handleExport('executive-brief', 'pdf')}
      />

      {/* Playbook Effectiveness Summary */}
      <Card
        title="Playbook Effectiveness Summary"
        subtitle="Historical save rate and protected MRR by retention playbook"
      >
        <Table columns={playbookColumns} data={reports} keyField="id" />
      </Card>

      {/* Confirmation Dialog for Status Change */}
      <Modal
        isOpen={Boolean(pendingStatusChange)}
        onClose={() => setPendingStatusChange(null)}
        title="Confirm Customer Status Change"
        subtitle={`Account: ${pendingStatusChange?.customerName || ''}`}
        footer={
          <>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setPendingStatusChange(null)}
            >
              Cancel
            </Button>
            <Button size="sm" onClick={confirmStatusChange}>
              Confirm Status Update
            </Button>
          </>
        }
      >
        <p className="text-sm text-[#E2E8F0]">
          Are you sure you want to change{' '}
          <strong className="text-[#F1F5F9]">{pendingStatusChange?.customerName}</strong> from{' '}
          <strong className="text-[#F1F5F9]">{pendingStatusChange?.fromStatus}</strong> to{' '}
          <strong className="text-[#22C1C3]">{pendingStatusChange?.toStatus}</strong>? This action will be
          recorded in the customer status history.
        </p>
      </Modal>

      {/* Customer Follow-Up & Notes Modal */}
      <FollowUpModal
        customer={followUpCustomer}
        isOpen={Boolean(followUpCustomer)}
        onClose={() => setFollowUpCustomerId(null)}
        onSaveFollowUp={handleSaveFollowUp}
      />
    </div>
  );
}
