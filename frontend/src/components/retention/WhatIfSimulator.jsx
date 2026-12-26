import { useEffect, useMemo, useState } from 'react';
import { Sliders } from 'lucide-react';
import { Badge, Input, Select } from '../ui';
import { formatCurrency, formatPercent } from '../../utils/formatters';

const CONTRACT_OPTIONS = [
  { value: 'Month-to-month', label: 'Month-to-month' },
  { value: 'One year', label: 'One year' },
  { value: 'Two year', label: 'Two year' },
];

export function WhatIfSimulator({ customer }) {
  const [monthlyCharges, setMonthlyCharges] = useState(
    customer?.monthlyRevenue || 500
  );
  const [contract, setContract] = useState(
    customer?.contract || 'Month-to-month'
  );
  const [discountPct, setDiscountPct] = useState(0);
  const [tenureMonths, setTenureMonths] = useState(customer?.tenureMonths || 6);

  useEffect(() => {
    if (!customer) return;
    setMonthlyCharges(customer.monthlyRevenue);
    setContract(customer.contract);
    setDiscountPct(0);
    setTenureMonths(customer.tenureMonths);
  }, [customer]);

  const simulation = useMemo(() => {
    const baseProb = customer?.churnProbability || 0.5;
    let delta = 0;

    if (contract !== customer?.contract) {
      if (contract === 'One year') delta -= 0.16;
      if (contract === 'Two year') delta -= 0.26;
      if (contract === 'Month-to-month') delta += 0.14;
    }

    delta -= (discountPct / 100) * 0.45;

    const tenureDiff = tenureMonths - (customer?.tenureMonths || 0);
    delta -= Math.max(-0.15, Math.min(0.15, tenureDiff * 0.004));

    const chargeDiff = monthlyCharges - (customer?.monthlyRevenue || 0);
    delta += Math.max(-0.12, Math.min(0.12, (chargeDiff / 500) * 0.05));

    const simulatedProb = Math.min(0.98, Math.max(0.03, baseProb + delta));
    const riskDifference = simulatedProb - baseProb;

    const effectiveMonthly = monthlyCharges * (1 - discountPct / 100);
    const originalExpectedAnnual =
      (customer?.monthlyRevenue || 0) * 12 * (1 - baseProb);
    const simulatedExpectedAnnual =
      effectiveMonthly * 12 * (1 - simulatedProb);
    const revenueImpact = simulatedExpectedAnnual - originalExpectedAnnual;

    return {
      originalProb: baseProb,
      simulatedProb,
      riskDifference,
      revenueImpact,
    };
  }, [customer, monthlyCharges, contract, discountPct, tenureMonths]);

  return (
    <div className="space-y-4 rounded-2xl border border-[#263247] bg-[#192337]/50 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Sliders className="h-4 w-4 text-[#22C1C3]" />
          <h4 className="text-xs font-semibold uppercase tracking-wide text-[#F1F5F9]">
            What-If Retention Simulator
          </h4>
        </div>
        <Badge tone="warning">Mock Simulation (Not Live ML)</Badge>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <Select
          id="sim-contract"
          label="Contract Type"
          value={contract}
          onChange={(e) => setContract(e.target.value)}
          options={CONTRACT_OPTIONS}
        />

        <Input
          id="sim-charges"
          type="number"
          min={50}
          max={5000}
          label="Monthly Charges ($)"
          value={monthlyCharges}
          onChange={(e) => setMonthlyCharges(Number(e.target.value) || 0)}
        />

        <div>
          <label
            htmlFor="sim-discount"
            className="mb-1.5 flex justify-between text-xs font-medium text-[#94A3B8]"
          >
            <span>Retention Discount</span>
            <span className="tabular-nums font-semibold text-[#22C1C3]">{discountPct}%</span>
          </label>
          <input
            id="sim-discount"
            type="range"
            min={0}
            max={30}
            step={5}
            value={discountPct}
            onChange={(e) => setDiscountPct(Number(e.target.value))}
            className="w-full accent-[#22C1C3]"
          />
        </div>

        <div>
          <label
            htmlFor="sim-tenure"
            className="mb-1.5 flex justify-between text-xs font-medium text-[#94A3B8]"
          >
            <span>Simulated Tenure</span>
            <span className="tabular-nums font-semibold text-[#22C1C3]">
              {tenureMonths} mos
            </span>
          </label>
          <input
            id="sim-tenure"
            type="range"
            min={1}
            max={60}
            value={tenureMonths}
            onChange={(e) => setTenureMonths(Number(e.target.value))}
            className="w-full accent-[#22C1C3]"
          />
        </div>
      </div>

      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
        <div className="rounded-xl border border-[#263247] bg-[#141B2B] p-2.5">
          <p className="text-[11px] text-[#94A3B8]">Original Risk</p>
          <p className="tabular-nums mt-0.5 text-sm font-semibold text-[#F1F5F9]">
            {formatPercent(simulation.originalProb)}
          </p>
        </div>
        <div className="rounded-xl border border-[#22C1C3]/30 bg-[#22C1C3]/10 p-2.5">
          <p className="text-[11px] text-[#22C1C3]">Simulated Risk</p>
          <p className="tabular-nums mt-0.5 text-sm font-semibold text-[#F1F5F9]">
            {formatPercent(simulation.simulatedProb)}
          </p>
        </div>
        <div className="rounded-xl border border-[#263247] bg-[#141B2B] p-2.5">
          <p className="text-[11px] text-[#94A3B8]">Risk Change</p>
          <p
            className={`tabular-nums mt-0.5 text-sm font-semibold ${
              simulation.riskDifference <= 0
                ? 'text-[#4ADE80]'
                : 'text-[#F87171]'
            }`}
          >
            {simulation.riskDifference >= 0 ? '+' : ''}
            {(simulation.riskDifference * 100).toFixed(1)}%
          </p>
        </div>
        <div className="rounded-xl border border-[#263247] bg-[#141B2B] p-2.5">
          <p className="text-[11px] text-[#94A3B8]">Est. Annual Impact</p>
          <p
            className={`tabular-nums mt-0.5 text-sm font-semibold ${
              simulation.revenueImpact >= 0
                ? 'text-[#4ADE80]'
                : 'text-[#F87171]'
            }`}
          >
            {simulation.revenueImpact >= 0 ? '+' : ''}
            {formatCurrency(simulation.revenueImpact)}
          </p>
        </div>
      </div>
    </div>
  );
}
