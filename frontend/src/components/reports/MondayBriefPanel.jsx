import { Calendar, Download, FileText } from 'lucide-react';
import { Badge, Button, Card } from '../ui';
import {
  MOCK_DASHBOARD_SUMMARY,
  MOCK_FEATURE_IMPORTANCE,
  MOCK_RETENTION_PLAYBOOKS,
} from '../../data/mockData';
import { formatCurrency, formatNumber, formatPercent } from '../../utils/formatters';

export function MondayBriefPanel({
  savedSummary,
  customers = [],
  onExportCsv,
  onExportPdf,
}) {
  const reportDate = new Date().toLocaleDateString('en-US', {
    weekday: 'long',
    year: 'numeric',
    month: 'long',
    day: 'numeric',
  });

  const kpis = MOCK_DASHBOARD_SUMMARY.kpis;
  const topPriorityCustomers = [...customers]
    .sort((a, b) => b.churnProbability - a.churnProbability)
    .slice(0, 3);

  return (
    <Card
      title="Monday Morning Executive Brief"
      subtitle={`Report Date: ${reportDate}`}
      actions={
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone="warning">Simulated Executive Summary</Badge>
          <Button size="sm" variant="secondary" onClick={onExportCsv}>
            <Download className="h-3.5 w-3.5" />
            Export Brief CSV
          </Button>
          <Button size="sm" onClick={onExportPdf}>
            <FileText className="h-3.5 w-3.5" />
            Export PDF
          </Button>
        </div>
      }
    >
      <div className="space-y-6">
        {/* 1. Executive Summary */}
        <div className="rounded-xl border border-[#263247] bg-[#192337]/60 p-4">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-[#22C1C3]">
            <Calendar className="h-3.5 w-3.5" />
            1. Executive Summary
          </div>
          <p className="mt-1.5 text-sm text-[#E2E8F0]">
            Across {formatNumber(kpis.totalCustomers)} analyzed accounts, the
            predicted 30-day churn rate is{' '}
            <strong className="text-[#F1F5F9]">{formatPercent(kpis.predictedChurnRate)}</strong> with{' '}
            <strong className="text-[#F87171]">{formatNumber(kpis.highRiskCustomers)}</strong> high-risk
            customers representing{' '}
            <strong className="text-[#F87171]">{formatCurrency(kpis.revenueAtRisk)}</strong> in monthly
            revenue exposure. Active retention playbooks have protected{' '}
            <strong className="text-[#4ADE80]">{formatCurrency(savedSummary?.totalSavedRevenue)}</strong>{' '}
            to date.
          </p>
        </div>

        {/* 2-5. Core Analysis Metrics */}
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-xl border border-[#263247] bg-[#0B0F19]/60 p-3">
            <p className="text-xs text-[#94A3B8]">2. Total Customers Analyzed</p>
            <p className="tabular-nums mt-1 text-lg font-semibold text-[#F1F5F9]">
              {formatNumber(kpis.totalCustomers)}
            </p>
          </div>
          <div className="rounded-xl border border-[#263247] bg-[#0B0F19]/60 p-3">
            <p className="text-xs text-[#94A3B8]">3. Predicted Churn Rate</p>
            <p className="tabular-nums mt-1 text-lg font-semibold text-[#FACC15]">
              {formatPercent(kpis.predictedChurnRate)}
            </p>
          </div>
          <div className="rounded-xl border border-[#263247] bg-[#0B0F19]/60 p-3">
            <p className="text-xs text-[#94A3B8]">4. High-Risk Customer Count</p>
            <p className="tabular-nums mt-1 text-lg font-semibold text-[#F87171]">
              {formatNumber(kpis.highRiskCustomers)}
            </p>
          </div>
          <div className="rounded-xl border border-[#263247] bg-[#0B0F19]/60 p-3">
            <p className="text-xs text-[#94A3B8]">5. Revenue at Risk (MRR)</p>
            <p className="tabular-nums mt-1 text-lg font-semibold text-[#F87171]">
              {formatCurrency(kpis.revenueAtRisk)}
            </p>
          </div>
        </div>

        {/* 6, 7, 8, 9 */}
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div className="rounded-xl border border-[#263247] bg-[#0B0F19]/60 p-4">
            <h4 className="text-xs font-semibold uppercase tracking-wide text-[#94A3B8]">
              6. Top Churn Drivers
            </h4>
            <ul className="mt-2 space-y-1.5 text-xs text-[#E2E8F0]">
              {MOCK_FEATURE_IMPORTANCE.slice(0, 4).map((item) => (
                <li key={item.feature} className="flex justify-between">
                  <span>{item.feature}</span>
                  <span className="tabular-nums font-semibold text-[#22C1C3]">
                    {formatPercent(item.importance)}
                  </span>
                </li>
              ))}
            </ul>
          </div>

          <div className="rounded-xl border border-[#263247] bg-[#0B0F19]/60 p-4">
            <h4 className="text-xs font-semibold uppercase tracking-wide text-[#94A3B8]">
              7. Highest-Priority Customers
            </h4>
            <ul className="mt-2 space-y-1.5 text-xs text-[#E2E8F0]">
              {topPriorityCustomers.map((c) => (
                <li key={c.id} className="flex justify-between gap-2">
                  <span className="truncate">
                    {c.name} ({c.id})
                  </span>
                  <span className="tabular-nums shrink-0 font-semibold text-[#F87171]">
                    {formatPercent(c.churnProbability)} · {formatCurrency(c.monthlyRevenue)}/mo
                  </span>
                </li>
              ))}
            </ul>
          </div>

          <div className="rounded-xl border border-[#263247] bg-[#0B0F19]/60 p-4">
            <h4 className="text-xs font-semibold uppercase tracking-wide text-[#94A3B8]">
              8. Recommended Retention Actions
            </h4>
            <ul className="mt-2 space-y-1.5 text-xs text-[#E2E8F0]">
              {MOCK_RETENTION_PLAYBOOKS.slice(0, 3).map((pb) => (
                <li key={pb.id}>
                  <span className="font-semibold text-[#F1F5F9]">
                    {pb.action}
                  </span>{' '}
                  — <span className="text-[#C084FC]">{pb.expectedImpact}</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="rounded-xl border border-[#22C55E]/30 bg-[#22C55E]/10 p-4">
            <h4 className="text-xs font-semibold uppercase tracking-wide text-[#4ADE80]">
              9. Saved Revenue Summary
            </h4>
            <div className="mt-2 grid grid-cols-2 gap-2 text-xs">
              <div>
                <p className="text-[#94A3B8]">Saved Customers</p>
                <p className="tabular-nums font-semibold text-[#F1F5F9]">
                  {formatNumber(savedSummary?.totalSavedCustomers)}
                </p>
              </div>
              <div>
                <p className="text-[#94A3B8]">Total Saved Revenue</p>
                <p className="tabular-nums font-semibold text-[#4ADE80]">
                  {formatCurrency(savedSummary?.totalSavedRevenue)}
                </p>
              </div>
              <div>
                <p className="text-[#94A3B8]">Revenue Recovered</p>
                <p className="tabular-nums font-semibold text-[#4ADE80]">
                  {formatCurrency(savedSummary?.revenueRecovered)}
                </p>
              </div>
              <div>
                <p className="text-[#94A3B8]">Success Rate</p>
                <p className="tabular-nums font-semibold text-[#F1F5F9]">
                  {formatPercent(savedSummary?.retentionSuccessRate)}
                </p>
              </div>
            </div>
          </div>
        </div>
      </div>
    </Card>
  );
}
