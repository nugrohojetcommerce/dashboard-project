(function (window) {
  'use strict';

  const state = {
    apiUrl: '',
    geoJsonUrl: '/static/maps/indonesia-province.geojson',
    getFilterParams: null,
    loadedKey: null,
    data: null,
    excludeOthers: false,
    mapMetric: 'nmv',       // nmv | net_orders | aov | cancel_rate_pct | cod_share_pct
    hmMetric: 'cancel_rate_pct', // cancel_rate_pct | nmv_share_pct | aov
    provSearch: '',
    abortCtrl: null,
    geoRegistered: false,
    geoLoading: null,
    charts: {
      payAovCr: null,
      delTrend: null,
      map: null,
    },
  };

  function getLang() {
    try {
      return (window.BII18n && window.BII18n.current) || localStorage.getItem('jetcommerce-bi-lang') || 'en';
    } catch (e) {
      return 'en';
    }
  }

  function pickLang(obj, base) {
    if (!obj) return '';
    const lang = getLang();
    return obj[base + '_' + lang] || obj[base + '_en'] || obj[base + '_id'] || obj[base] || '';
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

  function fmtInt(val) {
    return Math.round(Number(val || 0)).toLocaleString('en-US');
  }

  function themeColors() {
    const dark = document.documentElement.getAttribute('data-theme') === 'dark';
    const c = window.BITheme ? window.BITheme.getColors() : {};
    return {
      dark,
      text: c.text || (dark ? '#A1A1AA' : '#52525B'),
      muted: c.textMuted || '#71717A',
      grid: c.grid || (dark ? 'rgba(255,255,255,0.06)' : 'rgba(9,9,11,0.06)'),
      tooltipBg: c.tooltipBg || (dark ? '#18181B' : '#FFFFFF'),
      tooltipBorder: c.tooltipBorder || (dark ? '#27272A' : '#E4E4E7'),
      tooltipTitle: c.tooltipTitle || (dark ? '#A1A1AA' : '#71717A'),
      tooltipBody: c.tooltipBody || (dark ? '#FAFAFA' : '#09090B'),
      orange1: dark ? '#FF7A1A' : '#FF6B00',
      orange2: '#C2410C',
      orange3: '#FB923C',
      orange4: dark ? '#9A3412' : '#FDBA74',
      orange5: dark ? '#7C2D12' : '#FED7AA',
      zinc: dark ? '#3F3F46' : '#E4E4E7',
      mapEmpty: dark ? '#18181B' : '#F1F2F5',
      mapBorder: dark ? '#27272A' : '#FFFFFF',
      mapRamp: dark
        ? ['#27272A', '#7C2D12', '#C2410C', '#EA580C', '#FF7A1A']
        : ['#FFEDD5', '#FDBA74', '#FB923C', '#EA580C', '#FF6B00'],
      crRamp: dark
        ? ['#14532D', '#78350F', '#B45309', '#DC2626', '#EF4444']
        : ['#DCFCE7', '#FEF3C7', '#FDBA74', '#F87171', '#DC2626'],
    };
  }

  function destroyChart(key) {
    if (state.charts[key]) {
      try { state.charts[key].destroy(); } catch (e) {}
      state.charts[key] = null;
    }
  }

  function currentQueryString(extra) {
    const params = typeof state.getFilterParams === 'function' ? state.getFilterParams() : new URLSearchParams();
    if (state.excludeOthers) params.set('exclude_others', '1');
    if (extra) {
      Object.entries(extra).forEach(([k, v]) => {
        if (v !== undefined && v !== null && v !== '') params.set(k, String(v));
      });
    }
    return params.toString();
  }

  async function ensureGeoJson() {
    if (state.geoRegistered) return true;
    if (typeof window.echarts === 'undefined') return false;
    if (state.geoLoading) return state.geoLoading;

    state.geoLoading = fetch(state.geoJsonUrl)
      .then((r) => r.json())
      .then((geo) => {
        // Filter out the placeholder null-name feature (id-3700)
        if (geo && Array.isArray(geo.features)) {
          geo.features = geo.features.filter((ft) => ft && ft.properties && ft.properties.name);
        }
        window.echarts.registerMap('indonesia', geo);
        state.geoRegistered = true;
        return true;
      })
      .catch((err) => {
        console.error('Failed to load Indonesia GeoJSON:', err);
        return false;
      });
    return state.geoLoading;
  }

  async function loadData(force) {
    if (!state.apiUrl) return;
    const qs = currentQueryString();
    if (!force && state.loadedKey === qs && state.data) {
      resizeAll();
      return;
    }

    if (state.abortCtrl) state.abortCtrl.abort();
    state.abortCtrl = new AbortController();

    const loadingNote = document.getElementById('pdMetaLabel');
    if (loadingNote) loadingNote.textContent = 'Loading payment, logistics & regional analytics…';

    try {
      const [res] = await Promise.all([
        fetch(`${state.apiUrl}?${qs}`, { signal: state.abortCtrl.signal }),
        ensureGeoJson(),
      ]);
      if (!res.ok) throw new Error('HTTP ' + res.status);
      const data = await res.json();
      state.data = data;
      state.loadedKey = qs;
      renderAll(data);
    } catch (err) {
      if (err.name === 'AbortError') return;
      console.error('Payment & Delivery analytics error:', err);
      if (loadingNote) loadingNote.textContent = 'Failed to load Payment & Logistics analytics.';
    }
  }

  function renderAll(data) {
    if (!data) return;
    const meta = data.meta || {};
    const lbl = document.getElementById('pdMetaLabel');
    if (lbl) {
      lbl.textContent = `${meta.start_date || '—'} → ${meta.end_date || '—'} · vs ${meta.comp_label || meta.comp_type || 'M-1'}`;
    }

    renderKpis(data.kpis || {});
    renderVerdicts(data.verdicts || []);
    renderPaymentSection(data.payment_breakdown || [], data.platform_payment || []);
    renderDeliverySection(data.delivery_breakdown || [], data.delivery_trend || []);
    renderRegionalSection(data.provinces || [], data.regions || []);
    renderHeatmap(data.payment_delivery_matrix || [], data.payment_breakdown || [], data.delivery_breakdown || []);
  }

  function renderKpis(k) {
    const strip = document.getElementById('pdKpiStrip');
    if (!strip) return;
    const exGap = Number(k.ex_java_cancel_pct || 0) - Number(k.java_cancel_pct || 0);
    strip.innerHTML = `
      <div class="pd-kpi-cell">
        <div class="pd-kpi-top">
          <span class="pd-kpi-lbl">COD Dependency</span>
          <span class="pd-pill ${k.cod_cancel_pct >= 20 ? 'bad' : 'muted'} mono">CR ${(k.cod_cancel_pct || 0).toFixed(1)}%</span>
        </div>
        <div class="pd-kpi-val mono">${(k.cod_nmv_share_pct || 0).toFixed(1)}%</div>
        <div class="pd-kpi-sub mono">${(k.cod_order_share_pct || 0).toFixed(1)}% of net orders</div>
      </div>

      <div class="pd-kpi-cell">
        <div class="pd-kpi-top">
          <span class="pd-kpi-lbl">Paylater Share &amp; AOV</span>
          <span class="pd-pill orange mono">High Basket</span>
        </div>
        <div class="pd-kpi-val mono">${(k.paylater_nmv_share_pct || 0).toFixed(1)}%</div>
        <div class="pd-kpi-sub mono">AOV ${fmtRp(k.paylater_aov)} (avg ${fmtRp(k.overall_aov)})</div>
      </div>

      <div class="pd-kpi-cell">
        <div class="pd-kpi-top">
          <span class="pd-kpi-lbl">Fast Delivery (Instant + Same Day)</span>
          <span class="pd-pill good mono">Express</span>
        </div>
        <div class="pd-kpi-val mono">${(k.fast_delivery_share_pct || 0).toFixed(1)}%</div>
        <div class="pd-kpi-sub mono">Kargo share: ${(k.kargo_share_pct || 0).toFixed(1)}%</div>
      </div>

      <div class="pd-kpi-cell">
        <div class="pd-kpi-top">
          <span class="pd-kpi-lbl">Ex-Java NMV Share</span>
          <span class="pd-pill ${exGap >= 3 ? 'bad' : 'muted'} mono">${exGap >= 0 ? '+' : ''}${exGap.toFixed(1)}pp CR</span>
        </div>
        <div class="pd-kpi-val mono">${(k.ex_java_share_pct || 0).toFixed(1)}%</div>
        <div class="pd-kpi-sub mono">Ex-Java CR ${(k.ex_java_cancel_pct || 0).toFixed(1)}% vs Java ${(k.java_cancel_pct || 0).toFixed(1)}%</div>
      </div>

      <div class="pd-kpi-cell">
        <div class="pd-kpi-top">
          <span class="pd-kpi-lbl">Highest-Risk Payment</span>
          <span class="pd-pill ${k.highest_risk_payment_cr >= 22 ? 'bad' : 'warn'} mono">Alert</span>
        </div>
        <div class="pd-kpi-val mono">${(k.highest_risk_payment_cr || 0).toFixed(1)}%</div>
        <div class="pd-kpi-sub">${esc(k.highest_risk_payment || '—')} cancel rate</div>
      </div>

      <div class="pd-kpi-cell">
        <div class="pd-kpi-top">
          <span class="pd-kpi-lbl">Active Provinces &amp; Cancel</span>
          <span class="pd-pill muted mono">${fmtInt(k.active_provinces)} / 34</span>
        </div>
        <div class="pd-kpi-val mono">${(k.overall_cancel_pct || 0).toFixed(1)}%</div>
        <div class="pd-kpi-sub mono">${fmtInt(k.net_orders)} net / ${fmtInt(k.gross_orders)} gross orders</div>
      </div>
    `;
  }

  function renderVerdicts(cards) {
    const grid = document.getElementById('pdVerdictGrid');
    if (!grid) return;
    if (!cards.length) {
      grid.innerHTML = '<div style="grid-column:1/-1;text-align:center;padding:16px;color:var(--muted-foreground);font-size:.8rem;">No payment &amp; delivery diagnostics for selected filters.</div>';
      return;
    }
    const mitLbl = getLang() === 'id' ? 'Mitigasi' : 'Mitigation';
    const slashSvg = `
      <div class="jc-gcard-slash" aria-hidden="true">
        <svg viewBox="0 0 400 34" preserveAspectRatio="none">
          <polygon class="jc-gcard-slash-ribbon" points="0,17 400,2 400,14 0,32"></polygon>
          <polygon class="jc-gcard-slash-surface" points="0,32 400,14 400,34 0,34"></polygon>
        </svg>
      </div>`;

    grid.innerHTML = cards
      .map((c, idx) => {
        const off = (idx % 4) * 14;
        const toneCls = c.card_tone && c.card_tone !== 'default' ? ` tone-${esc(c.card_tone)}` : '';
        return `
          <article class="jc-gcard${toneCls}">
            <div class="jc-gcard-hero">
              <svg class="jc-gcard-wave" viewBox="0 0 320 180" preserveAspectRatio="none" aria-hidden="true">
                <path d="M-20,${120 - off} C60,${40 + off} 160,${150 - off} 340,${30 + off}" fill="none" stroke="#FFFFFF" stroke-width="1.5"/>
                <path d="M-20,${155 - off} C90,${75 + off} 190,${175 - off} 340,${68 + off}" fill="none" stroke="#FFFFFF" stroke-width="1.2"/>
              </svg>
              <div class="jc-gcard-top-row">
                <span class="jc-gcard-badge">${esc(pickLang(c, 'category'))}</span>
              </div>
              <div class="jc-gcard-val">${esc(c.highlight)}</div>
              <div class="jc-gcard-sub">${esc(pickLang(c, 'subtitle'))}</div>
              ${slashSvg}
            </div>
            <div class="jc-gcard-body">
              <p class="jc-gcard-desc">${esc(pickLang(c, 'verdict'))}</p>
              <div class="pd-gcard-mit">
                <span class="pd-gcard-mit-lbl">${mitLbl}</span>
                ${esc(pickLang(c, 'mitigation'))}
              </div>
              <div class="jc-gcard-foot align-end">
                <button type="button" class="jc-gcard-cta" data-pd-scroll="${esc(c.cta_scroll || '')}">
                  <span>${esc(pickLang(c, 'cta_label') || 'Inspect')}</span>
                  <i class="bi bi-arrow-right"></i>
                </button>
              </div>
            </div>
          </article>
        `;
      })
      .join('');

    grid.querySelectorAll('[data-pd-scroll]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const sel = btn.dataset.pdScroll;
        if (sel) document.querySelector(sel)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      });
    });
  }

  function renderPaymentSection(rows, platPay) {
    // 1. Combo chart: NMV (bars) + Cancel Rate % (line)
    const canvas = document.getElementById('pdPayAovCrChart');
    if (canvas && typeof Chart !== 'undefined') {
      destroyChart('payAovCr');
      const tc = themeColors();
      state.charts.payAovCr = new Chart(canvas.getContext('2d'), {
        type: 'bar',
        data: {
          labels: rows.map((r) => r.payment_type),
          datasets: [
            {
              label: 'AOV (Rp)',
              data: rows.map((r) => r.aov),
              backgroundColor: tc.orange1,
              borderRadius: 5,
              yAxisID: 'y',
              order: 2,
            },
            {
              type: 'line',
              label: 'Cancel Rate (%)',
              data: rows.map((r) => r.cancel_rate_pct),
              borderColor: tc.orange2,
              backgroundColor: tc.orange2,
              borderWidth: 2.2,
              pointRadius: 4,
              tension: 0.25,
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
              callbacks: {
                label: (ctx) => ctx.dataset.yAxisID === 'y1'
                  ? ` Cancel Rate: ${Number(ctx.parsed.y || 0).toFixed(2)}%`
                  : ` AOV: ${fmtRp(ctx.parsed.y)}`,
              },
            },
          },
          scales: {
            x: { grid: { display: false }, ticks: { color: tc.muted, font: { size: 11 } } },
            y: { position: 'left', grid: { color: tc.grid }, ticks: { color: tc.muted, font: { size: 11 }, callback: (v) => fmtRp(v) } },
            y1: { position: 'right', grid: { drawOnChartArea: false }, ticks: { color: tc.muted, font: { size: 11 }, callback: (v) => v + '%' } },
          },
        },
      });
    }

    // 2. Payment Economics Table
    const tbody = document.getElementById('pdPayTableBody');
    if (tbody) {
      tbody.innerHTML = rows.length
        ? rows
            .map((r) => {
              const g = r.nmv_growth_pct;
              const gHtml = g !== null && g !== undefined
                ? `<span class="pd-pill ${g >= 0 ? 'good' : 'bad'} mono">${g >= 0 ? '+' : ''}${Number(g).toFixed(1)}%</span>`
                : '<span class="pd-pill muted">—</span>';
              const crCls = r.cancel_rate_pct >= 25 ? 'bad' : (r.cancel_rate_pct >= 18 ? 'warn' : 'good');
              return `
                <tr>
                  <td><strong>${esc(r.payment_type)}</strong></td>
                  <td class="num mono"><strong>${fmtRp(r.nmv)}</strong></td>
                  <td class="num mono">${r.nmv_share_pct.toFixed(1)}%</td>
                  <td class="num">${gHtml}</td>
                  <td class="num mono">${fmtInt(r.net_orders)}</td>
                  <td class="num mono">${fmtRp(r.aov)}</td>
                  <td class="num mono">${r.abs.toFixed(2)}</td>
                  <td class="num"><span class="pd-pill ${crCls} mono">${r.cancel_rate_pct.toFixed(1)}%</span></td>
                  <td class="num mono" style="color:var(--muted-foreground);">${fmtRp(r.gmv_leakage)}</td>
                </tr>`;
            })
            .join('')
        : '<tr><td colspan="9" style="text-align:center;padding:18px;color:var(--muted-foreground);">No payment data.</td></tr>';
    }

    // 3. Platform x Payment Cards
    const ppGrid = document.getElementById('pdPlatPayGrid');
    if (ppGrid) {
      ppGrid.innerHTML = platPay.length
        ? platPay
            .map((pl) => {
              const top4 = (pl.payments || []).slice(0, 4);
              const icon = typeof window.renderPlatformIcon === 'function' ? window.renderPlatformIcon(pl.platform) : '';
              return `
                <div class="pd-pp-card">
                  <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;padding-bottom:6px;border-bottom:1px solid var(--border);">
                    <span style="display:inline-flex;align-items:center;gap:6px;font-weight:700;font-size:.82rem;">${icon}${esc(pl.platform)}</span>
                    <strong class="mono" style="font-size:.78rem;">${fmtRp(pl.total_nmv)}</strong>
                  </div>
                  ${top4
                    .map(
                      (p) => `
                    <div class="pd-pp-row">
                      <span>${esc(p.payment_type)} <span class="mono" style="color:var(--muted-foreground);">· CR ${p.cancel_rate_pct.toFixed(1)}%</span></span>
                      <strong class="mono">${p.share_pct.toFixed(1)}%</strong>
                    </div>`
                    )
                    .join('')}
                </div>`;
            })
            .join('')
        : '<div style="grid-column:1/-1;text-align:center;color:var(--muted-foreground);font-size:.78rem;">No platform payment breakdown.</div>';
    }
  }

  function renderDeliverySection(rows, trend) {
    const canvas = document.getElementById('pdDelTrendChart');
    if (canvas && typeof Chart !== 'undefined') {
      destroyChart('delTrend');
      const tc = themeColors();
      state.charts.delTrend = new Chart(canvas.getContext('2d'), {
        type: 'bar',
        data: {
          labels: trend.map((t) => t.label),
          datasets: [
            { label: 'Regular', data: trend.map((t) => t.Regular), backgroundColor: tc.orange1, stack: 'del', borderRadius: 2 },
            { label: 'Kargo', data: trend.map((t) => t.Kargo), backgroundColor: tc.orange2, stack: 'del', borderRadius: 2 },
            { label: 'Regular Hemat', data: trend.map((t) => t['Regular Hemat']), backgroundColor: tc.orange3, stack: 'del', borderRadius: 2 },
            { label: 'Instant / Same Day', data: trend.map((t) => t.Fast), backgroundColor: tc.orange4, stack: 'del', borderRadius: 2 },
            { label: 'Other', data: trend.map((t) => t.Other), backgroundColor: tc.zinc, stack: 'del', borderRadius: 2 },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          interaction: { mode: 'index', intersect: false },
          plugins: {
            legend: { position: 'bottom', labels: { boxWidth: 10, usePointStyle: true, color: tc.text, font: { size: 11 } } },
            tooltip: {
              backgroundColor: tc.tooltipBg,
              borderColor: tc.tooltipBorder,
              borderWidth: 1,
              titleColor: tc.tooltipTitle,
              bodyColor: tc.tooltipBody,
              callbacks: { label: (ctx) => ` ${ctx.dataset.label}: ${fmtRp(ctx.parsed.y)}` },
            },
          },
          scales: {
            x: { stacked: true, grid: { display: false }, ticks: { color: tc.muted, font: { size: 11 }, maxRotation: 0 } },
            y: { stacked: true, grid: { color: tc.grid }, ticks: { color: tc.muted, font: { size: 11 }, callback: (v) => fmtRp(v) } },
          },
        },
      });
    }

    const tbody = document.getElementById('pdDelTableBody');
    if (tbody) {
      tbody.innerHTML = rows.length
        ? rows
            .map((r) => {
              const g = r.nmv_growth_pct;
              const gHtml = g !== null && g !== undefined
                ? `<span class="pd-pill ${g >= 0 ? 'good' : 'bad'} mono">${g >= 0 ? '+' : ''}${Number(g).toFixed(1)}%</span>`
                : '<span class="pd-pill muted">—</span>';
              const crCls = r.cancel_rate_pct >= 25 ? 'bad' : (r.cancel_rate_pct >= 18 ? 'warn' : 'good');
              return `
                <tr>
                  <td><strong>${esc(r.delivery_category)}</strong></td>
                  <td class="num mono"><strong>${fmtRp(r.nmv)}</strong></td>
                  <td class="num mono">${r.nmv_share_pct.toFixed(1)}%</td>
                  <td class="num">${gHtml}</td>
                  <td class="num mono">${fmtInt(r.net_orders)}</td>
                  <td class="num mono">${fmtRp(r.aov)}</td>
                  <td class="num mono">${r.abs.toFixed(2)}</td>
                  <td class="num"><span class="pd-pill ${crCls} mono">${r.cancel_rate_pct.toFixed(1)}%</span></td>
                </tr>`;
            })
            .join('')
        : '<tr><td colspan="8" style="text-align:center;padding:18px;color:var(--muted-foreground);">No delivery data.</td></tr>';
    }
  }

  function renderRegionalSection(provinces, regions) {
    renderIndonesiaMap(provinces);

    // Region tiles
    const regEl = document.getElementById('pdRegionTiles');
    if (regEl) {
      regEl.innerHTML = (regions || [])
        .filter((r) => r.region !== 'Other')
        .slice(0, 6)
        .map(
          (r) => `
          <div class="pd-region-tile">
            <div style="display:flex;justify-content:space-between;gap:6px;">
              <strong>${esc(r.region)}</strong>
              <span class="mono" style="color:var(--primary);font-weight:700;">${r.nmv_share_pct.toFixed(1)}%</span>
            </div>
            <div class="mono" style="margin-top:3px;color:var(--muted-foreground);font-size:.7rem;">
              ${fmtRp(r.nmv)} · CR ${r.cancel_rate_pct.toFixed(1)}%
            </div>
          </div>`
        )
        .join('');
    }

    renderProvinceTable(provinces);
  }

  function renderProvinceTable(provinces) {
    const tbody = document.getElementById('pdProvTableBody');
    if (!tbody) return;
    const q = state.provSearch.trim().toLowerCase();
    const list = q
      ? provinces.filter((p) => p.short_name.toLowerCase().includes(q) || p.province.toLowerCase().includes(q) || p.region.toLowerCase().includes(q))
      : provinces;

    tbody.innerHTML = list.length
      ? list
          .map((p, idx) => {
            const crCls = p.cancel_rate_pct >= 22 ? 'bad' : (p.cancel_rate_pct >= 17 ? 'warn' : 'good');
            return `
              <tr>
                <td class="mono" style="color:var(--muted-foreground);">${idx + 1}</td>
                <td>
                  <strong>${esc(p.short_name)}</strong>
                  <div style="font-size:.68rem;color:var(--muted-foreground);">${esc(p.region)}</div>
                </td>
                <td class="num mono"><strong>${fmtRp(p.nmv)}</strong></td>
                <td class="num mono">${p.nmv_share_pct.toFixed(1)}%</td>
                <td class="num mono">${fmtInt(p.net_orders)}</td>
                <td class="num"><span class="pd-pill ${crCls} mono">${p.cancel_rate_pct.toFixed(1)}%</span></td>
                <td class="num mono">${p.cod_share_pct.toFixed(0)}%</td>
                <td style="font-size:.72rem;color:var(--muted-foreground);">${esc(p.top_payment)} · ${esc(p.top_delivery)}</td>
              </tr>`;
          })
          .join('')
      : '<tr><td colspan="8" style="text-align:center;padding:18px;color:var(--muted-foreground);">No provinces matched.</td></tr>';
  }

  function renderIndonesiaMap(provinces) {
    const dom = document.getElementById('pdIndonesiaMap');
    if (!dom || typeof window.echarts === 'undefined' || !state.geoRegistered) return;

    if (!state.charts.map) {
      state.charts.map = window.echarts.init(dom);
    }

    const tc = themeColors();
    const metric = state.mapMetric;
    const metricMeta = {
      nmv: { label: 'NMV (Rp)', fmt: (v) => fmtRp(v), ramp: tc.mapRamp },
      net_orders: { label: 'Net Orders', fmt: (v) => fmtInt(v), ramp: tc.mapRamp },
      aov: { label: 'AOV (Rp)', fmt: (v) => fmtRp(v), ramp: tc.mapRamp },
      cancel_rate_pct: { label: 'Cancel Rate (%)', fmt: (v) => Number(v || 0).toFixed(1) + '%', ramp: tc.crRamp },
      cod_share_pct: { label: 'COD Share (%)', fmt: (v) => Number(v || 0).toFixed(1) + '%', ramp: tc.mapRamp },
    }[metric] || { label: 'NMV (Rp)', fmt: (v) => fmtRp(v), ramp: tc.mapRamp };

    const seriesData = [];
    const lookupByGeo = {};
    let maxVal = 0;
    (provinces || []).forEach((p) => {
      if (!p.geo_name) return;
      const v = Number(p[metric] || 0);
      if (v > maxVal) maxVal = v;
      lookupByGeo[p.geo_name] = p;
      seriesData.push({ name: p.geo_name, value: v });
    });

    state.charts.map.setOption(
      {
        tooltip: {
          trigger: 'item',
          backgroundColor: tc.tooltipBg,
          borderColor: tc.tooltipBorder,
          borderWidth: 1,
          textStyle: { color: tc.tooltipBody, fontSize: 12 },
          formatter: (params) => {
            const p = lookupByGeo[params.name];
            if (!p) return `<strong>${esc(params.name)}</strong><br/>No sales recorded`;
            return `
              <div style="min-width:190px;">
                <div style="font-weight:700;margin-bottom:4px;">${esc(p.short_name)} <span style="font-weight:500;color:${tc.muted};">(${esc(p.region)})</span></div>
                <div>NMV: <strong>${fmtRp(p.nmv)}</strong> (${p.nmv_share_pct.toFixed(1)}%)</div>
                <div>Orders: <strong>${fmtInt(p.net_orders)}</strong> · AOV: <strong>${fmtRp(p.aov)}</strong></div>
                <div>Cancel Rate: <strong>${p.cancel_rate_pct.toFixed(1)}%</strong> · COD: <strong>${p.cod_share_pct.toFixed(1)}%</strong></div>
                <div style="margin-top:3px;font-size:11px;color:${tc.muted};">Top: ${esc(p.top_payment)} · ${esc(p.top_delivery)}</div>
              </div>`;
          },
        },
        visualMap: {
          min: 0,
          max: maxVal > 0 ? maxVal : 1,
          left: 10,
          bottom: 10,
          orient: 'horizontal',
          itemWidth: 12,
          itemHeight: 110,
          text: [metricMeta.fmt(maxVal), '0'],
          textStyle: { color: tc.muted, fontSize: 10 },
          inRange: { color: metricMeta.ramp },
          calculable: false,
        },
        series: [
          {
            name: metricMeta.label,
            type: 'map',
            map: 'indonesia',
            roam: true,
            zoom: 1.18,
            scaleLimit: { min: 1, max: 5 },
            itemStyle: {
              areaColor: tc.mapEmpty,
              borderColor: tc.mapBorder,
              borderWidth: 0.8,
            },
            emphasis: {
              label: { show: true, color: tc.tooltipBody, fontSize: 10, fontWeight: 600 },
              itemStyle: { areaColor: tc.orange1, borderColor: '#FFFFFF', borderWidth: 1.2 },
            },
            select: { disabled: true },
            data: seriesData,
          },
        ],
      },
      true
    );
  }

  function renderHeatmap(matrix, payRows, delRows) {
    const wrap = document.getElementById('pdHeatmapWrap');
    if (!wrap) return;
    if (!matrix || !matrix.length) {
      wrap.innerHTML = '<div style="padding:20px;text-align:center;color:var(--muted-foreground);font-size:.8rem;">No cross-dimensional matrix data.</div>';
      return;
    }

    const payments = payRows.map((r) => r.payment_type);
    const deliveries = delRows.map((r) => r.delivery_category);
    const cellMap = {};
    let maxVal = 0;
    const metric = state.hmMetric;

    matrix.forEach((c) => {
      const k = `${c.payment_type}||${c.delivery_category}`;
      cellMap[k] = c;
      const v = Number(c[metric] || 0);
      if (v > maxVal) maxVal = v;
    });

    const dark = document.documentElement.getAttribute('data-theme') === 'dark';

    function cellBg(cell) {
      if (!cell || !cell.gross_orders) return 'transparent';
      const v = Number(cell[metric] || 0);
      if (metric === 'cancel_rate_pct') {
        if (cell.gross_orders < 10) return 'transparent';
        if (v >= 30) return dark ? 'rgba(220,38,38,0.34)' : 'rgba(220,38,38,0.18)';
        if (v >= 20) return dark ? 'rgba(234,88,12,0.30)' : 'rgba(255,107,0,0.18)';
        if (v >= 14) return dark ? 'rgba(217,119,6,0.20)' : 'rgba(253,186,116,0.28)';
        return dark ? 'rgba(22,163,74,0.18)' : 'rgba(22,163,74,0.11)';
      }
      const ratio = maxVal > 0 ? Math.min(1, v / maxVal) : 0;
      const alpha = (0.06 + ratio * (dark ? 0.42 : 0.34)).toFixed(2);
      return `rgba(255, 107, 0, ${alpha})`;
    }

    function fmtCell(cell) {
      if (!cell || !cell.gross_orders) return '<span style="color:var(--muted-foreground);">—</span>';
      if (metric === 'cancel_rate_pct') {
        return `<span class="pd-hm-val mono">${cell.cancel_rate_pct.toFixed(1)}%</span><span class="pd-hm-sub mono">${fmtInt(cell.gross_orders)} ord</span>`;
      }
      if (metric === 'aov') {
        return `<span class="pd-hm-val mono">${fmtRp(cell.aov)}</span><span class="pd-hm-sub mono">${fmtInt(cell.net_orders)} ord</span>`;
      }
      return `<span class="pd-hm-val mono">${cell.nmv_share_pct.toFixed(1)}%</span><span class="pd-hm-sub mono">${fmtRp(cell.nmv)}</span>`;
    }

    const headCols = deliveries.map((d) => `<th>${esc(d)}</th>`).join('');
    const bodyRows = payments
      .map((p) => {
        const tds = deliveries
          .map((d) => {
            const cell = cellMap[`${p}||${d}`];
            const tip = cell
              ? `${p} × ${d} | NMV ${fmtRp(cell.nmv)} | Gross ${fmtInt(cell.gross_orders)} | CR ${cell.cancel_rate_pct.toFixed(1)}% | AOV ${fmtRp(cell.aov)}`
              : `${p} × ${d}: No orders`;
            return `<td style="background:${cellBg(cell)};" title="${esc(tip)}">${fmtCell(cell)}</td>`;
          })
          .join('');
        return `<tr><td>${esc(p)}</td>${tds}</tr>`;
      })
      .join('');

    wrap.innerHTML = `<table class="pd-hm-table"><thead><tr><th>Payment \\ Delivery</th>${headCols}</tr></thead><tbody>${bodyRows}</tbody></table>`;
  }

  async function exportExcel() {
    if (!state.apiUrl || !window.JCExcelExport) return;
    if (window.JCShowLoading) window.JCShowLoading('Exporting Payment & Logistics report…');
    try {
      const qs = currentQueryString({ export: '1' });
      const res = await fetch(`${state.apiUrl}?${qs}`);
      if (!res.ok) throw new Error('HTTP ' + res.status);
      const payload = await res.json();
      const rows = payload.rows || [];
      if (!rows.length) {
        if (window.BIToast) window.BIToast('No Payment & Logistics data to export.', 'warning');
        return;
      }
      await window.JCExcelExport.download({
        filename: `Payment_Delivery_Regional_${payload.start_date || ''}_to_${payload.end_date || ''}.xlsx`,
        sheetName: 'Payment_Delivery',
        columns: [
          { header: 'Platform', key: 'platform', type: 'text' },
          { header: 'Region', key: 'region', type: 'text' },
          { header: 'Province', key: 'province', type: 'text' },
          { header: 'Payment Type', key: 'payment_type', type: 'text' },
          { header: 'Delivery Category', key: 'delivery_category', type: 'text' },
          { header: 'NMV (Rp)', key: 'nmv', type: 'currency' },
          { header: 'GMV (Rp)', key: 'gmv', type: 'currency' },
          { header: 'Net Orders', key: 'net_orders', type: 'int' },
          { header: 'Gross Orders', key: 'gross_orders', type: 'int' },
          { header: 'Cancel Orders', key: 'cancel_orders', type: 'int' },
          { header: 'Cancel Rate (%)', key: 'cancel_rate_pct', type: 'number' },
          { header: 'AOV (Rp)', key: 'aov', type: 'currency' },
          { header: 'ABS', key: 'abs', type: 'dec2' },
        ],
        rows,
      });
      if (window.BIToast) window.BIToast(`Exported ${rows.length.toLocaleString('en-US')} Payment & Logistics rows.`, 'success');
    } catch (err) {
      console.error('PD export failed:', err);
      if (window.BIToast) window.BIToast('Failed to export Payment & Logistics data.', 'error');
    } finally {
      if (window.JCHideLoading) window.JCHideLoading();
    }
  }

  function resizeAll() {
    if (state.charts.map) {
      try { state.charts.map.resize(); } catch (e) {}
    }
  }

  function bindControls() {
    document.getElementById('pdExcludeOthers')?.addEventListener('change', (e) => {
      state.excludeOthers = !!e.target.checked;
      loadData(true);
    });

    document.getElementById('pdExportExcelBtn')?.addEventListener('click', exportExcel);

    document.querySelectorAll('#pdMapMetricSeg button').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.mapMetric = btn.dataset.metric;
        document.querySelectorAll('#pdMapMetricSeg button').forEach((b) => b.classList.toggle('active', b === btn));
        if (state.data) renderIndonesiaMap(state.data.provinces || []);
      });
    });

    document.querySelectorAll('#pdHmMetricSeg button').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.hmMetric = btn.dataset.metric;
        document.querySelectorAll('#pdHmMetricSeg button').forEach((b) => b.classList.toggle('active', b === btn));
        if (state.data) renderHeatmap(state.data.payment_delivery_matrix || [], state.data.payment_breakdown || [], state.data.delivery_breakdown || []);
      });
    });

    document.getElementById('pdProvSearch')?.addEventListener('input', (e) => {
      state.provSearch = e.target.value;
      if (state.data) renderProvinceTable(state.data.provinces || []);
    });

    document.addEventListener('bithemechange', () => {
      if (state.data) renderAll(state.data);
    });
    document.addEventListener('bilangchange', () => {
      if (state.data) renderVerdicts(state.data.verdicts || []);
    });
    window.addEventListener('resize', resizeAll);
  }

  window.BPPaymentDelivery = {
    init(opts) {
      state.apiUrl = opts.apiUrl || '';
      state.geoJsonUrl = opts.geoJsonUrl || state.geoJsonUrl;
      state.getFilterParams = opts.getFilterParams || null;
      bindControls();
    },
    ensureLoaded() {
      loadData(false);
    },
    onFilterChanged(isTabActive) {
      state.loadedKey = null;
      if (isTabActive) loadData(true);
    },
    resize: resizeAll,
  };
})(window);
