import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ExternalLink, X } from 'lucide-react';
import { Badge, Button, Select } from '../ui';
import { ShapExplanationPanel } from './ShapExplanationPanel';
import { WhatIfSimulator } from './WhatIfSimulator';
import { formatCurrency, formatPercent } from '../../utils/formatters';

const RISK_TONE = {
  High: 'danger',
  Medium: 'warning',
  Low: 'success',
};

const ACTION_OPTIONS = [
  { value: 'Assigned: CSM Outreach', label: 'CSM Executive Outreach' },
  { value: 'Assigned: 15% Loyalty Offer', label: '15% Loyalty Discount Offer' },
  { value: 'Assigned: Long-Term Contract', label: 'Recommend Long-Term Contract' },
  { value: 'Assigned: Onboarding Review', label: 'Technical Onboarding Review' },
  { value: 'No Action Needed', label: 'No Action Needed' },
];

export function CustomerDetailsDrawer({
  customer,
  isOpen,
  onClose,
  onAssignAction,
}) {
  const navigate = useNavigate();
  const [selectedAction, setSelectedAction] = useState(ACTION_OPTIONS[0].value);

  useEffect(() => {
    if (customer) {
      setSelectedAction(
        customer.retentionAction && customer.retentionAction !== 'Pending'
          ? customer.retentionAction
          : ACTION_OPTIONS[0].value
      );
    }
  }, [customer]);

  useEffect(() => {
    if (!isOpen) return undefined;
    const handleEsc = (e) => {
      if (e.key === 'Escape') onClose?.();
    };
    window.addEventListener('keydown', handleEsc);
    return () => window.removeEventListener('keydown', handleEsc);
  }, [isOpen, onClose]);

  if (!isOpen || !customer) return null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/70" onClick={onClose}>
      <aside
        role="dialog"
        aria-modal="true"
        aria-label={`Customer details for ${customer.name}`}
        className="flex h-full w-full max-w-2xl flex-col border-l border-[#263247] bg-[#141B2B] shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex flex-wrap items-start justify-between gap-2 border-b border-[#263247] px-4 py-4 sm:px-6">
          <div>
            <div className="flex items-center gap-2">
              <h3 className="text-base font-semibold text-[#F1F5F9]">
                {customer.name}
              </h3>
              <Badge tone={RISK_TONE[customer.riskTier] || 'neutral'}>
                {customer.riskTier} Risk
              </Badge>
            </div>
            <p className="mt-0.5 text-xs text-[#94A3B8]">
              {customer.id} · {customer.segment} · Status: {customer.status}
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                onClose?.();
                navigate(`/customers/${customer.id}`);
              }}
            >
              <ExternalLink className="h-3.5 w-3.5" />
              Full Page
            </Button>
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg p-1.5 text-[#94A3B8] hover:bg-[#192337] hover:text-[#F1F5F9]"
              aria-label="Close drawer"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        {/* Scrollable Body */}
        <div className="flex-1 space-y-5 overflow-y-auto p-4 sm:p-6">
          {/* Account & Revenue Summary */}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="rounded-xl border border-[#263247] bg-[#0B0F19]/60 p-3">
              <p className="text-[11px] text-[#94A3B8]">Churn Probability</p>
              <p className="tabular-nums mt-1 text-lg font-semibold text-[#F1F5F9]">
                {formatPercent(customer.churnProbability)}
              </p>
            </div>
            <div className="rounded-xl border border-[#263247] bg-[#0B0F19]/60 p-3">
              <p className="text-[11px] text-[#94A3B8]">Monthly Charges</p>
              <p className="tabular-nums mt-1 text-lg font-semibold text-[#F1F5F9]">
                {formatCurrency(customer.monthlyRevenue)}
              </p>
            </div>
            <div className="rounded-xl border border-[#263247] bg-[#0B0F19]/60 p-3">
              <p className="text-[11px] text-[#94A3B8]">Revenue at Risk</p>
              <p className="tabular-nums mt-1 text-lg font-semibold text-[#F87171]">
                {formatCurrency(customer.revenueAtRisk)}
              </p>
            </div>
            <div className="rounded-xl border border-[#263247] bg-[#0B0F19]/60 p-3">
              <p className="text-[11px] text-[#94A3B8]">Contract &amp; Tenure</p>
              <p className="mt-1 text-xs font-semibold text-[#F1F5F9]">
                {customer.contract}
              </p>
              <p className="tabular-nums text-[11px] text-[#64748B]">
                {customer.tenureMonths} months
              </p>
            </div>
          </div>

          {/* Recommended Retention Action */}
          <div className="rounded-2xl border border-[#3B82F6]/30 bg-[#3B82F6]/10 p-4">
            <p className="text-xs font-semibold text-[#F1F5F9]">
              Recommended Retention Action
            </p>
            <p className="mt-0.5 text-xs text-[#94A3B8]">
              {customer.recommendedPlaybook}
            </p>
            <div className="mt-3 flex flex-col gap-2 sm:flex-row sm:items-end">
              <div className="flex-1">
                <Select
                  id="drawer-action-select"
                  label="Assign Playbook"
                  value={selectedAction}
                  onChange={(e) => setSelectedAction(e.target.value)}
                  options={ACTION_OPTIONS}
                />
              </div>
              <Button
                size="sm"
                onClick={() => onAssignAction?.(customer.id, selectedAction)}
              >
                Save Action
              </Button>
            </div>
          </div>

          {/* Individual SHAP Explanations */}
          <ShapExplanationPanel factors={customer.shapFactors || []} />

          {/* What-If Retention Simulator */}
          <WhatIfSimulator customer={customer} />
        </div>
      </aside>
    </div>
  );
}
