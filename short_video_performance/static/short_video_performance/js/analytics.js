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
    apiAnalytics: app.dataset.apiAnalytics,
    apiCreators: app.dataset.apiCreators,
    latestDate: app.dataset.latestDate,
    minDate: app.dataset.minDate,
    preset: 'mtd',
    analyticsData: null,
    creatorData: null,
    creatorTab: 'creators',
    creatorSearch: '',
    creatorSort: 'video_gmv',
    creatorPage: 1,
    creatorPageSize: 20,
  };

  const els = {
    startDate: document.getElementById('svpStartDate'),
    endDate: document.getElementById('svpEndDate'),
    presets: document.getElementById('svpPresets'),
    brandWrap: document.getElementById('svpBrandFilterWrap'),
    groupWrap: document.getElementById('svpBrandGroupFilterWrap'),
    dimToggle: document.getElementById('svpDimensionToggle'),
    applyBtn: document.getElementById('svpApplyFilters'),
    resetBtn: document.getElementById('svpResetFilters'),
    refreshBtn: document.getElementById('svpRefreshBtn'),
    exportBtn: document.getElementById('svpExportBtn'),
    compMeta: document.getElementById('svpCompPeriodMeta'),
    kpiGrid: document.getElementById('svpAnalyticsKpiGrid'),
    highlights: document.getElementById('svpAnalyticsHighlights'),
    trendMetric: document.getElementById('svpAnalyticsTrendMetric'),
    trendSubtitle: document.getElementById('svpTrendSubtitle'),
    funnelBody: document.getElementById('svpFunnelBody'),
    ttSpecBody: document.getElementById('svpTikTokSpecificsBody'),
    shSpecBody: document.getElementById('svpShopeeSpecificsBody'),
    entityTitle: document.getElementById('svpAnalyticsEntityTitle'),
    entityCol: document.getElementById('svpAnalyticsEntityCol'),
    entityBody: document.getElementById('svpAnalyticsEntityBody'),
    entityFoot: document.getElementById('svpAnalyticsEntityFoot'),
    // Creator/Video drilldown
    creatorSummaryMeta: document.getElementById('svpCreatorSummaryMeta'),
    creatorTabToggle: document.getElementById('svpCreatorTabToggle'),
    creatorSearch: document.getElementById('svpCreatorSearch'),
    creatorSort: document.getElementById('svpCreatorSort'),
    creatorHead: document.getElementById('svpCreatorHead'),
    creatorBody: document.getElementById('svpCreatorBody'),
    pageInfo: document.getElementById('svpPageInfo'),
    prevPage: document.getElementById('svpPrevPage'),
    nextPage: document.getElementById('svpNextPage'),
  };

  const _isId = () => !!(window.BII18n && window.BII18n.current === 'id');
  const _t = (en, id) => (_isId() ? id : en);

  function formatLocalYMD(d) {
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    return `${y}-${m}-${day}`;
  }

  function parseLocalYMD(str) {
    if (!str) return new Date();
    const parts = str.split('-').map(Number);
    return new Date(parts[0], parts[1] - 1, parts[2], 12, 0, 0);
  }

  function calcPresetDates(presetName) {
    const anchorStr = els.endDate?.getAttribute('max') || state.latestDate;
    const endD = parseLocalYMD(anchorStr);
    let startD = new Date(endD.getFullYear(), endD.getMonth(), endD.getDate(), 12, 0, 0);
    let outEnd = new Date(endD.getFullYear(), endD.getMonth(), endD.getDate(), 12, 0, 0);

    if (presetName === '7d') {
      startD = new Date(endD.getFullYear(), endD.getMonth(), endD.getDate() - 6, 12, 0, 0);
    } else if (presetName === '14d') {
      startD = new Date(endD.getFullYear(), endD.getMonth(), endD.getDate() - 13, 12, 0, 0);
    } else if (presetName === '30d') {
      startD = new Date(endD.getFullYear(), endD.getMonth(), endD.getDate() - 29, 12, 0, 0);
    } else if (presetName === 'mtd') {
      startD = new Date(endD.getFullYear(), endD.getMonth(), 1, 12, 0, 0);
    } else if (presetName === 'last_month') {
      startD = new Date(endD.getFullYear(), endD.getMonth() - 1, 1, 12, 0, 0);
      outEnd = new Date(endD.getFullYear(), endD.getMonth(), 0, 12, 0, 0);
    }
    return { start: formatLocalYMD(startD), end: formatLocalYMD(outEnd) };
  }

  function syncActivePresetPill() {
    const s = els.startDate?.value || '';
    const e = els.endDate?.value || '';
    const keys = ['mtd', '7d', '14d', '30d', 'last_month'];
    let matched = 'custom';
    for (const k of keys) {
      const r = calcPresetDates(k);
      if (s === r.start && e === r.end) {
        matched = k;
        break;
      }
    }
    state.preset = matched;
    els.presets?.querySelectorAll('.svp-preset-btn').forEach((btn) => {
      btn.classList.toggle('active', btn.dataset.preset === matched);
    });
  }

  function applyPreset(presetName) {
    const { start, end } = calcPresetDates(presetName);
    state.preset = presetName;
    if (els.startDate) els.startDate.value = start;
    if (els.endDate) els.endDate.value = end;

    els.presets?.querySelectorAll('.svp-preset-btn').forEach((btn) => {
      btn.classList.toggle('active', btn.dataset.preset === presetName);
    });
  }

  function getBaseParams() {
    return {
      dimension: state.dimension,
      start_date: els.startDate?.value || '',
      end_date: els.endDate?.value || '',
      preset: state.preset,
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
    const label = state.dimension === 'brand_group' ? _t('Brand Group', 'Grup Brand') : 'Brand';
    if (els.entityTitle) els.entityTitle.textContent = _t(`${label} Performance Breakdown`, `Rincian Performa ${label}`);
    if (els.entityCol) els.entityCol.textContent = label;
    document.querySelectorAll('a[data-svp-nav-tab]').forEach((a) => {
      const url = new URL(a.href, window.location.origin);
      url.searchParams.set('dimension', state.dimension);
      a.href = url.pathname + url.search;
    });
  }

  function renderKpis(data) {
    const c = data.kpis?.current || {};
    const g = data.kpis?.growth || {};
    const meta = data.meta || {};
    if (els.compMeta) {
      els.compMeta.textContent = `${meta.start_date} → ${meta.end_date}  vs  ${meta.comp_label || ''}`;
    }

    const cards = [
      { label: 'Video GMV', val: fmtCompactCurrency(c.video_gmv), title: fmtCurrency(c.video_gmv), gr: g.video_gmv },
      { label: _t('Total Views', 'Total Tayangan'), val: fmtCompactNumber(c.views), title: fmtNumber(c.views), gr: g.views },
      { label: _t('Video Orders', 'Order Video'), val: fmtNumber(c.video_sku_orders), title: `${fmtNumber(c.video_items_sold)} ${_t('items sold', 'item terjual')}`, gr: g.video_sku_orders },
      { label: _t('GPM (per 1K Views)', 'GPM (per 1K Tayangan)'), val: fmtCompactCurrency(c.gpm), title: fmtCurrency(c.gpm), gr: g.gpm },
      { label: 'CTR', val: fmtPercent(c.ctr), title: `CTOR: ${fmtPercent(c.ctor)}`, gr: g.ctr, sub: `CTOR ${fmtPercent(c.ctor)}` },
      { label: _t('Engagement Rate', 'Rasio Interaksi'), val: fmtPercent(c.engagement_rate), title: `${fmtNumber(c.engagements)} ${_t('engagements', 'interaksi')}`, gr: g.engagement_rate, sub: `${fmtCompactNumber(c.new_followers)} ${_t('followers', 'pengikut')}` },
    ];

    els.kpiGrid.innerHTML = cards.map((card) => `
      <div class="svp-kpi" title="${escapeHtml(card.title)}">
        <div class="svp-kpi-head">
          <span class="svp-kpi-label">${escapeHtml(card.label)}</span>
        </div>
        <div class="svp-kpi-value mono">${escapeHtml(card.val)}</div>
        <div class="svp-kpi-foot">
          ${renderGrowthPill(card.gr, meta.comp_type || '')}
          ${card.sub ? `<span>${escapeHtml(card.sub)}</span>` : ''}
        </div>
      </div>
    `).join('');
  }

  function renderTrendChart(data) {
    const metric = els.trendMetric?.value || 'video_gmv';
    const curr = data.trend?.current || [];
    const comp = data.trend?.comparison || [];
    const meta = data.meta || {};

    const formatters = {
      video_gmv: { label: 'Video GMV (Rp)', fmt: fmtCompactCurrency, full: fmtCurrency },
      views: { label: 'Views', fmt: fmtCompactNumber, full: fmtNumber },
      video_sku_orders: { label: 'Orders', fmt: fmtNumber, full: fmtNumber },
      gpm: { label: 'GPM (Rp)', fmt: fmtCompactCurrency, full: fmtCurrency },
      ctr: { label: 'CTR (%)', fmt: fmtPercent, full: fmtPercent },
      ctor: { label: 'CTOR (%)', fmt: fmtPercent, full: fmtPercent },
    };
    const mCfg = formatters[metric] || formatters.video_gmv;

    if (els.trendSubtitle) {
      els.trendSubtitle.textContent = `${meta.granularity === 'monthly' ? 'Monthly' : 'Daily'} ${mCfg.label} (${meta.comp_label || ''})`;
    }

    charts.render('svpAnalyticsTrendChart', (colors) => ({
      type: 'line',
      data: {
        labels: curr.map((r) => r.label),
        datasets: [
          {
            label: `Current (${meta.start_date} – ${meta.end_date})`,
            data: curr.map((r) => r[metric]),
            borderColor: '#FF6B00',
            backgroundColor: 'rgba(255, 107, 0, 0.14)',
            borderWidth: 2.5,
            fill: true,
            tension: 0.3,
            pointRadius: curr.length > 35 ? 1 : 3,
          },
          {
            label: `Comparison (${meta.comp_type || 'Prev'})`,
            data: curr.map((_, i) => (comp[i] ? comp[i][metric] : null)),
            borderColor: '#94A3B8',
            borderDash: [5, 4],
            borderWidth: 1.8,
            fill: false,
            tension: 0.3,
            pointRadius: 0,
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
              label: (ctx) => ` ${ctx.dataset.label}: ${mCfg.full(ctx.parsed.y)}`,
            },
          },
        },
        scales: {
          x: { grid: { display: false }, ticks: { color: colors.textMuted, maxRotation: 0 } },
          y: {
            grid: { color: colors.grid },
            ticks: { color: colors.textMuted, callback: (v) => mCfg.fmt(v) },
          },
        },
      },
    }));
  }

  function renderFunnel(data) {
    const stages = data.funnel || [];
    if (!stages.length) {
      els.funnelBody.innerHTML = `<div class="svp-empty">${_t('No funnel data available.', 'Tidak ada data funnel.')}</div>`;
      return;
    }

    els.funnelBody.innerHTML = `
      <div class="svp-funnel-list">
        ${stages.map((s, idx) => {
          const width = idx === 0 ? 100 : Math.max(4, Math.min(100, Math.sqrt(s.rate_from_top || 0) * 10));
          return `
            <div class="svp-funnel-row">
              <div class="svp-funnel-head">
                <span style="font-weight:600">${escapeHtml(s.stage)}</span>
                <span class="mono">
                  <strong>${fmtCompactNumber(s.value)}</strong>
                  <span style="color:var(--text-muted);font-size:.72rem"> (${s.rate_from_top}% ${_t('of views', 'dari tayangan')})</span>
                </span>
              </div>
              <div class="svp-funnel-track">
                <div class="svp-funnel-bar" style="width:${width}%"></div>
              </div>
            </div>
          `;
        }).join('')}
      </div>
    `;
  }

  function renderPlatformSpecifics(data) {
    const tt = data.platform_specifics?.tiktok || {};
    const sh = data.platform_specifics?.shopee || {};

    els.ttSpecBody.innerHTML = `
      <div class="svp-platform-strip">
        <div class="svp-mini-stat"><div class="svp-mini-stat-label">Finish Rate</div><div class="svp-mini-stat-val mono">${fmtPercent(tt.finish_rate)}</div></div>
        <div class="svp-mini-stat"><div class="svp-mini-stat-label">Product Impressions</div><div class="svp-mini-stat-val mono">${fmtCompactNumber(tt.product_impressions)}</div></div>
        <div class="svp-mini-stat"><div class="svp-mini-stat-label">Product Clicks</div><div class="svp-mini-stat-val mono">${fmtCompactNumber(tt.product_clicks)}</div></div>
        <div class="svp-mini-stat"><div class="svp-mini-stat-label">V2L Clicks</div><div class="svp-mini-stat-val mono">${fmtCompactNumber(tt.v_to_l_clicks)}</div></div>
        <div class="svp-mini-stat"><div class="svp-mini-stat-label">Shoppable Attr. GMV</div><div class="svp-mini-stat-val mono">${fmtCompactCurrency(tt.shoppable_video_attributed_gmv)}</div></div>
        <div class="svp-mini-stat"><div class="svp-mini-stat-label">Videos w/ Sales</div><div class="svp-mini-stat-val mono">${fmtNumber(tt.video_with_sales)}</div></div>
      </div>
    `;

    els.shSpecBody.innerHTML = `
      <div class="svp-platform-strip">
        <div class="svp-mini-stat"><div class="svp-mini-stat-label">Placed Sales</div><div class="svp-mini-stat-val mono">${fmtCompactCurrency(sh.placed_sales)}</div></div>
        <div class="svp-mini-stat"><div class="svp-mini-stat-label">Placed Orders</div><div class="svp-mini-stat-val mono">${fmtNumber(sh.placed_orders)}</div></div>
        <div class="svp-mini-stat"><div class="svp-mini-stat-label">Add to Cart</div><div class="svp-mini-stat-val mono">${fmtCompactNumber(sh.add_to_cart)}</div></div>
        <div class="svp-mini-stat"><div class="svp-mini-stat-label">Effective Views</div><div class="svp-mini-stat-val mono">${fmtCompactNumber(sh.effective_views)}</div></div>
        <div class="svp-mini-stat"><div class="svp-mini-stat-label">Viewers</div><div class="svp-mini-stat-val mono">${fmtCompactNumber(sh.viewers)}</div></div>
        <div class="svp-mini-stat"><div class="svp-mini-stat-label">Avg Watch Duration</div><div class="svp-mini-stat-val mono">${fmtDuration(sh.avg_view_duration_sec)}</div></div>
      </div>
    `;
  }

  function renderEntityBreakdown(data) {
    const rows = data.entity_breakdown || [];
    if (!rows.length) {
      els.entityBody.innerHTML = '<tr><td colspan="18" class="svp-empty">No data for the selected filters.</td></tr>';
      if (els.entityFoot) els.entityFoot.innerHTML = '';
      return;
    }

    els.entityBody.innerHTML = rows.map((r) => {
      const m = r.current || {};
      const g = r.growth || {};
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
        </tr>
      `;
    }).join('');

    if (els.entityFoot && data.entity_totals) {
      const tm = data.entity_totals.current || {};
      const tg = data.entity_totals.growth || {};
      els.entityFoot.innerHTML = `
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
        </tr>
      `;
    }
  }

  function renderCreatorLink(item) {
    if (item.creator_url) {
      return `<a href="${escapeHtml(item.creator_url)}" target="_blank" rel="noopener noreferrer" class="svp-tt-link" title="Open TikTok profile">
        @${escapeHtml(item.creator_name)} <i class="bi bi-box-arrow-up-right"></i>
      </a>`;
    }
    return `<span class="mono" style="color:var(--text-muted)">${escapeHtml(item.creator_name)}</span>`;
  }

  function renderCreatorTable(data) {
    const sum = data.summary || {};
    const pag = data.pagination || {};
    const items = data.items || [];

    if (els.creatorSummaryMeta) {
      els.creatorSummaryMeta.textContent = `${fmtNumber(sum.unique_creators)} Creators · ${fmtNumber(sum.unique_videos)} Videos · ${fmtCompactCurrency(sum.total_gmv)} GMV`;
    }

    if (state.creatorTab === 'creators') {
      els.creatorHead.innerHTML = `
        <tr>
          <th style="width:45px">#</th>
          <th style="text-align:left">Creator (TikTok)</th>
          <th>Brand</th>
          <th>Videos</th>
          <th>Video GMV</th>
          <th>Orders</th>
          <th>Views</th>
          <th>GPM</th>
          <th>CTR</th>
          <th>CTOR</th>
          <th>Finish Rate</th>
          <th>Followers</th>
        </tr>
      `;

      if (!items.length) {
        els.creatorBody.innerHTML = '<tr><td colspan="12" class="svp-empty">No TikTok creators found for this filter.</td></tr>';
      } else {
        els.creatorBody.innerHTML = items.map((c) => `
          <tr>
            <td class="mono">${c.rank}</td>
            <td style="text-align:left">${renderCreatorLink(c)}</td>
            <td>${escapeHtml(c.primary_brand)}${c.brand_count > 1 ? ` <span class="svp-pill neutral">+${c.brand_count - 1}</span>` : ''}</td>
            <td class="mono">${fmtNumber(c.video_count)}</td>
            <td class="mono" style="font-weight:700" title="${fmtCurrency(c.video_gmv)}">${fmtCompactCurrency(c.video_gmv)}</td>
            <td class="mono">${fmtNumber(c.video_sku_orders)}</td>
            <td class="mono">${fmtCompactNumber(c.views)}</td>
            <td class="mono">${fmtCompactCurrency(c.gpm)}</td>
            <td class="mono">${fmtPercent(c.ctr)}</td>
            <td class="mono">${fmtPercent(c.ctor)}</td>
            <td class="mono">${fmtPercent(c.finish_rate)}</td>
            <td class="mono">${fmtNumber(c.new_followers)}</td>
          </tr>
        `).join('');
      }
    } else {
      els.creatorHead.innerHTML = `
        <tr>
          <th style="width:45px">#</th>
          <th style="text-align:left">Video &amp; Caption</th>
          <th style="text-align:left">Creator (TikTok)</th>
          <th>Brand</th>
          <th>Video GMV</th>
          <th>Orders</th>
          <th>Views</th>
          <th>GPM</th>
          <th>CTR</th>
          <th>Finish Rate</th>
          <th>Watch</th>
        </tr>
      `;

      if (!items.length) {
        els.creatorBody.innerHTML = '<tr><td colspan="11" class="svp-empty">No TikTok videos found for this filter.</td></tr>';
      } else {
        els.creatorBody.innerHTML = items.map((v) => {
          const caption = v.video_info || `Video ${v.video_id}`;
          const videoTitleHtml = v.video_url
            ? `<a href="${escapeHtml(v.video_url)}" target="_blank" rel="noopener noreferrer" class="svp-tt-link svp-video-caption" title="${escapeHtml(caption)}">${escapeHtml(caption)}</a>`
            : `<div class="svp-video-caption">${escapeHtml(caption)}</div>`;
          const productSub = v.products
            ? `<div style="font-size:.69rem;color:var(--text-muted);max-width:280px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;" title="${escapeHtml(v.products)}">${escapeHtml(v.products)}</div>`
            : '';
          const watchBtn = v.video_url
            ? `<a href="${escapeHtml(v.video_url)}" target="_blank" rel="noopener noreferrer" class="svp-watch-btn"><i class="bi bi-play-fill"></i> Watch</a>`
            : '—';

          return `
            <tr>
              <td class="mono">${v.rank}</td>
              <td style="text-align:left">${videoTitleHtml}${productSub}</td>
              <td style="text-align:left">${renderCreatorLink(v)}</td>
              <td>${escapeHtml(v.brand)}</td>
              <td class="mono" style="font-weight:700" title="${fmtCurrency(v.video_gmv)}">${fmtCompactCurrency(v.video_gmv)}</td>
              <td class="mono">${fmtNumber(v.video_sku_orders)}</td>
              <td class="mono">${fmtCompactNumber(v.views)}</td>
              <td class="mono">${fmtCompactCurrency(v.gpm)}</td>
              <td class="mono">${fmtPercent(v.ctr)}</td>
              <td class="mono">${fmtPercent(v.finish_rate)}</td>
              <td>${watchBtn}</td>
            </tr>
          `;
        }).join('');
      }
    }

    els.pageInfo.textContent = `Page ${pag.page || 1} of ${pag.total_pages || 1} (${fmtNumber(pag.total_items || 0)} total)`;
    els.prevPage.disabled = (pag.page || 1) <= 1;
    els.nextPage.disabled = (pag.page || 1) >= (pag.total_pages || 1);
  }

  function renderAnalyticsHighlights() {
    if (!els.highlights || !state.analyticsData) return;
    const data = state.analyticsData;
    const c = data.kpis?.current || {};
    const g = data.kpis?.growth || {};
    const meta = data.meta || {};
    const entities = [...(data.entity_breakdown || [])].sort((a, b) => (b.current?.video_gmv || 0) - (a.current?.video_gmv || 0));
    const topEnt = entities[0];
    const dimLabel = state.dimension === 'brand_group' ? _t('Brand Group', 'Grup Brand') : 'Brand';
    const topCreator = state.creatorData?.items?.[0] || null;

    const waveSvg = (off) => `
      <svg class="jc-gcard-wave" viewBox="0 0 320 180" preserveAspectRatio="none" aria-hidden="true">
        <path d="M-20,${120 - off} C60,${40 + off} 160,${150 - off} 340,${30 + off}" fill="none" stroke="#FFFFFF" stroke-width="1.5"/>
        <path d="M-20,${155 - off} C90,${75 + off} 190,${175 - off} 340,${68 + off}" fill="none" stroke="#FFFFFF" stroke-width="1.2"/>
        <path d="M-20,${60 + off} C110,${-10 + off} 210,${95 - off} 340,${12 + off}" fill="none" stroke="#FFFFFF" stroke-width="1"/>
      </svg>`;
    const slashSvg = `
      <div class="jc-gcard-slash" aria-hidden="true">
        <svg viewBox="0 0 400 34" preserveAspectRatio="none">
          <polygon class="jc-gcard-slash-ribbon" points="0,17 400,2 400,14 0,32"></polygon>
          <polygon class="jc-gcard-slash-surface" points="0,32 400,14 400,34 0,34"></polygon>
        </svg>
      </div>`;

    const c1Val = topEnt ? fmtCompactCurrency(topEnt.current?.video_gmv) : '—';
    const c1Sub = topEnt ? topEnt.label : _t(`No top ${dimLabel.toLowerCase()}`, `Belum ada ${dimLabel.toLowerCase()} teratas`);
    const c1Desc = topEnt
      ? _t(
          `Contributes ${topEnt.gmv_share}% of period Video GMV with ${fmtNumber(topEnt.current?.video_sku_orders)} orders & ${fmtCompactCurrency(topEnt.current?.gpm)} GPM.`,
          `Menyumbang ${topEnt.gmv_share}% Video GMV periode ini dengan ${fmtNumber(topEnt.current?.video_sku_orders)} order & GPM ${fmtCompactCurrency(topEnt.current?.gpm)}.`
        )
      : _t('No breakdown data for this range.', 'Tidak ada data rincian untuk rentang ini.');

    const c2Val = topCreator ? fmtCompactCurrency(topCreator.video_gmv) : '—';
    const c2Sub = topCreator ? (topCreator.creator_name || _t('Top Creator', 'Creator Teratas')) : _t('Loading top TikTok creator…', 'Memuat creator TikTok teratas…');
    const c2Desc = topCreator
      ? _t(
          `${fmtNumber(topCreator.video_sku_orders)} orders across ${fmtCompactNumber(topCreator.views)} views (GPM ${fmtCompactCurrency(topCreator.gpm)} · Finish ${fmtPercent(topCreator.finish_rate)}).`,
          `${fmtNumber(topCreator.video_sku_orders)} order dari ${fmtCompactNumber(topCreator.views)} tayangan (GPM ${fmtCompactCurrency(topCreator.gpm)} · Finish ${fmtPercent(topCreator.finish_rate)}).`
        )
      : _t('Ranked by Video GMV for the active periodic window.', 'Diurutkan berdasarkan Video GMV pada periode aktif.');

    const c3Val = fmtPercent(c.ctor);
    const c3Sub = `CTOR · CTR ${fmtPercent(c.ctr)}`;
    const c3Desc = _t(
      `${fmtNumber(c.video_sku_orders)} video orders converted from ${fmtCompactNumber(c.views)} views (${fmtCompactCurrency(c.gpm)} GPM).`,
      `${fmtNumber(c.video_sku_orders)} order video terkonversi dari ${fmtCompactNumber(c.views)} tayangan (GPM ${fmtCompactCurrency(c.gpm)}).`
    );

    els.highlights.innerHTML = `
      <article class="jc-gcard">
        <div class="jc-gcard-hero">
          ${waveSvg(0)}
          <div class="jc-gcard-top-row"><span class="jc-gcard-badge">${_t(`#1 ${dimLabel} Leader`, `#1 ${dimLabel} Teratas`)}</span></div>
          <div class="jc-gcard-val mono">${escapeHtml(c1Val)}</div>
          <div class="jc-gcard-sub">${escapeHtml(c1Sub)}</div>
          ${slashSvg}
        </div>
        <div class="jc-gcard-body">
          <div class="jc-gcard-meta-row">
            <span>${_t('Period Growth', 'Pertumbuhan Periode')}</span>
            ${topEnt ? renderGrowthPill(topEnt.growth?.video_gmv, meta.comp_type || '') : '<strong>—</strong>'}
          </div>
          <p class="jc-gcard-desc">${escapeHtml(c1Desc)}</p>
          <div class="jc-gcard-foot align-end">
            <button type="button" class="jc-gcard-cta" data-svp-scroll="#svpAnalyticsEntityBody">
              <span>${_t('Entity Breakdown', 'Rincian Entitas')}</span> <i class="bi bi-arrow-right"></i>
            </button>
          </div>
        </div>
      </article>

      <article class="jc-gcard tone-warm">
        <div class="jc-gcard-hero">
          ${waveSvg(14)}
          <div class="jc-gcard-top-row"><span class="jc-gcard-badge">${_t('#1 TikTok Creator', '#1 Creator TikTok')}</span></div>
          <div class="jc-gcard-val mono">${escapeHtml(c2Val)}</div>
          <div class="jc-gcard-sub">${escapeHtml(c2Sub)}</div>
          ${slashSvg}
        </div>
        <div class="jc-gcard-body">
          <div class="jc-gcard-meta-row">
            <span>${_t('Active Videos', 'Video Aktif')}</span>
            <strong class="mono">${topCreator ? escapeHtml(fmtNumber(topCreator.video_count || 1)) : '—'}</strong>
          </div>
          <p class="jc-gcard-desc">${escapeHtml(c2Desc)}</p>
          <div class="jc-gcard-foot align-end">
            <button type="button" class="jc-gcard-cta" data-svp-scroll="#svpCreatorTable">
              <span>${_t('Creator Drilldown', 'Detail Creator')}</span> <i class="bi bi-arrow-right"></i>
            </button>
          </div>
        </div>
      </article>

      <article class="jc-gcard tone-deep">
        <div class="jc-gcard-hero">
          ${waveSvg(26)}
          <div class="jc-gcard-top-row"><span class="jc-gcard-badge">${_t('Conversion Pulse', 'Sinyal Konversi')}</span></div>
          <div class="jc-gcard-val mono">${escapeHtml(c3Val)}</div>
          <div class="jc-gcard-sub">${escapeHtml(c3Sub)}</div>
          ${slashSvg}
        </div>
        <div class="jc-gcard-body">
          <div class="jc-gcard-meta-row">
            <span>${_t('CTOR Change', 'Perubahan CTOR')}</span>
            ${renderGrowthPill(g.ctor, meta.comp_type || '')}
          </div>
          <p class="jc-gcard-desc">${escapeHtml(c3Desc)}</p>
          <div class="jc-gcard-foot align-end">
            <button type="button" class="jc-gcard-cta" data-svp-scroll="#svpFunnelBody">
              <span>${_t('View Funnel', 'Lihat Funnel')}</span> <i class="bi bi-arrow-right"></i>
            </button>
          </div>
        </div>
      </article>
    `;

    els.highlights.querySelectorAll('[data-svp-scroll]').forEach((btn) => {
      btn.addEventListener('click', () => {
        document.querySelector(btn.dataset.svpScroll)?.scrollIntoView({ behavior: 'smooth', block: 'center' });
      });
    });
  }

  async function loadAnalytics() {
    if (window.JCShowLoading) window.JCShowLoading('Loading short video analytics…');
    try {
      const data = await api.getJson('analytics', state.apiAnalytics, getBaseParams());
      state.analyticsData = data;
      renderKpis(data);
      renderAnalyticsHighlights();
      renderTrendChart(data);
      renderFunnel(data);
      renderPlatformSpecifics(data);
      renderEntityBreakdown(data);
    } catch (err) {
      if (err.name === 'AbortError') return;
      console.error('Analytics load error:', err);
      els.entityBody.innerHTML = `<tr><td colspan="18" class="svp-empty text-danger">${escapeHtml(err.message)}</td></tr>`;
    } finally {
      if (window.JCHideLoading) window.JCHideLoading();
    }
  }

  async function loadCreators() {
    els.creatorBody.innerHTML = '<tr><td colspan="12"><div class="svp-skeleton"></div></td></tr>';
    if (window.JCShowLoading) window.JCShowLoading('Loading creator performance…');
    try {
      const base = getBaseParams();
      const data = await api.getJson('creators', state.apiCreators, {
        dimension: base.dimension,
        start_date: base.start_date,
        end_date: base.end_date,
        brand: base.brand,
        brand_group: base.brand_group,
        tab: state.creatorTab,
        search: state.creatorSearch,
        sort_by: state.creatorSort,
        page: state.creatorPage,
        page_size: state.creatorPageSize,
      });
      state.creatorData = data;
      renderCreatorTable(data);
      if (state.creatorTab === 'creators' && state.creatorPage === 1 && !state.creatorSearch) {
        renderAnalyticsHighlights();
      }
    } catch (err) {
      if (err.name === 'AbortError') return;
      console.error('Creators load error:', err);
      els.creatorBody.innerHTML = `<tr><td colspan="12" class="svp-empty text-danger">${escapeHtml(err.message)}</td></tr>`;
    } finally {
      if (window.JCHideLoading) window.JCHideLoading();
    }
  }

  function loadAll() {
    state.creatorPage = 1;
    loadAnalytics();
    loadCreators();
  }

  function exportExcel() {
    if (!state.analyticsData) {
      if (window.BIToast) window.BIToast('Data is still loading. Please wait a moment.', 'info');
      return;
    }
    if (typeof window.XLSX === 'undefined') {
      if (window.BIToast) window.BIToast('Excel export library is still loading. Try again shortly.', 'warning');
      return;
    }
    const wb = window.XLSX.utils.book_new();
    const entities = (state.analyticsData.entity_breakdown || []).map((r) => ({
      [state.dimension === 'brand_group' ? 'Brand Group' : 'Brand']: r.label,
      'Video GMV': r.current?.video_gmv,
      'GMV Growth %': r.growth?.video_gmv?.value,
      'GMV Share %': r.gmv_share,
      Orders: r.current?.video_sku_orders,
      'Orders Growth %': r.growth?.video_sku_orders?.value,
      Views: r.current?.views,
      'Views Growth %': r.growth?.views?.value,
      GPM: r.current?.gpm,
      'GPM Growth %': r.growth?.gpm?.value,
      'CTR %': r.current?.ctr,
      'CTR Growth %': r.growth?.ctr?.value,
      'CTOR %': r.current?.ctor,
      'CTOR Growth %': r.growth?.ctor?.value,
      'ER %': r.current?.engagement_rate,
      'ER Growth %': r.growth?.engagement_rate?.value,
      Followers: r.current?.new_followers,
      'Followers Growth %': r.growth?.new_followers?.value,
    }));
    window.XLSX.utils.book_append_sheet(wb, window.XLSX.utils.json_to_sheet(entities), 'Periodic Breakdown');

    if (state.creatorData?.items?.length) {
      const drill = state.creatorData.items.map((item) => ({
        Rank: item.rank,
        Creator: item.creator_name,
        'TikTok Profile URL': item.creator_url || '',
        ...(item.video_id ? { 'Video ID': item.video_id, Caption: item.video_info, 'TikTok Video URL': item.video_url || '' } : { Videos: item.video_count }),
        'Video GMV': item.video_gmv,
        Orders: item.video_sku_orders,
        Views: item.views,
        GPM: item.gpm,
        'CTR %': item.ctr,
        'Finish Rate %': item.finish_rate,
      }));
      const sheetName = state.creatorTab === 'videos'
        ? `Top Videos (Page ${state.creatorPage})`
        : `Top Creators (Page ${state.creatorPage})`;
      window.XLSX.utils.book_append_sheet(wb, window.XLSX.utils.json_to_sheet(drill), sheetName);
    }

    const meta = state.analyticsData.meta || {};
    window.XLSX.writeFile(wb, `short_video_analytics_${meta.start_date || ''}_to_${meta.end_date || ''}.xlsx`);
    const totalCreators = state.creatorData?.pagination?.total || 0;
    const exportedCount = state.creatorData?.items?.length || 0;
    if (window.BIToast) {
      const note = totalCreators > exportedCount
        ? ` (Creators sheet includes page ${state.creatorPage}: ${exportedCount} of ${totalCreators} rows)`
        : '';
      window.BIToast(`Short Video Analytics exported to Excel${note}.`, 'success');
    }
  }

  // Event listeners
  els.dimToggle?.addEventListener('click', (e) => {
    const btn = e.target.closest('button[data-dimension]');
    if (!btn || btn.dataset.dimension === state.dimension) return;
    state.dimension = btn.dataset.dimension;
    syncDimensionUI();
    loadAll();
  });

  els.presets?.addEventListener('click', (e) => {
    const btn = e.target.closest('.svp-preset-btn[data-preset]');
    if (!btn) return;
    applyPreset(btn.dataset.preset);
  });

  [els.startDate, els.endDate].forEach((input) => {
    input?.addEventListener('change', () => {
      syncActivePresetPill();
    });
  });

  els.applyBtn?.addEventListener('click', loadAll);
  els.refreshBtn?.addEventListener('click', loadAll);
  els.resetBtn?.addEventListener('click', () => {
    app.querySelectorAll('.svp-ms input[type="checkbox"]').forEach((cb) => { cb.checked = false; });
    app.querySelectorAll('.svp-ms').forEach((w) => {
      const lbl = w.querySelector('.svp-ms-trigger-text');
      const k = w.dataset.ms;
      if (lbl) lbl.textContent = k === 'platform' ? 'All Platforms' : (k === 'brand_group' ? 'All Brand Groups' : 'All Brands');
    });
    applyPreset('mtd');
    loadAll();
  });
  els.exportBtn?.addEventListener('click', exportExcel);
  els.trendMetric?.addEventListener('change', () => {
    if (state.analyticsData) renderTrendChart(state.analyticsData);
  });

  els.creatorTabToggle?.addEventListener('click', (e) => {
    const btn = e.target.closest('button[data-tab]');
    if (!btn || btn.dataset.tab === state.creatorTab) return;
    state.creatorTab = btn.dataset.tab;
    state.creatorPage = 1;
    els.creatorTabToggle.querySelectorAll('button[data-tab]').forEach((b) => {
      b.classList.toggle('active', b.dataset.tab === state.creatorTab);
    });
    loadCreators();
  });

  els.creatorSearch?.addEventListener('input', debounce((e) => {
    state.creatorSearch = e.target.value;
    state.creatorPage = 1;
    loadCreators();
  }, 300));

  els.creatorSort?.addEventListener('change', (e) => {
    state.creatorSort = e.target.value;
    state.creatorPage = 1;
    loadCreators();
  });

  els.prevPage?.addEventListener('click', () => {
    if (state.creatorPage > 1) {
      state.creatorPage -= 1;
      loadCreators();
    }
  });

  els.nextPage?.addEventListener('click', () => {
    state.creatorPage += 1;
    loadCreators();
  });

  document.addEventListener('bilangchange', () => {
    syncDimensionUI();
    if (state.analyticsData) {
      renderKpis(state.analyticsData);
      renderAnalyticsHighlights();
      renderFunnel(state.analyticsData);
      renderPlatformSpecifics(state.analyticsData);
      renderEntityBreakdown(state.analyticsData);
    }
    if (state.creatorData) {
      renderCreatorTable(state.creatorData);
    }
  });

  syncDimensionUI();
  syncActivePresetPill();
  loadAll();
}
