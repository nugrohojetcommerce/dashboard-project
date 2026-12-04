/**
 * Shared formatting, HTML escaping, growth pill rendering, and debounce utilities.
 */

const idrFormatter = new Intl.NumberFormat('id-ID', { maximumFractionDigits: 0 });
const numFormatter = new Intl.NumberFormat('id-ID', { maximumFractionDigits: 0 });
const decFormatter = new Intl.NumberFormat('id-ID', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export function escapeHtml(str) {
  if (str === null || str === undefined) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

export function fmtCurrency(val) {
  const n = Number(val || 0);
  return `Rp ${idrFormatter.format(Math.round(n))}`;
}

export function fmtCompactCurrency(val) {
  const n = Number(val || 0);
  const abs = Math.abs(n);
  if (abs >= 1e12) return `Rp ${(n / 1e12).toFixed(2)}T`;
  if (abs >= 1e9) return `Rp ${(n / 1e9).toFixed(2)}B`;
  if (abs >= 1e6) return `Rp ${(n / 1e6).toFixed(1)}M`;
  if (abs >= 1e3) return `Rp ${(n / 1e3).toFixed(1)}K`;
  return `Rp ${idrFormatter.format(Math.round(n))}`;
}

export function fmtNumber(val) {
  return numFormatter.format(Math.round(Number(val || 0)));
}

export function fmtCompactNumber(val) {
  const n = Number(val || 0);
  const abs = Math.abs(n);
  if (abs >= 1e9) return `${(n / 1e9).toFixed(2)}B`;
  if (abs >= 1e6) return `${(n / 1e6).toFixed(2)}M`;
  if (abs >= 1e3) return `${(n / 1e3).toFixed(1)}K`;
  return numFormatter.format(Math.round(n));
}

export function fmtPercent(val) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return '0.00%';
  return `${decFormatter.format(Number(val))}%`;
}

export function fmtDuration(sec) {
  const s = Number(sec || 0);
  if (!s) return '0.0s';
  if (s < 60) return `${s.toFixed(1)}s`;
  const m = Math.floor(s / 60);
  const rem = Math.round(s % 60);
  return `${m}m ${rem}s`;
}

export function fmtMetric(val, format) {
  switch (format) {
    case 'currency': return fmtCompactCurrency(val);
    case 'currency_full': return fmtCurrency(val);
    case 'percent': return fmtPercent(val);
    case 'duration': return fmtDuration(val);
    default: return fmtNumber(val);
  }
}

export function renderGrowthPill(growthVal, labelPrefix = '') {
  const val = typeof growthVal === 'object' && growthVal !== null ? growthVal.value : growthVal;
  if (val === null || val === undefined || Number.isNaN(Number(val))) {
    return `<span class="svp-pill neutral">${labelPrefix ? `${labelPrefix} ` : ''}—</span>`;
  }
  const n = Number(val);
  const cls = n > 0 ? 'pos' : n < 0 ? 'neg' : 'neutral';
  const arrow = n > 0 ? '▲' : n < 0 ? '▼' : '•';
  const sign = n > 0 ? '+' : '';
  return `<span class="svp-pill ${cls}">${labelPrefix ? `${labelPrefix} ` : ''}${arrow} ${sign}${n.toFixed(1)}%</span>`;
}

export function debounce(fn, delayMs = 300) {
  let timer = null;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), delayMs);
  };
}
