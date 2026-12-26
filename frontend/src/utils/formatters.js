/**
 * Format a number with locale thousand separators.
 * @param {number} value
 * @returns {string}
 */
export function formatNumber(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return '—';
  }
  return new Intl.NumberFormat('en-US').format(Number(value));
}

/**
 * Format a decimal (0-1) or percentage (0-100) as a percentage string.
 * @param {number} value
 * @param {boolean} isFraction
 * @param {number} decimals
 * @returns {string}
 */
export function formatPercent(value, isFraction = true, decimals = 1) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return '—';
  }
  const pct = isFraction ? Number(value) * 100 : Number(value);
  return `${pct.toFixed(decimals)}%`;
}

/**
 * Format a number as USD currency.
 * @param {number} value
 * @returns {string}
 */
export function formatCurrency(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return '—';
  }
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    maximumFractionDigits: 0,
  }).format(Number(value));
}
