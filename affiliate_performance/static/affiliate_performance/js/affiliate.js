(function () {
  'use strict';

  const appEl = document.getElementById('afApp');
  if (!appEl) return;

  const API = {
    summary: appEl.dataset.apiSummary,
    brandBreakdown: appEl.dataset.apiBrandBreakdown,
    creatorOverview: appEl.dataset.apiCreatorOverview,
    creators: appEl.dataset.apiCreators,
    creatorDetail: appEl.dataset.apiCreatorDetail,
  };

  function readJsonScript(id, fallback) {
    try {
      const el = document.getElementById(id);
      return el ? JSON.parse(el.textContent || 'null') : fallback;
    } catch (e) {
      return fallback;
    }
  }

  const filterMeta = readJsonScript('afFilterMetaJson', { brands: [], platforms: ['TikTok', 'Shopee'] });
  const initSelectedBrands = readJsonScript('afSelectedBrandsJson', []);
  const initSelectedPlatforms = readJsonScript('afSelectedPlatformsJson', []);
  const initialSummary = readJsonScript('afInitialSummaryJson', null);

  const state = {
    tab: document.getElementById('afPanelCreators')?.classList.contains('active') ? 'creators' : 'summary',
    startDate: document.getElementById('afStartDate')?.value || filterMeta.default_start,
    endDate: document.getElementById('afEndDate')?.value || filterMeta.default_end,
    brands: Array.isArray(initSelectedBrands) ? [...initSelectedBrands] : [],
    platform: Array.isArray(initSelectedPlatforms) && initSelectedPlatforms.length === 1 ? initSelectedPlatforms[0] : 'all',
    drillBrand: null,

    // Summary state
    summaryData: initialSummary,
    trendOverlay: 'roi',
    brandGran: 'all',
    brandPlatMode: 'all_combined',
    brandRows: [],
    brandSortKey: 'gmv',
    brandSortDir: 'desc',
    brandSearch: '',

    // Creator Level state
    creatorLoadedKey: null,
    creatorOverview: null,
    creatorItems: [],
    creatorPagination: { page: 1, page_size: 20, total_items: 0, total_pages: 0 },
    segment: 'all_selling',
    tier: 'all',
    collab: 'all',
    fmt: 'all',
    creatorSearch: '',
    creatorSort: 'gmv',
    page: 1,
    pageSize: 20,

    // Drawer state
    drawerData: null,
  };

  const charts = {
    daily: null,
    formatDonut: null,
    quad: null,
    tier: null,
    top10: null,
    drawer: null,
  };

  // ── Formatting & Bilingual Helpers ────────────────────────────────────────
  function getLang() {
    try {
      return (window.BII18n && window.BII18n.current) || localStorage.getItem('jetcommerce-bi-lang') || 'en';
    } catch (e) {
      return 'en';
    }
  }

  function pickLang(obj, baseKey) {
    if (!obj) return '';
    const lang = getLang();
    return obj[baseKey + '_' + lang] || obj[baseKey + '_en'] || obj[baseKey + '_id'] || obj[baseKey] || '';
  }

  function esc(str) {
    return String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function fmtRp(val) {
    const n = Number(val || 0);
    const abs = Math.abs(n);
    if (abs >= 1e9) return 'Rp ' + (n / 1e9).toFixed(2) + 'B';
    if (abs >= 1e6) return 'Rp ' + (n / 1e6).toFixed(1) + 'M';
    if (abs >= 1e3) return 'Rp ' + Math.round(n / 1e3).toLocaleString('en-US') + 'K';
    return 'Rp ' + Math.round(n).toLocaleString('en-US');
  }

  function fmtRpFull(val) {
    return 'Rp ' + Math.round(Number(val || 0)).toLocaleString('en-US');
  }

  function fmtInt(val) {
    return Math.round(Number(val || 0)).toLocaleString('en-US');
  }

  function fmtCompact(val) {
    const n = Number(val || 0);
    if (n >= 1e6) return (n / 1e6).toFixed(1) + 'M';
    if (n >= 1e3) return (n / 1e3).toFixed(1) + 'K';
    return fmtInt(n);
  }

  function fmtGrowthPill(el, pct, invertGood) {
    if (!el) return;
    if (pct === null || pct === undefined || Number.isNaN(Number(pct))) {
      el.className = 'af-pill muted mono';
      el.textContent = '—';
      return;
    }
    const v = Number(pct);
    const arrow = v > 0 ? '↑ ' : (v < 0 ? '↓ ' : '');
    const isGood = invertGood ? v < 0 : v > 0;
    const isBad = invertGood ? v > 0 : v < 0;
    el.className = 'af-pill mono ' + (isGood ? 'up' : (isBad ? 'down' : 'muted'));
    el.textContent = arrow + (v > 0 ? '+' : '') + v.toFixed(1) + '%';
  }

  function themeColors() {
    const c = window.BITheme ? window.BITheme.getColors() : {};
    const dark = document.documentElement.getAttribute('data-theme') === 'dark';
    return {
      dark,
      text: c.text || (dark ? '#A1A1AA' : '#52525B'),
      muted: c.textMuted || '#71717A',
      grid: c.grid || (dark ? 'rgba(255,255,255,0.06)' : 'rgba(9,9,11,0.06)'),
      tooltipBg: c.tooltipBg || (dark ? '#18181B' : '#FFFFFF'),
      tooltipBorder: c.tooltipBorder || (dark ? '#27272A' : '#E4E4E7'),
      tooltipTitle: c.tooltipTitle || (dark ? '#A1A1AA' : '#71717A'),
      tooltipBody: c.tooltipBody || (dark ? '#FAFAFA' : '#09090B'),
      orange1: dark ? '#FF7A1A' : '#FF6B00', // Primary Signal Orange (TikTok / Series 1)
      orange2: dark ? '#9A3412' : '#FDBA74', // Secondary Orange shade (Shopee / Series 2)
      orangeDeep: '#C2410C',                 // Deep Orange (Line / Series 3)
      orangeWarm: '#FB923C',
      zinc: dark ? '#A1A1AA' : '#52525B',
      donutBorder: c.donutBorder || (dark ? '#111113' : '#FFFFFF'),
      good: c.good || (dark ? '#22C55E' : '#15803D'),
      bad: c.bad || (dark ? '#F87171' : '#DC2626'),
      warn: c.warn || (dark ? '#F59E0B' : '#B45309'),
    };
  }

  function brandIconHtml(name) {
    if (typeof window.renderBrandIcon === 'function') {
      return `<span class="brand-with-logo">${window.renderBrandIcon(name)}<span>${esc(name)}</span></span>`;
    }
    return esc(name);
  }

  function platIconHtml(name) {
    if (typeof window.renderPlatformIcon === 'function') {
      return `${window.renderPlatformIcon(name)}<span>${esc(name)}</span>`;
    }
    return esc(name);
  }

  function effectiveBrands() {
    if (state.drillBrand) return [state.drillBrand];
    return state.brands;
  }

  function buildFilterParams(extra) {
    const p = new URLSearchParams();
    p.set('start_date', state.startDate);
    p.set('end_date', state.endDate);
    effectiveBrands().forEach((b) => p.append('brand', b));
    if (state.platform && state.platform !== 'all') {
      p.set('platform', state.platform);
    }
    if (extra) {
      Object.entries(extra).forEach(([k, v]) => {
        if (v !== undefined && v !== null && v !== '') p.set(k, String(v));
      });
    }
    return p.toString();
  }

  function filterFingerprint() {
    return [state.startDate, state.endDate, effectiveBrands().join(','), state.platform].join('|');
  }

  function destroyChart(key) {
    if (charts[key]) {
      try { charts[key].destroy(); } catch (e) {}
      charts[key] = null;
    }
  }

  // ── Filter Controls & Brand Multi-Select ──────────────────────────────────
  function renderBrandDropdown() {
    const list = document.getElementById('afBrandOptions');
    if (!list) return;
    const q = (document.getElementById('afBrandSearch')?.value || '').trim().toLowerCase();
    const all = filterMeta.brands || [];
    const filtered = q ? all.filter((b) => b.toLowerCase().includes(q)) : all;
    list.innerHTML = filtered.length
      ? filtered
          .map((b) => {
            const checked = state.brands.includes(b) ? 'checked' : '';
            return `<label class="af-dd-opt"><input type="checkbox" value="${esc(b)}" ${checked}><span>${esc(b)}</span></label>`;
          })
          .join('')
      : '<div style="padding:10px;text-align:center;font-size:.75rem;color:var(--muted-foreground);">No brands matched</div>';

    list.querySelectorAll('input[type="checkbox"]').forEach((cb) => {
      cb.addEventListener('change', () => {
        const val = cb.value;
        if (cb.checked) {
          if (!state.brands.includes(val)) state.brands.push(val);
        } else {
          state.brands = state.brands.filter((x) => x !== val);
        }
        updateBrandTriggerLabel();
      });
    });
    updateBrandTriggerLabel();
  }

  function updateBrandTriggerLabel() {
    const lbl = document.getElementById('afBrandDdLabel');
    const badge = document.getElementById('afBrandDdBadge');
    if (!lbl || !badge) return;
    if (state.brands.length === 0) {
      lbl.textContent = getLang() === 'id' ? 'Semua brand' : 'All brands';
      badge.classList.add('d-none');
    } else if (state.brands.length === 1) {
      lbl.textContent = state.brands[0];
      badge.classList.add('d-none');
    } else {
      lbl.textContent = getLang() === 'id' ? 'Brand dipilih' : 'Brands';
      badge.textContent = String(state.brands.length);
      badge.classList.remove('d-none');
    }
  }

  function syncPlatformButtons() {
    document.querySelectorAll('#afPlatformSegment .af-segment-btn').forEach((btn) => {
      btn.classList.toggle('active', btn.dataset.platform === state.platform);
    });
  }

  function syncDrillBanner() {
    const banner = document.getElementById('afDrillBanner');
    const nameEl = document.getElementById('afDrillBrandName');
    if (!banner || !nameEl) return;
    if (state.drillBrand) {
      nameEl.textContent = state.drillBrand;
      banner.classList.add('active');
    } else {
      banner.classList.remove('active');
    }
  }

  function applyPreset(preset) {
    const maxD = new Date((filterMeta.max_date || state.endDate) + 'T00:00:00');
    const minD = new Date((filterMeta.min_date || '2026-01-01') + 'T00:00:00');
    let s = new Date(maxD);
    let e = new Date(maxD);

    if (preset === '7d') {
      s.setDate(e.getDate() - 6);
    } else if (preset === '14d') {
      s.setDate(e.getDate() - 13);
    } else if (preset === '30d') {
      s.setDate(e.getDate() - 29);
    } else if (preset === 'mtd') {
      s = new Date(e.getFullYear(), e.getMonth(), 1);
    } else if (preset === 'last_month') {
      s = new Date(e.getFullYear(), e.getMonth() - 1, 1);
      e = new Date(e.getFullYear(), e.getMonth(), 0);
    }
    if (s < minD) s = new Date(minD);
    const fmtIso = (d) => {
      const y = d.getFullYear();
      const m = String(d.getMonth() + 1).padStart(2, '0');
      const day = String(d.getDate()).padStart(2, '0');
      return `${y}-${m}-${day}`;
    };
    state.startDate = fmtIso(s);
    state.endDate = fmtIso(e);
    document.getElementById('afStartDate').value = state.startDate;
    document.getElementById('afEndDate').value = state.endDate;
    document.querySelectorAll('#afPresets .af-segment-btn').forEach((b) => {
      b.classList.toggle('active', b.dataset.preset === preset);
    });
  }

  // ── TAB 1: SUMMARY RENDERERS ──────────────────────────────────────────────
  function renderSummary(data) {
    if (!data) return;
    state.summaryData = data;
    const kpi = data.kpi || {};
    const meta = data.meta || {};

    // Header meta
    document.getElementById('afPeriodMeta').textContent = `${meta.start_date || '—'} → ${meta.end_date || '—'} (${meta.period_days || 0}d)`;
    document.getElementById('afPortfolioMeta').textContent = `${meta.active_brands_count || 0}/${meta.portfolio_brands_count || 0} active brands`;
    document.getElementById('afPriorMeta').textContent = `${meta.prior_start_date || '—'} → ${meta.prior_end_date || '—'}`;

    // KPI Cell 1: GMV + Split Bar
    document.getElementById('kpiTotalGmv').textContent = fmtRp(kpi.total_gmv);
    document.getElementById('kpiPriorGmv').textContent = `vs ${fmtRp(kpi.prior_gmv)} prior period`;
    fmtGrowthPill(document.getElementById('kpiGmvGrowth'), kpi.gmv_growth_pct);
    document.getElementById('kpiSplitTiktokBar').style.width = `${kpi.tiktok_share_pct || 0}%`;
    document.getElementById('kpiSplitShopeeBar').style.width = `${kpi.shopee_share_pct || 0}%`;
    document.getElementById('kpiSplitTiktokTxt').textContent = `${(kpi.tiktok_share_pct || 0).toFixed(1)}%`;
    document.getElementById('kpiSplitShopeeTxt').textContent = `${(kpi.shopee_share_pct || 0).toFixed(1)}%`;

    // KPI Cell 2: Commissions & CPS
    document.getElementById('kpiCommissions').textContent = fmtRp(kpi.commissions);
    document.getElementById('kpiPriorComm').textContent = `vs ${fmtRp(kpi.prior_commissions)} prior period`;
    fmtGrowthPill(document.getElementById('kpiCommGrowth'), kpi.commissions_growth_pct, true);
    document.getElementById('kpiCpsPct').textContent = `${(kpi.cps_pct || 0).toFixed(2)}%`;

    // KPI Cell 3: ROI
    document.getElementById('kpiRoiVal').textContent = `${(kpi.roi || 0).toFixed(1)}x`;
    document.getElementById('kpiPriorRoi').textContent = `Prior: ${(kpi.prior_roi || 0).toFixed(1)}x ROI (CPS ${(kpi.prior_cps_pct || 0).toFixed(2)}%)`;
    const rv = kpi.roi_verdict || {};
    const rvEl = document.getElementById('kpiRoiVerdict');
    rvEl.className = `af-pill ${rv.tone || 'muted'}`;
    rvEl.textContent = pickLang(rv, 'label') || '—';
    fmtGrowthPill(document.getElementById('kpiRoiGrowth'), kpi.roi_growth_pct);

    // KPI Cell 4: Orders & Basket
    document.getElementById('kpiOrdersVal').textContent = fmtInt(kpi.orders);
    document.getElementById('kpiItemsBuyers').textContent = `${fmtInt(kpi.items_sold)} items sold · ${fmtInt(kpi.total_buyers)} buyers`;
    fmtGrowthPill(document.getElementById('kpiOrdersGrowth'), kpi.orders_growth_pct);
    document.getElementById('kpiAovUpt').textContent = `${fmtRp(kpi.aov)} · ${(kpi.upt || 0).toFixed(2)} UPT`;

    // KPI Cell 5: Selling Affiliates
    document.getElementById('kpiSellingAff').textContent = fmtInt(kpi.selling_affiliates);
    document.getElementById('kpiGmvPerAff').textContent = `Avg ${fmtRp(kpi.gmv_per_affiliate)} / selling affiliate`;
    fmtGrowthPill(document.getElementById('kpiSellingGrowth'), kpi.selling_growth_pct);
    document.getElementById('kpiPlatformSellers').textContent = `${fmtInt(kpi.tiktok_selling)} TT · ${fmtInt(kpi.shopee_selling)} SH`;

    // KPI Cell 6: Net Quality & Shopee Acquisition
    document.getElementById('kpiNetGmv').textContent = fmtRp(kpi.net_gmv);
    const refPct = Number(kpi.refund_rate_pct || 0);
    const refEl = document.getElementById('kpiRefundBadge');
    refEl.className = 'af-pill mono ' + (refPct >= 15 ? 'bad' : (refPct >= 10 ? 'warn' : 'good'));
    refEl.textContent = `TT Refund ${refPct.toFixed(1)}%`;
    document.getElementById('kpiRefundSub').textContent = `TikTok refunded: ${fmtRp(kpi.refunded_gmv)}`;
    document.getElementById('kpiNewBuyerFoot').textContent = `${(kpi.new_buyer_rate_pct || 0).toFixed(1)}% (${fmtInt(kpi.new_buyers)})`;

    renderVerdicts(data.verdicts || []);
    renderDailyChart(data.daily_trend || []);
    renderPlatformEconomics(data.platform_split || []);
    renderTikTokMechanics(data.tiktok_mechanics || {});
    renderShopeeMechanics(data.shopee_mechanics || {});
    renderQuadrant(data.brands || [], data.quadrant || {});
  }

  function gcardWaveSvg(idx) {
    const off = (idx % 4) * 14;
    return `
      <svg class="jc-gcard-wave" viewBox="0 0 320 180" preserveAspectRatio="none" aria-hidden="true">
        <path d="M-20,${120 - off} C60,${40 + off} 160,${150 - off} 340,${30 + off}" fill="none" stroke="#FFFFFF" stroke-width="1.5"/>
        <path d="M-20,${155 - off} C90,${75 + off} 190,${175 - off} 340,${68 + off}" fill="none" stroke="#FFFFFF" stroke-width="1.2"/>
        <path d="M-20,${60 + off} C110,${-10 + off} 210,${95 - off} 340,${12 + off}" fill="none" stroke="#FFFFFF" stroke-width="1"/>
      </svg>`;
  }

  const GCARD_SLASH_SVG = `
    <div class="jc-gcard-slash" aria-hidden="true">
      <svg viewBox="0 0 400 34" preserveAspectRatio="none">
        <polygon class="jc-gcard-slash-ribbon" points="0,17 400,2 400,14 0,32"></polygon>
        <polygon class="jc-gcard-slash-surface" points="0,32 400,14 400,34 0,34"></polygon>
      </svg>
    </div>`;

  function brandAvatarHtml(brandName) {
    if (!brandName) return '';
    if (typeof window.getBrandLogoUrl === 'function') {
      const url = window.getBrandLogoUrl(brandName);
      if (url) {
        return `<span class="jc-gcard-avatar"><img src="${esc(url)}" alt="${esc(brandName)}"></span>`;
      }
    }
    return `<span class="jc-gcard-avatar">${esc(brandName.slice(0, 2).toUpperCase())}</span>`;
  }

  function jumpToCreatorSegment(segKey, tierKey) {
    state.segment = segKey || 'all_selling';
    if (tierKey) {
      state.tier = tierKey;
      const tierEl = document.getElementById('afFilterTier');
      if (tierEl) tierEl.value = tierKey;
    }
    state.page = 1;
    document.querySelectorAll('#afSegmentChips .af-seg-chip').forEach((c) => {
      c.classList.toggle('active', c.dataset.seg === state.segment);
    });
    if (state.tab !== 'creators') {
      switchTab('creators');
    } else {
      loadCreatorList(true);
    }
    setTimeout(() => {
      document.getElementById('afSegmentChips')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }, 150);
  }

  function renderVerdicts(cards) {
    const grid = document.getElementById('afVerdictGrid');
    if (!grid) return;
    if (!cards.length) {
      grid.innerHTML = '<div class="af-empty-state">No automated diagnostics available.</div>';
      return;
    }
    const mitLabel = getLang() === 'id' ? 'Mitigasi' : 'Mitigation';
    grid.innerHTML = cards
      .map((c, idx) => {
        const cat = pickLang(c, 'category') || 'Insight';
        const highlight = c.highlight || pickLang(c, 'title');
        const sub = pickLang(c, 'subtitle') || pickLang(c, 'title');
        const body = pickLang(c, 'verdict');
        const mit = pickLang(c, 'mitigation');
        const ctaLbl = pickLang(c, 'cta_label') || (getLang() === 'id' ? 'Lihat Detail' : 'Explore');
        const toneCls = c.card_tone && c.card_tone !== 'default' ? ` tone-${esc(c.card_tone)}` : '';
        const avatar = c.target_brand ? brandAvatarHtml(c.target_brand) : '';

        return `
          <article class="jc-gcard${toneCls}">
            <div class="jc-gcard-hero">
              ${gcardWaveSvg(idx)}
              <div class="jc-gcard-top-row">
                <span class="jc-gcard-badge">${esc(cat)}</span>
                ${avatar}
              </div>
              <div class="jc-gcard-val">${esc(highlight)}</div>
              <div class="jc-gcard-sub">${esc(sub)}</div>
              ${GCARD_SLASH_SVG}
            </div>
            <div class="jc-gcard-body">
              <p class="jc-gcard-desc">${esc(body)}</p>
              <div class="af-gcard-mitigation">
                <span class="af-gcard-mitigation-lbl">${mitLabel}</span>
                ${esc(mit)}
              </div>
              <div class="jc-gcard-foot align-end">
                <button type="button" class="jc-gcard-cta"
                        data-af-cta-action="${esc(c.cta_action || '')}"
                        data-af-cta-target="${esc(c.cta_target || '')}">
                  <span>${esc(ctaLbl)}</span>
                  <i class="bi bi-arrow-right"></i>
                </button>
              </div>
            </div>
          </article>
        `;
      })
      .join('');

    grid.querySelectorAll('[data-af-cta-action]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const action = btn.dataset.afCtaAction;
        const target = btn.dataset.afCtaTarget;
        if (action === 'drill_brand' && target) {
          drillIntoBrand(target);
        } else if (action === 'jump_segment' && target) {
          jumpToCreatorSegment(target);
        } else if (action === 'scroll' && target) {
          document.querySelector(target)?.scrollIntoView({ behavior: 'smooth', block: 'center' });
        } else if (action === 'reset') {
          document.getElementById('afBtnReset')?.click();
        }
      });
    });
  }

  function renderDailyChart(series) {
    const canvas = document.getElementById('afDailyChart');
    if (!canvas || typeof Chart === 'undefined') return;
    destroyChart('daily');
    const tc = themeColors();
    const overlayKey = state.trendOverlay;

    const overlayMeta = {
      roi: { label: 'ROI (x)', fmt: (v) => v.toFixed(1) + 'x' },
      cps_pct: { label: 'Effective CPS (%)', fmt: (v) => v.toFixed(2) + '%' },
      orders: { label: 'Orders', fmt: (v) => fmtInt(v) },
      selling_affiliates: { label: 'Daily Selling Affiliates', fmt: (v) => fmtInt(v) },
    }[overlayKey] || { label: 'ROI (x)', fmt: (v) => v.toFixed(1) + 'x' };

    charts.daily = new Chart(canvas.getContext('2d'), {
      type: 'bar',
      data: {
        labels: series.map((d) => d.label),
        datasets: [
          {
            label: 'TikTok GMV',
            data: series.map((d) => d.tiktok_gmv),
            backgroundColor: tc.orange1,
            borderRadius: 4,
            stack: 'gmv',
            yAxisID: 'y',
            order: 2,
          },
          {
            label: 'Shopee GMV',
            data: series.map((d) => d.shopee_gmv),
            backgroundColor: tc.orange2,
            borderRadius: 4,
            stack: 'gmv',
            yAxisID: 'y',
            order: 2,
          },
          {
            type: 'line',
            label: overlayMeta.label,
            data: series.map((d) => d[overlayKey] || 0),
            borderColor: tc.orangeDeep,
            backgroundColor: tc.orangeDeep,
            borderWidth: 2,
            pointRadius: series.length > 25 ? 2 : 3,
            pointHoverRadius: 5,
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
          legend: {
            position: 'bottom',
            labels: { boxWidth: 10, boxHeight: 10, usePointStyle: true, color: tc.text, font: { size: 11 } },
          },
          tooltip: {
            backgroundColor: tc.tooltipBg,
            borderColor: tc.tooltipBorder,
            borderWidth: 1,
            titleColor: tc.tooltipTitle,
            bodyColor: tc.tooltipBody,
            callbacks: {
              label: (ctx) => {
                const v = ctx.parsed.y || 0;
                if (ctx.dataset.yAxisID === 'y1') return ` ${ctx.dataset.label}: ${overlayMeta.fmt(v)}`;
                return ` ${ctx.dataset.label}: ${fmtRp(v)}`;
              },
            },
          },
        },
        scales: {
          x: {
            stacked: true,
            grid: { display: false },
            ticks: { color: tc.muted, font: { size: 11 }, maxRotation: 0, autoSkip: true },
          },
          y: {
            stacked: true,
            position: 'left',
            grid: { color: tc.grid },
            ticks: { color: tc.muted, font: { size: 11 }, callback: (v) => fmtRp(v) },
          },
          y1: {
            position: 'right',
            grid: { drawOnChartArea: false },
            ticks: { color: tc.muted, font: { size: 11 }, callback: (v) => overlayMeta.fmt(Number(v)) },
          },
        },
      },
    });
  }

  function renderPlatformEconomics(rows) {
    const wrap = document.getElementById('afPlatformCards');
    if (!wrap) return;
    if (!rows.length) {
      wrap.innerHTML = '<div class="af-empty-state">No platform data.</div>';
      return;
    }
    wrap.innerHTML = rows
      .map((p) => {
        const roiTone = p.roi >= 20 ? 'good' : (p.roi >= 12 ? 'info' : 'warn');
        const subNote =
          p.platform === 'TikTok'
            ? `Universe ${fmtInt(p.affiliate_universe)} · Active ${p.active_rate_pct.toFixed(1)}%`
            : `${fmtInt(p.selling_affiliates)} selling affiliates · ${fmtRp(p.gmv_per_affiliate)}/aff`;
        return `
          <div class="af-plat-row">
            <div class="af-plat-head">
              <span class="af-plat-name">${platIconHtml(p.platform)}</span>
              <div style="display:flex;align-items:center;gap:6px;">
                <span class="af-pill orange mono">${p.gmv_share_pct.toFixed(1)}% GMV</span>
                <span class="af-pill ${roiTone} mono">${p.roi.toFixed(1)}x ROI</span>
              </div>
            </div>
            <div style="display:flex;align-items:baseline;justify-content:space-between;gap:8px;">
              <strong class="mono" style="font-size:1.1rem;">${fmtRp(p.gmv)}</strong>
              <span style="font-size:.72rem;color:var(--muted-foreground);">${esc(subNote)}</span>
            </div>
            <div class="af-plat-metrics">
              <div><span>Commissions</span><strong class="mono">${fmtRp(p.commissions)}</strong></div>
              <div><span>Effective CPS</span><strong class="mono">${p.cps_pct.toFixed(2)}%</strong></div>
              <div><span>Orders · AOV</span><strong class="mono">${fmtInt(p.orders)} · ${fmtRp(p.aov)}</strong></div>
            </div>
          </div>
        `;
      })
      .join('');
  }

  function renderTikTokMechanics(tt) {
    const box = document.getElementById('afTikTokContent');
    const badge = document.getElementById('afTtActiveBadge');
    if (!box) return;
    if (!tt || !tt.has_data) {
      destroyChart('formatDonut');
      if (badge) badge.textContent = 'No TikTok Data';
      box.innerHTML = '<div class="af-empty-state">No TikTok affiliate data for current filters.</div>';
      return;
    }

    if (badge) badge.textContent = `Active ${tt.active_rate_pct.toFixed(1)}% (${fmtInt(tt.selling_affiliates)}/${fmtCompact(tt.affiliate_universe)})`;

    // Ensure canvas exists if previously replaced by empty state
    if (!document.getElementById('afFormatDonut')) {
      box.innerHTML = `
        <div style="display:grid;grid-template-columns:150px minmax(0,1fr);gap:14px;align-items:center;">
          <div style="height:145px;position:relative;"><canvas id="afFormatDonut"></canvas></div>
          <div id="afFormatBreakdown" style="display:flex;flex-direction:column;gap:8px;"></div>
        </div>
        <div style="margin-top:14px;padding-top:12px;border-top:1px solid var(--border);">
          <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:6px;font-size:.76rem;font-weight:600;">
            <span>Open Collab vs Target Collab</span>
            <span class="mono" style="color:var(--muted-foreground);" id="afCollabShareLabel">—</span>
          </div>
          <div class="af-split-track">
            <div class="af-split-seg-1" id="afOpenBar" style="width:50%;"></div>
            <div class="af-split-seg-2" id="afTargetBar" style="width:50%;"></div>
          </div>
          <div class="af-stat-grid" style="margin-top:10px;" id="afCollabStats"></div>
        </div>
        <div class="af-stat-grid-4" style="margin-top:12px;" id="afTtBottomStrip"></div>
      `;
    }

    const tc = themeColors();
    destroyChart('formatDonut');
    charts.formatDonut = new Chart(document.getElementById('afFormatDonut').getContext('2d'), {
      type: 'doughnut',
      data: {
        labels: ['Video', 'Live', 'Showcase / Other'],
        datasets: [
          {
            data: [tt.video_gmv, tt.live_gmv, tt.other_gmv],
            backgroundColor: [tc.orange1, tc.orangeDeep, tc.orange2],
            borderColor: tc.donutBorder,
            borderWidth: 2,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: '66%',
        plugins: {
          legend: { display: false },
          tooltip: {
            backgroundColor: tc.tooltipBg,
            borderColor: tc.tooltipBorder,
            borderWidth: 1,
            titleColor: tc.tooltipTitle,
            bodyColor: tc.tooltipBody,
            callbacks: { label: (ctx) => ` ${ctx.label}: ${fmtRp(ctx.parsed)}` },
          },
        },
      },
    });

    document.getElementById('afFormatBreakdown').innerHTML = [
      { dot: 'af-dot-1', name: 'Video GMV', gmv: tt.video_gmv, pct: tt.video_share_pct, meta: `${fmtInt(tt.videos)} videos · ${fmtRp(tt.gmv_per_video)}/vid` },
      { dot: 'af-dot-3', name: 'Live GMV', gmv: tt.live_gmv, pct: tt.live_share_pct, meta: `${fmtInt(tt.livestreams)} lives · ${fmtRp(tt.gmv_per_live)}/live` },
      { dot: 'af-dot-2', name: 'Showcase / Other', gmv: tt.other_gmv, pct: tt.other_share_pct, meta: `${fmtInt(tt.product_showcase)} showcases` },
    ]
      .map(
        (f) => `
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;font-size:.76rem;">
          <div style="min-width:0;">
            <span class="af-dot ${f.dot}"></span><strong>${f.name}</strong>
            <div style="font-size:.7rem;color:var(--muted-foreground);padding-left:12px;">${f.meta}</div>
          </div>
          <div style="text-align:right;white-space:nowrap;">
            <strong class="mono">${fmtRp(f.gmv)}</strong>
            <div class="mono" style="font-size:.7rem;color:var(--muted-foreground);">${f.pct.toFixed(1)}%</div>
          </div>
        </div>`
      )
      .join('');

    document.getElementById('afCollabShareLabel').textContent = `Open ${tt.open_share_pct.toFixed(1)}% · Target ${tt.target_share_pct.toFixed(1)}%`;
    document.getElementById('afOpenBar').style.width = `${tt.open_share_pct}%`;
    document.getElementById('afTargetBar').style.width = `${tt.target_share_pct}%`;

    document.getElementById('afCollabStats').innerHTML = `
      <div class="af-stat-tile">
        <div class="af-stat-label"><span class="af-dot af-dot-1"></span>Open Collab</div>
        <div class="af-stat-val mono">${fmtRp(tt.open_gmv)}</div>
        <div class="af-stat-sub mono">ROI ${tt.open_roi.toFixed(1)}x · CPS ${tt.open_cps_pct.toFixed(2)}%</div>
      </div>
      <div class="af-stat-tile">
        <div class="af-stat-label"><span class="af-dot af-dot-2"></span>Target Collab</div>
        <div class="af-stat-val mono">${fmtRp(tt.target_gmv)}</div>
        <div class="af-stat-sub mono">ROI ${tt.target_roi.toFixed(1)}x · CPS ${tt.target_cps_pct.toFixed(2)}%</div>
      </div>
    `;

    document.getElementById('afTtBottomStrip').innerHTML = `
      <div class="af-stat-tile">
        <div class="af-stat-label">Impressions</div>
        <div class="af-stat-val mono">${fmtCompact(tt.product_impressions)}</div>
        <div class="af-stat-sub">Product reach</div>
      </div>
      <div class="af-stat-tile">
        <div class="af-stat-label">Weighted CTR</div>
        <div class="af-stat-val mono">${tt.ctr_pct.toFixed(2)}%</div>
        <div class="af-stat-sub">Impression → Click</div>
      </div>
      <div class="af-stat-tile">
        <div class="af-stat-label">Products Sold</div>
        <div class="af-stat-val mono">${fmtInt(tt.products_sold)}</div>
        <div class="af-stat-sub">Distinct SKU events</div>
      </div>
      <div class="af-stat-tile">
        <div class="af-stat-label">Refund Rate</div>
        <div class="af-stat-val mono" style="color:${tt.refund_rate_pct >= 15 ? 'var(--destructive)' : 'var(--foreground)'};">${tt.refund_rate_pct.toFixed(1)}%</div>
        <div class="af-stat-sub mono">${fmtRp(tt.refunded_gmv)}</div>
      </div>
    `;
  }

  function renderShopeeMechanics(sh) {
    const box = document.getElementById('afShopeeContent');
    const badge = document.getElementById('afShNewBuyerBadge');
    if (!box) return;
    if (!sh || !sh.has_data) {
      if (badge) badge.textContent = 'No Shopee Data';
      box.innerHTML = '<div class="af-empty-state">No Shopee affiliate data for current filters.</div>';
      return;
    }

    if (badge) badge.textContent = `New Buyer ${sh.new_buyer_rate_pct.toFixed(1)}%`;

    if (!document.getElementById('afShopeeFunnel')) {
      box.innerHTML = `
        <div>
          <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:6px;font-size:.76rem;font-weight:600;">
            <span>Buyer Acquisition Mix (New vs Returning)</span>
            <span class="mono" style="color:var(--muted-foreground);" id="afShBuyerMixLabel">—</span>
          </div>
          <div class="af-split-track">
            <div class="af-split-seg-1" id="afShNewBar" style="width:50%;"></div>
            <div class="af-split-seg-2" id="afShRetBar" style="width:50%;"></div>
          </div>
          <div class="af-split-legend">
            <span><span class="af-dot af-dot-1"></span>New Buyers <strong class="mono" id="afShNewTxt">0</strong></span>
            <span><span class="af-dot af-dot-2"></span>Returning Buyers <strong class="mono" id="afShRetTxt">0</strong></span>
          </div>
        </div>
        <div style="margin-top:14px;padding-top:12px;border-top:1px solid var(--border);">
          <div style="font-size:.76rem;font-weight:600;margin-bottom:10px;">Click-to-Order Funnel</div>
          <div class="af-funnel-list" id="afShopeeFunnel"></div>
        </div>
        <div class="af-stat-grid-3" style="margin-top:14px;" id="afShBottomStrip"></div>
      `;
    }

    const retPct = Math.max(0, 100 - sh.new_buyer_rate_pct);
    document.getElementById('afShBuyerMixLabel').textContent = `New ${sh.new_buyer_rate_pct.toFixed(1)}% · Returning ${retPct.toFixed(1)}%`;
    document.getElementById('afShNewBar').style.width = `${sh.new_buyer_rate_pct}%`;
    document.getElementById('afShRetBar').style.width = `${retPct}%`;
    document.getElementById('afShNewTxt').textContent = fmtInt(sh.new_buyers);
    document.getElementById('afShRetTxt').textContent = fmtInt(sh.returning_buyers);

    const maxF = Math.max(sh.clicks || 0, sh.orders || 0, sh.items_sold || 0, 1);
    const funnelRows = [
      { label: 'Affiliate Clicks', val: sh.clicks, pct: 100, note: 'Traffic entry' },
      { label: 'Total Buyers', val: sh.total_buyers, pct: sh.clicks > 0 ? Math.min(100, (sh.total_buyers / sh.clicks) * 100 * 3) : 60, note: `${sh.orders_per_buyer.toFixed(2)} orders/buyer` },
      { label: 'Affiliate Orders', val: sh.orders, pct: sh.clicks > 0 ? Math.min(100, Math.max(8, (sh.orders / maxF) * 100)) : 45, note: `CVR ${sh.click_to_order_cvr_pct.toFixed(2)}%` },
      { label: 'Items Sold', val: sh.items_sold, pct: sh.clicks > 0 ? Math.min(100, Math.max(8, (sh.items_sold / maxF) * 100)) : 50, note: `${sh.upt.toFixed(2)} UPT` },
    ];
    document.getElementById('afShopeeFunnel').innerHTML = funnelRows
      .map(
        (r) => `
        <div class="af-funnel-item">
          <div class="af-funnel-top">
            <span><strong>${r.label}</strong></span>
            <span class="mono">${fmtInt(r.val)} <span style="color:var(--muted-foreground);">(${r.note})</span></span>
          </div>
          <div class="af-funnel-bar-bg"><div class="af-funnel-bar-fill" style="width:${r.pct.toFixed(1)}%;"></div></div>
        </div>`
      )
      .join('');

    document.getElementById('afShBottomStrip').innerHTML = `
      <div class="af-stat-tile">
        <div class="af-stat-label">Revenue / Click</div>
        <div class="af-stat-val mono">${fmtRp(sh.revenue_per_click)}</div>
        <div class="af-stat-sub">GMV ÷ Clicks</div>
      </div>
      <div class="af-stat-tile">
        <div class="af-stat-label">Click → Order CVR</div>
        <div class="af-stat-val mono">${sh.click_to_order_cvr_pct.toFixed(2)}%</div>
        <div class="af-stat-sub">${fmtInt(sh.clicks)} clicks</div>
      </div>
      <div class="af-stat-tile">
        <div class="af-stat-label">Shopee ROI / CPS</div>
        <div class="af-stat-val mono">${sh.roi.toFixed(1)}x</div>
        <div class="af-stat-sub mono">CPS ${sh.cps_pct.toFixed(2)}%</div>
      </div>
    `;
  }

  function renderQuadrant(brands, qMeta) {
    const canvas = document.getElementById('afQuadChart');
    const playEl = document.getElementById('afQuadPlaybook');
    if (!canvas || typeof Chart === 'undefined') return;
    destroyChart('quad');

    const tc = themeColors();
    const active = brands.filter((b) => (b.gmv || 0) > 0 && (b.roi || 0) > 0);
    const medGmv = Number(qMeta.median_gmv || 0);
    const medRoi = Number(qMeta.median_roi || 0);

    document.getElementById('afQuadSub').textContent = `Median GMV ${fmtRp(medGmv)} · Median ROI ${medRoi.toFixed(1)}x · Bubble size = Selling Affiliates`;

    const maxAff = Math.max(...active.map((b) => b.selling_affiliates || 1), 1);
    const qColors = {
      star: tc.orange1,
      efficient_gem: tc.orangeWarm,
      high_cost: tc.orangeDeep,
      needs_activation: tc.zinc,
    };
    const qLabels = {
      star: 'Scale Stars',
      efficient_gem: 'Efficient Gems',
      high_cost: 'High-Cost Volume',
      needs_activation: 'Needs Activation',
    };

    const datasets = Object.keys(qLabels).map((qk) => ({
      label: qLabels[qk],
      data: active
        .filter((b) => b.quadrant === qk)
        .map((b) => ({
          x: b.gmv,
          y: b.roi,
          r: Math.max(6, Math.min(20, 6 + Math.sqrt((b.selling_affiliates || 1) / maxAff) * 14)),
          brand: b.brand,
          cps: b.cps_pct,
          sellers: b.selling_affiliates,
        })),
      backgroundColor: qColors[qk] + 'CC',
      borderColor: qColors[qk],
      borderWidth: 1.5,
    }));

    const medianLinePlugin = {
      id: 'afMedianLines',
      afterDraw(chart) {
        if (!active.length) return;
        const { ctx, chartArea, scales } = chart;
        if (!chartArea || !scales.x || !scales.y) return;
        ctx.save();
        ctx.setLineDash([4, 4]);
        ctx.strokeStyle = tc.muted;
        ctx.lineWidth = 1;
        const xPos = scales.x.getPixelForValue(medGmv);
        const yPos = scales.y.getPixelForValue(medRoi);
        if (xPos >= chartArea.left && xPos <= chartArea.right) {
          ctx.beginPath();
          ctx.moveTo(xPos, chartArea.top);
          ctx.lineTo(xPos, chartArea.bottom);
          ctx.stroke();
        }
        if (yPos >= chartArea.top && yPos <= chartArea.bottom) {
          ctx.beginPath();
          ctx.moveTo(chartArea.left, yPos);
          ctx.lineTo(chartArea.right, yPos);
          ctx.stroke();
        }
        ctx.restore();
      },
    };

    charts.quad = new Chart(canvas.getContext('2d'), {
      type: 'bubble',
      data: { datasets },
      plugins: [medianLinePlugin],
      options: {
        responsive: true,
        maintainAspectRatio: false,
        onClick: (evt, elems) => {
          if (elems.length) {
            const pt = datasets[elems[0].datasetIndex].data[elems[0].index];
            if (pt && pt.brand) drillIntoBrand(pt.brand);
          }
        },
        plugins: {
          legend: {
            position: 'bottom',
            labels: { boxWidth: 10, usePointStyle: true, color: tc.text, font: { size: 11 } },
          },
          tooltip: {
            backgroundColor: tc.tooltipBg,
            borderColor: tc.tooltipBorder,
            borderWidth: 1,
            titleColor: tc.tooltipTitle,
            bodyColor: tc.tooltipBody,
            callbacks: {
              title: (items) => items[0]?.raw?.brand || '',
              label: (ctx) => {
                const raw = ctx.raw || {};
                return [
                  ` GMV: ${fmtRp(raw.x)}`,
                  ` ROI: ${Number(raw.y || 0).toFixed(1)}x (CPS ${Number(raw.cps || 0).toFixed(2)}%)`,
                  ` Selling Affiliates: ${fmtInt(raw.sellers)}`,
                ];
              },
            },
          },
        },
        scales: {
          x: {
            title: { display: true, text: 'Affiliate GMV (Rp)', color: tc.muted, font: { size: 11 } },
            grid: { color: tc.grid },
            ticks: { color: tc.muted, font: { size: 11 }, callback: (v) => fmtRp(v) },
          },
          y: {
            title: { display: true, text: 'Commission ROI (x)', color: tc.muted, font: { size: 11 } },
            grid: { color: tc.grid },
            ticks: { color: tc.muted, font: { size: 11 }, callback: (v) => Number(v).toFixed(0) + 'x' },
          },
        },
      },
    });

    if (playEl) {
      const notes = qMeta.quadrant_notes || {};
      const counts = qMeta.counts || {};
      const order = [
        { key: 'star', tone: 'good' },
        { key: 'efficient_gem', tone: 'orange' },
        { key: 'high_cost', tone: 'warn' },
        { key: 'needs_activation', tone: 'muted' },
      ];
      playEl.innerHTML = order
        .map(({ key, tone }) => {
          const n = notes[key] || {};
          return `
            <div class="af-quad-item">
              <div class="af-quad-item-head">
                <span class="af-quad-item-title">${esc(pickLang(n, 'title') || qLabels[key])}</span>
                <span class="af-pill ${tone} mono">${counts[key] || 0} brands</span>
              </div>
              <div class="af-quad-item-desc"><strong>${esc(pickLang(n, 'desc'))}:</strong> ${esc(pickLang(n, 'mitigation'))}</div>
            </div>`;
        })
        .join('');
    }
  }

  // ── Brand Breakdown Table ─────────────────────────────────────────────────
  async function loadBrandBreakdown() {
    const tbody = document.getElementById('afBrandTableBody');
    if (tbody) tbody.innerHTML = '<tr><td colspan="16" class="af-empty-state">Loading brand breakdown…</td></tr>';
    try {
      const qs = buildFilterParams({ granularity: state.brandGran, platform_mode: state.brandPlatMode });
      const res = await fetch(`${API.brandBreakdown}?${qs}`);
      const data = await res.json();
      state.brandRows = data.rows || [];
      renderBrandTable();
    } catch (err) {
      console.error('Brand breakdown error:', err);
      if (tbody) tbody.innerHTML = '<tr><td colspan="16" class="af-empty-state">Failed to load brand data.</td></tr>';
    }
  }

  function renderBrandTable() {
    const tbody = document.getElementById('afBrandTableBody');
    const periodCol = document.getElementById('afBrandColPeriod');
    if (!tbody) return;

    const showPeriod = state.brandGran !== 'all';
    if (periodCol) periodCol.classList.toggle('d-none', !showPeriod);

    const q = state.brandSearch.trim().toLowerCase();
    let rows = q
      ? state.brandRows.filter((r) => (r.brand || '').toLowerCase().includes(q) || (r.platform_str || '').toLowerCase().includes(q))
      : [...state.brandRows];

    const key = state.brandSortKey;
    const mul = state.brandSortDir === 'asc' ? 1 : -1;
    rows.sort((a, b) => ((Number(a[key] || 0) - Number(b[key] || 0)) * mul));

    if (!rows.length) {
      tbody.innerHTML = '<tr><td colspan="16" class="af-empty-state">No brand rows matched current filters.</td></tr>';
      return;
    }

    tbody.innerHTML = rows
      .map((r, idx) => {
        const hasTT = (r.platforms || []).includes('TikTok') || r.tt_gmv > 0;
        const hasSH = (r.platforms || []).includes('Shopee') || r.sh_gmv > 0;
        const refCell = hasTT ? `<span class="${r.refund_rate_pct >= 15 ? 'af-pill bad mono' : 'mono'}">${r.refund_rate_pct.toFixed(1)}%</span>` : '—';
        const nbCell = hasSH ? `<span class="mono">${r.new_buyer_rate_pct.toFixed(1)}%</span>` : '—';
        const qLabel = pickLang(r, 'verdict_label');
        return `
          <tr class="clickable" data-brand="${esc(r.brand)}">
            <td class="mono" style="color:var(--muted-foreground);">${idx + 1}</td>
            ${showPeriod ? `<td class="mono">${esc(r.period_label)}</td>` : ''}
            <td><strong>${brandIconHtml(r.brand)}</strong></td>
            <td><span class="af-pill muted">${esc(r.platform_str || '—')}</span></td>
            <td class="num mono"><strong>${fmtRp(r.gmv)}</strong></td>
            <td class="num mono" style="color:var(--muted-foreground);">${r.gmv_share_pct.toFixed(1)}%</td>
            <td class="num mono">${fmtRp(r.commissions)}</td>
            <td class="num mono">${r.cps_pct.toFixed(2)}%</td>
            <td class="num mono"><strong style="color:${r.roi >= 20 ? 'var(--positive)' : 'var(--foreground)'};">${r.roi.toFixed(1)}x</strong></td>
            <td class="num mono">${fmtInt(r.orders)}</td>
            <td class="num mono">${fmtRp(r.aov)}</td>
            <td class="num mono">${fmtInt(r.selling_affiliates)}</td>
            <td class="num mono">${fmtRp(r.gmv_per_affiliate)}</td>
            <td class="num">${refCell}</td>
            <td class="num">${nbCell}</td>
            <td><span class="af-pill ${esc(r.verdict_tone || 'muted')}">${esc(qLabel)}</span></td>
          </tr>`;
      })
      .join('');

    tbody.querySelectorAll('tr.clickable').forEach((tr) => {
      tr.addEventListener('click', () => {
        const b = tr.dataset.brand;
        if (b) drillIntoBrand(b);
      });
    });
  }

  // ── TAB 2: CREATOR LEVEL RENDERERS ────────────────────────────────────────
  async function loadCreatorTab(forceOverview) {
    const fp = filterFingerprint();
    const needOverview = forceOverview || state.creatorLoadedKey !== fp;

    if (window.JCShowLoading) window.JCShowLoading('Loading affiliate creator analytics…');
    try {
      const jobs = [];
      if (needOverview) {
        jobs.push(
          fetch(`${API.creatorOverview}?${buildFilterParams()}`)
            .then((r) => r.json())
            .then((data) => {
              state.creatorOverview = data;
              state.creatorLoadedKey = fp;
              renderCreatorOverview(data);
            })
        );
      }
      jobs.push(loadCreatorList(false));
      await Promise.all(jobs);
    } catch (err) {
      console.error('Creator tab load error:', err);
      if (window.BIToast) window.BIToast('Failed to load creator analytics', 'error');
    } finally {
      if (window.JCHideLoading) window.JCHideLoading();
    }
  }

  async function loadCreatorList(showSpinner) {
    const tbody = document.getElementById('afCreatorBody');
    if (tbody) tbody.innerHTML = '<tr><td colspan="15" class="af-empty-state">Loading creators…</td></tr>';
    if (showSpinner && window.JCShowLoading) window.JCShowLoading('Loading creators…');
    try {
      const qs = buildFilterParams({
        segment: state.segment,
        tier: state.tier,
        collab: state.collab,
        fmt: state.fmt,
        search: state.creatorSearch,
        sort_by: state.creatorSort,
        page: state.page,
        page_size: state.pageSize,
      });
      const res = await fetch(`${API.creators}?${qs}`);
      const data = await res.json();
      state.creatorItems = data.items || [];
      state.creatorPagination = data.pagination || { page: 1, page_size: state.pageSize, total_items: 0, total_pages: 0 };
      renderCreatorTable();
    } catch (err) {
      console.error('Creator list error:', err);
      if (tbody) tbody.innerHTML = '<tr><td colspan="15" class="af-empty-state">Failed to load creator roster.</td></tr>';
    } finally {
      if (showSpinner && window.JCHideLoading) window.JCHideLoading();
    }
  }

  function renderCreatorOverview(data) {
    if (!data) return;
    const p = data.portfolio || {};
    const par = data.pareto || {};
    const segs = data.segments || {};

    // Portfolio health tiles
    document.getElementById('afPortRoiBadge').textContent = `Blended ROI ${(p.blended_roi || 0).toFixed(1)}x`;
    document.getElementById('afPortfolioTiles').innerHTML = `
      <div class="af-stat-tile">
        <div class="af-stat-label">Selling Creators</div>
        <div class="af-stat-val mono">${fmtInt(p.selling_creators)}</div>
        <div class="af-stat-sub">of ${fmtCompact(p.total_universe)} universe</div>
      </div>
      <div class="af-stat-tile">
        <div class="af-stat-label">Consistent (≥3d)</div>
        <div class="af-stat-val mono">${fmtInt(p.consistent_creators)}</div>
        <div class="af-stat-sub mono">${(p.consistent_share_pct || 0).toFixed(1)}% of sellers</div>
      </div>
      <div class="af-stat-tile">
        <div class="af-stat-label">Cross-Brand Sellers</div>
        <div class="af-stat-val mono">${fmtInt(p.cross_brand_creators)}</div>
        <div class="af-stat-sub">Promote ≥2 brands</div>
      </div>
      <div class="af-stat-tile">
        <div class="af-stat-label">Avg GMV / Seller</div>
        <div class="af-stat-val mono">${fmtRp(p.avg_gmv_per_seller)}</div>
        <div class="af-stat-sub mono">Median: ${fmtRp(p.median_gmv)}</div>
      </div>
      <div class="af-stat-tile">
        <div class="af-stat-label">Median ROI</div>
        <div class="af-stat-val mono">${(p.median_roi || 0).toFixed(1)}x</div>
        <div class="af-stat-sub">Creator benchmark</div>
      </div>
      <div class="af-stat-tile">
        <div class="af-stat-label">Universe Active %</div>
        <div class="af-stat-val mono">${(p.active_rate_pct || 0).toFixed(2)}%</div>
        <div class="af-stat-sub">Converted to sales</div>
      </div>
    `;
    document.getElementById('afPortfolioNote').textContent =
      getLang() === 'id'
        ? `Dari ${fmtInt(p.total_universe)} creator terdeteksi, ${fmtInt(p.selling_creators)} mencetak penjualan dan ${fmtInt(p.cross_brand_creators)} sudah menjual lebih dari satu brand Jetcommerce.`
        : `Out of ${fmtInt(p.total_universe)} tracked creators, ${fmtInt(p.selling_creators)} generated sales and ${fmtInt(p.cross_brand_creators)} sold across multiple Jetcommerce brands.`;

    // Pareto concentration risk
    const pb = document.getElementById('afParetoBadge');
    pb.className = `af-pill ${par.risk_tone || 'muted'}`;
    pb.textContent = pickLang(par, 'risk_label') || '—';

    const paretoRows = [
      { label: 'Top 3 Affiliates', pct: par.top3_share_pct || 0, note: (par.top3_names || []).slice(0, 3).map((n) => '@' + n).join(', ') || '—' },
      { label: 'Top 10 Affiliates', pct: par.top10_share_pct || 0, note: 'Core revenue concentration' },
      { label: 'Top 20 Affiliates', pct: par.top20_share_pct || 0, note: 'Upper tier coverage' },
      { label: 'Long-Tail (Rank 21+)', pct: par.long_tail_share_pct || 0, note: 'Diversified base' },
    ];
    document.getElementById('afParetoBars').innerHTML = paretoRows
      .map(
        (r) => `
        <div class="af-funnel-item">
          <div class="af-funnel-top">
            <span><strong>${r.label}</strong> <span style="color:var(--muted-foreground);font-size:.71rem;">${esc(r.note)}</span></span>
            <strong class="mono">${r.pct.toFixed(1)}%</strong>
          </div>
          <div class="af-funnel-bar-bg"><div class="af-funnel-bar-fill" style="width:${Math.min(100, r.pct)}%;"></div></div>
        </div>`
      )
      .join('');

    const actLbl = getLang() === 'id' ? 'Mitigasi:' : 'Mitigation:';
    document.getElementById('afParetoVerdict').innerHTML = `${esc(pickLang(par, 'verdict'))} <strong>${actLbl}</strong> ${esc(pickLang(par, 'mitigation'))}`;

    // Segment chip counts
    document.getElementById('segCntAll').textContent = fmtInt(segs.all_selling);
    document.getElementById('segCntPower').textContent = fmtInt(segs.power_affiliate);
    document.getElementById('segCntRising').textContent = fmtInt(segs.rising_gem);
    document.getElementById('segCntRefund').textContent = fmtInt(segs.high_refund);
    document.getElementById('segCntNewBuyer').textContent = fmtInt(segs.new_buyer_hunter);
    document.getElementById('segCntCross').textContent = fmtInt(segs.cross_brand);
    document.getElementById('segCntLowRoi').textContent = fmtInt(segs.low_roi);

    renderCreatorSpotlights(data);
    renderFollowerTiers(data.follower_tiers || [], data.meta?.has_tiktok);
    renderTop10Chart(data.top10 || []);
  }

  function renderCreatorSpotlights(data) {
    const wrap = document.getElementById('afCreatorSpotlights');
    if (!wrap) return;
    const p = data.portfolio || {};
    const par = data.pareto || {};
    const top1 = (data.top10 || [])[0];
    const tiers = (data.follower_tiers || []).filter((t) => t.creators > 0 && t.roi > 0);
    const bestTier = tiers.length ? [...tiers].sort((a, b) => b.roi - a.roi)[0] : null;
    const isId = getLang() === 'id';

    // Card 1: #1 Top Affiliate
    const c1Val = top1 ? fmtRp(top1.gmv) : 'Rp 0';
    const c1Sub = top1
      ? `@${top1.creator_key} · ${top1.platform} (${top1.roi.toFixed(1)}x ROI)`
      : (isId ? 'Belum ada creator aktif' : 'No active creator');
    const c1Desc = top1
      ? (isId
          ? `Kontributor #1 menyumbang ${top1.gmv_share_pct.toFixed(1)}% GMV dengan ${fmtInt(top1.orders)} order dalam ${top1.active_days} hari aktif (${top1.brand_count} brand).`
          : `#1 affiliate drives ${top1.gmv_share_pct.toFixed(1)}% of GMV across ${fmtInt(top1.orders)} orders in ${top1.active_days} active days (${top1.brand_count} brand${top1.brand_count > 1 ? 's' : ''}).`)
      : (isId ? 'Perluas rentang tanggal untuk melihat top affiliate.' : 'Expand the date window to see top affiliates.');

    // Card 2: Pareto Concentration Risk
    const parTone = par.risk_tone === 'bad' ? ' tone-alert' : (par.risk_tone === 'warn' ? ' tone-warm' : ' tone-deep');
    const c2Val = `${(par.top10_share_pct || 0).toFixed(1)}%`;
    const c2Sub = `${pickLang(par, 'risk_label') || '—'} · Top 10 Share`;
    const c2Desc = pickLang(par, 'verdict') || '';

    // Card 3: Best-ROI Follower Tier (TikTok) OR Cross-Brand Engine
    const c3Badge = bestTier
      ? (isId ? 'Tier ROI Tertinggi (TT)' : 'Top ROI Tier (TT)')
      : (isId ? 'Jangkauan Lintas Brand' : 'Cross-Brand Engine');
    const c3Val = bestTier ? `${bestTier.roi.toFixed(1)}x ROI` : `${fmtInt(p.cross_brand_creators)} Creators`;
    const c3Sub = bestTier
      ? `${bestTier.label_en} · ${bestTier.gmv_share_pct.toFixed(1)}% GMV Share`
      : (isId ? 'Aktif di ≥2 brand Jetcommerce' : 'Selling across ≥2 Jetcommerce brands');
    const c3Desc = bestTier
      ? (isId
          ? `${fmtInt(bestTier.creators)} creator tier ${bestTier.label_en} mencetak ${fmtRp(bestTier.gmv)} (CPS ${bestTier.cps_pct.toFixed(2)}%) — format dominan: ${bestTier.dominant_format}.`
          : `${fmtInt(bestTier.creators)} ${bestTier.label_en} sellers drove ${fmtRp(bestTier.gmv)} (${bestTier.cps_pct.toFixed(2)}% CPS) — dominant format: ${bestTier.dominant_format}.`)
      : (isId
          ? `${fmtInt(p.cross_brand_creators)} creator sudah mempromosikan lebih dari satu brand — kandidat kuat untuk seeding lintas portofolio.`
          : `${fmtInt(p.cross_brand_creators)} affiliates already sell multiple Jetcommerce brands — prime candidates for portfolio cross-seeding.`);

    wrap.innerHTML = `
      <article class="jc-gcard">
        <div class="jc-gcard-hero">
          ${gcardWaveSvg(0)}
          <div class="jc-gcard-top-row">
            <span class="jc-gcard-badge">${isId ? '#1 Top Affiliate' : '#1 Top Affiliate'}</span>
          </div>
          <div class="jc-gcard-val">${esc(c1Val)}</div>
          <div class="jc-gcard-sub">${esc(c1Sub)}</div>
          ${GCARD_SLASH_SVG}
        </div>
        <div class="jc-gcard-body">
          <p class="jc-gcard-desc">${esc(c1Desc)}</p>
          <div class="jc-gcard-foot align-end">
            <button type="button" class="jc-gcard-cta" id="afSpotTop1Btn" ${top1 ? '' : 'disabled'}>
              <span>${isId ? 'Bedah Creator' : 'Inspect Creator'}</span>
              <i class="bi bi-arrow-right"></i>
            </button>
          </div>
        </div>
      </article>

      <article class="jc-gcard${parTone}">
        <div class="jc-gcard-hero">
          ${gcardWaveSvg(1)}
          <div class="jc-gcard-top-row">
            <span class="jc-gcard-badge">${isId ? 'Konsentrasi Pareto' : 'Pareto Concentration'}</span>
          </div>
          <div class="jc-gcard-val">${esc(c2Val)}</div>
          <div class="jc-gcard-sub">${esc(c2Sub)}</div>
          ${GCARD_SLASH_SVG}
        </div>
        <div class="jc-gcard-body">
          <p class="jc-gcard-desc">${esc(c2Desc)}</p>
          <div class="jc-gcard-foot align-end">
            <button type="button" class="jc-gcard-cta" id="afSpotPowerBtn">
              <span>${isId ? 'Lihat Power Affiliates' : 'View Power Affiliates'}</span>
              <i class="bi bi-arrow-right"></i>
            </button>
          </div>
        </div>
      </article>

      <article class="jc-gcard tone-warm">
        <div class="jc-gcard-hero">
          ${gcardWaveSvg(2)}
          <div class="jc-gcard-top-row">
            <span class="jc-gcard-badge">${esc(c3Badge)}</span>
          </div>
          <div class="jc-gcard-val">${esc(c3Val)}</div>
          <div class="jc-gcard-sub">${esc(c3Sub)}</div>
          ${GCARD_SLASH_SVG}
        </div>
        <div class="jc-gcard-body">
          <p class="jc-gcard-desc">${esc(c3Desc)}</p>
          <div class="jc-gcard-foot align-end">
            <button type="button" class="jc-gcard-cta" id="afSpotTierBtn">
              <span>${bestTier ? (isId ? 'Filter Tier Ini' : 'Filter This Tier') : (isId ? 'Lihat Cross-Brand' : 'View Cross-Brand')}</span>
              <i class="bi bi-arrow-right"></i>
            </button>
          </div>
        </div>
      </article>
    `;

    if (top1) {
      document.getElementById('afSpotTop1Btn')?.addEventListener('click', () => {
        openCreatorDrawer(top1.creator_key, top1.platform);
      });
    }
    document.getElementById('afSpotPowerBtn')?.addEventListener('click', () => {
      jumpToCreatorSegment('power_affiliate');
    });
    document.getElementById('afSpotTierBtn')?.addEventListener('click', () => {
      if (bestTier) {
        jumpToCreatorSegment('all_selling', bestTier.tier);
      } else {
        jumpToCreatorSegment('cross_brand');
      }
    });
  }

  function renderFollowerTiers(tiers, hasTiktok) {
    const body = document.getElementById('afTierBody');
    const tbody = document.getElementById('afTierTableBody');
    const canvas = document.getElementById('afTierChart');
    if (!body) return;
    destroyChart('tier');

    if (!hasTiktok || !tiers.length || tiers.every((t) => t.creators === 0)) {
      if (tbody) tbody.innerHTML = '<tr><td colspan="7" class="af-empty-state">Follower tier breakdown applies to TikTok affiliates (Shopee does not expose follower counts).</td></tr>';
      return;
    }

    const tc = themeColors();
    if (canvas && typeof Chart !== 'undefined') {
      charts.tier = new Chart(canvas.getContext('2d'), {
        type: 'bar',
        data: {
          labels: tiers.map((t) => t.label_en.split(' ')[0]),
          datasets: [
            {
              label: 'GMV Share %',
              data: tiers.map((t) => t.gmv_share_pct),
              backgroundColor: tc.orange1,
              borderRadius: 5,
              yAxisID: 'y',
              order: 2,
            },
            {
              type: 'line',
              label: 'ROI (x)',
              data: tiers.map((t) => t.roi),
              borderColor: tc.orangeDeep,
              backgroundColor: tc.orangeDeep,
              borderWidth: 2,
              pointRadius: 3.5,
              tension: 0.3,
              yAxisID: 'y1',
              order: 1,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { position: 'bottom', labels: { boxWidth: 10, usePointStyle: true, color: tc.text, font: { size: 11 } } },
            tooltip: {
              backgroundColor: tc.tooltipBg,
              borderColor: tc.tooltipBorder,
              borderWidth: 1,
              titleColor: tc.tooltipTitle,
              bodyColor: tc.tooltipBody,
            },
          },
          scales: {
            x: { grid: { display: false }, ticks: { color: tc.muted, font: { size: 11 } } },
            y: { position: 'left', grid: { color: tc.grid }, ticks: { color: tc.muted, font: { size: 11 }, callback: (v) => v + '%' } },
            y1: { position: 'right', grid: { drawOnChartArea: false }, ticks: { color: tc.muted, font: { size: 11 }, callback: (v) => v + 'x' } },
          },
        },
      });
    }

    if (tbody) {
      tbody.innerHTML = tiers
        .map(
          (t) => `
          <tr>
            <td><strong>${esc(t.label_en)}</strong></td>
            <td class="num mono">${fmtInt(t.creators)}</td>
            <td class="num mono">${fmtRp(t.gmv)}</td>
            <td class="num mono">${t.gmv_share_pct.toFixed(1)}%</td>
            <td class="num mono">${t.cps_pct.toFixed(2)}%</td>
            <td class="num mono"><strong>${t.roi.toFixed(1)}x</strong></td>
            <td><span class="af-pill muted">${esc(t.dominant_format)}</span></td>
          </tr>`
        )
        .join('');
    }
  }

  function renderTop10Chart(top10) {
    const canvas = document.getElementById('afTop10Chart');
    if (!canvas || typeof Chart === 'undefined') return;
    destroyChart('top10');
    if (!top10.length) return;

    const tc = themeColors();
    charts.top10 = new Chart(canvas.getContext('2d'), {
      type: 'bar',
      data: {
        labels: top10.map((c) => {
          const name = c.display_name || c.creator_key;
          return name.length > 20 ? name.slice(0, 19) + '…' : name;
        }),
        datasets: [
          {
            label: 'Affiliate GMV',
            data: top10.map((c) => c.gmv),
            backgroundColor: tc.orange1,
            borderRadius: 5,
            barThickness: 18,
          },
        ],
      },
      options: {
        indexAxis: 'y',
        responsive: true,
        maintainAspectRatio: false,
        onClick: (evt, elems) => {
          if (elems.length) {
            const c = top10[elems[0].index];
            if (c) openCreatorDrawer(c.creator_key, c.platform);
          }
        },
        plugins: {
          legend: { display: false },
          tooltip: {
            backgroundColor: tc.tooltipBg,
            borderColor: tc.tooltipBorder,
            borderWidth: 1,
            titleColor: tc.tooltipTitle,
            bodyColor: tc.tooltipBody,
            callbacks: {
              title: (items) => {
                const c = top10[items[0].dataIndex];
                return `${c.display_name} (${c.platform})`;
              },
              label: (ctx) => {
                const c = top10[ctx.dataIndex];
                return [
                  ` GMV: ${fmtRp(c.gmv)} (${c.gmv_share_pct.toFixed(1)}% share)`,
                  ` ROI: ${c.roi.toFixed(1)}x · CPS: ${c.cps_pct.toFixed(2)}%`,
                  ` Orders: ${fmtInt(c.orders)} · Active: ${c.active_days}d · Brands: ${c.brand_count}`,
                ];
              },
            },
          },
        },
        scales: {
          x: { grid: { color: tc.grid }, ticks: { color: tc.muted, font: { size: 11 }, callback: (v) => fmtRp(v) } },
          y: { grid: { display: false }, ticks: { color: tc.text, font: { size: 11, weight: '600' } } },
        },
      },
    });
  }

  function renderCreatorTable() {
    const tbody = document.getElementById('afCreatorBody');
    const pageInfo = document.getElementById('afPageInfo');
    const prevBtn = document.getElementById('afPrevPage');
    const nextBtn = document.getElementById('afNextPage');
    if (!tbody) return;

    const pg = state.creatorPagination;
    const startIdx = pg.total_items > 0 ? (pg.page - 1) * pg.page_size + 1 : 0;
    const endIdx = Math.min(pg.total_items, pg.page * pg.page_size);
    if (pageInfo) {
      pageInfo.textContent = `Showing ${fmtInt(startIdx)}–${fmtInt(endIdx)} of ${fmtInt(pg.total_items)} creators (Page ${pg.page} / ${Math.max(1, pg.total_pages)})`;
    }
    if (prevBtn) prevBtn.disabled = pg.page <= 1;
    if (nextBtn) nextBtn.disabled = pg.page >= pg.total_pages;

    if (!state.creatorItems.length) {
      tbody.innerHTML = '<tr><td colspan="15" class="af-empty-state">No creators matched the active filters or segment.</td></tr>';
      return;
    }

    tbody.innerHTML = state.creatorItems
      .map((c) => {
        const isTT = c.platform === 'TikTok';
        // Note: For TikTok, creator_key IS the unified handle/ID (affiliate_id & affiliate_name are null)
        const handleSub = isTT
          ? `@${c.creator_key}`
          : (c.display_name !== c.creator_key ? `@${c.creator_key}` : `ID ${c.affiliate_id}`);

        const follHtml = isTT
          ? `<span class="mono">${fmtCompact(c.followers)}</span> <span class="af-pill muted">${esc(c.follower_tier)}</span>`
          : '<span style="color:var(--muted-foreground);">—</span>';

        const formatCollabHtml = isTT
          ? `
            <div style="display:flex;flex-direction:column;gap:3px;">
              <div class="af-mini-bar" title="Video ${c.video_share_pct}% / Live ${c.live_share_pct}% / Other ${c.other_share_pct}%">
                <div class="af-split-seg-1" style="width:${c.video_share_pct}%;"></div>
                <div class="af-split-seg-3" style="width:${c.live_share_pct}%;"></div>
                <div class="af-split-seg-2" style="width:${c.other_share_pct}%;"></div>
              </div>
              <span style="font-size:.69rem;color:var(--muted-foreground);">
                ${c.target_collab_gmv > 0 && c.open_collab_gmv > 0 ? 'Mixed' : (c.target_collab_gmv > 0 ? 'Target' : 'Open')}
                · V ${c.video_share_pct.toFixed(0)}% / L ${c.live_share_pct.toFixed(0)}%
              </span>
            </div>`
          : '<span style="font-size:.72rem;color:var(--muted-foreground);">Shopee Link</span>';

        let signalHtml = '—';
        if (isTT) {
          if (c.gmv <= 0) {
            signalHtml = `<span class="mono">${fmtCompact(c.product_impressions)} impr</span>`;
          } else {
            signalHtml = `<span class="${c.refund_rate_pct >= 15 ? 'af-pill bad mono' : 'mono'}">Ref ${c.refund_rate_pct.toFixed(1)}%</span>`;
          }
        } else {
          signalHtml = `<span class="mono">New ${c.new_buyer_rate_pct.toFixed(0)}% · ${fmtCompact(c.clicks)} clk</span>`;
        }

        const brandShort =
          c.brand_count > 1
            ? `<span class="af-pill orange">${c.brand_count} brands</span>`
            : `<span style="font-size:.75rem;">${esc(c.brands_csv)}</span>`;

        return `
          <tr class="clickable" data-ckey="${esc(c.creator_key)}" data-plat="${esc(c.platform)}">
            <td class="mono" style="color:var(--muted-foreground);">${c.rank}</td>
            <td>
              <div style="font-weight:600;color:var(--foreground);">${esc(c.display_name)}</div>
              <div class="mono" style="font-size:.7rem;color:var(--muted-foreground);">${esc(handleSub)}</div>
            </td>
            <td><span class="af-pill muted">${esc(c.platform)}</span></td>
            <td title="${esc(c.brands_csv)}">${brandShort}</td>
            <td class="num">${follHtml}</td>
            <td class="num mono">${c.active_days}d</td>
            <td class="num mono"><strong>${fmtRp(c.gmv)}</strong></td>
            <td class="num mono">${fmtRp(c.commissions)}</td>
            <td class="num mono">${c.cps_pct.toFixed(2)}%</td>
            <td class="num mono"><strong style="color:${c.roi >= 20 ? 'var(--positive)' : 'var(--foreground)'};">${c.roi.toFixed(1)}x</strong></td>
            <td class="num mono">${fmtInt(c.orders)}</td>
            <td class="num mono">${fmtRp(c.aov)}</td>
            <td>${formatCollabHtml}</td>
            <td class="num">${signalHtml}</td>
            <td><span class="af-pill ${esc(c.diag_tone || 'muted')}">${esc(pickLang(c, 'diag_label'))}</span></td>
          </tr>`;
      })
      .join('');

    tbody.querySelectorAll('tr.clickable').forEach((tr) => {
      tr.addEventListener('click', () => {
        openCreatorDrawer(tr.dataset.ckey, tr.dataset.plat);
      });
    });
  }

  // ── CREATOR DEEP-DIVE DRAWER ──────────────────────────────────────────────
  async function openCreatorDrawer(creatorKey, platform) {
    const bd = document.getElementById('afDrawerBackdrop');
    const dr = document.getElementById('afDrawer');
    bd.classList.add('open');
    dr.classList.add('open');
    document.getElementById('afDrawerName').textContent = creatorKey;
    document.getElementById('afDrawerPlat').textContent = platform;
    document.getElementById('afDrawerKpi').innerHTML = '<div style="grid-column:1/-1;text-align:center;color:var(--muted-foreground);">Loading creator profile…</div>';

    try {
      const qs = buildFilterParams({ creator_key: creatorKey, platform });
      const res = await fetch(`${API.creatorDetail}?${qs}`);
      const data = await res.json();
      if (!data.found) {
        document.getElementById('afDrawerKpi').innerHTML = '<div style="grid-column:1/-1;text-align:center;">No records found in selected range.</div>';
        return;
      }
      state.drawerData = data;
      renderCreatorDrawer(data);
    } catch (err) {
      console.error('Drawer load error:', err);
    }
  }

  function closeCreatorDrawer() {
    document.getElementById('afDrawerBackdrop').classList.remove('open');
    document.getElementById('afDrawer').classList.remove('open');
  }

  function renderCreatorDrawer(data) {
    const c = data.creator || {};
    const daily = data.daily || [];
    const brands = data.brands || [];
    const isTT = c.platform === 'TikTok';

    document.getElementById('afDrawerName').textContent = c.display_name || c.creator_key;
    document.getElementById('afDrawerPlat').textContent = c.platform;
    const diagEl = document.getElementById('afDrawerDiag');
    diagEl.className = `af-pill ${c.diag_tone || 'muted'}`;
    diagEl.textContent = pickLang(c, 'diag_label');
    document.getElementById('afDrawerHandle').textContent = `@${c.creator_key}`;
    document.getElementById('afDrawerFollowers').textContent = isTT && c.followers > 0 ? `${fmtCompact(c.followers)} followers` : '';

    const extLink = document.getElementById('afDrawerExtLink');
    if (c.profile_url) {
      extLink.href = c.profile_url;
      extLink.classList.remove('d-none');
    } else {
      extLink.classList.add('d-none');
    }

    document.getElementById('afDrawerKpi').innerHTML = `
      <div>
        <div class="af-stat-label">Affiliate GMV</div>
        <div class="af-stat-val mono">${fmtRp(c.gmv)}</div>
        <div class="af-stat-sub mono">Comm: ${fmtRp(c.commissions)}</div>
      </div>
      <div>
        <div class="af-stat-label">ROI &amp; CPS</div>
        <div class="af-stat-val mono">${c.roi.toFixed(1)}x</div>
        <div class="af-stat-sub mono">Effective CPS ${c.cps_pct.toFixed(2)}%</div>
      </div>
      <div>
        <div class="af-stat-label">Orders &amp; AOV</div>
        <div class="af-stat-val mono">${fmtInt(c.orders)}</div>
        <div class="af-stat-sub mono">AOV ${fmtRp(c.aov)} · ${fmtInt(c.items_sold)} items</div>
      </div>
      <div>
        <div class="af-stat-label">Active Consistency</div>
        <div class="af-stat-val mono">${c.active_days}/${c.period_days}d</div>
        <div class="af-stat-sub mono">${c.consistency_pct.toFixed(0)}% active days</div>
      </div>
    `;

    // Daily trend chart
    destroyChart('drawer');
    const tc = themeColors();
    const dCanvas = document.getElementById('afDrawerChart');
    if (dCanvas && typeof Chart !== 'undefined') {
      charts.drawer = new Chart(dCanvas.getContext('2d'), {
        type: 'bar',
        data: {
          labels: daily.map((d) => d.label),
          datasets: [
            {
              label: 'GMV',
              data: daily.map((d) => d.gmv),
              backgroundColor: tc.orange1,
              borderRadius: 4,
              yAxisID: 'y',
            },
            {
              type: 'line',
              label: 'Orders',
              data: daily.map((d) => d.orders),
              borderColor: tc.orangeDeep,
              backgroundColor: tc.orangeDeep,
              borderWidth: 2,
              pointRadius: 2.5,
              tension: 0.3,
              yAxisID: 'y1',
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { position: 'bottom', labels: { boxWidth: 10, color: tc.text, font: { size: 11 } } } },
          scales: {
            x: { grid: { display: false }, ticks: { color: tc.muted, font: { size: 10 }, maxRotation: 0 } },
            y: { position: 'left', grid: { color: tc.grid }, ticks: { color: tc.muted, font: { size: 10 }, callback: (v) => fmtRp(v) } },
            y1: { position: 'right', grid: { drawOnChartArea: false }, ticks: { color: tc.muted, font: { size: 10 } } },
          },
        },
      });
    }

    // Channel specifics box
    const chBox = document.getElementById('afDrawerChannelBox');
    if (isTT) {
      chBox.innerHTML = `
        <div class="af-stat-grid">
          <div class="af-stat-tile">
            <div class="af-stat-label">Format Split (Video / Live / Other)</div>
            <div class="af-stat-val mono" style="font-size:.86rem;">${c.video_share_pct.toFixed(0)}% / ${c.live_share_pct.toFixed(0)}% / ${c.other_share_pct.toFixed(0)}%</div>
            <div class="af-stat-sub">${fmtInt(c.videos)} videos · ${fmtInt(c.livestreams)} lives</div>
          </div>
          <div class="af-stat-tile">
            <div class="af-stat-label">Collab Mix (Open / Target)</div>
            <div class="af-stat-val mono" style="font-size:.86rem;">${c.open_share_pct.toFixed(0)}% / ${c.target_share_pct.toFixed(0)}%</div>
            <div class="af-stat-sub mono">ROI: ${c.open_roi.toFixed(1)}x Open · ${c.target_roi.toFixed(1)}x Target</div>
          </div>
          <div class="af-stat-tile">
            <div class="af-stat-label">Impressions &amp; CTR</div>
            <div class="af-stat-val mono" style="font-size:.86rem;">${fmtCompact(c.product_impressions)}</div>
            <div class="af-stat-sub mono">CTR ${c.ctr_pct.toFixed(2)}%</div>
          </div>
          <div class="af-stat-tile">
            <div class="af-stat-label">Refund Hygiene</div>
            <div class="af-stat-val mono" style="font-size:.86rem;color:${c.refund_rate_pct >= 15 ? 'var(--destructive)' : 'var(--foreground)'};">${c.refund_rate_pct.toFixed(1)}%</div>
            <div class="af-stat-sub mono">${fmtRp(c.refunded_gmv)} (${fmtInt(c.items_refunded)} items)</div>
          </div>
        </div>`;
    } else {
      chBox.innerHTML = `
        <div class="af-stat-grid-3">
          <div class="af-stat-tile">
            <div class="af-stat-label">Affiliate Clicks</div>
            <div class="af-stat-val mono">${fmtInt(c.clicks)}</div>
            <div class="af-stat-sub mono">CVR ${c.click_to_order_cvr_pct.toFixed(2)}%</div>
          </div>
          <div class="af-stat-tile">
            <div class="af-stat-label">New Buyers</div>
            <div class="af-stat-val mono">${fmtInt(c.new_buyers)}</div>
            <div class="af-stat-sub mono">${c.new_buyer_rate_pct.toFixed(1)}% of buyers</div>
          </div>
          <div class="af-stat-tile">
            <div class="af-stat-label">Total Buyers</div>
            <div class="af-stat-val mono">${fmtInt(c.buyers)}</div>
            <div class="af-stat-sub">Unique purchasers</div>
          </div>
        </div>`;
    }

    // Multi-brand footprint
    document.getElementById('afDrawerBrandsBody').innerHTML = brands.length
      ? brands
          .map(
            (b) => `
            <tr>
              <td><strong>${brandIconHtml(b.brand)}</strong></td>
              <td class="num mono">${fmtRp(b.gmv)}</td>
              <td class="num mono">${b.gmv_share_pct.toFixed(1)}%</td>
              <td class="num mono">${b.cps_pct.toFixed(2)}%</td>
              <td class="num mono">${b.roi.toFixed(1)}x</td>
              <td class="num mono">${fmtInt(b.orders)}</td>
              <td class="num mono">${b.active_days}d</td>
            </tr>`
          )
          .join('')
      : '<tr><td colspan="7" class="af-empty-state">No brand records.</td></tr>';

    // Actionable Playbook
    const verdict = pickLang(c, 'diag_verdict');
    const mits = getLang() === 'id' ? (c.mitigations_id || []) : (c.mitigations_en || []);
    document.getElementById('afDrawerPlaybookBox').innerHTML = `
      <div style="font-weight:700;margin-bottom:6px;color:var(--primary);">${getLang() === 'id' ? 'Diagnosis & Rekomendasi Aksi' : 'Diagnosis & Action Playbook'}</div>
      <p style="margin:0 0 8px;color:var(--foreground);">${esc(verdict)}</p>
      <ol class="af-playbook-list">${mits.map((m) => `<li>${esc(m)}</li>`).join('')}</ol>
    `;
  }

  // ── Refresh / Drilldown / Navigation Flow ─────────────────────────────────
  async function refreshActiveTab() {
    state.startDate = document.getElementById('afStartDate').value || state.startDate;
    state.endDate = document.getElementById('afEndDate').value || state.endDate;
    syncDrillBanner();

    if (state.tab === 'summary') {
      if (window.JCShowLoading) window.JCShowLoading('Loading affiliate summary…');
      try {
        const res = await fetch(`${API.summary}?${buildFilterParams()}`);
        const data = await res.json();
        renderSummary(data);
        await loadBrandBreakdown();
      } catch (err) {
        console.error('Summary refresh error:', err);
        if (window.BIToast) window.BIToast('Failed to load affiliate summary', 'error');
      } finally {
        if (window.JCHideLoading) window.JCHideLoading();
      }
    } else {
      state.page = 1;
      await loadCreatorTab(true);
    }
  }

  function switchTab(tabName) {
    state.tab = tabName === 'creators' ? 'creators' : 'summary';
    document.getElementById('afTabSummary').classList.toggle('active', state.tab === 'summary');
    document.getElementById('afTabCreators').classList.toggle('active', state.tab === 'creators');
    document.getElementById('afPanelSummary').classList.toggle('active', state.tab === 'summary');
    document.getElementById('afPanelCreators').classList.toggle('active', state.tab === 'creators');

    if (state.tab === 'creators') {
      loadCreatorTab(false);
    } else if (!state.summaryData) {
      refreshActiveTab();
    }
  }

  function drillIntoBrand(brandName) {
    state.drillBrand = brandName;
    syncDrillBanner();
    refreshActiveTab();
  }

  // ── Excel Export Helpers ──────────────────────────────────────────────────
  function exportBrandsExcel() {
    if (!window.JCExcelExport || !state.brandRows.length) return;
    window.JCExcelExport.download({
      filename: `affiliate_brands_${state.startDate}_${state.endDate}.xlsx`,
      sheetName: 'Brand Affiliate',
      columns: [
        { header: 'Period', key: 'period_label', type: 'text' },
        { header: 'Brand', key: 'brand', type: 'text' },
        { header: 'Platform', key: 'platform_str', type: 'text' },
        { header: 'Affiliate GMV', key: 'gmv', type: 'currency' },
        { header: 'Share (%)', key: 'gmv_share_pct', type: 'number' },
        { header: 'Commissions', key: 'commissions', type: 'currency' },
        { header: 'CPS (%)', key: 'cps_pct', type: 'number' },
        { header: 'ROI (x)', key: 'roi', type: 'number' },
        { header: 'Orders', key: 'orders', type: 'integer' },
        { header: 'AOV', key: 'aov', type: 'currency' },
        { header: 'Selling Affiliates', key: 'selling_affiliates', type: 'integer' },
        { header: 'GMV / Affiliate', key: 'gmv_per_affiliate', type: 'currency' },
        { header: 'TikTok Refund (%)', key: 'refund_rate_pct', type: 'number' },
        { header: 'Shopee New Buyer (%)', key: 'new_buyer_rate_pct', type: 'number' },
        { header: 'Quadrant', key: 'verdict_label', type: 'text' },
      ],
      rows: state.brandRows,
    });
  }

  function exportCreatorsExcel() {
    if (!window.JCExcelExport || !state.creatorItems.length) return;
    window.JCExcelExport.download({
      filename: `affiliate_creators_${state.segment}_${state.startDate}_${state.endDate}.xlsx`,
      sheetName: 'Affiliate Creators',
      columns: [
        { header: 'Rank', key: 'rank', type: 'integer' },
        { header: 'Creator Handle', key: 'creator_key', type: 'text' },
        { header: 'Display Name', key: 'display_name', type: 'text' },
        { header: 'Platform', key: 'platform', type: 'text' },
        { header: 'Brands', key: 'brands_csv', type: 'text' },
        { header: 'Followers (TT)', key: 'followers', type: 'integer' },
        { header: 'Follower Tier', key: 'follower_tier', type: 'text' },
        { header: 'Active Days', key: 'active_days', type: 'integer' },
        { header: 'Affiliate GMV', key: 'gmv', type: 'currency' },
        { header: 'Commissions', key: 'commissions', type: 'currency' },
        { header: 'CPS (%)', key: 'cps_pct', type: 'number' },
        { header: 'ROI (x)', key: 'roi', type: 'number' },
        { header: 'Orders', key: 'orders', type: 'integer' },
        { header: 'AOV', key: 'aov', type: 'currency' },
        { header: 'TikTok Refund (%)', key: 'refund_rate_pct', type: 'number' },
        { header: 'Shopee New Buyers', key: 'new_buyers', type: 'integer' },
        { header: 'Diagnosis', key: 'diag_label_en', type: 'text' },
      ],
      rows: state.creatorItems,
    });
  }

  // ── Event Binding ─────────────────────────────────────────────────────────
  function bindEvents() {
    // Tab switcher
    document.getElementById('afTabSummary')?.addEventListener('click', () => switchTab('summary'));
    document.getElementById('afTabCreators')?.addEventListener('click', () => switchTab('creators'));

    // Date presets
    document.querySelectorAll('#afPresets .af-segment-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        applyPreset(btn.dataset.preset);
        refreshActiveTab();
      });
    });

    // Clear active preset highlight on manual date change
    ['afStartDate', 'afEndDate'].forEach((id) => {
      document.getElementById(id)?.addEventListener('change', () => {
        document.querySelectorAll('#afPresets .af-segment-btn').forEach((b) => b.classList.remove('active'));
      });
    });

    // Brand dropdown
    const ddMenu = document.getElementById('afBrandDdMenu');
    document.getElementById('afBrandDdTrigger')?.addEventListener('click', (e) => {
      e.stopPropagation();
      ddMenu.classList.toggle('open');
      if (ddMenu.classList.contains('open')) document.getElementById('afBrandSearch')?.focus();
    });
    document.getElementById('afBrandSearch')?.addEventListener('input', renderBrandDropdown);
    document.getElementById('afBrandSelectAll')?.addEventListener('click', () => {
      state.brands = [...(filterMeta.brands || [])];
      renderBrandDropdown();
    });
    document.getElementById('afBrandClearAll')?.addEventListener('click', () => {
      state.brands = [];
      renderBrandDropdown();
    });
    document.getElementById('afBrandDone')?.addEventListener('click', () => ddMenu.classList.remove('open'));
    document.addEventListener('click', (e) => {
      if (!document.getElementById('afBrandDdWrap')?.contains(e.target)) ddMenu?.classList.remove('open');
    });

    // Platform switcher
    document.querySelectorAll('#afPlatformSegment .af-segment-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.platform = btn.dataset.platform;
        syncPlatformButtons();
        refreshActiveTab();
      });
    });

    // Apply & Reset
    document.getElementById('afBtnApply')?.addEventListener('click', () => {
      state.drillBrand = null;
      refreshActiveTab();
    });
    document.getElementById('afBtnReset')?.addEventListener('click', () => {
      state.brands = [];
      state.platform = 'all';
      state.drillBrand = null;
      state.segment = 'all_selling';
      state.tier = 'all';
      state.collab = 'all';
      state.fmt = 'all';
      state.creatorSearch = '';
      state.startDate = filterMeta.default_start;
      state.endDate = filterMeta.default_end;
      document.getElementById('afStartDate').value = state.startDate;
      document.getElementById('afEndDate').value = state.endDate;
      renderBrandDropdown();
      syncPlatformButtons();
      refreshActiveTab();
    });

    // Drilldown banner controls
    document.getElementById('afBtnClearDrill')?.addEventListener('click', () => {
      state.drillBrand = null;
      refreshActiveTab();
    });
    document.getElementById('afBtnDrillCreators')?.addEventListener('click', () => {
      switchTab('creators');
    });

    // Trend overlay selector
    document.getElementById('afTrendOverlay')?.addEventListener('change', (e) => {
      state.trendOverlay = e.target.value;
      if (state.summaryData) renderDailyChart(state.summaryData.daily_trend || []);
    });

    // Brand table granularity & platform mode
    document.querySelectorAll('#afBrandGranSeg .af-segment-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.brandGran = btn.dataset.gran;
        document.querySelectorAll('#afBrandGranSeg .af-segment-btn').forEach((b) => b.classList.toggle('active', b === btn));
        loadBrandBreakdown();
      });
    });
    document.querySelectorAll('#afBrandPlatSeg .af-segment-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.brandPlatMode = btn.dataset.pmode;
        document.querySelectorAll('#afBrandPlatSeg .af-segment-btn').forEach((b) => b.classList.toggle('active', b === btn));
        loadBrandBreakdown();
      });
    });
    document.getElementById('afBrandTableSearch')?.addEventListener('input', (e) => {
      state.brandSearch = e.target.value;
      renderBrandTable();
    });
    document.querySelectorAll('#afBrandTable th.sortable').forEach((th) => {
      th.addEventListener('click', () => {
        const k = th.dataset.bsort;
        if (state.brandSortKey === k) {
          state.brandSortDir = state.brandSortDir === 'desc' ? 'asc' : 'desc';
        } else {
          state.brandSortKey = k;
          state.brandSortDir = 'desc';
        }
        renderBrandTable();
      });
    });

    // Creator segment chips
    document.querySelectorAll('#afSegmentChips .af-seg-chip').forEach((chip) => {
      chip.addEventListener('click', () => {
        state.segment = chip.dataset.seg;
        state.page = 1;
        document.querySelectorAll('#afSegmentChips .af-seg-chip').forEach((c) => c.classList.toggle('active', c === chip));
        loadCreatorList(true);
      });
    });

    // Creator toolbar filters
    let searchTimer = null;
    document.getElementById('afCreatorSearch')?.addEventListener('input', (e) => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => {
        state.creatorSearch = e.target.value;
        state.page = 1;
        loadCreatorList(false);
      }, 320);
    });
    ['afFilterTier', 'afFilterCollab', 'afFilterFmt', 'afCreatorSort', 'afPageSize'].forEach((id) => {
      document.getElementById(id)?.addEventListener('change', (e) => {
        if (id === 'afFilterTier') state.tier = e.target.value;
        if (id === 'afFilterCollab') state.collab = e.target.value;
        if (id === 'afFilterFmt') state.fmt = e.target.value;
        if (id === 'afCreatorSort') state.creatorSort = e.target.value;
        if (id === 'afPageSize') state.pageSize = Number(e.target.value) || 20;
        state.page = 1;
        loadCreatorList(true);
      });
    });

    document.getElementById('afPrevPage')?.addEventListener('click', () => {
      if (state.page > 1) {
        state.page -= 1;
        loadCreatorList(true);
      }
    });
    document.getElementById('afNextPage')?.addEventListener('click', () => {
      if (state.page < (state.creatorPagination.total_pages || 1)) {
        state.page += 1;
        loadCreatorList(true);
      }
    });

    // Exports
    document.getElementById('afExportBrands')?.addEventListener('click', exportBrandsExcel);
    document.getElementById('afExportCreators')?.addEventListener('click', exportCreatorsExcel);

    // Drawer close
    document.getElementById('afDrawerClose')?.addEventListener('click', closeCreatorDrawer);
    document.getElementById('afDrawerBackdrop')?.addEventListener('click', closeCreatorDrawer);
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') closeCreatorDrawer();
    });

    // Theme & Language live reactivity
    document.addEventListener('bithemechange', () => {
      if (state.summaryData) {
        renderDailyChart(state.summaryData.daily_trend || []);
        renderTikTokMechanics(state.summaryData.tiktok_mechanics || {});
        renderQuadrant(state.summaryData.brands || [], state.summaryData.quadrant || {});
      }
      if (state.creatorOverview) {
        renderFollowerTiers(state.creatorOverview.follower_tiers || [], state.creatorOverview.meta?.has_tiktok);
        renderTop10Chart(state.creatorOverview.top10 || []);
      }
      if (state.drawerData && document.getElementById('afDrawer')?.classList.contains('open')) {
        renderCreatorDrawer(state.drawerData);
      }
    });

    document.addEventListener('bilangchange', () => {
      updateBrandTriggerLabel();
      if (state.summaryData) {
        renderSummary(state.summaryData);
        renderBrandTable();
      }
      if (state.creatorOverview) {
        renderCreatorOverview(state.creatorOverview);
        renderCreatorTable();
      }
      if (state.drawerData && document.getElementById('afDrawer')?.classList.contains('open')) {
        renderCreatorDrawer(state.drawerData);
      }
    });
  }

  // ── Init ──────────────────────────────────────────────────────────────────
  renderBrandDropdown();
  syncPlatformButtons();
  bindEvents();

  if (state.summaryData) {
    renderSummary(state.summaryData);
    loadBrandBreakdown();
  }
  if (state.tab === 'creators') {
    loadCreatorTab(true);
  }
})();
