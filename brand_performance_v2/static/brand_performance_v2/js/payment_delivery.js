(function (window) {
  'use strict';

  const state = {
    apiUrl: '',
    districtGeoJsonUrl: '/static/maps/indonesia-districts.geojson?v=4',
    provinceGeoJsonUrl: '/static/maps/indonesia-provinces-wgs84.geojson?v=2',
    getFilterParams: null,
    loadedKey: null,
    data: null,
    excludeOthers: false,
    mapLevel: 'district',   // 'district' | 'province'
    mapMetric: 'nmv',       // nmv | net_orders | aov | cancel_rate_pct | cod_share_pct | fast_delivery_share_pct
    hmMetric: 'cancel_rate_pct', // cancel_rate_pct | nmv_share_pct | aov
    provSearch: '',
    filterProvince: null,   // optional province filter when drilling from Provinces -> Districts
    selectedGeoKey: null,
    selectedGeoLabel: null,
    focusedProv: null,      // { geoName, province, label } when a province is clicked in province mode
    abortCtrl: null,
    geoRegistered: { district: false, province: false },
    geoLoading: { district: null, province: null },
    boundsByLevel: { district: {}, province: {} },
    centroidsByLevel: { district: {}, province: {} },
    charts: {
      payAovCr: null,
      delTrend: null,
      map: null,
    },
  };

  const DEFAULT_CAMERA = { center: [118.0, -2.2], zoom: 1.18 };

  function isConf() {
    try {
      return typeof window.isConfidentialActive === 'function' && window.isConfidentialActive();
    } catch (_) {
      return false;
    }
  }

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
    if (isConf()) return 'Rp •••';
    const n = Number(val || 0);
    const abs = Math.abs(n);
    if (abs >= 1e9) return 'Rp ' + (n / 1e9).toFixed(2) + 'B';
    if (abs >= 1e6) return 'Rp ' + (n / 1e6).toFixed(1) + 'M';
    if (abs >= 1e3) return 'Rp ' + Math.round(n / 1e3).toLocaleString('en-US') + 'K';
    return 'Rp ' + Math.round(n).toLocaleString('en-US');
  }

  function fmtInt(val) {
    if (isConf()) return '•••';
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
      mapEmpty: dark ? '#2C3545' : '#FFFFFF',
      mapBorder: dark ? '#4B5870' : '#94A3B8',
      mapRamp: dark
        ? ['#3B485E', '#9A3412', '#EA580C', '#FF6B00', '#FDBA74']
        : ['#FFEDD5', '#FDBA74', '#FB923C', '#FF6B00', '#9A3412'],
      crRamp: dark
        ? ['#1E293B', '#78350F', '#D97706', '#DC2626', '#991B1B']
        : ['#D1FAE5', '#FEF08A', '#F59E0B', '#EF4444', '#991B1B'],
      fastRamp: dark
        ? ['#1E293B', '#065F46', '#059669', '#10B981', '#34D399']
        : ['#F1F5F9', '#A7F3D0', '#34D399', '#10B981', '#047857'],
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

  function computeFeatureGeoStats(level, geo) {
    const bmap = {};
    const cmap = {};
    if (!geo || !Array.isArray(geo.features)) return;
    geo.features.forEach((ft) => {
      const name = ft?.properties?.name;
      if (!name || !ft.geometry) return;
      let minLon = Infinity, maxLon = -Infinity, minLat = Infinity, maxLat = -Infinity;
      const visit = (coords) => {
        if (!Array.isArray(coords) || !coords.length) return;
        if (typeof coords[0] === 'number' && typeof coords[1] === 'number') {
          const lon = coords[0], lat = coords[1];
          if (lon < minLon) minLon = lon;
          if (lon > maxLon) maxLon = lon;
          if (lat < minLat) minLat = lat;
          if (lat > maxLat) maxLat = lat;
        } else {
          for (let i = 0; i < coords.length; i++) visit(coords[i]);
        }
      };
      visit(ft.geometry.coordinates);
      if (isFinite(minLon) && isFinite(minLat)) {
        const cLon = (minLon + maxLon) / 2;
        const cLat = (minLat + maxLat) / 2;
        bmap[name] = {
          center: [cLon, cLat],
          spanLon: Math.max(0.05, maxLon - minLon),
          spanLat: Math.max(0.05, maxLat - minLat),
        };
        cmap[name] = [cLon, cLat];
      }
    });
    state.boundsByLevel[level] = bmap;
    state.centroidsByLevel[level] = cmap;
  }

  async function ensureGeoJson(level) {
    const lv = level === 'province' ? 'province' : 'district';
    if (state.geoRegistered[lv]) return true;
    if (typeof window.echarts === 'undefined') return false;
    if (state.geoLoading[lv]) return state.geoLoading[lv];

    const url = lv === 'district' ? state.districtGeoJsonUrl : state.provinceGeoJsonUrl;
    const mapName = lv === 'district' ? 'pd_indonesia_districts' : 'pd_indonesia_provinces';

    state.geoLoading[lv] = fetch(url)
      .then((r) => r.json())
      .then((geo) => {
        if (geo && Array.isArray(geo.features)) {
          geo.features = geo.features.filter((ft) => ft && ft.properties && ft.properties.name);
        }
        computeFeatureGeoStats(lv, geo);
        window.echarts.registerMap(mapName, geo);
        state.geoRegistered[lv] = true;
        return true;
      })
      .catch((err) => {
        console.error('Failed to load Payment & Logistics GeoJSON:', lv, err);
        return false;
      });
    return state.geoLoading[lv];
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
    if (loadingNote) loadingNote.textContent = 'Loading payment, logistics & 514-district regional analytics…';

    try {
      const [res] = await Promise.all([
        fetch(`${state.apiUrl}?${qs}`, { signal: state.abortCtrl.signal }),
        ensureGeoJson(state.mapLevel),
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
    renderRegionalSection(data.provinces || [], data.districts || [], data.regions || []);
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
          <span class="pd-kpi-lbl">Active Districts &amp; Cancel</span>
          <span class="pd-pill muted mono">${fmtInt(k.active_districts || 0)} / 514 · ${fmtInt(k.active_provinces)} Prov</span>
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

  function updateMapFocusPill(label, showDrill) {
    const pill = document.getElementById('pdMapFocusPill');
    const nameEl = document.getElementById('pdMapFocusName');
    const drillBtn = document.getElementById('pdMapDrillBtn');
    if (!pill || !nameEl) return;
    if (label) {
      nameEl.textContent = label;
      pill.classList.add('is-visible');
      if (drillBtn) drillBtn.style.display = showDrill ? 'inline-flex' : 'none';
    } else {
      pill.classList.remove('is-visible');
      if (drillBtn) drillBtn.style.display = 'none';
    }
  }

  function updateProvFilterChip() {
    const chip = document.getElementById('pdProvFilterChip');
    const nameEl = document.getElementById('pdProvFilterChipName');
    if (!chip || !nameEl) return;
    if (state.mapLevel === 'district' && state.filterProvince) {
      nameEl.textContent = state.filterProvince;
      chip.classList.add('is-visible');
    } else {
      chip.classList.remove('is-visible');
    }
  }

  function buildFocusPinData(level, key, label) {
    if (!key) return [];
    const pt = state.centroidsByLevel[level]?.[key];
    if (!pt) return [];
    return [{ name: label || key, value: [pt[0], pt[1], 1] }];
  }

  function flyToEntity(level, key, label) {
    const chart = state.charts.map;
    if (!chart || !key) return;
    const b = state.boundsByLevel[level]?.[key];
    if (!b) return;
    const zoomLon = 42.0 / Math.max(b.spanLon * 2.5, 0.35);
    const zoomLat = 16.0 / Math.max(b.spanLat * 2.5, 0.35);
    const maxZ = level === 'district' ? 18 : 7.5;
    const minZ = level === 'district' ? 4.5 : 2.6;
    const targetZoom = Math.max(minZ, Math.min(maxZ, Math.min(zoomLon, zoomLat)));
    const pinData = buildFocusPinData(level, key, label);
    chart.setOption({
      geo: [{ center: b.center, zoom: targetZoom }],
      series: [{ id: 'focus_pin', data: pinData }],
    }, false);
  }

  function zoomMapBy(factor) {
    const chart = state.charts.map;
    if (!chart) return;
    const opt = chart.getOption();
    const g = opt?.geo?.[0];
    if (!g) return;
    const nextZoom = Math.max(1.0, Math.min(28, Number(g.zoom || 1.18) * factor));
    chart.setOption({ geo: [{ center: g.center || DEFAULT_CAMERA.center, zoom: nextZoom }] }, false);
  }

  function resetMapView() {
    state.selectedGeoKey = null;
    state.selectedGeoLabel = null;
    state.focusedProv = null;
    updateMapFocusPill(null, false);
    if (state.charts.map) {
      state.charts.map.setOption({
        geo: [{ center: DEFAULT_CAMERA.center, zoom: DEFAULT_CAMERA.zoom }],
        series: [{ id: 'focus_pin', data: [] }],
      }, false);
    }
    highlightLeaderboardRow(null);
  }

  function highlightLeaderboardRow(key) {
    const tbody = document.getElementById('pdProvTableBody');
    if (!tbody) return;
    tbody.querySelectorAll('tr.is-selected').forEach((tr) => tr.classList.remove('is-selected'));
    if (key) {
      const target = tbody.querySelector(`tr[data-geo-key="${CSS.escape(key)}"]`);
      if (target) target.classList.add('is-selected');
    }
  }

  function renderRegionalSection(provinces, districts, regions) {
    renderIndonesiaMap({ preserveCamera: false });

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

    renderGeoLeaderboard();
  }

  function renderGeoLeaderboard() {
    const tbody = document.getElementById('pdProvTableBody');
    if (!tbody || !state.data) return;

    const isDist = state.mapLevel === 'district';
    const titleEl = document.getElementById('pdGeoTableTitle');
    const subEl = document.getElementById('pdGeoTableSub');
    const colEl = document.getElementById('pdGeoColLabel');
    const searchEl = document.getElementById('pdProvSearch');
    if (titleEl) titleEl.textContent = isDist ? 'Region Rollup & District Leaderboard' : 'Region Rollup & Province Leaderboard';
    if (subEl) subEl.textContent = isDist
      ? 'Click any Kab/Kota to fly on the map · Hover to highlight polygon'
      : 'Island cluster share and full 34-province breakdown';
    if (colEl) colEl.textContent = isDist ? 'District' : 'Province';
    if (searchEl) searchEl.placeholder = isDist ? 'Search district or province…' : 'Search province…';
    updateProvFilterChip();

    const q = state.provSearch.trim().toLowerCase();
    let list;
    if (isDist) {
      list = (state.data.districts || []).slice();
      if (state.filterProvince) {
        list = list.filter((d) => d.province === state.filterProvince || d.short_province === state.filterProvince);
      }
      if (q) {
        list = list.filter(
          (d) =>
            (d.name || '').toLowerCase().includes(q) ||
            (d.short_province || '').toLowerCase().includes(q) ||
            (d.province || '').toLowerCase().includes(q) ||
            (d.region || '').toLowerCase().includes(q) ||
            (d.code || '').includes(q)
        );
      }
      list = list.slice(0, 120);
    } else {
      list = (state.data.provinces || []).slice();
      if (q) {
        list = list.filter(
          (p) =>
            (p.short_name || '').toLowerCase().includes(q) ||
            (p.province || '').toLowerCase().includes(q) ||
            (p.region || '').toLowerCase().includes(q)
        );
      }
    }

    tbody.innerHTML = list.length
      ? list
          .map((item, idx) => {
            const crCls = item.cancel_rate_pct >= 22 ? 'bad' : (item.cancel_rate_pct >= 17 ? 'warn' : 'good');
            const geoKey = isDist ? item.code : (item.geo_name || '');
            const primaryLbl = isDist ? item.name : item.short_name;
            const subLbl = isDist ? `${item.short_province} · ${item.region}` : item.region;
            const selected = state.selectedGeoKey && geoKey === state.selectedGeoKey;
            return `
              <tr class="pd-geo-row${selected ? ' is-selected' : ''}" data-geo-key="${esc(geoKey)}" data-geo-label="${esc(primaryLbl)}" data-prov-name="${esc(item.province || '')}">
                <td class="mono" style="color:var(--muted-foreground);">${idx + 1}</td>
                <td>
                  <strong>${esc(primaryLbl)}</strong>
                  <div style="font-size:.68rem;color:var(--muted-foreground);">${esc(subLbl)}</div>
                </td>
                <td class="num mono"><strong>${fmtRp(item.nmv)}</strong></td>
                <td class="num mono">${Number(item.nmv_share_pct || 0).toFixed(1)}%</td>
                <td class="num mono">${fmtInt(item.net_orders)}</td>
                <td class="num"><span class="pd-pill ${crCls} mono">${Number(item.cancel_rate_pct || 0).toFixed(1)}%</span></td>
                <td class="num mono">${Number(item.cod_share_pct || 0).toFixed(0)}%</td>
                <td style="font-size:.72rem;color:var(--muted-foreground);">${esc(item.top_payment)} · ${esc(item.top_delivery)}</td>
              </tr>`;
          })
          .join('')
      : `<tr><td colspan="8" style="text-align:center;padding:18px;color:var(--muted-foreground);">No ${isDist ? 'districts' : 'provinces'} matched.</td></tr>`;

    tbody.querySelectorAll('tr.pd-geo-row').forEach((tr) => {
      const geoKey = tr.getAttribute('data-geo-key');
      const geoLabel = tr.getAttribute('data-geo-label');
      const provName = tr.getAttribute('data-prov-name');
      tr.addEventListener('click', () => {
        if (!geoKey) return;
        state.selectedGeoKey = geoKey;
        state.selectedGeoLabel = geoLabel;
        if (state.mapLevel === 'province') {
          state.focusedProv = { geoName: geoKey, province: provName, label: geoLabel };
          updateMapFocusPill(geoLabel, true);
        } else {
          state.focusedProv = null;
          updateMapFocusPill(geoLabel, false);
        }
        highlightLeaderboardRow(geoKey);
        flyToEntity(state.mapLevel, geoKey, geoLabel);
      });
      tr.addEventListener('mouseenter', () => {
        if (geoKey && state.charts.map) {
          try { state.charts.map.dispatchAction({ type: 'highlight', seriesIndex: 0, name: geoKey }); } catch (_) {}
        }
      });
      tr.addEventListener('mouseleave', () => {
        if (geoKey && state.charts.map) {
          try { state.charts.map.dispatchAction({ type: 'downplay', seriesIndex: 0, name: geoKey }); } catch (_) {}
        }
      });
    });
  }

  async function renderIndonesiaMap(opts = {}) {
    const dom = document.getElementById('pdIndonesiaMap');
    if (!dom || typeof window.echarts === 'undefined' || !state.data) return;

    const lv = state.mapLevel;
    const ok = await ensureGeoJson(lv);
    if (!ok) return;

    const titleEl = document.getElementById('pdMapTitle');
    if (titleEl) {
      titleEl.textContent = lv === 'district'
        ? 'Indonesia 514-District Choropleth Map'
        : 'Indonesia 34-Province Choropleth Map';
    }

    if (!state.charts.map) {
      state.charts.map = window.echarts.init(dom);
      state.charts.map.on('click', (params) => {
        if (!params || !params.data) return;
        const d = params.data.raw;
        if (!d) return;
        if (state.mapLevel === 'district') {
          state.selectedGeoKey = d.code;
          state.selectedGeoLabel = d.name;
          state.focusedProv = null;
          updateMapFocusPill(`${d.name} (${d.short_province})`, false);
          highlightLeaderboardRow(d.code);
          flyToEntity('district', d.code, d.name);
        } else {
          state.selectedGeoKey = d.geo_name;
          state.selectedGeoLabel = d.short_name;
          state.focusedProv = { geoName: d.geo_name, province: d.province, label: d.short_name };
          updateMapFocusPill(d.short_name, true);
          highlightLeaderboardRow(d.geo_name);
          flyToEntity('province', d.geo_name, d.short_name);
        }
      });
    }

    // Preserve current camera if requested
    let camCenter = DEFAULT_CAMERA.center;
    let camZoom = DEFAULT_CAMERA.zoom;
    if (opts.preserveCamera) {
      try {
        const curGeo = state.charts.map.getOption()?.geo?.[0];
        if (curGeo && curGeo.center) camCenter = curGeo.center;
        if (curGeo && curGeo.zoom) camZoom = curGeo.zoom;
      } catch (_) {}
    }

    const tc = themeColors();
    const metric = state.mapMetric;
    const metricMeta = {
      nmv: { label: 'NMV (Rp)', fmt: (v) => fmtRp(v), ramp: tc.mapRamp },
      net_orders: { label: 'Net Orders', fmt: (v) => fmtInt(v), ramp: tc.mapRamp },
      aov: { label: 'AOV (Rp)', fmt: (v) => fmtRp(v), ramp: tc.mapRamp },
      cancel_rate_pct: { label: 'Cancel Rate (%)', fmt: (v) => Number(v || 0).toFixed(1) + '%', ramp: tc.crRamp },
      cod_share_pct: { label: 'COD Share (%)', fmt: (v) => Number(v || 0).toFixed(1) + '%', ramp: tc.mapRamp },
      fast_delivery_share_pct: { label: 'Fast Delivery (%)', fmt: (v) => Number(v || 0).toFixed(1) + '%', ramp: tc.fastRamp },
    }[metric] || { label: 'NMV (Rp)', fmt: (v) => fmtRp(v), ramp: tc.mapRamp };

    const rows = lv === 'district' ? (state.data.districts || []) : (state.data.provinces || []);
    const seriesData = [];
    const lookupByKey = {};
    const vals = [];

    rows.forEach((r) => {
      const key = lv === 'district' ? r.code : r.geo_name;
      if (!key) return;
      const v = Number(r[metric] || 0);
      vals.push(v);
      lookupByKey[key] = r;
      seriesData.push({ name: key, value: v, raw: r });
    });

    // Use P96 cap for skew-heavy metrics (nmv, net_orders) so Tier-2 cities stay distinct
    let maxVal = 1;
    if (vals.length) {
      const sorted = vals.slice().sort((a, b) => a - b);
      if (metric === 'nmv' || metric === 'net_orders') {
        const p96 = sorted[Math.min(sorted.length - 1, Math.floor(sorted.length * 0.96))];
        maxVal = Math.max(p96 || sorted[sorted.length - 1] || 1, 1);
      } else if (metric === 'cancel_rate_pct') {
        maxVal = Math.min(50, Math.max(25, sorted[Math.floor(sorted.length * 0.95)] || 35));
      } else {
        maxVal = Math.max(sorted[sorted.length - 1] || 1, 1);
      }
    }

    const mapName = lv === 'district' ? 'pd_indonesia_districts' : 'pd_indonesia_provinces';
    const vmBg = tc.dark ? 'rgba(24, 24, 27, 0.92)' : 'rgba(255, 255, 255, 0.94)';
    const vmBorder = tc.dark ? '#3F3F46' : '#CBD5E1';
    const vmText = tc.dark ? '#D4D4D8' : '#334155';

    state.charts.map.setOption(
      {
        backgroundColor: 'transparent',
        animationDurationUpdate: 360,
        animationEasingUpdate: 'cubicOut',
        tooltip: {
          trigger: 'item',
          confine: true,
          backgroundColor: tc.tooltipBg,
          borderColor: tc.tooltipBorder,
          borderWidth: 1,
          padding: [10, 12],
          textStyle: { color: tc.tooltipBody, fontSize: 12 },
          extraCssText: tc.dark
            ? 'box-shadow: 0 10px 28px rgba(0,0,0,0.55); border-radius: 8px; pointer-events: none;'
            : 'box-shadow: 0 10px 28px rgba(15,23,42,0.14); border-radius: 8px; pointer-events: none;',
          formatter: (params) => {
            const r = lookupByKey[params.name];
            if (!r) return `<div style="font-weight:700;">${esc(params.name)}</div><div style="opacity:.7;font-size:11px;">No orders in selected period</div>`;
            const head = lv === 'district' ? r.name : r.short_name;
            const sub = lv === 'district' ? `${r.short_province} · ${r.region}` : r.region;
            return `
              <div style="min-width:205px;">
                <div style="font-weight:700;font-size:12.5px;margin-bottom:2px;">${esc(head)}</div>
                <div style="font-size:11px;opacity:.7;margin-bottom:6px;">${esc(sub)}</div>
                <div style="display:flex;justify-content:space-between;gap:12px;"><span>NMV</span><b>${fmtRp(r.nmv)} (${Number(r.nmv_share_pct || 0).toFixed(1)}%)</b></div>
                <div style="display:flex;justify-content:space-between;gap:12px;"><span>Orders · AOV</span><b>${fmtInt(r.net_orders)} · ${fmtRp(r.aov)}</b></div>
                <div style="display:flex;justify-content:space-between;gap:12px;"><span>Cancel Rate</span><b>${Number(r.cancel_rate_pct || 0).toFixed(1)}%</b></div>
                <div style="display:flex;justify-content:space-between;gap:12px;"><span>COD Share / CR</span><b>${Number(r.cod_share_pct || 0).toFixed(1)}% · CR ${Number(r.cod_cancel_pct || 0).toFixed(1)}%</b></div>
                <div style="display:flex;justify-content:space-between;gap:12px;"><span>Fast Delivery</span><b>${Number(r.fast_delivery_share_pct || 0).toFixed(1)}%</b></div>
                <div style="margin-top:4px;font-size:11px;color:${tc.muted};">Top Mix: ${esc(r.top_payment)} · ${esc(r.top_delivery)}</div>
              </div>`;
          },
        },
        geo: {
          map: mapName,
          roam: true,
          center: camCenter,
          zoom: camZoom,
          scaleLimit: { min: 1.0, max: 28 },
          selectedMode: false,
          itemStyle: {
            areaColor: tc.mapEmpty,
            borderColor: tc.mapBorder,
            borderWidth: lv === 'district' ? 0.65 : 1.0,
          },
          emphasis: {
            label: { show: false },
            itemStyle: {
              areaColor: '#FF6B00',
              borderColor: tc.dark ? '#FFFFFF' : '#18181B',
              borderWidth: 1.4,
            },
          },
        },
        visualMap: {
          min: 0,
          max: maxVal,
          left: 12,
          bottom: 12,
          orient: 'horizontal',
          itemWidth: 10,
          itemHeight: 110,
          backgroundColor: vmBg,
          borderColor: vmBorder,
          borderWidth: 1,
          borderRadius: 6,
          padding: [6, 10],
          text: [metricMeta.fmt(maxVal), '0'],
          textStyle: { color: vmText, fontSize: 10, fontWeight: 600 },
          inRange: { color: metricMeta.ramp },
          calculable: false,
        },
        series: [
          {
            name: metricMeta.label,
            type: 'map',
            geoIndex: 0,
            data: seriesData,
          },
          {
            id: 'focus_pin',
            name: 'Selected',
            type: 'scatter',
            coordinateSystem: 'geo',
            silent: true,
            zlevel: 3,
            symbolSize: 10,
            itemStyle: {
              color: '#18181B',
              borderColor: '#FFFFFF',
              borderWidth: 2.2,
            },
            label: {
              show: true,
              position: 'top',
              distance: 6,
              color: '#FFFFFF',
              backgroundColor: '#18181B',
              padding: [3, 7],
              borderRadius: 4,
              fontSize: 10,
              fontWeight: 600,
            },
            data: buildFocusPinData(lv, state.selectedGeoKey, state.selectedGeoLabel),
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
          { header: 'District Code', key: 'district_code', type: 'text' },
          { header: 'District', key: 'district_clean', type: 'text' },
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

    document.querySelectorAll('#pdMapLevelSeg button').forEach((btn) => {
      btn.addEventListener('click', () => {
        const nextLv = btn.dataset.level === 'province' ? 'province' : 'district';
        if (nextLv === state.mapLevel) return;
        state.mapLevel = nextLv;
        state.selectedGeoKey = null;
        state.selectedGeoLabel = null;
        state.focusedProv = null;
        if (nextLv === 'province') state.filterProvince = null;
        document.querySelectorAll('#pdMapLevelSeg button').forEach((b) => b.classList.toggle('active', b === btn));
        updateMapFocusPill(null, false);
        if (state.data) {
          renderIndonesiaMap({ preserveCamera: true });
          renderGeoLeaderboard();
        }
      });
    });

    document.querySelectorAll('#pdMapMetricSeg button').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.mapMetric = btn.dataset.metric;
        document.querySelectorAll('#pdMapMetricSeg button').forEach((b) => b.classList.toggle('active', b === btn));
        if (state.data) renderIndonesiaMap({ preserveCamera: true });
      });
    });

    document.getElementById('pdZoomInBtn')?.addEventListener('click', () => zoomMapBy(1.65));
    document.getElementById('pdZoomOutBtn')?.addEventListener('click', () => zoomMapBy(1 / 1.65));
    document.getElementById('pdZoomResetBtn')?.addEventListener('click', resetMapView);
    document.getElementById('pdMapResetFocusBtn')?.addEventListener('click', resetMapView);

    document.getElementById('pdMapDrillBtn')?.addEventListener('click', async () => {
      if (!state.focusedProv) return;
      const fp = state.focusedProv;
      state.mapLevel = 'district';
      state.filterProvince = fp.province;
      state.selectedGeoKey = null;
      state.selectedGeoLabel = null;
      state.focusedProv = null;
      document.querySelectorAll('#pdMapLevelSeg button').forEach((b) => {
        b.classList.toggle('active', b.dataset.level === 'district');
      });
      updateMapFocusPill(`${fp.label} Districts`, false);
      await renderIndonesiaMap({ preserveCamera: true });
      renderGeoLeaderboard();
      // Zoom smoothly to the drilled province's bounding box
      const pb = state.boundsByLevel.province?.[fp.geoName];
      if (pb && state.charts.map) {
        const z = Math.max(3.2, Math.min(9.5, Math.min(42 / Math.max(pb.spanLon * 2.1, 0.5), 16 / Math.max(pb.spanLat * 2.1, 0.5))));
        state.charts.map.setOption({ geo: [{ center: pb.center, zoom: z }] }, false);
      }
    });

    document.getElementById('pdProvFilterClearBtn')?.addEventListener('click', () => {
      state.filterProvince = null;
      renderGeoLeaderboard();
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
      if (state.data) renderGeoLeaderboard();
    });

    document.addEventListener('bithemechange', () => {
      if (state.data) {
        renderPaymentSection(state.data.payment_breakdown || [], state.data.platform_payment || []);
        renderDeliverySection(state.data.delivery_breakdown || [], state.data.delivery_trend || []);
        renderIndonesiaMap({ preserveCamera: true });
        renderHeatmap(state.data.payment_delivery_matrix || [], state.data.payment_breakdown || [], state.data.delivery_breakdown || []);
      }
    });
    document.addEventListener('bilangchange', () => {
      if (state.data) renderVerdicts(state.data.verdicts || []);
    });
    window.addEventListener('resize', resizeAll);
  }

  window.BPPaymentDelivery = {
    init(opts) {
      state.apiUrl = opts.apiUrl || '';
      if (opts.districtGeoJsonUrl) state.districtGeoJsonUrl = opts.districtGeoJsonUrl;
      if (opts.provinceGeoJsonUrl) state.provinceGeoJsonUrl = opts.provinceGeoJsonUrl;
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
