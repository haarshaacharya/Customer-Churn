import { churnApi } from '../services/churnApi';
import { useAsync } from '../hooks/useAsync';
import { MondayBriefPanel } from '../components/reports/MondayBriefPanel';
import { ErrorState, LoadingSpinner } from '../components/ui';
import { downloadCsvReport, downloadPdfPrintReport } from '../utils/reportExporter';
import { formatCurrency, formatPercent } from '../utils/formatters';

export function ExecutiveBriefPage() {
  const { data, loading, error, unauthorized, refetch } = useAsync(
    () => churnApi.getRetentionReports(),
    []
  );

  if (loading) return <LoadingSpinner label="Preparing Monday Morning Executive Brief..." />;
  if (error) {
    return (
      <ErrorState
        unauthorized={unauthorized}
        message={error}
        onRetry={refetch}
      />
    );
  }

  const savedSummary = data?.savedRevenueSummary || {};

  const handleExportCsv = () => {
    downloadCsvReport('monday_executive_brief.csv', [
      {
        SavedCustomers: savedSummary.totalSavedCustomers,
        TotalSavedRevenue: savedSummary.totalSavedRevenue,
        RevenueAtRisk: savedSummary.revenueAtRisk,
        RevenueRecovered: savedSummary.revenueRecovered,
        SuccessRate: formatPercent(savedSummary.retentionSuccessRate),
      },
    ]);
  };

  const handleExportPdf = () => {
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
  };

  return (
    <MondayBriefPanel
      savedSummary={savedSummary}
      customers={data?.customers || []}
      onExportCsv={handleExportCsv}
      onExportPdf={handleExportPdf}
    />
  );
}
