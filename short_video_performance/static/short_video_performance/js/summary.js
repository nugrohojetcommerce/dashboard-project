import { ApiClient } from './core/api.js';
import { ChartManager } from './core/charts.js';
import { MultiSelectGroup } from './core/multiselect.js';
import {
  debounce,
  escapeHtml,
  fmtCompactCurrency,
  fmtCompactNumber,
  fmtCurrency,
  fmtDuration,
  fmtMetric,
  fmtNumber,
  fmtPercent,
  renderGrowthPill,
} from './core/formatters.js';

const app = document.getElementById('svpApp');
if (app) {
  const api = new ApiClient();
  const charts = new ChartManager();
  const ms = new MultiSelectGroup(app);

  const state = {
    dimension: app.dataset.dimension || 'brand',
    apiSummary: app.dataset.apiSummary,
    lastData: null,
    sortKey: 'video_gmv',
    sortDir: 'desc',
    searchQuery: '',
  };

  const els = {
    asOfDate: document.getElementById('svpAsOfDate'),
    brandWrap: document.getElementById('svpBrandFilterWrap'),
    groupWrap: document.getElementById('svpBrandGroupFilterWrap'),
    dimToggle: document.getElementById('svpDimensionToggle'),
    applyBtn: document.getElementById('svpApplyFilters'),
    refreshBtn: document.getElementById('svpRefreshBtn'),
    exportBtn: document.getElementById('svpExportBtn'),
    lastUpdated: document.getElementById('svpLastUpdatedMeta'),
    mtdMeta: document.getElementById('svpMtdPeriodMeta'),
    kpiGrid: document.getElementById('svpKpiGrid'),
    trendMetric: document.getElementById('svpTrendMetric'),
    platBody: document.getElementById('svpPlatformComparisonBody'),
    matrixBody: document.getElementById('svpMatrixBody'),
    breakdownTitle: document.getElementById('svpBreakdownTitle'),
    breakdownEntityCol: document.getElementById('svpBreakdownEntityCol'),
    breakdownBody: document.getElementById('svpBreakdownBody'),
    breakdownFoot: document.getElementById('svpBreakdownFoot'),
    breakdownSearch: document.getElementById('svpBreakdownSearch'),
    breakdownTable: document.getElementById('svpBreakdownTable'),
  };

  function getParams() {
    return {
      dimension: state.dimension,
      as_of_date: els.asOfDate?.value || '',
      brand: state.dimension === 'brand' ? ms.getValues('brand') : [],
      brand_group: state.dimension === 'brand_group' ? ms.getValues('brand_group') : [],
      platform: ms.getValues('platform'),
    };
  }

  function syncDimensionUI() {
    els.dimToggle?.querySelectorAll('button[data-dimension]').forEach((btn) => {
      btn.classList.toggle('active', btn.dataset.dimension === state.dimension);
    });
    if (els.brandWrap) els.brandWrap.style.display = state.dimension === 'brand' ? '' : 'none';
    if (els.groupWrap) els.groupWrap.style.display = state.dimension === 'brand_group' ? '' : 'none';
    const label = state.dimension === 'brand_group' ? 'Brand Group' : 'Brand';
    if (els.breakdownTitle) els.breakdownTitle.textContent = `${label} Breakdown (MTD)`;
    if (els.breakdownEntityCol) els.breakdownEntityCol.textContent = label;
  }

  function renderKpis(data) {
    const mtd = data.kpis?.mtd || {};
    const mom = data.kpis?.mom_growth || {};
    const yoy = data.kpis?.yoy_growth || {};
    const mtdPeriod = data.meta?.periods?.mtd;
    if (els.mtdMeta && mtdPeriod) {
      els.mtdMeta.textContent = `MTD: ${mtdPeriod.start} → ${mtdPeriod.end}`;
    }

    const cards = [
      { label: 'Video GMV (MTD)', val: fmtCompactCurrency(mtd.video_gmv), title: fmtCurrency(mtd.video_gmv), icon: 'bi-currency-dollar', mom: mom.video_gmv, yoy: yoy.video_gmv },
      { label: 'Total Views', val: fmtCompactNumber(mtd.views), title: fmtNumber(mtd.views), icon: 'bi-eye-fill', mom: mom.views, yoy: yoy.views },
      { label: 'Video Orders', val: fmtNumber(mtd.video_sku_orders), title: `${fmtNumber(mtd.video_items_sold)} items sold`, icon: 'bi-cart-check-fill', mom: mom.video_sku_orders, yoy: yoy.video_sku_orders },
      { label: 'GPM (per 1K Views)', val: fmtCompactCurrency(mtd.gpm), title: fmtCurrency(mtd.gpm), icon: 'bi-lightning-charge-fill', mom: mom.gpm, yoy: yoy.gpm },
      { label: 'CTR / CTOR', val: `${fmtPercent(mtd.ctr)}`, title: `CTOR: ${fmtPercent(mtd.ctor)}`, icon: 'bi-cursor-fill', mom: mom.ctr, sub: `CTOR ${fmtPercent(mtd.ctor)}` },
      { label: 'Engagement Rate', val: fmtPercent(mtd.engagement_rate), title: `${fmtNumber(mtd.engagements)} engagements`, icon: 'bi-heart-fill', mom: mom.engagement_rate, sub: `${fmtCompactNumber(mtd.new_followers)} followers` },
    ];

    els.kpiGrid.innerHTML = cards.map((c) => `
      <div class="svp-kpi" title="${escapeHtml(c.title)}">
        <div class="svp-kpi-head">
          <span class="svp-kpi-label">${escapeHtml(c.label)}</span>
          <span class="svp-kpi-icon"><i class="bi ${c.icon}"></i></span>
        </div>
        <div class="svp-kpi-value mono">${escapeHtml(c.val)}</div>
        <div class="svp-kpi-foot">
          ${renderGrowthPill(c.mom, 'MoM')}
          ${c.sub ? `<span>${escapeHtml(c.sub)}</span>` : renderGrowthPill(c.yoy, 'YoY')}
        </div>
      </div>
    `).join('');
  }

  function renderTrendChart(data) {
    const trend = data.daily_trend || [];
    const overlayKey = els.trendMetric?.value || 'views';
    const overlayMeta = {
      views: { label: 'Views', color: '#0EA5E9', fmt: fmtCompactNumber },
      video_sku_orders: { label: 'Orders', color: '#10B981', fmt: fmtNumber },
      gpm: { label: 'GPM (Rp)', color: '#8B5CF6', fmt: fmtCompactCurrency },
    }[overlayKey] || { label: 'Views', color: '#0EA5E9', fmt: fmtCompactNumber };

    charts.render('svpSummaryTrendChart', (colors) => ({
      type: 'bar',
      data: {
        labels: trend.map((r) => r.label),
        datasets: [
          {
            type: 'bar',
            label: 'Video GMV (Rp)',
            data: trend.map((r) => r.video_gmv),
            backgroundColor: 'rgba(255, 107, 0, 0.72)',
            borderRadius: 5,
            yAxisID: 'y',
            order: 2,
          },
          {
            type: 'line',
            label: overlayMeta.label,
            data: trend.map((r) => r[overlayKey]),
            borderColor: overlayMeta.color,
            backgroundColor: overlayMeta.color,
            borderWidth: 2,
            pointRadius: 2,
            tension: 0.3,
            yAxisID: 'y1',
            order: 1,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: 'index', intersect: false },
        plugins: {
          legend: { position: 'top', labels: { color: colors.text, boxWidth: 12 } },
          tooltip: {
            callbacks: {
              label: (ctx) => {
                const v = ctx.parsed.y;
                return ctx.datasetIndex === 0
                  ? ` Video GMV: ${fmtCurrency(v)}`
                  : ` ${overlayMeta.label}: ${overlayMeta.fmt(v)}`;
              },
            },
          },
        },
        scales: {
          x: { grid: { display: false }, ticks: { color: colors.textMuted, maxRotation: 0 } },
          y: {
            position: 'left',
            grid: { color: colors.grid },
            ticks: { color: colors.textMuted, callback: (v) => fmtCompactCurrency(v) },
          },
          y1: {
            position: 'right',
            grid: { drawOnChartArea: false },
            ticks: { color: colors.textMuted, callback: (v) => overlayMeta.fmt(v) },
          },
        },
      },
    }));
  }

  function renderPlatformComparison(data) {
    const items = data.platform_comparison || [];
    if (!items.length) {
      els.platBody.innerHTML = '<div class="svp-empty">No platform data for the selected filters.</div>';
      return;
    }

    els.platBody.innerHTML = items.map((item) => {
      const m = item.metrics || {};
      const cls = item.platform.toLowerCase() === 'tiktok' ? 'tiktok' : 'shopee';
      const icon = cls === 'tiktok' ? 'bi-tiktok' : 'bi-bag-fill';
      return `
        <div class="mb-3 pb-3" style="border-bottom: 1px solid var(--svp-border);">
          <div class="d-flex justify-content-between align-items-center mb-2">
            <span class="svp-plat-badge ${cls}"><i class="bi ${icon}"></i> ${escapeHtml(item.platform)}</span>
            <div class="d-flex align-items-center gap-2">
              <span class="svp-section-meta">GMV Share: <strong class="mono">${item.gmv_share}%</strong></span>
              ${renderGrowthPill(item.mom_growth?.video_gmv, 'MoM')}
            </div>
          </div>
          <div class="svp-platform-strip">
            <div class="svp-mini-stat">
              <div class="svp-mini-stat-label">Video GMV</div>
              <div class="svp-mini-stat-val mono">${fmtCompactCurrency(m.video_gmv)}</div>
              <div class="mt-1">${renderGrowthPill(item.mom_growth?.video_gmv, 'MoM')}</div>
            </div>
            <div class="svp-mini-stat">
              <div class="svp-mini-stat-label">Views</div>
              <div class="svp-mini-stat-val mono">${fmtCompactNumber(m.views)}</div>
              <div class="mt-1">${renderGrowthPill(item.mom_growth?.views, 'MoM')}</div>
            </div>
            <div class="svp-mini-stat">
              <div class="svp-mini-stat-label">Orders</div>
              <div class="svp-mini-stat-val mono">${fmtNumber(m.video_sku_orders)}</div>
              <div class="mt-1">${renderGrowthPill(item.mom_growth?.video_sku_orders, 'MoM')}</div>
            </div>
            <div class="svp-mini-stat">
              <div class="svp-mini-stat-label">GPM</div>
              <div class="svp-mini-stat-val mono">${fmtCompactCurrency(m.gpm)}</div>
              <div class="mt-1">${renderGrowthPill(item.mom_growth?.gpm, 'MoM')}</div>
            </div>
          </div>
        </div>
      `;
    }).join('');
  }

  function renderMatrix(data) {
    const rows = data.executive_matrix || [];
    if (!rows.length) {
      els.matrixBody.innerHTML = '<tr><td colspan="10" class="svp-empty">No data available for selected filters.</td></tr>';
      return;
    }

    els.matrixBody.innerHTML = rows.map((r) => `
      <tr>
        <td style="font-weight:600">${escapeHtml(r.label)}</td>
        <td class="mono">${escapeHtml(fmtMetric(r.day, r.format))}</td>
        <td>${renderGrowthPill(r.dod_growth)}</td>
        <td class="mono">${escapeHtml(fmtMetric(r.wtd, r.format))}</td>
        <td>${renderGrowthPill(r.wow_growth)}</td>
        <td class="mono" style="font-weight:700">${escapeHtml(fmtMetric(r.mtd, r.format))}</td>
        <td>${renderGrowthPill(r.mom_growth)}</td>
        <td>${renderGrowthPill(r.mtd_yoy_growth)}</td>
        <td class="mono">${escapeHtml(fmtMetric(r.ytd, r.format))}</td>
        <td>${renderGrowthPill(r.ytd_yoy_growth)}</td>
      </tr>
    `).join('');
  }

  function renderBreakdown() {
    const raw = state.lastData?.breakdown || [];
    const q = state.searchQuery.trim().toLowerCase();
    let rows = q ? raw.filter((r) => r.label.toLowerCase().includes(q) || (r.brand_group || '').toLowerCase().includes(q)) : [...raw];

    const key = state.sortKey;
    const dir = state.sortDir === 'asc' ? 1 : -1;
    rows.sort((a, b) => {
      if (key === 'label') return a.label.localeCompare(b.label) * dir;
      return ((a.metrics?.[key] || 0) - (b.metrics?.[key] || 0)) * dir;
    });

    if (!rows.length) {
      els.breakdownBody.innerHTML = '<tr><td colspan="20" class="svp-empty">No matching rows found.</td></tr>';
      if (els.breakdownFoot) els.breakdownFoot.innerHTML = '';
      return;
    }

    els.breakdownBody.innerHTML = rows.map((r) => {
      const m = r.metrics || {};
      const g = r.mom_growth || {};
      const sub = state.dimension === 'brand' ? `<div style="font-size:.69rem;color:var(--text-muted)">${escapeHtml(r.brand_group)}</div>` : '';
      return `
        <tr>
          <td><strong>${escapeHtml(r.label)}</strong>${sub}</td>
          <td class="mono" style="font-weight:700" title="${fmtCurrency(m.video_gmv)}">${fmtCompactCurrency(m.video_gmv)}</td>
          <td class="svp-col-growth">${renderGrowthPill(g.video_gmv)}</td>
          <td class="mono">${r.gmv_share}%</td>
          <td class="mono">${fmtNumber(m.video_sku_orders)}</td>
          <td class="svp-col-growth">${renderGrowthPill(g.video_sku_orders)}</td>
          <td class="mono">${fmtCompactNumber(m.views)}</td>
          <td class="svp-col-growth">${renderGrowthPill(g.views)}</td>
          <td class="mono">${fmtCompactCurrency(m.gpm)}</td>
          <td class="svp-col-growth">${renderGrowthPill(g.gpm)}</td>
          <td class="mono">${fmtPercent(m.ctr)}</td>
          <td class="svp-col-growth">${renderGrowthPill(g.ctr)}</td>
          <td class="mono">${fmtPercent(m.ctor)}</td>
          <td class="svp-col-growth">${renderGrowthPill(g.ctor)}</td>
          <td class="mono">${fmtPercent(m.engagement_rate)}</td>
          <td class="svp-col-growth">${renderGrowthPill(g.engagement_rate)}</td>
          <td class="mono">${fmtNumber(m.new_followers)}</td>
          <td class="svp-col-growth">${renderGrowthPill(g.new_followers)}</td>
          <td class="mono">${fmtNumber(m.video_with_sales)}</td>
          <td class="svp-col-growth">${renderGrowthPill(g.video_with_sales)}</td>
        </tr>
      `;
    }).join('');

    if (els.breakdownFoot && state.lastData?.breakdown_totals) {
      const tm = state.lastData.breakdown_totals.metrics || {};
      const tg = state.lastData.breakdown_totals.mom_growth || {};
      els.breakdownFoot.innerHTML = `
        <tr>
          <td>Total</td>
          <td class="mono" title="${fmtCurrency(tm.video_gmv)}">${fmtCompactCurrency(tm.video_gmv)}</td>
          <td class="svp-col-growth">${renderGrowthPill(tg.video_gmv)}</td>
          <td class="mono">100.0%</td>
          <td class="mono">${fmtNumber(tm.video_sku_orders)}</td>
          <td class="svp-col-growth">${renderGrowthPill(tg.video_sku_orders)}</td>
          <td class="mono">${fmtCompactNumber(tm.views)}</td>
          <td class="svp-col-growth">${renderGrowthPill(tg.views)}</td>
          <td class="mono">${fmtCompactCurrency(tm.gpm)}</td>
          <td class="svp-col-growth">${renderGrowthPill(tg.gpm)}</td>
          <td class="mono">${fmtPercent(tm.ctr)}</td>
          <td class="svp-col-growth">${renderGrowthPill(tg.ctr)}</td>
          <td class="mono">${fmtPercent(tm.ctor)}</td>
          <td class="svp-col-growth">${renderGrowthPill(tg.ctor)}</td>
          <td class="mono">${fmtPercent(tm.engagement_rate)}</td>
          <td class="svp-col-growth">${renderGrowthPill(tg.engagement_rate)}</td>
          <td class="mono">${fmtNumber(tm.new_followers)}</td>
          <td class="svp-col-growth">${renderGrowthPill(tg.new_followers)}</td>
          <td class="mono">${fmtNumber(tm.video_with_sales)}</td>
          <td class="svp-col-growth">${renderGrowthPill(tg.video_with_sales)}</td>
        </tr>
      `;
    }
  }

  function exportExcel() {
    if (!state.lastData || typeof window.XLSX === 'undefined') return;
    const wb = window.XLSX.utils.book_new();
    const matrixSheet = (state.lastData.executive_matrix || []).map((r) => ({
      Metric: r.label,
      Day: r.day,
      'DoD %': r.dod_growth,
      WTD: r.wtd,
      'WoW %': r.wow_growth,
      MTD: r.mtd,
      'MoM %': r.mom_growth,
      'MTD YoY %': r.mtd_yoy_growth,
      YTD: r.ytd,
      'YTD YoY %': r.ytd_yoy_growth,
    }));
    const breakdownSheet = (state.lastData.breakdown || []).map((r) => ({
      [state.dimension === 'brand_group' ? 'Brand Group' : 'Brand']: r.label,
      'Video GMV': r.metrics?.video_gmv,
      'GMV MoM %': r.mom_growth?.video_gmv,
      'GMV Share %': r.gmv_share,
      Orders: r.metrics?.video_sku_orders,
      'Orders MoM %': r.mom_growth?.video_sku_orders,
      Views: r.metrics?.views,
      'Views MoM %': r.mom_growth?.views,
      GPM: r.metrics?.gpm,
      'GPM MoM %': r.mom_growth?.gpm,
      'CTR %': r.metrics?.ctr,
      'CTR MoM %': r.mom_growth?.ctr,
      'CTOR %': r.metrics?.ctor,
      'CTOR MoM %': r.mom_growth?.ctor,
      'ER %': r.metrics?.engagement_rate,
      'ER MoM %': r.mom_growth?.engagement_rate,
      'New Followers': r.metrics?.new_followers,
      'Followers MoM %': r.mom_growth?.new_followers,
      'Videos w/ Sales': r.metrics?.video_with_sales,
      'Videos w/ Sales MoM %': r.mom_growth?.video_with_sales,
    }));

    window.XLSX.utils.book_append_sheet(wb, window.XLSX.utils.json_to_sheet(matrixSheet), 'Executive Matrix');
    window.XLSX.utils.book_append_sheet(wb, window.XLSX.utils.json_to_sheet(breakdownSheet), 'Breakdown');
    window.XLSX.writeFile(wb, `short_video_summary_${state.lastData.meta?.as_of_date || 'export'}.xlsx`);
  }

  async function loadSummary() {
    try {
      const data = await api.getJson('summary', state.apiSummary, getParams());
      state.lastData = data;
      renderKpis(data);
      renderTrendChart(data);
      renderPlatformComparison(data);
      renderMatrix(data);
      renderBreakdown();
      if (els.lastUpdated) {
        els.lastUpdated.textContent = `As of ${data.meta?.as_of_date || ''}`;
      }
    } catch (err) {
      if (err.name === 'AbortError') return;
      console.error('Summary load error:', err);
      els.matrixBody.innerHTML = `<tr><td colspan="10" class="svp-empty text-danger">${escapeHtml(err.message)}</td></tr>`;
    }
  }

  // Event bindings
  els.dimToggle?.addEventListener('click', (e) => {
    const btn = e.target.closest('button[data-dimension]');
    if (!btn || btn.dataset.dimension === state.dimension) return;
    state.dimension = btn.dataset.dimension;
    syncDimensionUI();
    loadSummary();
  });

  els.applyBtn?.addEventListener('click', loadSummary);
  els.refreshBtn?.addEventListener('click', loadSummary);
  els.asOfDate?.addEventListener('change', loadSummary);
  els.trendMetric?.addEventListener('change', () => {
    if (state.lastData) renderTrendChart(state.lastData);
  });
  els.exportBtn?.addEventListener('click', exportExcel);

  els.breakdownSearch?.addEventListener('input', debounce((e) => {
    state.searchQuery = e.target.value;
    renderBreakdown();
  }, 200));

  els.breakdownTable?.querySelector('thead')?.addEventListener('click', (e) => {
    const th = e.target.closest('th.sortable[data-sort]');
    if (!th) return;
    const key = th.dataset.sort;
    if (state.sortKey === key) {
      state.sortDir = state.sortDir === 'desc' ? 'asc' : 'desc';
    } else {
      state.sortKey = key;
      state.sortDir = key === 'label' ? 'asc' : 'desc';
    }
    renderBreakdown();
  });

  syncDimensionUI();
  loadSummary();
}
