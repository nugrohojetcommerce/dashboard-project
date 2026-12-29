/**
 * Brand Performance v2 — Geo & 514-District Intelligence Module (Sales Analytics)
 * Powers:
 *  - Hairline KPI Strip + 3 Signal Orange Executive Verdict & Mitigation Cards (.jc-gcard)
 *  - Interactive Indonesia 514-District <-> 34-Province ECharts Choropleth Map + Region Zoom + Metric Switcher
 *  - Live District Inspector Panel (KPIs vs National, Platform Split, Top Local Hero SKUs)
 *  - District Efficiency Matrix (4-Quadrant Scatter Plot with switchable Y-axis)
 *  - District x SKU Intelligence (Local Hero SKUs + SKU White-Space Finder)
 *  - Searchable, Filterable, Sortable, Paginated 512-District Leaderboard + Excel Export
 */
(function (global) {
  'use strict';

  let cfg = null;
  let overviewData = null;
  let isLoaded = false;
  let isLoading = false;
  let abortOverview = null;
  let abortDetail = null;

  let mapChart = null;
  let scatterChart = null;
  let sfMapChart = null;
  let tierTrendChart = null;
  let inspTrendChart = null;
  let registeredDistrictsMap = false;
  let registeredProvincesMap = false;
  const centroidsByLevel = { district: {}, province: {} };

  // Compare & Drilldown state
  let tierTrendMode = 'share';       // 'share' | 'nmv'
  let compareCodes = [];             // up to 3 BPS district codes
  let focusedGeoProv = null;         // { geoName, province, label } for 1-click Province -> District drilldown
  let focusedSfProv = null;

  const PLAT_COLORS = {
    Shopee: '#FF6B00',
    Tiktok: '#18181B',
    Tokopedia: '#16A34A',
    Lazada: '#2563EB',
    Other: '#94A3B8',
  };
  const PLAT_CODE_IDX = { Shopee: 1, Tiktok: 2, Tokopedia: 3, Lazada: 4, Other: 5 };

  const MAP_STYLE_KEY = 'bp2_geo_map_style';
  const VALID_STYLES = ['choropleth', 'bubble'];
  let mapStyle = 'choropleth';
  try {
    const saved = localStorage.getItem(MAP_STYLE_KEY);
    if (saved && VALID_STYLES.includes(saved)) mapStyle = saved;
  } catch (_) {}

  // Dual-flow mode: 'geo' (Geo-First) | 'sku' (SKU-First)
  let flowMode = 'geo';

  // Interactive UI state (Geo-First)
  let mapLevel = 'district';         // 'district' | 'province'
  let mapMetric = 'nmv';             // 'nmv' | 'nmv_growth' | 'cancel_rate_pct' | 'rebate_pct' | 'orders_per_buyer'
  let mapZoomPreset = 'all';         // 'all' | 'jabodetabek' | 'java' | 'sumatra' | 'kalimantan' | 'sulawesi' | 'east'
  let scatterYAxis = 'cancel_rate_pct'; // 'cancel_rate_pct' | 'rebate_pct' | 'orders_per_buyer'
  let activeQuadFilter = 'all';      // 'all' | 'cash_cow' | 'bleeding_giant' | 'hidden_gem' | 'drag'
  let selectedDistrictCode = null;
  let activeSkuTab = 'local_hero';   // 'local_hero' | 'whitespace'
  let selectedWhitespaceSku = null;
  let cachedDistrictDetail = {};     // district_code -> json
  let cachedWhitespaceDetail = {};   // sku_code -> json
  let cachedSkuGeoMap = {};          // sku_code -> json

  // Interactive UI state (SKU-First)
  let sfSelectedSku = null;
  let sfData = null;
  let sfAbort = null;
  let sfSuggestAbort = null;
  let sfSuggestTimer = null;
  let sfSuggestItems = [];
  let sfSuggestActiveIdx = -1;
  let sfSuggestMenuEl = null;
  let sfSuggestOpen = false;
  let sfLastSearchHits = [];
  let sfMapLevel = 'district';
  let sfMapMetric = 'nmv';           // 'nmv' | 'penetration_index' | 'nmv_growth' | 'cancel_rate_pct' | 'price_realization_pct'
  let sfZoomPreset = 'all';
  let sfInspectedCode = null;
  let sfTblTier = 'all';
  let sfTblSearch = '';
  let sfTblSortKey = 'nmv';
  let sfTblSortDir = 'desc';
  let sfTblPage = 1;

  // Table state
  let tblTier = 'all';
  let tblProvince = 'all';
  let tblSearch = '';
  let tblSortKey = 'nmv';
  let tblSortDir = 'desc';
  let tblPage = 1;
  const TBL_PAGE_SIZE = 20;

  const ZOOM_PRESETS = {
    all:         { center: [118.0, -2.2], zoom: 1.18 },
    jabodetabek: { center: [106.85, -6.32], zoom: 16.5 },
    java:        { center: [110.2, -7.25], zoom: 5.2 },
    sumatra:     { center: [101.2, 0.2], zoom: 3.1 },
    kalimantan:  { center: [114.6, 0.3], zoom: 3.4 },
    sulawesi:    { center: [121.0, -2.0], zoom: 3.7 },
    east:        { center: [130.5, -4.2], zoom: 2.5 },
  };

  function $(id) {
    return document.getElementById(id);
  }

  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function isConf() {
    try {
      return typeof global.isConfidentialActive === 'function' && global.isConfidentialActive();
    } catch (_) {
      return false;
    }
  }

  function isDark() {
    return document.documentElement.getAttribute('data-theme') === 'dark';
  }

  function fmtRp(val) {
    if (isConf()) return 'Rp •••';
    const n = Number(val || 0);
    const abs = Math.abs(n);
    if (abs >= 1e9) return `Rp ${(n / 1e9).toFixed(2)}B`;
    if (abs >= 1e6) return `Rp ${(n / 1e6).toFixed(1)}M`;
    if (abs >= 1e3) return `Rp ${(n / 1e3).toFixed(0)}K`;
    return `Rp ${Math.round(n).toLocaleString('en-US')}`;
  }

  function fmtNum(val) {
    if (isConf()) return '•••';
    return Math.round(Number(val || 0)).toLocaleString('en-US');
  }

  function fmtPct(val, dec = 1) {
    if (isConf()) return '•••%';
    if (val == null || !isFinite(val)) return '—';
    return `${Number(val).toFixed(dec)}%`;
  }

  function fmtGrowth(val) {
    if (isConf()) return '•••%';
    if (val == null || !isFinite(val)) return '—';
    const n = Number(val);
    return `${n > 0 ? '+' : ''}${n.toFixed(1)}%`;
  }

  /* ── Map GeoJSON Registration + One-Time Centroid Cache ── */
  function extractCentroids(geo) {
    const out = {};
    (geo.features || []).forEach((f) => {
      const name = f?.properties?.name;
      const geom = f?.geometry;
      if (!name || !geom) return;
      let rings = [];
      if (geom.type === 'Polygon') rings = [geom.coordinates[0]];
      else if (geom.type === 'MultiPolygon') rings = geom.coordinates.map((p) => p[0]);
      if (!rings.length) return;
      let best = rings[0];
      for (let i = 1; i < rings.length; i++) {
        if (rings[i].length > best.length) best = rings[i];
      }
      if (!best || !best.length) return;
      let sx = 0, sy = 0;
      for (let i = 0; i < best.length; i++) {
        sx += best[i][0];
        sy += best[i][1];
      }
      out[name] = [sx / best.length, sy / best.length];
    });
    return out;
  }

  async function ensureMapRegistered(level) {
    if (typeof echarts === 'undefined') return false;
    if (level === 'district') {
      if (registeredDistrictsMap) return true;
      const res = await fetch(cfg.districtGeoJsonUrl);
      if (!res.ok) throw new Error('District GeoJSON load failed');
      const geo = await res.json();
      centroidsByLevel.district = extractCentroids(geo);
      echarts.registerMap('indonesia_districts', geo);
      registeredDistrictsMap = true;
      return true;
    } else {
      if (registeredProvincesMap) return true;
      const res = await fetch(cfg.provinceGeoJsonUrl);
      if (!res.ok) throw new Error('Province GeoJSON load failed');
      const geo = await res.json();
      centroidsByLevel.province = extractCentroids(geo);
      echarts.registerMap('indonesia_provinces', geo);
      registeredProvincesMap = true;
      return true;
    }
  }

  /* ── Native Single-Call ECharts Camera Fly-To (Zero rAF setOption Loop, <15ms Latency) ── */
  const chartCameras = new WeakMap();

  function getChartCamera(chart) {
    if (chartCameras.has(chart)) return chartCameras.get(chart);
    const st = { center: [118.0, -2.2], zoom: 1.18 };
    chartCameras.set(chart, st);
    return st;
  }

  function syncCameraFromRoam(chart) {
    if (!chart) return;
    try {
      const g = chart.getOption()?.geo?.[0];
      if (g && Array.isArray(g.center) && g.zoom) {
        const st = getChartCamera(chart);
        st.center = [Number(g.center[0]), Number(g.center[1])];
        st.zoom = Number(g.zoom);
      }
    } catch (_) {}
  }

  function buildFocusPinData(level, key, label) {
    const coord = key ? (centroidsByLevel[level] || {})[key] : null;
    if (!coord) return [];
    const shortLbl = (label || '').replace(/^Kota\s+|^Kab\.\s+/i, '');
    return [{
      value: [coord[0], coord[1]],
      name: shortLbl,
      label: { show: Boolean(shortLbl), formatter: shortLbl },
    }];
  }

  // Single lightweight partial setOption: lets ECharts ZRender animate the transform matrix natively!
  function flyToCamera(chart, targetCenter, targetZoom, pinData) {
    if (!chart || !Array.isArray(targetCenter)) return;
    const st = getChartCamera(chart);
    const toZoom = Math.max(1.0, Math.min(28, Number(targetZoom || 1.18)));
    st.center = [Number(targetCenter[0]), Number(targetCenter[1])];
    st.zoom = toZoom;

    const patch = {
      animationDurationUpdate: 380,
      animationEasingUpdate: 'cubicOut',
      geo: [{ center: st.center, zoom: toZoom }],
    };
    if (pinData !== undefined) {
      patch.series = [{ id: 'focus_pin', data: pinData }];
    }
    try {
      chart.setOption(patch, { notMerge: false, lazyUpdate: false });
    } catch (_) {}
  }

  function flyToEntity(chart, level, key, tierHint, label) {
    const coord = (centroidsByLevel[level] || {})[key];
    if (!chart || !coord) return;
    let z = level === 'province' ? 4.4 : 5.4;
    if (level === 'district') {
      if (tierHint === 'Jabodetabek') z = 11.5;
      else if (tierHint === 'Java (Non-Jabo)') z = 7.2;
    }
    const pinData = buildFocusPinData(level, key, label);
    flyToCamera(chart, coord, z, pinData);
  }

  function zoomChartBy(chart, factor) {
    if (!chart) return;
    const st = getChartCamera(chart);
    flyToCamera(chart, st.center, st.zoom * factor);
  }

  function updateFocusPill(pillId, nameId, label) {
    const pill = $(pillId);
    const nameEl = $(nameId);
    if (!pill || !nameEl) return;
    if (label) {
      nameEl.textContent = label;
      pill.classList.add('is-visible');
    } else {
      pill.classList.remove('is-visible');
    }
  }

  function toggleRowSelection(tbodyId, attrName, activeCode) {
    const tbody = $(tbodyId);
    if (!tbody) return;
    tbody.querySelectorAll('tr.is-selected').forEach((tr) => tr.classList.remove('is-selected'));
    if (activeCode) {
      const target = tbody.querySelector(`tr[${attrName}="${activeCode}"]`);
      if (target) target.classList.add('is-selected');
    }
  }

  /* ── High-Contrast Executive ECharts Map Builder (Choropleth & Proportional Bubbles) ── */
  function buildGeoMapOption(opts) {
    const {
      style, level, mapName, metricKey, metricMeta, seriesData,
      vMin, vMax, zp, dark, tooltipFormatter, selectedKey, selectedLabel,
    } = opts;

    const cmap = centroidsByLevel[level] || {};
    const maxNmv = Math.max(1, ...seriesData.map((d) => Number(d.nmv || 0)));

    const tooltipCfg = {
      trigger: 'item',
      confine: true,
      backgroundColor: dark ? '#18181B' : '#FFFFFF',
      borderColor: dark ? '#3F3F46' : '#CBD5E1',
      borderWidth: 1,
      padding: [10, 12],
      textStyle: { color: dark ? '#FAFAFA' : '#09090B', fontSize: 12 },
      extraCssText: dark
        ? 'box-shadow: 0 10px 28px rgba(0,0,0,0.55); border-radius: 8px; pointer-events: none;'
        : 'box-shadow: 0 10px 28px rgba(15,23,42,0.14); border-radius: 8px; pointer-events: none;',
      formatter: tooltipFormatter,
    };

    const vmBg = dark ? 'rgba(24, 24, 27, 0.92)' : 'rgba(255, 255, 255, 0.94)';
    const vmBorder = dark ? '#3F3F46' : '#CBD5E1';
    const vmText = dark ? '#D4D4D8' : '#334155';

    const hiLbl = metricKey === 'nmv'
      ? 'High'
      : (metricKey === 'penetration_index' ? '2.5×' : (metricKey === 'nmv_growth' ? `+${Math.round(vMax)}%` : `${vMax.toFixed(0)}%`));
    const loLbl = metricKey === 'nmv'
      ? 'Low'
      : (metricKey === 'penetration_index' ? '0.2×' : (metricKey === 'nmv_growth' ? `${Math.round(vMin)}%` : `${vMin.toFixed(0)}%`));

    // High-contrast crisp islands over cool slate backdrop (#DCE4EE light / #090B10 dark)
    const baseGeo = {
      map: mapName,
      roam: true,
      center: zp.center,
      zoom: zp.zoom,
      scaleLimit: { min: 1.0, max: 28 },
      selectedMode: false,
      itemStyle: {
        areaColor: dark ? '#2C3545' : '#FFFFFF',
        borderColor: dark ? '#4B5870' : '#94A3B8',
        borderWidth: level === 'district' ? 0.65 : 1.0,
      },
      emphasis: {
        label: { show: false },
        itemStyle: {
          areaColor: '#FF6B00',
          borderColor: dark ? '#FFFFFF' : '#18181B',
          borderWidth: 1.4,
        },
      },
    };

    // Always-mounted focus pin series (enables instant 1-item partial updates without touching 514 polygons!)
    const focusPinSeries = [{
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
      data: buildFocusPinData(level, selectedKey, selectedLabel),
    }];

    // ── VIEW 2: PROPORTIONAL BUBBLES ──
    if (style === 'bubble') {
      const bubblePts = seriesData
        .filter((d) => d.nmv > 0 && cmap[d.name])
        .sort((a, b) => (a.nmv || 0) - (b.nmv || 0))
        .map((d) => {
          const [lon, lat] = cmap[d.name];
          return { ...d, value: [lon, lat, d.nmv] };
        });
      const bubbleSize = (nmv) => Math.max(5, Math.min(30, Math.sqrt(Math.max(0, nmv) / maxNmv) * 30));

      return {
        backgroundColor: 'transparent',
        animationDurationUpdate: 360,
        animationEasingUpdate: 'cubicOut',
        tooltip: tooltipCfg,
        geo: {
          ...baseGeo,
          itemStyle: {
            areaColor: dark ? '#252E3D' : '#FFFFFF',
            borderColor: dark ? '#475569' : '#94A3B8',
            borderWidth: level === 'district' ? 0.55 : 0.95,
          },
          emphasis: {
            label: { show: false },
            itemStyle: { areaColor: dark ? '#334155' : '#FFF7ED' },
          },
        },
        series: [
          {
            name: metricMeta.label,
            type: 'scatter',
            coordinateSystem: 'geo',
            symbolSize: (val) => bubbleSize(val[2]),
            itemStyle: {
              color: 'rgba(255, 107, 0, 0.78)',
              borderColor: dark ? '#090B10' : '#FFFFFF',
              borderWidth: 1.2,
            },
            emphasis: {
              scale: 1.22,
              itemStyle: {
                color: '#FF6B00',
                borderColor: '#18181B',
                borderWidth: 1.8,
              },
            },
            data: bubblePts,
          },
          ...focusPinSeries,
        ],
      };
    }

    // ── VIEW 1 (Default): HIGH-CONTRAST MONOCHROME CHOROPLETH (or Discrete Channel Winner) ──
    const visualMapCfg = metricKey === 'top_platform'
      ? {
          type: 'piecewise',
          seriesIndex: 0,
          left: 14,
          bottom: 14,
          orient: 'horizontal',
          itemWidth: 11,
          itemHeight: 11,
          itemGap: 8,
          backgroundColor: vmBg,
          borderColor: vmBorder,
          borderWidth: 1,
          borderRadius: 6,
          padding: [6, 10],
          textStyle: { color: vmText, fontSize: 10, fontWeight: 600 },
          pieces: [
            { value: 1, label: 'Shopee', color: '#FF6B00' },
            { value: 2, label: 'TikTok', color: dark ? '#E4E4E7' : '#18181B' },
            { value: 3, label: 'Tokopedia', color: '#16A34A' },
            { value: 4, label: 'Lazada', color: '#2563EB' },
          ],
        }
      : {
          seriesIndex: 0,
          min: vMin,
          max: vMax,
          left: 14,
          bottom: 14,
          orient: 'horizontal',
          itemWidth: 10,
          itemHeight: 112,
          calculable: false,
          backgroundColor: vmBg,
          borderColor: vmBorder,
          borderWidth: 1,
          borderRadius: 6,
          padding: [6, 10],
          text: [hiLbl, loLbl],
          textStyle: { color: vmText, fontSize: 10, fontWeight: 600 },
          inRange: { color: metricMeta.colors },
        };

    return {
      backgroundColor: 'transparent',
      animationDurationUpdate: 360,
      animationEasingUpdate: 'cubicOut',
      tooltip: tooltipCfg,
      geo: baseGeo,
      visualMap: visualMapCfg,
      series: [
        {
          name: metricMeta.label,
          type: 'map',
          geoIndex: 0,
          data: seriesData,
        },
        ...focusPinSeries,
      ],
    };
  }

  function setMapStyle(style) {
    if (!VALID_STYLES.includes(style)) return;
    mapStyle = style;
    try { localStorage.setItem(MAP_STYLE_KEY, style); } catch (_) {}
    document.querySelectorAll('[data-geo-map-style]').forEach((b) => {
      b.classList.toggle('active', b.getAttribute('data-geo-map-style') === mapStyle);
    });
    if (overviewData && overviewData.has_data && flowMode === 'geo') renderMap({ preserveCamera: true });
    if (sfData && sfData.has_data && flowMode === 'sku') renderSkuFirstMap({ preserveCamera: true });
  }

  /* ── Data Loading ── */
  async function loadOverview() {
    if (!cfg || isLoading) return;
    isLoading = true;
    if (abortOverview) abortOverview.abort();
    abortOverview = new AbortController();

    const loadingEl = $('geoDistrictLoading');
    const contentEl = $('geoDistrictContent');
    const emptyEl = $('geoDistrictEmpty');
    if (loadingEl) loadingEl.style.display = 'flex';
    if (emptyEl) emptyEl.style.display = 'none';

    try {
      const params = cfg.getFilterParams ? cfg.getFilterParams() : new URLSearchParams();
      const url = new URL(cfg.overviewUrl, window.location.origin);
      params.forEach((v, k) => url.searchParams.append(k, v));

      const res = await fetch(url, { signal: abortOverview.signal });
      if (!res.ok) throw new Error('HTTP ' + res.status);
      const data = await res.json();

      overviewData = data;
      isLoaded = true;
      cachedDistrictDetail = {};
      cachedWhitespaceDetail = {};
      cachedSkuGeoMap = {};
      sfData = null;

      if (!data || !data.has_data || !data.districts || !data.districts.length) {
        if (contentEl) contentEl.style.display = 'none';
        if ($('geoSkuFirstWrap')) $('geoSkuFirstWrap').style.display = 'none';
        if (emptyEl) emptyEl.style.display = 'block';
        return;
      }

      if (emptyEl) emptyEl.style.display = 'none';
      if (contentEl) contentEl.style.display = flowMode === 'geo' ? 'flex' : 'none';
      if ($('geoSkuFirstWrap')) $('geoSkuFirstWrap').style.display = flowMode === 'sku' ? 'flex' : 'none';

      // Default selections
      selectedDistrictCode = data.districts[0].code;
      selectedWhitespaceSku = (data.top_skus && data.top_skus.length) ? data.top_skus[0].sku_code : null;
      if (!sfSelectedSku || !(data.top_skus || []).some((s) => s.sku_code === sfSelectedSku)) {
        sfSelectedSku = selectedWhitespaceSku;
      }
      tblPage = 1;

      renderAllOverview();
      // Auto-load top district details immediately for right Inspector + Local Hero tab
      if (selectedDistrictCode) {
        loadDistrictDetail(selectedDistrictCode);
      }
      if (activeSkuTab === 'whitespace' && selectedWhitespaceSku) {
        loadSkuWhitespace(selectedWhitespaceSku);
      }
      if (flowMode === 'sku' && sfSelectedSku) {
        loadSkuGeoMap(sfSelectedSku);
      }
    } catch (err) {
      if (err.name !== 'AbortError') {
        console.error('Geo District overview error:', err);
        if (emptyEl) {
          emptyEl.style.display = 'block';
          emptyEl.textContent = 'Failed to load Geo & District Intelligence data.';
        }
      }
    } finally {
      isLoading = false;
      if (loadingEl) loadingEl.style.display = 'none';
    }
  }

  function renderAllOverview() {
    if (!overviewData || !overviewData.has_data) return;
    renderKpiStrip();
    renderVerdicts();
    renderTierStrip();
    populateDropdowns();
    renderMap();
    renderTierTrendChart();
    renderChannelDominanceAndGaps();
    renderCompareBar();
    renderQuadrantAndScatter();
    renderDistrictTable();
    if (compareCodes.length >= 2) loadCompareCities();
  }

  /* ── 1. Hairline KPI Strip ── */
  function renderKpiStrip() {
    const k = overviewData.kpi_strip;
    const subEl = $('geoTabSubtitle');
    if (subEl) {
      subEl.textContent = `${overviewData.period_label} vs ${overviewData.comp_type} (${overviewData.comp_label}) · 514 standardized BPS districts & SKU intelligence`;
    }
    if ($('geoKpiActive')) $('geoKpiActive').textContent = `${k.active_districts} / ${k.total_districts}`;
    if ($('geoKpiActiveSub')) $('geoKpiActiveSub').innerHTML = `<b>${fmtPct(k.coverage_pct)}</b> nationwide coverage`;
    if ($('geoKpiNmv')) $('geoKpiNmv').textContent = fmtRp(k.total_nmv);
    if ($('geoKpiNmvSub')) {
      const gCls = k.nmv_growth == null ? 'muted' : (k.nmv_growth >= 0 ? 'pos' : 'neg');
      $('geoKpiNmvSub').innerHTML = `<span class="bp2-geo-pill ${gCls}">${fmtGrowth(k.nmv_growth)}</span> vs ${esc(overviewData.comp_type)}`;
    }
    if ($('geoKpiTop10')) $('geoKpiTop10').textContent = fmtPct(k.top10_share_pct);
    if ($('geoKpiTop10Sub')) $('geoKpiTop10Sub').textContent = 'Share of top 10 districts';
    if ($('geoKpiCancel')) $('geoKpiCancel').textContent = fmtPct(k.avg_cancel_rate_pct);
    if ($('geoKpiCancelSub')) $('geoKpiCancelSub').innerHTML = `Avg Rebate <b>${fmtPct(k.avg_rebate_pct)}</b> of NMV`;
    if ($('geoKpiRepeat')) $('geoKpiRepeat').textContent = isConf() ? '•••×' : `${Number(k.orders_per_buyer || 0).toFixed(2)}×`;
    if ($('geoKpiRepeatSub')) $('geoKpiRepeatSub').innerHTML = `<b>${fmtNum(k.total_unique_buyers)}</b> unique buyers`;
  }

  /* ── 2. 3 Executive Verdict & Mitigation Cards (.jc-gcard) ── */
  function renderVerdicts() {
    const wrap = $('geoVerdictGrid');
    if (!wrap) return;
    const verdicts = overviewData.verdicts || [];
    wrap.innerHTML = verdicts.map((v) => {
      const toneCls = v.tone === 'alert' ? 'tone-alert' : (v.tone === 'warm' ? 'tone-warm' : (v.tone === 'charcoal' ? 'tone-charcoal' : ''));
      const valStr = isConf() ? '•••' : esc(v.value);
      return `
        <article class="jc-gcard ${toneCls}">
          <div class="jc-gcard-hero">
            <svg class="jc-gcard-wave" viewBox="0 0 400 160" preserveAspectRatio="none" aria-hidden="true">
              <path d="M-20,30 Q180,120 420,20" fill="none" stroke="#FFFFFF" stroke-width="1.6"/>
              <path d="M-20,68 Q200,145 420,56" fill="none" stroke="#FFFFFF" stroke-width="1.1"/>
            </svg>
            <div class="jc-gcard-top-row">
              <span class="jc-gcard-badge">${esc(v.badge)}</span>
            </div>
            <div class="jc-gcard-val">${valStr}</div>
            <div class="jc-gcard-sub">${esc(v.subtitle)}</div>
            <div class="jc-gcard-slash" aria-hidden="true">
              <svg viewBox="0 0 400 32" preserveAspectRatio="none">
                <polygon class="jc-gcard-slash-ribbon" points="0,24 400,2 400,11 0,32"></polygon>
                <polygon class="jc-gcard-slash-surface" points="0,30 400,9 400,32 0,32"></polygon>
              </svg>
            </div>
          </div>
          <div class="jc-gcard-body">
            <p class="jc-gcard-desc">${esc(v.desc)}</p>
            ${v.cta_label ? `
              <div class="jc-gcard-foot align-end">
                <button type="button" class="jc-gcard-cta" data-geo-cta="${esc(v.cta_action)}">${esc(v.cta_label)} &rarr;</button>
              </div>` : ''}
          </div>
        </article>
      `;
    }).join('');

    wrap.querySelectorAll('[data-geo-cta]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const act = btn.getAttribute('data-geo-cta') || '';
        if (act.startsWith('district:')) {
          const code = act.split(':')[1];
          selectDistrict(code, true);
        } else if (act.startsWith('tier:')) {
          const t = act.split(':')[1];
          tblTier = t;
          if ($('geoTblTierFilter')) $('geoTblTierFilter').value = t;
          tblPage = 1;
          renderDistrictTable();
          $('geoLeaderboardCard')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
      });
    });
  }

  /* ── 3. Tier Split Bar ── */
  function renderTierStrip() {
    const tiers = overviewData.tier_split || [];
    const jabo = tiers.find(t => t.tier === 'Jabodetabek') || {};
    const java = tiers.find(t => t.tier === 'Java (Non-Jabo)') || {};
    const exj = tiers.find(t => t.tier === 'Ex-Java') || {};
    if ($('geoBarJabo')) $('geoBarJabo').style.width = `${Math.max(2, jabo.share_pct || 0)}%`;
    if ($('geoBarJava')) $('geoBarJava').style.width = `${Math.max(2, java.share_pct || 0)}%`;
    if ($('geoBarEx')) $('geoBarEx').style.width = `${Math.max(2, exj.share_pct || 0)}%`;

    const dotColors = { 'Jabodetabek': '#FF6B00', 'Java (Non-Jabo)': '#FDBA74', 'Ex-Java': '#71717A' };
    if ($('geoTierGrid')) {
      $('geoTierGrid').innerHTML = tiers.map((t) => {
        const gCls = t.nmv_growth == null ? 'muted' : (t.nmv_growth >= 0 ? 'pos' : 'neg');
        return `
          <div class="bp2-geo-tier-item">
            <div class="bp2-geo-tier-head">
              <span class="bp2-geo-tier-name"><span class="bp2-geo-dot" style="background:${dotColors[t.tier] || '#71717A'};"></span>${esc(t.tier)}</span>
              <span class="bp2-geo-pill ${gCls}">${fmtGrowth(t.nmv_growth)}</span>
            </div>
            <div style="font-size:.95rem;font-weight:700;" class="mono">${fmtPct(t.share_pct)} <span style="font-size:.73rem;font-weight:500;color:var(--muted-foreground);">· ${fmtRp(t.nmv)}</span></div>
            <div class="bp2-geo-tier-meta mono">
              <span>${t.districts} districts</span>
              <span>CR ${fmtPct(t.cancel_rate_pct)}</span>
              <span>Rebate ${fmtPct(t.rebate_pct)}</span>
              <span>${isConf() ? '•••×' : Number(t.orders_per_buyer || 0).toFixed(2) + '×'} ord/buyer</span>
            </div>
          </div>
        `;
      }).join('');
    }
  }

  /* ── Populate Province & White-Space SKU Dropdowns ── */
  function populateDropdowns() {
    const provSel = $('geoTblProvFilter');
    if (provSel) {
      const prev = provSel.value;
      const provs = (overviewData.provinces || []).slice().sort((a, b) => a.name.localeCompare(b.name));
      provSel.innerHTML = `<option value="all">All Provinces (${provs.length})</option>` +
        provs.map((p) => `<option value="${esc(p.province)}">${esc(p.name)} (${p.districts})</option>`).join('');
      if (provs.some((p) => p.province === prev)) provSel.value = prev;
      else tblProvince = 'all';
    }

    const skuSel = $('geoWsSkuSelect');
    if (skuSel) {
      const skus = overviewData.top_skus || [];
      skuSel.innerHTML = skus.map((s, idx) =>
        `<option value="${esc(s.sku_code)}">#${idx + 1} · ${esc(s.sku_code)} — ${esc(s.product_name.slice(0, 62))} (${fmtRp(s.nmv)})</option>`
      ).join('');
      if (selectedWhitespaceSku && skus.some((s) => s.sku_code === selectedWhitespaceSku)) {
        skuSel.value = selectedWhitespaceSku;
      }
    }

    populateSkuFirstDropdown(overviewData.top_skus || []);
  }

  function populateSkuFirstDropdown(skus, preserveSelected) {
    const sfSel = $('geoSfSkuSelect');
    if (!sfSel) return;
    const list = (skus || []).slice();
    if (preserveSelected && sfSelectedSku && !list.some((s) => s.sku_code === sfSelectedSku)) {
      list.unshift({
        sku_code: sfSelectedSku,
        product_name: preserveSelected,
        nmv: 0,
      });
    }
    sfSel.innerHTML = list.length ? list.map((s, idx) =>
      `<option value="${esc(s.sku_code)}">${s.nmv ? `#${idx + 1} · ` : ''}${esc(s.sku_code)} — ${esc((s.product_name || s.sku_code).slice(0, 64))}${s.nmv ? ` (${fmtRp(s.nmv)})` : ''}</option>`
    ).join('') : '<option value="">No SKUs found</option>';
    if (sfSelectedSku && list.some((s) => s.sku_code === sfSelectedSku)) {
      sfSel.value = sfSelectedSku;
    }
  }

  /* ── 4. Interactive 514-District / 34-Province Executive Map ── */
  async function renderMap(renderOpts = {}) {
    const dom = $('geoChoroplethMap');
    if (!dom || !overviewData) return;

    try {
      await ensureMapRegistered(mapLevel);
    } catch (err) {
      console.error(err);
      dom.innerHTML = '<div style="padding:32px;text-align:center;color:var(--muted-foreground);font-size:.82rem;">Unable to load map boundary GeoJSON.</div>';
      return;
    }

    if (!mapChart) {
      mapChart = echarts.init(dom);
      mapChart.on('georoam', () => syncCameraFromRoam(mapChart));
      mapChart.on('click', (params) => {
        if (mapLevel === 'district' && params.data && params.data.code) {
          selectDistrict(params.data.code, false, { flyMap: true });
        } else if (mapLevel === 'province' && params.data && params.data.province) {
          tblProvince = params.data.province;
          if ($('geoTblProvFilter')) $('geoTblProvFilter').value = tblProvince;
          tblPage = 1;
          renderDistrictTable();
          const pLabel = params.data.label || params.data.province;
          focusedGeoProv = { geoName: params.data.name, province: params.data.province, label: pLabel };
          updateFocusPill('geoMapFocusPill', 'geoMapFocusName', pLabel);
          if ($('geoMapDrillBtn')) $('geoMapDrillBtn').style.display = 'inline-flex';
          flyToEntity(mapChart, 'province', params.data.name, null, pLabel);
          const topInProv = (overviewData.districts || []).find((d) => d.province === params.data.province);
          if (topInProv) selectDistrict(topInProv.code, false, { flyMap: false });
        }
      });
    }

    const dark = isDark();
    const rows = mapLevel === 'district' ? (overviewData.districts || []) : (overviewData.provinces || []);
    const mapName = mapLevel === 'district' ? 'indonesia_districts' : 'indonesia_provinces';

    const metricMeta = {
      nmv:             { label: 'NMV (Rp)', colors: dark ? ['#3B485E', '#9A3412', '#EA580C', '#FF6B00', '#FDBA74'] : ['#FFEDD5', '#FDBA74', '#FB923C', '#FF6B00', '#9A3412'] },
      nmv_growth:      { label: `Growth vs ${overviewData.comp_type} (%)`, colors: ['#DC2626', '#F87171', '#E4E4E7', '#34D399', '#059669'] },
      cancel_rate_pct: { label: 'Cancel Rate (%)', colors: dark ? ['#1E293B', '#78350F', '#D97706', '#DC2626', '#991B1B'] : ['#D1FAE5', '#FEF08A', '#F59E0B', '#EF4444', '#991B1B'] },
      rebate_pct:      { label: 'Rebate % of NMV', colors: dark ? ['#3B485E', '#9A3412', '#EA580C', '#DC2626'] : ['#FFEDD5', '#FDBA74', '#EA580C', '#B91C1C'] },
      orders_per_buyer:{ label: 'Orders / Buyer', colors: dark ? ['#3B485E', '#9A3412', '#EA580C', '#FF6B00'] : ['#FFEDD5', '#FDBA74', '#FB923C', '#EA580C'] },
      top_platform:    { label: 'Channel Winner', colors: ['#FF6B00', '#18181B', '#16A34A', '#2563EB'] },
    }[mapMetric] || { label: 'NMV', colors: ['#FFEDD5', '#FF6B00'] };

    const seriesData = rows.map((r) => {
      const val = mapMetric === 'top_platform' ? (PLAT_CODE_IDX[r.top_platform] || 5) : r[mapMetric];
      return {
        name: mapLevel === 'district' ? r.code : r.geo_name,
        value: val == null ? 0 : Number(val),
        rawVal: val,
        label: r.name,
        code: r.code || null,
        province: r.province,
        province_short: r.province_short || r.name,
        tier: r.tier || '',
        nmv: r.nmv,
        share_pct: r.share_pct,
        nmv_growth: r.nmv_growth,
        cancel_rate_pct: r.cancel_rate_pct,
        rebate_pct: r.rebate_pct,
        orders_per_buyer: r.orders_per_buyer,
        top_platform: r.top_platform || 'Other',
        top_platform_share_pct: r.top_platform_share_pct || 0,
        net_orders: r.net_orders,
      };
    });

    const validNums = seriesData.map((d) => d.rawVal).filter((v) => v != null && isFinite(v));
    let vMin = 0, vMax = 100;
    if (mapMetric === 'nmv_growth') {
      vMin = -40;
      vMax = 40;
    } else if (validNums.length) {
      const sorted = validNums.slice().sort((a, b) => a - b);
      vMin = sorted[0];
      // Use P96 cap for NMV so Jakarta doesn't wash out all Tier-2 cities
      const p96 = sorted[Math.min(sorted.length - 1, Math.floor(sorted.length * 0.96))];
      vMax = Math.max(p96, vMin + 1);
    }

    const camSt = getChartCamera(mapChart);
    const zp = renderOpts.preserveCamera
      ? { center: camSt.center, zoom: camSt.zoom }
      : (ZOOM_PRESETS[mapZoomPreset] || ZOOM_PRESETS.all);
    if (!renderOpts.preserveCamera) {
      camSt.center = [zp.center[0], zp.center[1]];
      camSt.zoom = zp.zoom;
    }
    const selDist = mapLevel === 'district' && selectedDistrictCode
      ? (overviewData.districts || []).find((d) => d.code === selectedDistrictCode)
      : null;

    const opt = buildGeoMapOption({
      style: mapStyle,
      level: mapLevel,
      mapName,
      metricKey: mapMetric,
      metricMeta,
      seriesData,
      vMin,
      vMax,
      zp,
      dark,
      selectedKey: selDist ? selDist.code : null,
      selectedLabel: selDist ? selDist.name : null,
      tooltipFormatter: (params) => {
        const d = params.data;
        if (!d) {
          return `<div style="font-weight:700;">${esc(params.name)}</div><div style="opacity:.7;font-size:11px;">No orders in selected period</div>`;
        }
        return `
          <div style="min-width:190px;">
            <div style="font-weight:700;font-size:12.5px;margin-bottom:2px;">${esc(d.label)}</div>
            <div style="font-size:11px;opacity:.7;margin-bottom:6px;">${esc(d.province_short)}${d.tier ? ' · ' + esc(d.tier) : ''}</div>
            <div style="display:flex;justify-content:space-between;gap:12px;"><span>NMV</span><b>${fmtRp(d.nmv)} (${fmtPct(d.share_pct)})</b></div>
            <div style="display:flex;justify-content:space-between;gap:12px;"><span>Growth (${esc(overviewData.comp_type)})</span><b>${fmtGrowth(d.nmv_growth)}</b></div>
            <div style="display:flex;justify-content:space-between;gap:12px;"><span>Cancel Rate</span><b>${fmtPct(d.cancel_rate_pct)}</b></div>
            <div style="display:flex;justify-content:space-between;gap:12px;"><span>Rebate % NMV</span><b>${fmtPct(d.rebate_pct)}</b></div>
            <div style="display:flex;justify-content:space-between;gap:12px;"><span>Orders / Buyer</span><b>${isConf() ? '•••×' : Number(d.orders_per_buyer || 0).toFixed(2) + '×'}</b></div>
            <div style="display:flex;justify-content:space-between;gap:12px;"><span>Top Channel</span><b>${esc(d.top_platform)} (${fmtPct(d.top_platform_share_pct)})</b></div>
          </div>
        `;
      },
    });
    mapChart.setOption(opt, !renderOpts.smoothMerge);
  }

  /* ── 5. District Inspector & Local Hero SKU Loader ── */
  function selectDistrict(code, scrollToInspector, opts = {}) {
    if (!code) return;
    selectedDistrictCode = code;
    const dist = (overviewData?.districts || []).find((d) => d.code === code);
    toggleRowSelection('geoDistrictTblBody', 'data-dist-code', code);
    if (dist && mapChart && mapLevel === 'district') {
      focusedGeoProv = null;
      if ($('geoMapDrillBtn')) $('geoMapDrillBtn').style.display = 'none';
      updateFocusPill('geoMapFocusPill', 'geoMapFocusName', dist.name);
      if (opts.flyMap !== false) {
        flyToEntity(mapChart, 'district', code, dist.tier, dist.name);
      } else {
        try {
          mapChart.setOption({ series: [{ id: 'focus_pin', data: buildFocusPinData('district', code, dist.name) }] }, { notMerge: false });
        } catch (_) {}
      }
    }
    syncInspectorCompareBtn();
    loadDistrictDetail(code);
    if (scrollToInspector) {
      $('geoInspectorCard')?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
  }

  async function loadDistrictDetail(code) {
    const bodyEl = $('geoInspectorBody');
    const titleEl = $('geoInspectorTitle');
    const subEl = $('geoInspectorSub');
    const dist = (overviewData?.districts || []).find((d) => d.code === code);
    if (titleEl) titleEl.textContent = dist ? dist.name : `District ${code}`;
    if (subEl) subEl.textContent = dist ? `${dist.province_short} · ${dist.tier} · Code ${dist.code}` : '';

    if (cachedDistrictDetail[code]) {
      renderDistrictInspector(dist, cachedDistrictDetail[code]);
      renderLocalHeroTable(dist, cachedDistrictDetail[code]);
      return;
    }

    if (bodyEl) {
      bodyEl.innerHTML = '<div style="padding:20px;text-align:center;color:var(--muted-foreground);font-size:.78rem;">Loading city breakdown &amp; local SKUs…</div>';
    }

    if (abortDetail) abortDetail.abort();
    abortDetail = new AbortController();

    try {
      const params = cfg.getFilterParams ? cfg.getFilterParams() : new URLSearchParams();
      params.set('mode', 'district');
      params.set('district_code', code);
      const url = new URL(cfg.skuDetailUrl, window.location.origin);
      params.forEach((v, k) => url.searchParams.append(k, v));

      const res = await fetch(url, { signal: abortDetail.signal });
      if (!res.ok) throw new Error('HTTP ' + res.status);
      const detail = await res.json();
      cachedDistrictDetail[code] = detail;
      renderDistrictInspector(dist, detail);
      renderLocalHeroTable(dist, detail);
    } catch (err) {
      if (err.name !== 'AbortError') {
        console.error('District detail error:', err);
        if (bodyEl) bodyEl.innerHTML = '<div style="padding:16px;color:var(--muted-foreground);font-size:.78rem;">Failed to load district SKU breakdown.</div>';
      }
    }
  }

  function renderDistrictInspector(dist, detail) {
    const bodyEl = $('geoInspectorBody');
    if (!bodyEl) return;
    const natCancel = overviewData?.kpi_strip?.avg_cancel_rate_pct || 0;
    const natRebate = overviewData?.kpi_strip?.avg_rebate_pct || 0;

    const kpiHtml = dist ? `
      <div class="bp2-geo-insp-kpis">
        <div class="bp2-geo-insp-kpi">
          <span>NMV (${fmtPct(dist.share_pct)} nat.)</span>
          <strong>${fmtRp(dist.nmv)}</strong>
        </div>
        <div class="bp2-geo-insp-kpi">
          <span>Growth (${esc(overviewData.comp_type)})</span>
          <strong>${fmtGrowth(dist.nmv_growth)}</strong>
        </div>
        <div class="bp2-geo-insp-kpi">
          <span>Cancel Rate (Nat. ${fmtPct(natCancel)})</span>
          <strong style="color:${dist.cancel_rate_pct > natCancel + 3 ? '#DC2626' : 'var(--foreground)'};">${fmtPct(dist.cancel_rate_pct)}</strong>
        </div>
        <div class="bp2-geo-insp-kpi">
          <span>Rebate % NMV (Nat. ${fmtPct(natRebate)})</span>
          <strong>${fmtPct(dist.rebate_pct)}</strong>
        </div>
      </div>
    ` : '';

    const plats = detail?.platforms || [];
    const platHtml = plats.length ? `
      <div class="bp2-geo-insp-sec-lbl">Channel Mix</div>
      <div class="bp2-geo-plat-bar">
        ${plats.map((p) => `
          <div class="bp2-geo-plat-row">
            <span style="font-weight:600;color:var(--foreground);">${esc(p.platform)}</span>
            <div class="bp2-geo-plat-track"><div class="bp2-geo-plat-fill" style="width:${Math.min(100, Math.max(2, p.share_pct))}%;"></div></div>
            <span class="mono" style="text-align:right;color:var(--muted-foreground);">${fmtPct(p.share_pct)}</span>
          </div>
        `).join('')}
      </div>
    ` : '';

    const skus = (detail?.top_skus || []).slice(0, 5);
    const skuHtml = skus.length ? `
      <div class="bp2-geo-insp-sec-lbl">Top 5 SKUs in City (Local Affinity)</div>
      <div class="bp2-geo-sku-mini-list">
        ${skus.map((s) => {
          const affCls = s.local_affinity >= 1.5 ? 'accent' : (s.local_affinity <= 0.7 ? 'muted' : 'pos');
          return `
            <div class="bp2-geo-sku-mini">
              <div class="bp2-geo-sku-mini-top">
                <span class="bp2-geo-sku-mini-name" title="${esc(s.product_name)}">${esc(s.product_name)}</span>
                <span class="bp2-geo-pill ${affCls}" title="City Share / National Share">${Number(s.local_affinity || 1).toFixed(1)}×</span>
              </div>
              <div class="bp2-geo-sku-mini-meta mono">
                <span>${esc(s.sku_code)}</span>
                <span style="display:inline-flex;align-items:center;gap:6px;">
                  <span><b>${fmtRp(s.nmv)}</b> · ${fmtNum(s.net_orders)} ord</span>
                  <button type="button" class="bp2-geo-link-pill" data-open-sku-map="${esc(s.sku_code)}" data-open-sku-name="${esc(s.product_name)}" title="Explore this SKU across 514 districts">Map &rarr;</button>
                </span>
              </div>
            </div>
          `;
        }).join('')}
      </div>
    ` : `<div style="font-size:.76rem;color:var(--muted-foreground);">No SKU breakdown available for this city.</div>`;

    const trendPts = detail?.daily_trend || [];
    const trendHtml = trendPts.length >= 2 ? `
      <div class="bp2-geo-insp-sec-lbl">NMV &amp; Cancel Trend</div>
      <div class="bp2-geo-insp-trend" id="geoInspMiniTrend"></div>
    ` : '';

    bodyEl.innerHTML = kpiHtml + trendHtml + platHtml + skuHtml;
    bodyEl.querySelectorAll('[data-open-sku-map]').forEach((btn) => {
      btn.addEventListener('click', (ev) => {
        ev.stopPropagation();
        openSkuInSkuFirst(btn.getAttribute('data-open-sku-map'), btn.getAttribute('data-open-sku-name'));
      });
    });

    if (trendPts.length >= 2) {
      renderInspectorMiniTrend(trendPts);
    }
  }

  function renderInspectorMiniTrend(pts) {
    const dom = $('geoInspMiniTrend');
    if (!dom || typeof echarts === 'undefined') return;
    if (inspTrendChart) {
      try { inspTrendChart.dispose(); } catch (_) {}
      inspTrendChart = null;
    }
    inspTrendChart = echarts.init(dom);
    const dark = isDark();
    inspTrendChart.setOption({
      backgroundColor: 'transparent',
      grid: { left: 4, right: 4, top: 10, bottom: 20, containLabel: true },
      tooltip: {
        trigger: 'axis',
        backgroundColor: dark ? '#18181B' : '#FFFFFF',
        borderColor: dark ? '#3F3F46' : '#E4E4E7',
        textStyle: { color: dark ? '#FAFAFA' : '#09090B', fontSize: 11 },
        formatter: (items) => {
          if (!items || !items.length) return '';
          const idx = items[0].dataIndex;
          const p = pts[idx];
          return `<b>${esc(p.label)}</b><br/>NMV: <b>${fmtRp(p.nmv)}</b><br/>Cancel: <b>${fmtPct(p.cancel_rate_pct)}</b>`;
        },
      },
      xAxis: {
        type: 'category',
        data: pts.map((p) => p.label),
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: { color: dark ? '#A1A1AA' : '#71717A', fontSize: 9.5, interval: 'auto' },
      },
      yAxis: [
        { type: 'value', show: false },
        { type: 'value', show: false, min: 0, max: (v) => Math.max(40, Math.ceil(v.max * 1.15)) },
      ],
      series: [
        {
          name: 'NMV',
          type: 'bar',
          barMaxWidth: 10,
          itemStyle: { color: 'rgba(255, 107, 0, 0.72)', borderRadius: [3, 3, 0, 0] },
          data: pts.map((p) => p.nmv),
        },
        {
          name: 'Cancel %',
          type: 'line',
          yAxisIndex: 1,
          smooth: true,
          symbol: 'none',
          lineStyle: { color: '#DC2626', width: 1.75 },
          data: pts.map((p) => p.cancel_rate_pct),
        },
      ],
    });
  }

  /* ── 5B. Regional Expansion Trend Chart (Jabodetabek vs Java vs Ex-Java) ── */
  function renderTierTrendChart() {
    const dom = $('geoTierTrendChart');
    const pts = overviewData?.tier_trend || [];
    if (!dom || typeof echarts === 'undefined') return;
    if (!pts.length) {
      dom.innerHTML = '<div style="padding:28px;text-align:center;color:var(--muted-foreground);font-size:.78rem;">No trend data for selected period.</div>';
      return;
    }
    if (!tierTrendChart) tierTrendChart = echarts.init(dom);
    const dark = isDark();
    const isShare = tierTrendMode === 'share';
    const labels = pts.map((p) => p.label);

    tierTrendChart.setOption({
      backgroundColor: 'transparent',
      animationDurationUpdate: 320,
      tooltip: {
        trigger: 'axis',
        backgroundColor: dark ? '#18181B' : '#FFFFFF',
        borderColor: dark ? '#3F3F46' : '#E4E4E7',
        textStyle: { color: dark ? '#FAFAFA' : '#09090B', fontSize: 12 },
        formatter: (items) => {
          if (!items || !items.length) return '';
          const p = pts[items[0].dataIndex];
          return `
            <div style="font-weight:700;margin-bottom:4px;">${esc(p.label)}</div>
            <div><span style="color:#FF6B00;">●</span> Jabodetabek: <b>${fmtPct(p.jabo_share)}</b> (${fmtRp(p.jabo_nmv)})</div>
            <div><span style="color:#FDBA74;">●</span> Java (Non-Jabo): <b>${fmtPct(p.java_share)}</b> (${fmtRp(p.java_nmv)})</div>
            <div><span style="color:${dark ? '#A1A1AA' : '#52525B'};">●</span> Ex-Java: <b>${fmtPct(p.ex_share)}</b> (${fmtRp(p.ex_nmv)})</div>
          `;
        },
      },
      legend: {
        top: 6,
        right: 16,
        textStyle: { color: dark ? '#A1A1AA' : '#71717A', fontSize: 11 },
      },
      grid: { left: 52, right: 20, top: 34, bottom: 28 },
      xAxis: {
        type: 'category',
        boundaryGap: false,
        data: labels,
        axisLine: { lineStyle: { color: dark ? '#27272A' : '#E4E4E7' } },
        axisLabel: { color: dark ? '#A1A1AA' : '#71717A', fontSize: 10 },
      },
      yAxis: {
        type: 'value',
        max: isShare ? 100 : null,
        axisLabel: {
          color: dark ? '#A1A1AA' : '#71717A',
          fontSize: 10,
          formatter: (v) => (isConf() ? '••' : (isShare ? `${v}%` : (v >= 1e9 ? `${(v / 1e9).toFixed(1)}B` : `${(v / 1e6).toFixed(0)}M`))),
        },
        splitLine: { lineStyle: { color: dark ? '#27272A' : '#F4F4F5' } },
      },
      series: [
        {
          name: 'Jabodetabek',
          type: 'line',
          stack: isShare ? 'tier' : undefined,
          areaStyle: isShare ? { opacity: 0.82 } : { opacity: 0.14 },
          smooth: true,
          symbol: 'none',
          itemStyle: { color: '#FF6B00' },
          data: pts.map((p) => (isShare ? p.jabo_share : p.jabo_nmv)),
        },
        {
          name: 'Java (Non-Jabo)',
          type: 'line',
          stack: isShare ? 'tier' : undefined,
          areaStyle: isShare ? { opacity: 0.85 } : { opacity: 0.14 },
          smooth: true,
          symbol: 'none',
          itemStyle: { color: '#FDBA74' },
          data: pts.map((p) => (isShare ? p.java_share : p.java_nmv)),
        },
        {
          name: 'Ex-Java',
          type: 'line',
          stack: isShare ? 'tier' : undefined,
          areaStyle: isShare ? { opacity: 0.78 } : { opacity: 0.12 },
          smooth: true,
          symbol: 'none',
          itemStyle: { color: dark ? '#A1A1AA' : '#52525B' },
          data: pts.map((p) => (isShare ? p.ex_share : p.ex_nmv)),
        },
      ],
    }, true);
  }

  /* ── 5C. Channel Mix by Regional Tier & Channel Gap Opportunities ── */
  function renderChannelDominanceAndGaps() {
    const matrixEl = $('geoTierPlatMatrix');
    const dark = isDark();
    const pColor = (p) => (p === 'Tiktok' && dark ? '#E4E4E7' : (PLAT_COLORS[p] || '#94A3B8'));

    if (matrixEl) {
      const mat = overviewData?.tier_platform_matrix || [];
      matrixEl.innerHTML = mat.length ? mat.map((row) => `
        <div class="bp2-geo-matrix-row">
          <div class="bp2-geo-matrix-head">
            <span>${esc(row.tier)}</span>
            <span class="mono" style="color:var(--muted-foreground);font-weight:500;">${fmtRp(row.total_nmv)}</span>
          </div>
          <div class="bp2-geo-stacked-bar">
            ${(row.platforms || []).filter((p) => p.share_pct > 0).map((p) =>
              `<div style="width:${p.share_pct}%;background:${pColor(p.platform)};" title="${esc(p.platform)}: ${fmtPct(p.share_pct)} (${fmtRp(p.nmv)})"></div>`
            ).join('')}
          </div>
          <div class="bp2-geo-matrix-leg mono">
            ${(row.platforms || []).map((p) =>
              `<span><span class="bp2-geo-dot" style="background:${pColor(p.platform)};display:inline-block;margin-right:4px;"></span>${esc(p.platform)} <b style="color:var(--foreground);">${fmtPct(p.share_pct)}</b></span>`
            ).join('')}
          </div>
        </div>
      `).join('') : '<div style="font-size:.76rem;color:var(--muted-foreground);">No channel tier data available.</div>';
    }

    const gapBody = $('geoChannelGapBody');
    if (gapBody) {
      const gaps = overviewData?.channel_gaps || [];
      gapBody.innerHTML = gaps.length ? gaps.map((g) => `
        <tr class="clickable" data-gap-code="${esc(g.code)}">
          <td>
            <b>${esc(g.name)}</b>
            <div style="font-size:.67rem;color:var(--muted-foreground);">${esc(g.province)} · Winner: ${esc(g.top_platform)}</div>
          </td>
          <td><span class="bp2-geo-pill warn">${esc(g.platform)} (-${Number(g.gap_pp || 0).toFixed(1)}pp)</span></td>
          <td class="num mono">${fmtPct(g.city_plat_share_pct)} <span style="color:var(--muted-foreground);">vs ${fmtPct(g.nat_plat_share_pct)}</span></td>
          <td class="num mono" style="font-weight:700;color:var(--primary);">+${fmtRp(g.est_upside_nmv)}</td>
        </tr>
      `).join('') : '<tr><td colspan="4" style="text-align:center;color:var(--muted-foreground);padding:20px;">Channel distribution is balanced across major cities (no &ge;8pp gap).</td></tr>';

      gapBody.querySelectorAll('[data-gap-code]').forEach((tr) => {
        tr.addEventListener('click', () => selectDistrict(tr.getAttribute('data-gap-code'), true, { flyMap: true }));
      });
    }
  }

  /* ── 5D. Head-to-Head 2–3 City Comparison ── */
  function syncInspectorCompareBtn() {
    const btn = $('geoInspCompareBtn');
    if (!btn) return;
    const added = selectedDistrictCode && compareCodes.includes(selectedDistrictCode);
    btn.classList.toggle('is-added', Boolean(added));
    btn.textContent = added ? '✓ In Compare' : '+ Compare';
  }

  function toggleCompareCity(code) {
    if (!code) return;
    const idx = compareCodes.indexOf(code);
    if (idx >= 0) {
      compareCodes.splice(idx, 1);
    } else {
      if (compareCodes.length >= 3) compareCodes.shift();
      compareCodes.push(code);
    }
    syncInspectorCompareBtn();
    renderCompareBar();
    renderDistrictTable();
    if (compareCodes.length >= 2) {
      loadCompareCities();
    } else if ($('geoCompareBody')) {
      $('geoCompareBody').innerHTML = compareCodes.length === 1
        ? '<div style="padding:16px;text-align:center;color:var(--muted-foreground);font-size:.76rem;">Select 1 more city to view side-by-side comparison.</div>'
        : '';
    }
  }

  function renderCompareBar() {
    const chipsEl = $('geoCompareChips');
    const clearBtn = $('geoCompareClearBtn');
    if (clearBtn) clearBtn.style.display = compareCodes.length ? '' : 'none';
    if (!chipsEl) return;
    if (!compareCodes.length) {
      chipsEl.innerHTML = '<span style="font-size:.73rem;color:var(--muted-foreground);">Click "+ Compare" in the Inspector or any row in the Leaderboard below (up to 3 cities).</span>';
      return;
    }
    const dists = overviewData?.districts || [];
    chipsEl.innerHTML = compareCodes.map((c) => {
      const d = dists.find((x) => x.code === c);
      return `<span class="bp2-geo-cmp-chip">${esc(d ? d.name : c)}<button type="button" data-cmp-rm="${esc(c)}" aria-label="Remove">&times;</button></span>`;
    }).join('');
    chipsEl.querySelectorAll('[data-cmp-rm]').forEach((b) => {
      b.addEventListener('click', () => toggleCompareCity(b.getAttribute('data-cmp-rm')));
    });
  }

  async function loadCompareCities() {
    const bodyEl = $('geoCompareBody');
    if (!bodyEl || compareCodes.length < 2 || !cfg) return;
    bodyEl.innerHTML = '<div style="padding:20px;text-align:center;color:var(--muted-foreground);font-size:.78rem;">Loading side-by-side district comparison…</div>';
    try {
      const params = cfg.getFilterParams ? cfg.getFilterParams() : new URLSearchParams();
      params.set('mode', 'compare');
      params.set('district_codes', compareCodes.join(','));
      const url = new URL(cfg.skuDetailUrl, window.location.origin);
      params.forEach((v, k) => url.searchParams.append(k, v));
      const res = await fetch(url);
      if (!res.ok) throw new Error('HTTP ' + res.status);
      const data = await res.json();
      renderCompareGrid(data);
    } catch (err) {
      console.error('Compare error:', err);
      bodyEl.innerHTML = '<div style="padding:16px;color:var(--muted-foreground);font-size:.78rem;">Failed to load comparison.</div>';
    }
  }

  function renderCompareGrid(data) {
    const bodyEl = $('geoCompareBody');
    if (!bodyEl) return;
    const cities = data?.cities || [];
    if (!cities.length) {
      bodyEl.innerHTML = '<div style="padding:16px;text-align:center;color:var(--muted-foreground);font-size:.78rem;">No data for selected cities.</div>';
      return;
    }
    const maxNmv = Math.max(...cities.map((c) => c.nmv || 0));
    const minCancel = Math.min(...cities.map((c) => c.cancel_rate_pct || 999));

    bodyEl.innerHTML = `<div class="bp2-geo-compare-grid">${cities.map((c) => {
      const gCls = c.nmv_growth == null ? 'muted' : (c.nmv_growth >= 0 ? 'pos' : 'neg');
      return `
        <div class="bp2-geo-cmp-col">
          <div style="display:flex;align-items:flex-start;justify-content:space-between;gap:8px;">
            <div>
              <div style="font-size:.86rem;font-weight:700;color:var(--foreground);">${esc(c.name)}</div>
              <div style="font-size:.69rem;color:var(--muted-foreground);">${esc(c.province)} · ${esc(c.tier)}</div>
            </div>
            <span class="bp2-geo-pill ${gCls}">${fmtGrowth(c.nmv_growth)}</span>
          </div>
          <div class="bp2-geo-cmp-metrics">
            <div class="bp2-geo-cmp-stat">
              <span>NMV ${c.nmv === maxNmv ? '★' : ''}</span>
              <strong>${fmtRp(c.nmv)}</strong>
            </div>
            <div class="bp2-geo-cmp-stat">
              <span>Cancel Rate ${c.cancel_rate_pct === minCancel ? '✓' : ''}</span>
              <strong style="color:${c.cancel_rate_pct >= 25 ? '#DC2626' : 'var(--foreground)'};">${fmtPct(c.cancel_rate_pct)}</strong>
            </div>
            <div class="bp2-geo-cmp-stat">
              <span>Rebate (Plat / Seller)</span>
              <strong>${fmtPct(c.rebate_pct)} <span style="font-size:.66rem;font-weight:500;color:var(--muted-foreground);">(${fmtPct(c.plat_rebate_pct)}/${fmtPct(c.seller_rebate_pct)})</span></strong>
            </div>
            <div class="bp2-geo-cmp-stat">
              <span>AOV · Ord/Buyer</span>
              <strong>${fmtRp(c.aov)} · ${isConf() ? '••×' : Number(c.orders_per_buyer || 0).toFixed(2) + '×'}</strong>
            </div>
          </div>
          <div>
            <div class="bp2-geo-insp-sec-lbl" style="margin-bottom:4px;">Channel Split</div>
            <div class="bp2-geo-plat-bar">
              ${(c.platforms || []).slice(0, 4).map((p) => `
                <div class="bp2-geo-plat-row">
                  <span style="font-weight:600;">${esc(p.platform)}</span>
                  <div class="bp2-geo-plat-track"><div class="bp2-geo-plat-fill" style="width:${Math.min(100, Math.max(2, p.share_pct))}%;"></div></div>
                  <span class="mono" style="text-align:right;color:var(--muted-foreground);">${fmtPct(p.share_pct)}</span>
                </div>
              `).join('')}
            </div>
          </div>
          <div>
            <div class="bp2-geo-insp-sec-lbl" style="margin-bottom:4px;">Top 5 SKUs</div>
            <div style="display:flex;flex-direction:column;gap:4px;">
              ${(c.top_skus || []).map((s) => `
                <div style="display:flex;align-items:center;justify-content:space-between;gap:6px;font-size:.71rem;padding:4px 6px;border-radius:5px;background:var(--muted);">
                  <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;" title="${esc(s.product_name)}">
                    <span class="bp2-geo-pill ${s.is_shared ? 'muted' : 'accent'}" style="font-size:.6rem;padding:1px 5px;margin-right:4px;">${s.is_shared ? 'Shared' : 'Local'}</span>${esc(s.sku_code)}
                  </span>
                  <span class="mono" style="font-weight:600;flex-shrink:0;">${fmtRp(s.nmv)}</span>
                </div>
              `).join('')}
            </div>
          </div>
        </div>
      `;
    }).join('')}</div>`;
  }

  /* ── 5E. 1-Click Province -> District Drilldown ── */
  async function drillProvinceToDistricts(isSkuFirst) {
    const provInfo = isSkuFirst ? focusedSfProv : focusedGeoProv;
    if (!provInfo) return;
    const coord = (centroidsByLevel.province || {})[provInfo.geoName];

    if (isSkuFirst) {
      sfMapLevel = 'district';
      document.querySelectorAll('[data-sf-map-level]').forEach((b) => b.classList.toggle('active', b.getAttribute('data-sf-map-level') === 'district'));
      if ($('sfMapDrillBtn')) $('sfMapDrillBtn').style.display = 'none';
      focusedSfProv = null;
      await renderSkuFirstMap({ preserveCamera: true });
      if (sfMapChart && coord) flyToCamera(sfMapChart, coord, 5.2, []);
    } else {
      mapLevel = 'district';
      document.querySelectorAll('[data-geo-map-level]').forEach((b) => b.classList.toggle('active', b.getAttribute('data-geo-map-level') === 'district'));
      if ($('geoMapDrillBtn')) $('geoMapDrillBtn').style.display = 'none';
      focusedGeoProv = null;
      await renderMap({ preserveCamera: true });
      if (mapChart && coord) flyToCamera(mapChart, coord, 5.2, []);
    }
  }

  /* ── 6. District Efficiency Matrix (4-Quadrant Scatter) ── */
  function renderQuadrantAndScatter() {
    if (!overviewData) return;
    const qs = overviewData.quadrant_summary || {};
    const th = overviewData.quadrant_thresholds || {};
    const defs = [
      { key: 'cash_cow',       label: 'Cash Cows',       desc: 'High NMV · Low Cancel',  color: '#FF6B00' },
      { key: 'bleeding_giant', label: 'Bleeding Giants', desc: 'High NMV · High Cancel', color: '#DC2626' },
      { key: 'hidden_gem',     label: 'Hidden Gems',     desc: 'Emerging · Low Cancel',  color: '#10B981' },
      { key: 'drag',           label: 'Drag / Marginal', desc: 'Low NMV · High Cancel',  color: '#71717A' },
    ];

    const strip = $('geoQuadStrip');
    if (strip) {
      strip.innerHTML = defs.map((q) => {
        const st = qs[q.key] || { count: 0, nmv: 0, share_pct: 0 };
        const isAct = activeQuadFilter === q.key;
        return `
          <button type="button" class="bp2-geo-quad-btn${isAct ? ' active' : ''}" data-geo-quad="${q.key}">
            <div class="bp2-geo-quad-head">
              <span><span class="bp2-geo-dot" style="background:${q.color};display:inline-block;margin-right:6px;"></span>${q.label}</span>
              <span class="bp2-geo-pill muted">${st.count}</span>
            </div>
            <div class="bp2-geo-quad-val">${fmtRp(st.nmv)} <span style="font-size:.72rem;font-weight:500;color:var(--muted-foreground);">(${fmtPct(st.share_pct)})</span></div>
            <div class="bp2-geo-quad-desc">${q.desc}</div>
          </button>
        `;
      }).join('');

      strip.querySelectorAll('[data-geo-quad]').forEach((btn) => {
        btn.addEventListener('click', () => {
          const k = btn.getAttribute('data-geo-quad');
          activeQuadFilter = (activeQuadFilter === k) ? 'all' : k;
          renderQuadrantAndScatter();
          tblPage = 1;
          renderDistrictTable();
        });
      });
    }

    const dom = $('geoScatterChart');
    if (!dom || typeof echarts === 'undefined') return;
    if (!scatterChart) {
      scatterChart = echarts.init(dom);
      scatterChart.on('click', (params) => {
        if (params.data && params.data.code) {
          selectDistrict(params.data.code, true);
        }
      });
    }

    const dark = isDark();
    const qColors = { cash_cow: '#FF6B00', bleeding_giant: '#DC2626', hidden_gem: '#10B981', drag: '#71717A' };
    const yMeta = {
      cancel_rate_pct:  { name: 'Cancel Rate (%)',   med: th.median_cancel_pct },
      rebate_pct:       { name: 'Rebate % of NMV',   med: th.median_rebate_pct },
      orders_per_buyer: { name: 'Orders / Buyer',    med: overviewData.kpi_strip?.orders_per_buyer || 1.1 },
    }[scatterYAxis];

    const pool = (overviewData.districts || []).filter((d) =>
      d.nmv > 0 && (activeQuadFilter === 'all' || d.quadrant === activeQuadFilter)
    ).slice(0, 220);

    const pts = pool.map((d) => ({
      value: [Math.max(1, d.nmv), Number(d[scatterYAxis] || 0), d.net_orders],
      code: d.code,
      name: d.name,
      province: d.province_short,
      tier: d.tier,
      quadrant: d.quadrant,
      nmv: d.nmv,
      cancel_rate_pct: d.cancel_rate_pct,
      rebate_pct: d.rebate_pct,
      orders_per_buyer: d.orders_per_buyer,
      itemStyle: { color: qColors[d.quadrant] || '#71717A', opacity: 0.82 },
    }));

    scatterChart.setOption({
      backgroundColor: 'transparent',
      grid: { left: 56, right: 24, top: 24, bottom: 42 },
      tooltip: {
        trigger: 'item',
        backgroundColor: dark ? '#18181B' : '#FFFFFF',
        borderColor: dark ? '#27272A' : '#E4E4E7',
        borderWidth: 1,
        textStyle: { color: dark ? '#FAFAFA' : '#09090B', fontSize: 12 },
        formatter: (p) => {
          const d = p.data;
          return `
            <div style="font-weight:700;">${esc(d.name)}</div>
            <div style="font-size:11px;opacity:.7;margin-bottom:5px;">${esc(d.province)} · ${esc(d.tier)}</div>
            <div>NMV: <b>${fmtRp(d.nmv)}</b></div>
            <div>Cancel Rate: <b>${fmtPct(d.cancel_rate_pct)}</b></div>
            <div>Rebate % NMV: <b>${fmtPct(d.rebate_pct)}</b></div>
            <div>Orders / Buyer: <b>${isConf() ? '•••×' : Number(d.orders_per_buyer || 0).toFixed(2) + '×'}</b></div>
          `;
        },
      },
      xAxis: {
        type: 'log',
        name: 'District NMV (Log Scale)',
        nameLocation: 'middle',
        nameGap: 26,
        nameTextStyle: { color: dark ? '#A1A1AA' : '#71717A', fontSize: 11 },
        axisLabel: {
          color: dark ? '#A1A1AA' : '#71717A',
          fontSize: 10,
          formatter: (v) => (isConf() ? '••' : (v >= 1e9 ? `${(v / 1e9).toFixed(0)}B` : (v >= 1e6 ? `${(v / 1e6).toFixed(0)}M` : `${(v / 1e3).toFixed(0)}K`))),
        },
        splitLine: { lineStyle: { color: dark ? '#27272A' : '#F4F4F5' } },
      },
      yAxis: {
        type: 'value',
        name: yMeta.name,
        nameTextStyle: { color: dark ? '#A1A1AA' : '#71717A', fontSize: 11 },
        axisLabel: { color: dark ? '#A1A1AA' : '#71717A', fontSize: 10 },
        splitLine: { lineStyle: { color: dark ? '#27272A' : '#F4F4F5' } },
      },
      series: [
        {
          type: 'scatter',
          symbolSize: (val) => Math.max(7, Math.min(26, Math.sqrt(val[2] || 1) * 0.55 + 5)),
          data: pts,
          markLine: {
            silent: true,
            symbol: 'none',
            lineStyle: { type: 'dashed', color: dark ? '#52525B' : '#A1A1AA', width: 1 },
            label: { color: dark ? '#A1A1AA' : '#71717A', fontSize: 10 },
            data: [
              ...(th.scale_cut_nmv > 0 ? [{ xAxis: th.scale_cut_nmv, name: 'Scale P75' }] : []),
              ...(yMeta.med > 0 ? [{ yAxis: yMeta.med, name: 'Median' }] : []),
            ],
          },
        },
      ],
    }, true);
  }

  /* ── 7. District x SKU Intelligence (Local Hero & SKU White-Space) ── */
  function renderLocalHeroTable(dist, detail) {
    const lbl = $('geoLocalHeroCityLabel');
    if (lbl) lbl.textContent = dist ? `${dist.name} (${dist.province_short})` : 'Selected District';
    const tbody = $('geoLocalHeroBody');
    if (!tbody) return;
    const skus = detail?.top_skus || [];
    if (!skus.length) {
      tbody.innerHTML = '<tr><td colspan="8" style="text-align:center;color:var(--muted-foreground);padding:20px;">No SKU data for this district in selected timeframe.</td></tr>';
      return;
    }
    tbody.innerHTML = skus.map((s) => {
      const affCls = s.local_affinity >= 1.5 ? 'accent' : (s.local_affinity <= 0.7 ? 'muted' : 'pos');
      return `
        <tr>
          <td class="mono" style="font-weight:600;white-space:nowrap;">
            <div>${esc(s.sku_code)}</div>
            <button type="button" class="bp2-geo-link-pill" style="margin-top:3px;" data-open-sku-map="${esc(s.sku_code)}" data-open-sku-name="${esc(s.product_name)}">Map SKU &rarr;</button>
          </td>
          <td style="max-width:280px;">${esc(s.product_name)}</td>
          <td class="num mono" style="font-weight:600;">${fmtRp(s.nmv)}</td>
          <td class="num mono">${fmtPct(s.city_share_pct)}</td>
          <td class="num mono">${fmtPct(s.national_share_pct)}</td>
          <td class="num"><span class="bp2-geo-pill ${affCls}">${Number(s.local_affinity || 1).toFixed(2)}×</span></td>
          <td class="num mono">${fmtNum(s.net_orders)}</td>
          <td class="num mono">${fmtPct(s.price_realization_pct)}</td>
        </tr>
      `;
    }).join('');
    tbody.querySelectorAll('[data-open-sku-map]').forEach((btn) => {
      btn.addEventListener('click', () => {
        openSkuInSkuFirst(btn.getAttribute('data-open-sku-map'), btn.getAttribute('data-open-sku-name'));
      });
    });
  }

  async function loadSkuWhitespace(skuCode) {
    if (!skuCode) return;
    selectedWhitespaceSku = skuCode;
    const wsWrap = $('geoWhitespaceWrap');
    if (cachedWhitespaceDetail[skuCode]) {
      renderSkuWhitespace(cachedWhitespaceDetail[skuCode]);
      return;
    }
    if (wsWrap) wsWrap.innerHTML = '<div style="padding:24px;text-align:center;color:var(--muted-foreground);font-size:.8rem;">Analyzing under-penetrated cities for selected SKU…</div>';

    try {
      const params = cfg.getFilterParams ? cfg.getFilterParams() : new URLSearchParams();
      params.set('mode', 'sku_whitespace');
      params.set('sku_code', skuCode);
      const url = new URL(cfg.skuDetailUrl, window.location.origin);
      params.forEach((v, k) => url.searchParams.append(k, v));
      const res = await fetch(url);
      if (!res.ok) throw new Error('HTTP ' + res.status);
      const data = await res.json();
      cachedWhitespaceDetail[skuCode] = data;
      renderSkuWhitespace(data);
    } catch (err) {
      console.error('SKU whitespace error:', err);
      if (wsWrap) wsWrap.innerHTML = '<div style="padding:20px;color:var(--muted-foreground);font-size:.8rem;">Failed to load SKU White-Space analysis.</div>';
    }
  }

  function renderSkuWhitespace(data) {
    const wsWrap = $('geoWhitespaceWrap');
    if (!wsWrap) return;
    if (!data || !data.has_data) {
      wsWrap.innerHTML = '<div style="padding:20px;color:var(--muted-foreground);font-size:.8rem;">No white-space data found for this SKU.</div>';
      return;
    }
    const sk = data.sku;
    const ws = data.whitespace_cities || [];
    const sh = data.stronghold_cities || [];

    wsWrap.innerHTML = `
      <div style="padding:12px 16px;border-bottom:1px solid var(--border);display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;">
        <div>
          <div style="font-size:.82rem;font-weight:700;color:var(--foreground);">${esc(sk.product_name)}</div>
          <div class="mono" style="font-size:.72rem;color:var(--muted-foreground);">${esc(sk.sku_code)} · National NMV ${fmtRp(sk.national_nmv)} (${fmtPct(sk.national_share_pct)} share) · RSP Realization ${fmtPct(sk.price_realization_pct)}</div>
        </div>
        <div style="text-align:right;">
          <div style="font-size:.68rem;color:var(--muted-foreground);text-transform:uppercase;letter-spacing:.04em;font-weight:700;">Est. Top-City White-Space Upside</div>
          <div class="mono" style="font-size:1.1rem;font-weight:800;color:var(--primary);">+${fmtRp(sk.total_whitespace_upside)}</div>
        </div>
      </div>
      <div class="bp2-geo-ws-grid">
        <div class="bp2-geo-card" style="box-shadow:none;">
          <div class="bp2-geo-card-head" style="padding:10px 12px;">
            <div>
              <h4 class="bp2-geo-card-title" style="font-size:.8rem;">Under-Penetrated Major Cities (White-Space)</h4>
              <p class="bp2-geo-card-sub">High brand NMV cities where this SKU sits below 0.85× national penetration</p>
            </div>
          </div>
          <div class="bp2-geo-tbl-wrap">
            <table class="bp2-geo-tbl">
              <thead>
                <tr>
                  <th>District</th>
                  <th class="num">Brand City NMV</th>
                  <th class="num">SKU NMV</th>
                  <th class="num">Pen. Index</th>
                  <th class="num">Est. Upside</th>
                </tr>
              </thead>
              <tbody>
                ${ws.length ? ws.map((r) => `
                  <tr class="clickable" data-ws-code="${esc(r.code)}">
                    <td><b>${esc(r.name)}</b><div style="font-size:.68rem;color:var(--muted-foreground);">${esc(r.province)} · ${esc(r.tier)}</div></td>
                    <td class="num mono">${fmtRp(r.brand_city_nmv)}</td>
                    <td class="num mono">${fmtRp(r.sku_city_nmv)}</td>
                    <td class="num"><span class="bp2-geo-pill warn">${Number(r.penetration_index || 0).toFixed(2)}×</span></td>
                    <td class="num mono" style="font-weight:700;color:var(--primary);">+${fmtRp(r.est_whitespace_nmv)}</td>
                  </tr>
                `).join('') : '<tr><td colspan="5" style="text-align:center;color:var(--muted-foreground);padding:16px;">Evenly penetrated across top 35 cities.</td></tr>'}
              </tbody>
            </table>
          </div>
        </div>

        <div class="bp2-geo-card" style="box-shadow:none;">
          <div class="bp2-geo-card-head" style="padding:10px 12px;">
            <div>
              <h4 class="bp2-geo-card-title" style="font-size:.8rem;">Top Stronghold Cities</h4>
              <p class="bp2-geo-card-sub">Cities where this SKU over-indexes vs national mix</p>
            </div>
          </div>
          <div class="bp2-geo-tbl-wrap">
            <table class="bp2-geo-tbl">
              <thead>
                <tr>
                  <th>District</th>
                  <th class="num">SKU NMV</th>
                  <th class="num">Pen. Index</th>
                  <th class="num">RSP %</th>
                </tr>
              </thead>
              <tbody>
                ${sh.map((r) => `
                  <tr class="clickable" data-ws-code="${esc(r.code)}">
                    <td><b>${esc(r.name)}</b><div style="font-size:.68rem;color:var(--muted-foreground);">${esc(r.province)}</div></td>
                    <td class="num mono" style="font-weight:600;">${fmtRp(r.sku_city_nmv)}</td>
                    <td class="num"><span class="bp2-geo-pill pos">${Number(r.penetration_index || 0).toFixed(2)}×</span></td>
                    <td class="num mono">${fmtPct(r.price_realization_pct)}</td>
                  </tr>
                `).join('')}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;

    wsWrap.querySelectorAll('[data-ws-code]').forEach((tr) => {
      tr.addEventListener('click', () => selectDistrict(tr.getAttribute('data-ws-code'), true));
    });
  }

  /* ── 8. Searchable, Filterable, Sortable 512-District Leaderboard ── */
  function getFilteredDistricts() {
    const q = tblSearch.trim().toLowerCase();
    return (overviewData?.districts || []).filter((d) => {
      if (tblTier !== 'all' && d.tier !== tblTier) return false;
      if (tblProvince !== 'all' && d.province !== tblProvince) return false;
      if (activeQuadFilter !== 'all' && d.quadrant !== activeQuadFilter) return false;
      if (q && !(d.name.toLowerCase().includes(q) || d.province_short.toLowerCase().includes(q) || d.code.includes(q))) return false;
      return true;
    }).sort((a, b) => {
      const av = a[tblSortKey] ?? -999999;
      const bv = b[tblSortKey] ?? -999999;
      if (typeof av === 'string') return tblSortDir === 'asc' ? av.localeCompare(bv) : bv.localeCompare(av);
      return tblSortDir === 'asc' ? av - bv : bv - av;
    });
  }

  function renderDistrictTable() {
    const tbody = $('geoDistrictTblBody');
    if (!tbody || !overviewData) return;
    const filtered = getFilteredDistricts();
    const total = filtered.length;
    const totalPages = Math.max(1, Math.ceil(total / TBL_PAGE_SIZE));
    if (tblPage > totalPages) tblPage = totalPages;
    const start = (tblPage - 1) * TBL_PAGE_SIZE;
    const slice = filtered.slice(start, start + TBL_PAGE_SIZE);

    if ($('geoTblCount')) {
      $('geoTblCount').textContent = `Showing ${total ? start + 1 : 0}–${Math.min(start + TBL_PAGE_SIZE, total)} of ${total} districts`;
    }
    if ($('geoTblPageInfo')) $('geoTblPageInfo').textContent = `Page ${tblPage} / ${totalPages}`;
    if ($('geoTblPrev')) $('geoTblPrev').disabled = tblPage <= 1;
    if ($('geoTblNext')) $('geoTblNext').disabled = tblPage >= totalPages;

    const qLabels = {
      cash_cow:       ['Cash Cow', 'accent'],
      bleeding_giant: ['Bleeding', 'neg'],
      hidden_gem:     ['Hidden Gem', 'pos'],
      drag:           ['Drag', 'muted'],
    };

    tbody.innerHTML = slice.length ? slice.map((d) => {
      const gCls = d.nmv_growth == null ? 'muted' : (d.nmv_growth >= 0 ? 'pos' : 'neg');
      const [qTxt, qCls] = qLabels[d.quadrant] || ['—', 'muted'];
      const isSel = d.code === selectedDistrictCode;
      return `
        <tr class="clickable${isSel ? ' is-selected' : ''}" data-dist-code="${esc(d.code)}">
          <td>
            <div style="font-weight:600;">${esc(d.name)}</div>
            <div style="font-size:.68rem;color:var(--muted-foreground);">${esc(d.province_short)} · ${esc(d.tier)} · <span class="mono">${esc(d.code)}</span></div>
          </td>
          <td><span class="bp2-geo-pill ${qCls}">${qTxt}</span></td>
          <td class="num mono" style="font-weight:600;">${fmtRp(d.nmv)}</td>
          <td class="num mono">${fmtPct(d.share_pct)}</td>
          <td class="num"><span class="bp2-geo-pill ${gCls}">${fmtGrowth(d.nmv_growth)}</span></td>
          <td class="num mono">${fmtNum(d.net_orders)}</td>
          <td class="num mono">${fmtNum(d.unique_buyers)}</td>
          <td class="num mono">${isConf() ? '•••×' : Number(d.orders_per_buyer || 0).toFixed(2) + '×'}</td>
          <td class="num mono">${fmtRp(d.aov)}</td>
          <td class="num mono" style="color:${d.cancel_rate_pct >= 25 ? '#DC2626' : 'var(--foreground)'};font-weight:${d.cancel_rate_pct >= 25 ? '700' : '500'};">${fmtPct(d.cancel_rate_pct)}</td>
          <td class="num mono">${fmtPct(d.rebate_pct)}</td>
          <td style="text-align:center;">
            <button type="button" class="bp2-geo-cmp-btn-sm${compareCodes.includes(d.code) ? ' is-added' : ''}" data-tbl-cmp="${esc(d.code)}">${compareCodes.includes(d.code) ? '✓ Added' : '+ Compare'}</button>
          </td>
        </tr>
      `;
    }).join('') : '<tr><td colspan="12" style="text-align:center;color:var(--muted-foreground);padding:24px;">No districts match current filters.</td></tr>';

    tbody.querySelectorAll('[data-tbl-cmp]').forEach((btn) => {
      btn.addEventListener('click', (ev) => {
        ev.stopPropagation();
        toggleCompareCity(btn.getAttribute('data-tbl-cmp'));
      });
    });

    tbody.querySelectorAll('[data-dist-code]').forEach((tr) => {
      const code = tr.getAttribute('data-dist-code');
      tr.addEventListener('click', () => selectDistrict(code, true, { flyMap: true }));
      tr.addEventListener('mouseenter', () => {
        if (mapChart && mapLevel === 'district') {
          try { mapChart.dispatchAction({ type: 'highlight', seriesIndex: 0, name: code }); } catch (_) {}
        }
      });
      tr.addEventListener('mouseleave', () => {
        if (mapChart && mapLevel === 'district') {
          try { mapChart.dispatchAction({ type: 'downplay', seriesIndex: 0, name: code }); } catch (_) {}
        }
      });
    });
  }

  function exportDistrictExcel() {
    if (typeof XLSX === 'undefined' || !overviewData) return;
    const rows = getFilteredDistricts().map((d) => ({
      'BPS Code': d.code,
      'District': d.name,
      'Province': d.province_short,
      'Tier': d.tier,
      'Quadrant': d.quadrant,
      'NMV (IDR)': d.nmv,
      'Share (%)': d.share_pct,
      'Growth (%)': d.nmv_growth,
      'GMV (IDR)': d.gmv,
      'Net Orders': d.net_orders,
      'Unique Buyers': d.unique_buyers,
      'Orders/Buyer': d.orders_per_buyer,
      'AOV (IDR)': d.aov,
      'Cancel Rate (%)': d.cancel_rate_pct,
      'Rebate % NMV': d.rebate_pct,
      'Platform Rebate %': d.plat_rebate_pct,
      'Seller Rebate %': d.seller_rebate_pct,
    }));
    const ws = XLSX.utils.json_to_sheet(rows);
    const wb = XLSX.utils.book_new();
    XLSX.utils.book_append_sheet(wb, ws, 'Districts');
    XLSX.writeFile(wb, `Geo_District_Intelligence_${new Date().toISOString().slice(0, 10)}.xlsx`);
  }

  /* =====================================================================
     FLOW B — SKU-FIRST (SKU -> 514-DISTRICT MAP & ECONOMICS)
     ===================================================================== */
  function switchFlowMode(mode) {
    flowMode = mode === 'sku' ? 'sku' : 'geo';
    document.querySelectorAll('[data-geo-flow]').forEach((b) => {
      const act = b.getAttribute('data-geo-flow') === flowMode;
      b.classList.toggle('active', act);
      b.setAttribute('aria-selected', act ? 'true' : 'false');
    });

    const geoWrap = $('geoDistrictContent');
    const skuWrap = $('geoSkuFirstWrap');
    if (geoWrap) geoWrap.style.display = (flowMode === 'geo' && overviewData && overviewData.has_data) ? 'flex' : 'none';
    if (skuWrap) skuWrap.style.display = (flowMode === 'sku' && overviewData && overviewData.has_data) ? 'flex' : 'none';

    if (flowMode === 'sku') {
      if (sfSelectedSku) {
        if (!sfData || sfData.sku?.sku_code !== sfSelectedSku) {
          loadSkuGeoMap(sfSelectedSku);
        } else {
          requestAnimationFrame(() => { if (sfMapChart) try { sfMapChart.resize(); } catch (_) {} });
        }
      }
    } else {
      requestAnimationFrame(() => {
        if (mapChart) try { mapChart.resize(); } catch (_) {}
        if (scatterChart) try { scatterChart.resize(); } catch (_) {}
      });
    }
  }

  function openSkuInSkuFirst(skuCode, productName) {
    if (!skuCode) return;
    sfSelectedSku = skuCode;
    populateSkuFirstDropdown(overviewData?.top_skus || [], productName || skuCode);
    switchFlowMode('sku');
    loadSkuGeoMap(skuCode);
    $('geoSkuFirstWrap')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  function openCityInGeoFirst(districtCode) {
    if (!districtCode) return;
    switchFlowMode('geo');
    selectDistrict(districtCode, true);
  }

  /* =====================================================================
     REUSABLE DESIGN-SYSTEM CUSTOM DROPDOWN ENHANCER (PORTAL-BASED)
     Replaces native <select> popups on analytics.html with .bp2-dropdown-*
     matching UI while staying 100% synced with native .value & .innerHTML.
     ===================================================================== */
  const customSelectInstances = [];

  function closeAllCustomSelects(exceptInstance) {
    customSelectInstances.forEach((inst) => {
      if (inst !== exceptInstance) inst.close();
    });
  }

  function enhanceSelect(sel) {
    if (!sel || sel.dataset.cselectEnhanced === '1') return null;
    sel.dataset.cselectEnhanced = '1';

    const wrap = document.createElement('div');
    wrap.className = 'bp2-cselect' + (sel.id === 'rawPageSizeSelect' ? ' bp2-cselect-sm' : '');
    if (sel.style.flex) wrap.style.flex = sel.style.flex;
    if (sel.style.maxWidth) wrap.style.maxWidth = sel.style.maxWidth;
    if (sel.style.minWidth) wrap.style.minWidth = sel.style.minWidth;
    if (sel.style.width) wrap.style.width = sel.style.width;
    if (sel.id === 'geoTblTierFilter' || sel.id === 'sfTblTierFilter') wrap.style.minWidth = '142px';
    if (sel.id === 'geoTblProvFilter') { wrap.style.minWidth = '168px'; wrap.style.maxWidth = '210px'; }
    if (sel.id === 'geoWsSkuSelect') { wrap.style.minWidth = '240px'; wrap.style.maxWidth = '460px'; }
    if (sel.id === 'rawPageSizeSelect') { wrap.style.minWidth = '112px'; }

    const trigger = document.createElement('button');
    trigger.type = 'button';
    trigger.className = 'bp2-cselect-trigger';
    trigger.setAttribute('aria-haspopup', 'listbox');
    trigger.setAttribute('aria-expanded', 'false');
    if (sel.getAttribute('aria-label')) trigger.setAttribute('aria-label', sel.getAttribute('aria-label'));

    const labelSpan = document.createElement('span');
    labelSpan.className = 'bp2-cselect-label';
    const caretIcon = document.createElement('i');
    caretIcon.className = 'bi bi-chevron-down bp2-cselect-caret';
    trigger.appendChild(labelSpan);
    trigger.appendChild(caretIcon);

    sel.parentNode.insertBefore(wrap, sel);
    wrap.appendChild(sel);
    wrap.appendChild(trigger);
    sel.classList.add('bp2-cselect-native');
    sel.tabIndex = -1;

    // Portal menu attached to body so overflow:hidden cards never clip it
    const menu = document.createElement('div');
    menu.className = 'bp2-cselect-menu';
    menu.setAttribute('role', 'listbox');

    const searchBox = document.createElement('div');
    searchBox.className = 'bp2-cselect-search';
    searchBox.innerHTML = '<i class="bi bi-search"></i><input type="text" placeholder="Filter options…">';
    const searchInput = searchBox.querySelector('input');

    const listEl = document.createElement('div');
    listEl.className = 'bp2-cselect-list';

    menu.appendChild(searchBox);
    menu.appendChild(listEl);
    document.body.appendChild(menu);

    let isOpen = false;
    let focusedIdx = -1;
    let visibleOpts = [];

    function getNativeOptions() {
      return Array.from(sel.options || []).map((o) => ({
        value: o.value,
        label: o.textContent || o.label || o.value,
        disabled: !!o.disabled,
      }));
    }

    function updateTriggerLabel() {
      const opts = getNativeOptions();
      const cur = opts.find((o) => o.value === sel.value) || opts[0];
      labelSpan.textContent = cur ? cur.label : 'Select…';
      trigger.title = cur ? cur.label : '';
    }

    function positionMenu() {
      const rect = trigger.getBoundingClientRect();
      const vw = window.innerWidth;
      const vh = window.innerHeight;
      const minW = Math.max(rect.width, 175);
      const maxW = Math.min(480, vw - 24);
      menu.style.minWidth = `${Math.min(minW, maxW)}px`;
      menu.style.maxWidth = `${maxW}px`;

      const mh = Math.min(menu.offsetHeight || 280, 320);
      const spaceBelow = vh - rect.bottom - 12;
      const spaceAbove = rect.top - 12;
      const openUp = spaceBelow < mh && spaceAbove > spaceBelow;

      let left = rect.left;
      const mw = Math.max(menu.offsetWidth || minW, minW);
      if (left + mw > vw - 12) {
        left = Math.max(12, rect.right - mw);
      }
      menu.style.left = `${Math.round(left)}px`;
      if (openUp) {
        menu.style.top = 'auto';
        menu.style.bottom = `${Math.round(vh - rect.top + 6)}px`;
      } else {
        menu.style.bottom = 'auto';
        menu.style.top = `${Math.round(rect.bottom + 6)}px`;
      }
    }

    function renderList(filterText = '') {
      const allOpts = getNativeOptions();
      const showSearch = allOpts.length > 8;
      searchBox.style.display = showSearch ? 'flex' : 'none';

      const q = filterText.trim().toLowerCase();
      visibleOpts = q
        ? allOpts.filter((o) => o.label.toLowerCase().includes(q) || o.value.toLowerCase().includes(q))
        : allOpts;

      if (!visibleOpts.length) {
        listEl.innerHTML = '<div class="bp2-cselect-empty">No matching options</div>';
        focusedIdx = -1;
        return;
      }

      const curVal = sel.value;
      listEl.innerHTML = visibleOpts.map((o, idx) => {
        const active = o.value === curVal;
        return `
          <button type="button" class="bp2-cselect-item${active ? ' is-active' : ''}" data-idx="${idx}" data-val="${esc(o.value)}" role="option" aria-selected="${active ? 'true' : 'false'}" title="${esc(o.label)}">
            <span class="bp2-cselect-item-text">${esc(o.label)}</span>
            ${active ? '<i class="bi bi-check2 bp2-cselect-item-check"></i>' : ''}
          </button>
        `;
      }).join('');

      focusedIdx = visibleOpts.findIndex((o) => o.value === curVal);
      listEl.querySelectorAll('.bp2-cselect-item').forEach((btn) => {
        btn.addEventListener('click', (e) => {
          e.stopPropagation();
          selectValue(btn.getAttribute('data-val'));
        });
      });
    }

    function highlightFocused() {
      const btns = listEl.querySelectorAll('.bp2-cselect-item');
      btns.forEach((b, i) => b.classList.toggle('is-focused', i === focusedIdx));
      if (btns[focusedIdx]) btns[focusedIdx].scrollIntoView({ block: 'nearest' });
    }

    function selectValue(val) {
      const prev = sel.value;
      nativeValSet(val);
      updateTriggerLabel();
      close();
      trigger.focus();
      if (val !== prev) {
        sel.dispatchEvent(new Event('change', { bubbles: true }));
      }
    }

    function open() {
      if (isOpen) return;
      closeAllCustomSelects(inst);
      closeSkuSuggestions();
      document.querySelectorAll('.bp2-dropdown-wrap.open').forEach((el) => el.classList.remove('open'));
      isOpen = true;
      wrap.classList.add('is-open');
      trigger.setAttribute('aria-expanded', 'true');
      searchInput.value = '';
      renderList('');
      menu.classList.add('is-open');
      positionMenu();
      const activeEl = listEl.querySelector('.bp2-cselect-item.is-active');
      if (activeEl) activeEl.scrollIntoView({ block: 'nearest' });
      if (searchBox.style.display !== 'none') {
        requestAnimationFrame(() => searchInput.focus());
      }
    }

    function close() {
      if (!isOpen) return;
      isOpen = false;
      wrap.classList.remove('is-open');
      trigger.setAttribute('aria-expanded', 'false');
      menu.classList.remove('is-open');
    }

    const valueDesc = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value');
    const nativeValSet = (v) => {
      if (valueDesc && valueDesc.set) valueDesc.set.call(sel, v);
      else sel.value = v;
    };
    if (valueDesc && valueDesc.get && valueDesc.set) {
      Object.defineProperty(sel, 'value', {
        configurable: true,
        get() { return valueDesc.get.call(this); },
        set(v) {
          valueDesc.set.call(this, v);
          updateTriggerLabel();
          if (isOpen) renderList(searchInput.value);
        },
      });
    }

    const mo = new MutationObserver(() => {
      updateTriggerLabel();
      if (isOpen) {
        renderList(searchInput.value);
        positionMenu();
      }
    });
    mo.observe(sel, { childList: true, subtree: true, attributes: true });

    trigger.addEventListener('click', (e) => {
      e.stopPropagation();
      if (isOpen) close();
      else open();
    });

    const handleKey = (e) => {
      if (!isOpen) {
        if (e.key === 'ArrowDown' || e.key === 'ArrowUp' || e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          open();
        }
        return;
      }
      if (e.key === 'Escape') {
        e.preventDefault();
        close();
        trigger.focus();
      } else if (e.key === 'ArrowDown') {
        e.preventDefault();
        if (!visibleOpts.length) return;
        focusedIdx = (focusedIdx + 1) % visibleOpts.length;
        highlightFocused();
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        if (!visibleOpts.length) return;
        focusedIdx = (focusedIdx - 1 + visibleOpts.length) % visibleOpts.length;
        highlightFocused();
      } else if (e.key === 'Enter') {
        e.preventDefault();
        if (focusedIdx >= 0 && visibleOpts[focusedIdx]) {
          selectValue(visibleOpts[focusedIdx].value);
        } else if (visibleOpts.length === 1) {
          selectValue(visibleOpts[0].value);
        }
      }
    };
    trigger.addEventListener('keydown', handleKey);
    searchInput.addEventListener('keydown', handleKey);
    searchInput.addEventListener('input', () => {
      renderList(searchInput.value);
      focusedIdx = visibleOpts.length ? 0 : -1;
      highlightFocused();
      positionMenu();
    });
    menu.addEventListener('click', (e) => e.stopPropagation());

    updateTriggerLabel();

    const inst = { sel, wrap, trigger, menu, open, close, sync: updateTriggerLabel, positionMenu, get isOpen() { return isOpen; } };
    customSelectInstances.push(inst);
    return inst;
  }

  function enhanceAllPageSelects() {
    [
      'geoWsSkuSelect',
      'geoTblTierFilter',
      'geoTblProvFilter',
      'geoSfSkuSelect',
      'sfTblTierFilter',
      'rawPageSizeSelect',
    ].forEach((id) => {
      const el = $(id);
      if (el) enhanceSelect(el);
    });
  }

  document.addEventListener('click', (e) => {
    customSelectInstances.forEach((inst) => {
      if (inst.isOpen && !inst.wrap.contains(e.target) && !inst.menu.contains(e.target)) {
        inst.close();
      }
    });
    if (sfSuggestOpen) {
      const inp = $('geoSfSearchInput');
      const wrap = inp?.closest('.bp2-geo-sku-search-wrap');
      if ((!wrap || !wrap.contains(e.target)) && (!sfSuggestMenuEl || !sfSuggestMenuEl.contains(e.target))) {
        closeSkuSuggestions();
      }
    }
  });

  window.addEventListener('scroll', () => {
    customSelectInstances.forEach((inst) => { if (inst.isOpen) inst.positionMenu(); });
    if (sfSuggestOpen) positionSkuSuggestions();
  }, true);

  window.addEventListener('resize', () => {
    customSelectInstances.forEach((inst) => { if (inst.isOpen) inst.positionMenu(); });
    if (sfSuggestOpen) positionSkuSuggestions();
  }, { passive: true });

  /* ── Live Clickable SKU Autocomplete Suggestions for #geoSfSearchInput ── */
  function ensureSkuSuggestMenu() {
    if (sfSuggestMenuEl) return sfSuggestMenuEl;
    sfSuggestMenuEl = document.createElement('div');
    sfSuggestMenuEl.className = 'bp2-geo-suggest-menu';
    sfSuggestMenuEl.setAttribute('role', 'listbox');
    sfSuggestMenuEl.innerHTML = `
      <div class="bp2-geo-suggest-head">
        <span id="geoSfSuggestHeading">Top Hero SKUs</span>
        <span id="geoSfSuggestMeta"></span>
      </div>
      <div class="bp2-geo-suggest-list" id="geoSfSuggestList"></div>
    `;
    document.body.appendChild(sfSuggestMenuEl);
    return sfSuggestMenuEl;
  }

  function positionSkuSuggestions() {
    const inp = $('geoSfSearchInput');
    if (!inp || !sfSuggestMenuEl) return;
    const rect = inp.getBoundingClientRect();
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const minW = Math.max(rect.width + 64, 340);
    const maxW = Math.min(520, vw - 24);
    const width = Math.min(minW, maxW);
    sfSuggestMenuEl.style.width = `${Math.round(width)}px`;

    let left = rect.left;
    if (left + width > vw - 12) left = Math.max(12, vw - width - 12);
    sfSuggestMenuEl.style.left = `${Math.round(left)}px`;

    const spaceBelow = vh - rect.bottom - 12;
    const spaceAbove = rect.top - 12;
    if (spaceBelow < 220 && spaceAbove > spaceBelow) {
      sfSuggestMenuEl.style.top = 'auto';
      sfSuggestMenuEl.style.bottom = `${Math.round(vh - rect.top + 6)}px`;
    } else {
      sfSuggestMenuEl.style.bottom = 'auto';
      sfSuggestMenuEl.style.top = `${Math.round(rect.bottom + 6)}px`;
    }
  }

  function closeSkuSuggestions() {
    if (!sfSuggestMenuEl) return;
    sfSuggestOpen = false;
    sfSuggestActiveIdx = -1;
    sfSuggestMenuEl.classList.remove('is-open');
  }

  function highlightMatch(text, query) {
    const safe = esc(text || '');
    const q = (query || '').trim();
    if (!q) return safe;
    const safeQ = q.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    try {
      return safe.replace(new RegExp(`(${safeQ})`, 'ig'), '<mark>$1</mark>');
    } catch (_) {
      return safe;
    }
  }

  function selectSkuSuggestion(sku) {
    if (!sku || !sku.sku_code) return;
    const inp = $('geoSfSearchInput');
    const clearBtn = $('geoSfSearchClear');
    if (inp) inp.value = sku.product_name || sku.sku_code;
    if (clearBtn) clearBtn.style.display = 'inline-flex';
    closeSkuSuggestions();

    sfSelectedSku = sku.sku_code;
    const basePool = sfLastSearchHits.length ? sfLastSearchHits : (overviewData?.top_skus || []);
    const merged = basePool.some((s) => s.sku_code === sku.sku_code) ? basePool : [sku, ...basePool];
    populateSkuFirstDropdown(merged, sku.product_name || sku.sku_code);
    loadSkuGeoMap(sku.sku_code);
  }

  function renderSkuSuggestions(items, query, opts = {}) {
    const menu = ensureSkuSuggestMenu();
    closeAllCustomSelects(null);
    sfSuggestItems = (items || []).slice(0, 25);
    sfSuggestActiveIdx = sfSuggestItems.length ? 0 : -1;

    const headEl = menu.querySelector('#geoSfSuggestHeading');
    const metaEl = menu.querySelector('#geoSfSuggestMeta');
    const listEl = menu.querySelector('#geoSfSuggestList');
    const q = (query || '').trim();

    if (headEl) {
      if (opts.loading) {
        headEl.innerHTML = `<span class="spinner-border spinner-border-sm" style="width:10px;height:10px;margin-right:5px;border-width:1.5px;"></span>Searching full SKU catalog…`;
      } else if (!q) {
        headEl.textContent = 'Top Hero SKUs (click to map)';
      } else {
        headEl.textContent = `SKU Suggestions for "${q.slice(0, 28)}"`;
      }
    }
    if (metaEl) {
      metaEl.textContent = sfSuggestItems.length ? `${sfSuggestItems.length} found` : '';
    }

    if (!sfSuggestItems.length) {
      listEl.innerHTML = opts.loading
        ? '<div class="bp2-geo-suggest-empty">Searching SKU catalog…</div>'
        : `<div class="bp2-geo-suggest-empty">No matching SKUs found for "${esc(q)}"</div>`;
    } else {
      listEl.innerHTML = sfSuggestItems.map((s, idx) => {
        const isActive = s.sku_code === sfSelectedSku;
        const isFocused = idx === sfSuggestActiveIdx;
        return `
          <button type="button" class="bp2-geo-suggest-item${isActive ? ' is-active' : ''}${isFocused ? ' is-focused' : ''}" data-sidx="${idx}" role="option">
            <div class="bp2-geo-suggest-main">
              <span class="bp2-geo-suggest-name">${highlightMatch(s.product_name || s.sku_code, q)}</span>
              <span class="bp2-geo-suggest-meta">
                <span class="bp2-geo-suggest-code">${highlightMatch(s.sku_code, q)}</span>
                ${s.net_orders != null ? `<span>${fmtNum(s.net_orders)} ord</span>` : ''}
              </span>
            </div>
            <div class="bp2-geo-suggest-right">
              <span class="bp2-geo-suggest-nmv">${fmtRp(s.nmv)}</span>
              ${isActive ? '<span class="bp2-geo-suggest-ord" style="color:var(--orange,#FF6B00);font-weight:600;">Active</span>' : ''}
            </div>
          </button>
        `;
      }).join('');

      listEl.querySelectorAll('.bp2-geo-suggest-item').forEach((btn) => {
        btn.addEventListener('mousedown', (e) => {
          e.preventDefault();
          const idx = Number(btn.getAttribute('data-sidx'));
          if (sfSuggestItems[idx]) selectSkuSuggestion(sfSuggestItems[idx]);
        });
      });
    }

    sfSuggestOpen = true;
    menu.classList.add('is-open');
    positionSkuSuggestions();
  }

  function highlightSuggestIdx() {
    if (!sfSuggestMenuEl) return;
    const btns = sfSuggestMenuEl.querySelectorAll('.bp2-geo-suggest-item');
    btns.forEach((b, i) => b.classList.toggle('is-focused', i === sfSuggestActiveIdx));
    if (btns[sfSuggestActiveIdx]) btns[sfSuggestActiveIdx].scrollIntoView({ block: 'nearest' });
  }

  function triggerLiveSkuSuggestions(immediateRemote = false) {
    const inp = $('geoSfSearchInput');
    if (!inp || !cfg) return;
    const q = (inp.value || '').trim();
    const clearBtn = $('geoSfSearchClear');
    if (clearBtn) clearBtn.style.display = q ? 'inline-flex' : 'none';

    const localPool = overviewData?.top_skus || [];
    if (!q) {
      if (sfSuggestTimer) { clearTimeout(sfSuggestTimer); sfSuggestTimer = null; }
      if (sfSuggestAbort) { sfSuggestAbort.abort(); sfSuggestAbort = null; }
      sfLastSearchHits = [];
      renderSkuSuggestions(localPool, '', { loading: false });
      return;
    }

    const ql = q.toLowerCase();
    const seen = new Set();
    const localHits = [];
    [...localPool, ...sfLastSearchHits].forEach((s) => {
      if (!s || !s.sku_code || seen.has(s.sku_code)) return;
      if (s.sku_code.toLowerCase().includes(ql) || (s.product_name || '').toLowerCase().includes(ql)) {
        seen.add(s.sku_code);
        localHits.push(s);
      }
    });
    localHits.sort((a, b) => Number(b.nmv || 0) - Number(a.nmv || 0));

    const shouldRemote = q.length >= 2;
    renderSkuSuggestions(localHits, q, { loading: shouldRemote });

    if (sfSuggestTimer) { clearTimeout(sfSuggestTimer); sfSuggestTimer = null; }
    if (!shouldRemote) return;

    const runRemote = async () => {
      if (sfSuggestAbort) sfSuggestAbort.abort();
      sfSuggestAbort = new AbortController();
      try {
        const params = cfg.getFilterParams ? cfg.getFilterParams() : new URLSearchParams();
        params.set('mode', 'sku_search');
        params.set('q', q);
        const url = new URL(cfg.skuDetailUrl, window.location.origin);
        params.forEach((v, k) => url.searchParams.append(k, v));
        const res = await fetch(url, { signal: sfSuggestAbort.signal });
        if (!res.ok) throw new Error('HTTP ' + res.status);
        const data = await res.json();
        const found = data.skus || [];
        sfLastSearchHits = found;
        if ((($('geoSfSearchInput')?.value || '').trim()) === q) {
          renderSkuSuggestions(found, q, { loading: false });
        }
      } catch (err) {
        if (err.name !== 'AbortError') {
          console.error('Live SKU suggest error:', err);
          if ((($('geoSfSearchInput')?.value || '').trim()) === q) {
            renderSkuSuggestions(localHits, q, { loading: false });
          }
        }
      }
    };

    if (immediateRemote) runRemote();
    else sfSuggestTimer = setTimeout(runRemote, 220);
  }

  async function searchSkusForPicker() {
    const q = ($('geoSfSearchInput')?.value || '').trim();
    if (!q) {
      populateSkuFirstDropdown(overviewData?.top_skus || []);
      triggerLiveSkuSuggestions(false);
      return;
    }
    const btn = $('geoSfSearchBtn');
    if (btn) { btn.disabled = true; btn.textContent = 'Searching…'; }
    try {
      const params = cfg.getFilterParams ? cfg.getFilterParams() : new URLSearchParams();
      params.set('mode', 'sku_search');
      params.set('q', q);
      const url = new URL(cfg.skuDetailUrl, window.location.origin);
      params.forEach((v, k) => url.searchParams.append(k, v));
      const res = await fetch(url);
      if (!res.ok) throw new Error('HTTP ' + res.status);
      const data = await res.json();
      const found = data.skus || [];
      sfLastSearchHits = found;
      renderSkuSuggestions(found, q, { loading: false });
      populateSkuFirstDropdown(found);
    } catch (err) {
      console.error('SKU search error:', err);
    } finally {
      if (btn) { btn.disabled = false; btn.textContent = 'Search'; }
    }
  }

  async function loadSkuGeoMap(skuCode) {
    if (!skuCode || !cfg) return;
    sfSelectedSku = skuCode;
    if ($('geoSfSkuSelect') && $('geoSfSkuSelect').value !== skuCode) {
      $('geoSfSkuSelect').value = skuCode;
    }

    if (cachedSkuGeoMap[skuCode]) {
      sfData = cachedSkuGeoMap[skuCode];
      renderSkuFirstAll();
      return;
    }

    if (sfAbort) sfAbort.abort();
    sfAbort = new AbortController();

    const loadEl = $('geoSfLoading');
    const bodyEl = $('geoSfBody');
    const emptyEl = $('geoSfEmpty');
    if (loadEl) loadEl.style.display = 'flex';
    if (bodyEl) bodyEl.style.display = 'none';
    if (emptyEl) emptyEl.style.display = 'none';

    try {
      const params = cfg.getFilterParams ? cfg.getFilterParams() : new URLSearchParams();
      params.set('mode', 'sku_geo_map');
      params.set('sku_code', skuCode);
      const url = new URL(cfg.skuDetailUrl, window.location.origin);
      params.forEach((v, k) => url.searchParams.append(k, v));

      const res = await fetch(url, { signal: sfAbort.signal });
      if (!res.ok) throw new Error('HTTP ' + res.status);
      const data = await res.json();
      cachedSkuGeoMap[skuCode] = data;
      sfData = data;
      renderSkuFirstAll();
    } catch (err) {
      if (err.name !== 'AbortError') {
        console.error('SKU geo map error:', err);
        if (emptyEl) {
          emptyEl.style.display = 'block';
          emptyEl.textContent = 'Failed to load geographic footprint for this SKU.';
        }
      }
    } finally {
      if (loadEl) loadEl.style.display = 'none';
    }
  }

  function renderSkuFirstAll() {
    const bodyEl = $('geoSfBody');
    const emptyEl = $('geoSfEmpty');
    const bannerEl = $('geoSfBanner');

    if (!sfData || !sfData.has_data || !sfData.sku) {
      if (bodyEl) bodyEl.style.display = 'none';
      if (bannerEl) bannerEl.style.display = 'none';
      if (emptyEl) emptyEl.style.display = 'block';
      return;
    }
    if (emptyEl) emptyEl.style.display = 'none';
    if (bodyEl) bodyEl.style.display = 'flex';

    const sk = sfData.sku;
    if (bannerEl) {
      bannerEl.style.display = 'flex';
      const platsTxt = (sk.platforms || []).map((p) => `${p.platform} ${fmtPct(p.share_pct)}`).join(' · ');
      bannerEl.innerHTML = `
        <div>
          <div class="bp2-geo-sku-banner-name">${esc(sk.product_name)}</div>
          <div class="bp2-geo-sku-banner-meta mono">
            <b>${esc(sk.sku_code)}</b>${sk.brand ? ` · ${esc(sk.brand)}` : ''} · ${fmtNum(sk.net_orders)} net orders · ${fmtNum(sk.net_quantity)} qty${platsTxt ? ` · ${platsTxt}` : ''}
          </div>
        </div>
        <span class="bp2-geo-pill accent">${fmtPct(sk.brand_share_pct)} of Brand NMV</span>
      `;
    }

    // 5-Col KPI Strip
    if ($('sfKpiReach')) $('sfKpiReach').textContent = `${sk.active_districts} / ${sk.brand_active_districts}`;
    if ($('sfKpiReachSub')) $('sfKpiReachSub').innerHTML = `<b>${fmtPct(sk.coverage_vs_brand_pct)}</b> of brand's active cities`;
    if ($('sfKpiNmv')) $('sfKpiNmv').textContent = fmtRp(sk.nmv);
    if ($('sfKpiNmvSub')) {
      const gCls = sk.nmv_growth == null ? 'muted' : (sk.nmv_growth >= 0 ? 'pos' : 'neg');
      $('sfKpiNmvSub').innerHTML = `<span class="bp2-geo-pill ${gCls}">${fmtGrowth(sk.nmv_growth)}</span> vs ${esc(sfData.comp_type)}`;
    }
    if ($('sfKpiTop10')) $('sfKpiTop10').textContent = fmtPct(sk.top10_share_pct);
    if ($('sfKpiTop10Sub')) $('sfKpiTop10Sub').innerHTML = `Cancel Rate <b>${fmtPct(sk.cancel_rate_pct)}</b>`;
    if ($('sfKpiRsp')) $('sfKpiRsp').textContent = fmtPct(sk.price_realization_pct);
    if ($('sfKpiRspSub')) $('sfKpiRspSub').innerHTML = `Seller Disc <b>${fmtPct(sk.seller_disc_pct)}</b> · Plat <b>${fmtPct(sk.plat_disc_pct)}</b>`;
    if ($('sfKpiUpside')) $('sfKpiUpside').textContent = `+${fmtRp(sk.total_whitespace_upside)}`;
    if ($('sfKpiUpsideSub')) $('sfKpiUpsideSub').textContent = `${(sfData.whitespace_cities || []).length} under-penetrated major cities`;

    // Tier Split
    const tiers = sfData.tier_split || [];
    const jabo = tiers.find((t) => t.tier === 'Jabodetabek') || {};
    const java = tiers.find((t) => t.tier === 'Java (Non-Jabo)') || {};
    const exj = tiers.find((t) => t.tier === 'Ex-Java') || {};
    if ($('sfBarJabo')) $('sfBarJabo').style.width = `${Math.max(2, jabo.share_pct || 0)}%`;
    if ($('sfBarJava')) $('sfBarJava').style.width = `${Math.max(2, java.share_pct || 0)}%`;
    if ($('sfBarEx')) $('sfBarEx').style.width = `${Math.max(2, exj.share_pct || 0)}%`;

    const dotColors = { 'Jabodetabek': '#FF6B00', 'Java (Non-Jabo)': '#FDBA74', 'Ex-Java': '#71717A' };
    if ($('sfTierGrid')) {
      $('sfTierGrid').innerHTML = tiers.map((t) => {
        const gCls = t.nmv_growth == null ? 'muted' : (t.nmv_growth >= 0 ? 'pos' : 'neg');
        return `
          <div class="bp2-geo-tier-item">
            <div class="bp2-geo-tier-head">
              <span class="bp2-geo-tier-name"><span class="bp2-geo-dot" style="background:${dotColors[t.tier] || '#71717A'};"></span>${esc(t.tier)}</span>
              <span class="bp2-geo-pill ${gCls}">${fmtGrowth(t.nmv_growth)}</span>
            </div>
            <div style="font-size:.95rem;font-weight:700;" class="mono">${fmtPct(t.share_pct)} <span style="font-size:.73rem;font-weight:500;color:var(--muted-foreground);">· ${fmtRp(t.nmv)}</span></div>
            <div class="bp2-geo-tier-meta mono">
              <span>${t.districts} cities</span>
              <span>CR ${fmtPct(t.cancel_rate_pct)}</span>
              <span>RSP ${fmtPct(t.price_realization_pct)}</span>
            </div>
          </div>
        `;
      }).join('');
    }

    // Default inspected city = #1 city for this SKU
    sfInspectedCode = (sfData.districts && sfData.districts.length) ? sfData.districts[0].code : null;
    sfTblPage = 1;

    renderSkuFirstMap();
    if (sfInspectedCode) renderSkuCityInspector(sfInspectedCode);
    renderSkuStrongholdAndWhitespace();
    renderSkuDistrictTable();
  }

  async function renderSkuFirstMap(renderOpts = {}) {
    const dom = $('sfChoroplethMap');
    if (!dom || !sfData || !sfData.has_data) return;

    try {
      await ensureMapRegistered(sfMapLevel);
    } catch (err) {
      console.error(err);
      return;
    }

    if (!sfMapChart) {
      sfMapChart = echarts.init(dom);
      sfMapChart.on('georoam', () => syncCameraFromRoam(sfMapChart));
      sfMapChart.on('click', (params) => {
        if (sfMapLevel === 'district' && params.data && params.data.code) {
          focusSkuCity(params.data.code, null, true);
        } else if (sfMapLevel === 'province' && params.data && params.data.province) {
          const pLabel = params.data.label || params.data.province;
          focusedSfProv = { geoName: params.data.name, province: params.data.province, label: pLabel };
          updateFocusPill('sfMapFocusPill', 'sfMapFocusName', pLabel);
          if ($('sfMapDrillBtn')) $('sfMapDrillBtn').style.display = 'inline-flex';
          flyToEntity(sfMapChart, 'province', params.data.name, null, pLabel);
          const topD = (sfData.districts || []).find((d) => d.province === params.data.province);
          if (topD) {
            sfInspectedCode = topD.code;
            renderSkuCityInspector(sfInspectedCode);
          }
        }
      });
    }

    const dark = isDark();
    const rows = sfMapLevel === 'district' ? (sfData.districts || []) : (sfData.provinces || []);
    const mapName = sfMapLevel === 'district' ? 'indonesia_districts' : 'indonesia_provinces';

    const metricMeta = {
      nmv:                   { label: 'SKU NMV', colors: dark ? ['#3B485E', '#9A3412', '#EA580C', '#FF6B00', '#FDBA74'] : ['#FFEDD5', '#FDBA74', '#FB923C', '#FF6B00', '#9A3412'] },
      penetration_index:     { label: 'Penetration Index (×)', colors: ['#F59E0B', '#FDE68A', '#E4E4E7', '#34D399', '#047857'] },
      nmv_growth:            { label: `Growth (${sfData.comp_type})`, colors: ['#DC2626', '#F87171', '#E4E4E7', '#34D399', '#059669'] },
      cancel_rate_pct:       { label: 'Cancel Rate (%)', colors: dark ? ['#1E293B', '#78350F', '#D97706', '#DC2626', '#991B1B'] : ['#D1FAE5', '#FEF08A', '#F59E0B', '#EF4444', '#991B1B'] },
      price_realization_pct: { label: 'RSP Realization (%)', colors: ['#DC2626', '#F59E0B', '#FDE68A', '#34D399', '#059669'] },
    }[sfMapMetric] || { label: 'SKU NMV', colors: ['#FFEDD5', '#FF6B00'] };

    const seriesData = rows.map((r) => ({
      name: sfMapLevel === 'district' ? r.code : r.geo_name,
      value: r[sfMapMetric] == null ? 0 : Number(r[sfMapMetric]),
      rawVal: r[sfMapMetric],
      label: r.name,
      code: r.code || null,
      province: r.province,
      province_short: r.province_short || r.name,
      tier: r.tier || '',
      nmv: r.nmv,
      share_pct: r.share_pct,
      nmv_growth: r.nmv_growth,
      penetration_index: r.penetration_index,
      cancel_rate_pct: r.cancel_rate_pct,
      price_realization_pct: r.price_realization_pct,
      net_orders: r.net_orders,
    }));

    const validNums = seriesData.map((d) => d.rawVal).filter((v) => v != null && isFinite(v));
    let vMin = 0, vMax = 100;
    if (sfMapMetric === 'nmv_growth') {
      vMin = -50; vMax = 50;
    } else if (sfMapMetric === 'penetration_index') {
      vMin = 0.2; vMax = 2.5;
    } else if (validNums.length) {
      const sorted = validNums.slice().sort((a, b) => a - b);
      vMin = sorted[0];
      const p95 = sorted[Math.min(sorted.length - 1, Math.floor(sorted.length * 0.95))];
      vMax = Math.max(p95, vMin + 1);
    }

    const sfCam = getChartCamera(sfMapChart);
    const zp = renderOpts.preserveCamera
      ? { center: sfCam.center, zoom: sfCam.zoom }
      : (ZOOM_PRESETS[sfZoomPreset] || ZOOM_PRESETS.all);
    if (!renderOpts.preserveCamera) {
      sfCam.center = [zp.center[0], zp.center[1]];
      sfCam.zoom = zp.zoom;
    }
    const selSf = sfMapLevel === 'district' && sfInspectedCode
      ? ((sfData.districts || []).find((d) => d.code === sfInspectedCode) || (sfData.whitespace_cities || []).find((w) => w.code === sfInspectedCode))
      : null;

    const opt = buildGeoMapOption({
      style: mapStyle,
      level: sfMapLevel,
      mapName,
      metricKey: sfMapMetric,
      metricMeta,
      seriesData,
      vMin,
      vMax,
      zp,
      dark,
      selectedKey: selSf ? selSf.code : null,
      selectedLabel: selSf ? selSf.name : null,
      tooltipFormatter: (params) => {
        const d = params.data;
        if (!d) {
          return `<div style="font-weight:700;">${esc(params.name)}</div><div style="opacity:.7;font-size:11px;">0 sales for this SKU in period</div>`;
        }
        return `
          <div style="min-width:190px;">
            <div style="font-weight:700;font-size:12.5px;margin-bottom:2px;">${esc(d.label)}</div>
            <div style="font-size:11px;opacity:.7;margin-bottom:6px;">${esc(d.province_short)}${d.tier ? ' · ' + esc(d.tier) : ''}</div>
            <div style="display:flex;justify-content:space-between;gap:12px;"><span>SKU NMV</span><b>${fmtRp(d.nmv)} (${fmtPct(d.share_pct)})</b></div>
            <div style="display:flex;justify-content:space-between;gap:12px;"><span>Penetration Index</span><b>${Number(d.penetration_index || 0).toFixed(2)}×</b></div>
            <div style="display:flex;justify-content:space-between;gap:12px;"><span>Growth (${esc(sfData.comp_type)})</span><b>${fmtGrowth(d.nmv_growth)}</b></div>
            <div style="display:flex;justify-content:space-between;gap:12px;"><span>Cancel Rate</span><b>${fmtPct(d.cancel_rate_pct)}</b></div>
            <div style="display:flex;justify-content:space-between;gap:12px;"><span>RSP Realization</span><b>${fmtPct(d.price_realization_pct)}</b></div>
          </div>
        `;
      },
    });
    sfMapChart.setOption(opt, !renderOpts.smoothMerge);
  }

  function focusSkuCity(code, fallbackWsRow, flyMap) {
    if (!code) return;
    sfInspectedCode = code;
    toggleRowSelection('sfDistrictTblBody', 'data-sf-row', code);
    const row = (sfData?.districts || []).find((x) => x.code === code) || fallbackWsRow;
    if (row && sfMapChart && sfMapLevel === 'district') {
      updateFocusPill('sfMapFocusPill', 'sfMapFocusName', row.name);
      if (flyMap !== false) {
        flyToEntity(sfMapChart, 'district', code, row.tier, row.name);
      } else {
        try {
          sfMapChart.setOption({ series: [{ id: 'focus_pin', data: buildFocusPinData('district', code, row.name) }] }, { notMerge: false });
        } catch (_) {}
      }
    }
    renderSkuCityInspector(code, fallbackWsRow);
  }

  function renderSkuCityInspector(code, fallbackWsRow) {
    const bodyEl = $('sfInspectorBody');
    const titleEl = $('sfInspectorTitle');
    const subEl = $('sfInspectorSub');
    if (!bodyEl || !sfData) return;

    const d = (sfData.districts || []).find((x) => x.code === code);
    const sk = sfData.sku;

    if (!d && fallbackWsRow) {
      if (titleEl) titleEl.textContent = fallbackWsRow.name;
      if (subEl) subEl.textContent = `${fallbackWsRow.province} · ${fallbackWsRow.tier} · Zero SKU Sales`;
      bodyEl.innerHTML = `
        <div class="bp2-geo-insp-kpis">
          <div class="bp2-geo-insp-kpi">
            <span>Brand City NMV</span>
            <strong>${fmtRp(fallbackWsRow.brand_city_nmv)}</strong>
          </div>
          <div class="bp2-geo-insp-kpi">
            <span>SKU Sales in City</span>
            <strong style="color:#DC2626;">Rp 0</strong>
          </div>
        </div>
        <div style="padding:10px 12px;border-radius:var(--radius-sm);background:var(--primary-subtle);border:1px solid var(--primary-subtle-border);font-size:.76rem;line-height:1.45;">
          <b>Pure White-Space Gap:</b> Brand kamu punya omzet <b class="mono">${fmtRp(fallbackWsRow.brand_city_nmv)}</b> di kota ini, tapi SKU <b>${esc(sk.sku_code)}</b> belum terjual sama sekali. Estimasi potensi upside: <b class="mono" style="color:var(--primary);">+${fmtRp(fallbackWsRow.est_whitespace_nmv)}</b>.
        </div>
        <div>
          <button type="button" class="bp2-geo-btn" id="sfJumpGeoBtn">Inspect ${esc(fallbackWsRow.name)} in Geo-First &rarr;</button>
        </div>
      `;
      $('sfJumpGeoBtn')?.addEventListener('click', () => openCityInGeoFirst(fallbackWsRow.code));
      return;
    }

    if (!d) {
      bodyEl.innerHTML = '<div style="padding:20px;text-align:center;color:var(--muted-foreground);font-size:.78rem;">Select a district on the map or table.</div>';
      return;
    }

    if (titleEl) titleEl.textContent = d.name;
    if (subEl) subEl.textContent = `${d.province_short} · ${d.tier} · Code ${d.code}`;

    const penCls = d.penetration_index >= 1.4 ? 'pos' : (d.penetration_index < 0.85 ? 'warn' : 'accent');
    const penNote = d.penetration_index >= 1.4
      ? 'Stronghold: SKU over-indexes strongly in this city.'
      : (d.penetration_index < 0.85 && d.est_whitespace_nmv > 0
        ? `Under-penetrated vs national mix · Est. upside +${fmtRp(d.est_whitespace_nmv)}`
        : 'In line with national SKU mix.');

    const plats = d.platforms || [];
    bodyEl.innerHTML = `
      <div class="bp2-geo-insp-kpis">
        <div class="bp2-geo-insp-kpi">
          <span>SKU NMV (${fmtPct(d.share_pct)} of SKU)</span>
          <strong>${fmtRp(d.nmv)}</strong>
        </div>
        <div class="bp2-geo-insp-kpi">
          <span>Growth (${esc(sfData.comp_type)})</span>
          <strong>${fmtGrowth(d.nmv_growth)}</strong>
        </div>
        <div class="bp2-geo-insp-kpi">
          <span>Penetration Index</span>
          <strong><span class="bp2-geo-pill ${penCls}">${Number(d.penetration_index || 0).toFixed(2)}×</span></strong>
        </div>
        <div class="bp2-geo-insp-kpi">
          <span>RSP Realization (Nat. ${fmtPct(sk.price_realization_pct)})</span>
          <strong>${fmtPct(d.price_realization_pct)}</strong>
        </div>
        <div class="bp2-geo-insp-kpi">
          <span>Net Orders / Qty</span>
          <strong>${fmtNum(d.net_orders)} / ${fmtNum(d.net_quantity)}</strong>
        </div>
        <div class="bp2-geo-insp-kpi">
          <span>Cancel Rate (Nat. ${fmtPct(sk.cancel_rate_pct)})</span>
          <strong style="color:${d.cancel_rate_pct > sk.cancel_rate_pct + 4 ? '#DC2626' : 'var(--foreground)'};">${fmtPct(d.cancel_rate_pct)}</strong>
        </div>
      </div>
      <div style="font-size:.74rem;color:var(--muted-foreground);line-height:1.4;">${penNote}</div>
      ${plats.length ? `
        <div class="bp2-geo-insp-sec-lbl">SKU Channel Split in ${esc(d.name)}</div>
        <div class="bp2-geo-plat-bar">
          ${plats.map((p) => `
            <div class="bp2-geo-plat-row">
              <span style="font-weight:600;color:var(--foreground);">${esc(p.platform)}</span>
              <div class="bp2-geo-plat-track"><div class="bp2-geo-plat-fill" style="width:${Math.min(100, Math.max(2, p.share_pct))}%;"></div></div>
              <span class="mono" style="text-align:right;color:var(--muted-foreground);">${fmtPct(p.share_pct)}</span>
            </div>
          `).join('')}
        </div>
      ` : ''}
      <div style="padding-top:4px;">
        <button type="button" class="bp2-geo-btn" id="sfJumpGeoBtn">Inspect all SKUs in ${esc(d.name)} &rarr;</button>
      </div>
    `;
    $('sfJumpGeoBtn')?.addEventListener('click', () => openCityInGeoFirst(d.code));
  }

  function renderSkuStrongholdAndWhitespace() {
    if (!sfData) return;
    const ws = sfData.whitespace_cities || [];
    const sh = sfData.stronghold_cities || [];

    const wsBody = $('sfWhitespaceBody');
    if (wsBody) {
      wsBody.innerHTML = ws.length ? ws.map((r) => `
        <tr class="clickable" data-sf-ws="${esc(r.code)}">
          <td>
            <b>${esc(r.name)}</b> ${r.zero_sales ? '<span class="bp2-geo-pill neg" style="margin-left:4px;">0 Sales</span>' : ''}
            <div style="font-size:.68rem;color:var(--muted-foreground);">${esc(r.province)} · ${esc(r.tier)}</div>
          </td>
          <td class="num mono">${fmtRp(r.brand_city_nmv)}</td>
          <td class="num mono">${fmtRp(r.sku_city_nmv)}</td>
          <td class="num"><span class="bp2-geo-pill warn">${Number(r.penetration_index || 0).toFixed(2)}×</span></td>
          <td class="num mono" style="font-weight:700;color:var(--primary);">+${fmtRp(r.est_whitespace_nmv)}</td>
        </tr>
      `).join('') : '<tr><td colspan="5" style="text-align:center;color:var(--muted-foreground);padding:16px;">Well-penetrated across all top 40 brand cities.</td></tr>';

      wsBody.querySelectorAll('[data-sf-ws]').forEach((tr) => {
        tr.addEventListener('click', () => {
          const code = tr.getAttribute('data-sf-ws');
          const wsRow = ws.find((w) => w.code === code);
          focusSkuCity(code, wsRow, true);
          $('sfInspectorCard')?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        });
      });
    }

    const shBody = $('sfStrongholdBody');
    if (shBody) {
      shBody.innerHTML = sh.length ? sh.map((r) => `
        <tr class="clickable" data-sf-sh="${esc(r.code)}">
          <td><b>${esc(r.name)}</b><div style="font-size:.68rem;color:var(--muted-foreground);">${esc(r.province_short)} · ${esc(r.tier)}</div></td>
          <td class="num mono" style="font-weight:600;">${fmtRp(r.nmv)}</td>
          <td class="num"><span class="bp2-geo-pill pos">${Number(r.penetration_index || 0).toFixed(2)}×</span></td>
          <td class="num mono">${fmtPct(r.price_realization_pct)}</td>
        </tr>
      `).join('') : '<tr><td colspan="4" style="text-align:center;color:var(--muted-foreground);padding:16px;">No stronghold cities found.</td></tr>';

      shBody.querySelectorAll('[data-sf-sh]').forEach((tr) => {
        tr.addEventListener('click', () => {
          focusSkuCity(tr.getAttribute('data-sf-sh'), null, true);
          $('sfInspectorCard')?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        });
      });
    }
  }

  function getFilteredSkuDistricts() {
    const q = sfTblSearch.trim().toLowerCase();
    return (sfData?.districts || []).filter((d) => {
      if (sfTblTier !== 'all' && d.tier !== sfTblTier) return false;
      if (q && !(d.name.toLowerCase().includes(q) || d.province_short.toLowerCase().includes(q) || d.code.includes(q))) return false;
      return true;
    }).sort((a, b) => {
      const av = a[sfTblSortKey] ?? -999999;
      const bv = b[sfTblSortKey] ?? -999999;
      if (typeof av === 'string') return sfTblSortDir === 'asc' ? av.localeCompare(bv) : bv.localeCompare(av);
      return sfTblSortDir === 'asc' ? av - bv : bv - av;
    });
  }

  function renderSkuDistrictTable() {
    const tbody = $('sfDistrictTblBody');
    if (!tbody || !sfData) return;
    const filtered = getFilteredSkuDistricts();
    const total = filtered.length;
    const totalPages = Math.max(1, Math.ceil(total / TBL_PAGE_SIZE));
    if (sfTblPage > totalPages) sfTblPage = totalPages;
    const start = (sfTblPage - 1) * TBL_PAGE_SIZE;
    const slice = filtered.slice(start, start + TBL_PAGE_SIZE);

    if ($('sfTblCount')) $('sfTblCount').textContent = `Showing ${total ? start + 1 : 0}–${Math.min(start + TBL_PAGE_SIZE, total)} of ${total} districts`;
    if ($('sfTblPageInfo')) $('sfTblPageInfo').textContent = `Page ${sfTblPage} / ${totalPages}`;
    if ($('sfTblPrev')) $('sfTblPrev').disabled = sfTblPage <= 1;
    if ($('sfTblNext')) $('sfTblNext').disabled = sfTblPage >= totalPages;

    tbody.innerHTML = slice.length ? slice.map((d) => {
      const gCls = d.nmv_growth == null ? 'muted' : (d.nmv_growth >= 0 ? 'pos' : 'neg');
      const pCls = d.penetration_index >= 1.4 ? 'pos' : (d.penetration_index < 0.85 ? 'warn' : 'muted');
      const isSel = d.code === sfInspectedCode;
      return `
        <tr class="clickable${isSel ? ' is-selected' : ''}" data-sf-row="${esc(d.code)}">
          <td>
            <div style="font-weight:600;">${esc(d.name)}</div>
            <div style="font-size:.68rem;color:var(--muted-foreground);">${esc(d.province_short)} · ${esc(d.tier)}</div>
          </td>
          <td class="num mono" style="font-weight:600;">${fmtRp(d.nmv)}</td>
          <td class="num mono">${fmtPct(d.share_pct)}</td>
          <td class="num"><span class="bp2-geo-pill ${gCls}">${fmtGrowth(d.nmv_growth)}</span></td>
          <td class="num mono">${fmtRp(d.brand_city_nmv)}</td>
          <td class="num"><span class="bp2-geo-pill ${pCls}">${Number(d.penetration_index || 0).toFixed(2)}×</span></td>
          <td class="num mono">${fmtNum(d.net_orders)}</td>
          <td class="num mono">${fmtNum(d.net_quantity)}</td>
          <td class="num mono" style="color:${d.cancel_rate_pct >= 25 ? '#DC2626' : 'var(--foreground)'};">${fmtPct(d.cancel_rate_pct)}</td>
          <td class="num mono">${fmtPct(d.price_realization_pct)}</td>
        </tr>
      `;
    }).join('') : '<tr><td colspan="10" style="text-align:center;color:var(--muted-foreground);padding:20px;">No districts match current filter.</td></tr>';

    tbody.querySelectorAll('[data-sf-row]').forEach((tr) => {
      const code = tr.getAttribute('data-sf-row');
      tr.addEventListener('click', () => {
        focusSkuCity(code, null, true);
        $('sfInspectorCard')?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      });
      tr.addEventListener('mouseenter', () => {
        if (sfMapChart && sfMapLevel === 'district') {
          try { sfMapChart.dispatchAction({ type: 'highlight', seriesIndex: 0, name: code }); } catch (_) {}
        }
      });
      tr.addEventListener('mouseleave', () => {
        if (sfMapChart && sfMapLevel === 'district') {
          try { sfMapChart.dispatchAction({ type: 'downplay', seriesIndex: 0, name: code }); } catch (_) {}
        }
      });
    });
  }

  function exportSkuDistrictExcel() {
    if (typeof XLSX === 'undefined' || !sfData || !sfData.sku) return;
    const rows = getFilteredSkuDistricts().map((d) => ({
      'SKU Code': sfData.sku.sku_code,
      'Product Name': sfData.sku.product_name,
      'BPS Code': d.code,
      'District': d.name,
      'Province': d.province_short,
      'Tier': d.tier,
      'SKU NMV (IDR)': d.nmv,
      'Share of SKU (%)': d.share_pct,
      'Growth (%)': d.nmv_growth,
      'Brand City NMV (IDR)': d.brand_city_nmv,
      'Penetration Index': d.penetration_index,
      'Est. White-Space Upside (IDR)': d.est_whitespace_nmv,
      'Net Orders': d.net_orders,
      'Net Qty': d.net_quantity,
      'Cancel Rate (%)': d.cancel_rate_pct,
      'RSP Realization (%)': d.price_realization_pct,
    }));
    const ws = XLSX.utils.json_to_sheet(rows);
    const wb = XLSX.utils.book_new();
    XLSX.utils.book_append_sheet(wb, ws, 'SKU_Districts');
    XLSX.writeFile(wb, `SKU_Geo_${sfData.sku.sku_code}_${new Date().toISOString().slice(0, 10)}.xlsx`);
  }

  /* ── Bind Static UI Controls Once ── */
  function bindControls() {
    document.querySelectorAll('[data-geo-map-style]').forEach((btn) => {
      btn.classList.toggle('active', btn.getAttribute('data-geo-map-style') === mapStyle);
      btn.addEventListener('click', () => setMapStyle(btn.getAttribute('data-geo-map-style')));
    });

    $('geoMapDrillBtn')?.addEventListener('click', () => drillProvinceToDistricts(false));
    $('sfMapDrillBtn')?.addEventListener('click', () => drillProvinceToDistricts(true));

    document.querySelectorAll('[data-geo-trend-mode]').forEach((btn) => {
      btn.addEventListener('click', () => {
        tierTrendMode = btn.getAttribute('data-geo-trend-mode');
        document.querySelectorAll('[data-geo-trend-mode]').forEach((b) => b.classList.toggle('active', b === btn));
        renderTierTrendChart();
      });
    });

    $('geoInspCompareBtn')?.addEventListener('click', () => {
      if (selectedDistrictCode) toggleCompareCity(selectedDistrictCode);
    });
    $('geoCompareTop3Btn')?.addEventListener('click', () => {
      const top3 = (overviewData?.districts || []).slice(0, 3).map((d) => d.code);
      if (top3.length >= 2) {
        compareCodes = top3;
        syncInspectorCompareBtn();
        renderCompareBar();
        renderDistrictTable();
        loadCompareCities();
        $('geoCompareCard')?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      }
    });
    $('geoCompareClearBtn')?.addEventListener('click', () => {
      compareCodes = [];
      syncInspectorCompareBtn();
      renderCompareBar();
      renderDistrictTable();
      if ($('geoCompareBody')) $('geoCompareBody').innerHTML = '';
    });

    document.querySelectorAll('[data-geo-flow]').forEach((btn) => {
      btn.addEventListener('click', () => switchFlowMode(btn.getAttribute('data-geo-flow')));
    });

    // Enhance all native <select> elements on analytics.html to match design-system dropdowns
    enhanceAllPageSelects();

    // SKU-First controls
    $('geoSfSkuSelect')?.addEventListener('change', (e) => {
      if (e.target.value) loadSkuGeoMap(e.target.value);
    });
    $('geoSfSearchBtn')?.addEventListener('click', searchSkusForPicker);
    $('geoSfSearchClear')?.addEventListener('click', () => {
      const inp = $('geoSfSearchInput');
      if (inp) { inp.value = ''; inp.focus(); }
      sfLastSearchHits = [];
      populateSkuFirstDropdown(overviewData?.top_skus || []);
      triggerLiveSkuSuggestions(false);
    });
    const sfSearchInp = $('geoSfSearchInput');
    if (sfSearchInp) {
      sfSearchInp.addEventListener('focus', () => triggerLiveSkuSuggestions(false));
      sfSearchInp.addEventListener('input', () => triggerLiveSkuSuggestions(false));
      sfSearchInp.addEventListener('keydown', (e) => {
        if (e.key === 'ArrowDown') {
          e.preventDefault();
          if (!sfSuggestOpen) { triggerLiveSkuSuggestions(false); return; }
          if (!sfSuggestItems.length) return;
          sfSuggestActiveIdx = (sfSuggestActiveIdx + 1) % sfSuggestItems.length;
          highlightSuggestIdx();
        } else if (e.key === 'ArrowUp') {
          e.preventDefault();
          if (!sfSuggestOpen || !sfSuggestItems.length) return;
          sfSuggestActiveIdx = (sfSuggestActiveIdx - 1 + sfSuggestItems.length) % sfSuggestItems.length;
          highlightSuggestIdx();
        } else if (e.key === 'Enter') {
          e.preventDefault();
          if (sfSuggestOpen && sfSuggestActiveIdx >= 0 && sfSuggestItems[sfSuggestActiveIdx]) {
            selectSkuSuggestion(sfSuggestItems[sfSuggestActiveIdx]);
          } else {
            searchSkusForPicker();
          }
        } else if (e.key === 'Escape') {
          closeSkuSuggestions();
        }
      });
    }
    document.querySelectorAll('[data-sf-map-level]').forEach((btn) => {
      btn.addEventListener('click', () => {
        sfMapLevel = btn.getAttribute('data-sf-map-level');
        document.querySelectorAll('[data-sf-map-level]').forEach((b) => b.classList.toggle('active', b === btn));
        updateFocusPill('sfMapFocusPill', 'sfMapFocusName', null);
        renderSkuFirstMap({ preserveCamera: true });
      });
    });
    document.querySelectorAll('[data-sf-map-metric]').forEach((btn) => {
      btn.addEventListener('click', () => {
        sfMapMetric = btn.getAttribute('data-sf-map-metric');
        document.querySelectorAll('[data-sf-map-metric]').forEach((b) => b.classList.toggle('active', b === btn));
        renderSkuFirstMap({ preserveCamera: true, smoothMerge: true });
      });
    });
    document.querySelectorAll('[data-sf-zoom]').forEach((btn) => {
      btn.addEventListener('click', () => {
        sfZoomPreset = btn.getAttribute('data-sf-zoom');
        document.querySelectorAll('[data-sf-zoom]').forEach((b) => b.classList.toggle('active', b === btn));
      const zp = ZOOM_PRESETS[sfZoomPreset] || ZOOM_PRESETS.all;
      if (sfZoomPreset === 'all') updateFocusPill('sfMapFocusPill', 'sfMapFocusName', null);
      if (sfMapChart) flyToCamera(sfMapChart, zp.center, zp.zoom, sfZoomPreset === 'all' ? [] : undefined);
      else renderSkuFirstMap();
    });
    });
    $('sfZoomInBtn')?.addEventListener('click', () => zoomChartBy(sfMapChart, 1.65));
    $('sfZoomOutBtn')?.addEventListener('click', () => zoomChartBy(sfMapChart, 1 / 1.65));
    const resetSfView = () => {
      sfZoomPreset = 'all';
      document.querySelectorAll('[data-sf-zoom]').forEach((b) => b.classList.toggle('active', b.getAttribute('data-sf-zoom') === 'all'));
      updateFocusPill('sfMapFocusPill', 'sfMapFocusName', null);
      if (sfMapChart) flyToCamera(sfMapChart, ZOOM_PRESETS.all.center, ZOOM_PRESETS.all.zoom, []);
    };
    $('sfZoomResetBtn')?.addEventListener('click', resetSfView);
    $('sfMapResetFocusBtn')?.addEventListener('click', resetSfView);
    $('sfTblTierFilter')?.addEventListener('change', (e) => {
      sfTblTier = e.target.value; sfTblPage = 1; renderSkuDistrictTable();
    });
    $('sfTblSearch')?.addEventListener('input', (e) => {
      sfTblSearch = e.target.value; sfTblPage = 1; renderSkuDistrictTable();
    });
    $('sfTblPrev')?.addEventListener('click', () => { if (sfTblPage > 1) { sfTblPage--; renderSkuDistrictTable(); } });
    $('sfTblNext')?.addEventListener('click', () => { sfTblPage++; renderSkuDistrictTable(); });
    $('sfExportExcelBtn')?.addEventListener('click', exportSkuDistrictExcel);
    document.querySelectorAll('#sfDistrictTable thead th[data-sf-sort]').forEach((th) => {
      th.addEventListener('click', () => {
        const key = th.getAttribute('data-sf-sort');
        if (sfTblSortKey === key) sfTblSortDir = sfTblSortDir === 'desc' ? 'asc' : 'desc';
        else { sfTblSortKey = key; sfTblSortDir = 'desc'; }
        sfTblPage = 1;
        renderSkuDistrictTable();
      });
    });
    document.querySelectorAll('[data-geo-map-level]').forEach((btn) => {
      btn.addEventListener('click', () => {
        mapLevel = btn.getAttribute('data-geo-map-level');
        document.querySelectorAll('[data-geo-map-level]').forEach((b) => b.classList.toggle('active', b === btn));
        updateFocusPill('geoMapFocusPill', 'geoMapFocusName', null);
        renderMap({ preserveCamera: true });
      });
    });

    document.querySelectorAll('[data-geo-map-metric]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const prevMetric = mapMetric;
        mapMetric = btn.getAttribute('data-geo-map-metric');
        document.querySelectorAll('[data-geo-map-metric]').forEach((b) => b.classList.toggle('active', b === btn));
        const crossingType = prevMetric === 'top_platform' || mapMetric === 'top_platform';
        renderMap({ preserveCamera: true, smoothMerge: !crossingType });
      });
    });

    document.querySelectorAll('[data-geo-zoom]').forEach((btn) => {
      btn.addEventListener('click', () => {
        mapZoomPreset = btn.getAttribute('data-geo-zoom');
        document.querySelectorAll('[data-geo-zoom]').forEach((b) => b.classList.toggle('active', b === btn));
        const zp = ZOOM_PRESETS[mapZoomPreset] || ZOOM_PRESETS.all;
        if (mapZoomPreset === 'all') updateFocusPill('geoMapFocusPill', 'geoMapFocusName', null);
        if (mapChart) flyToCamera(mapChart, zp.center, zp.zoom, mapZoomPreset === 'all' ? [] : undefined);
        else renderMap();
      });
    });
    $('geoZoomInBtn')?.addEventListener('click', () => zoomChartBy(mapChart, 1.65));
    $('geoZoomOutBtn')?.addEventListener('click', () => zoomChartBy(mapChart, 1 / 1.65));
    const resetGeoView = () => {
      mapZoomPreset = 'all';
      document.querySelectorAll('[data-geo-zoom]').forEach((b) => b.classList.toggle('active', b.getAttribute('data-geo-zoom') === 'all'));
      updateFocusPill('geoMapFocusPill', 'geoMapFocusName', null);
      if (mapChart) flyToCamera(mapChart, ZOOM_PRESETS.all.center, ZOOM_PRESETS.all.zoom, []);
    };
    $('geoZoomResetBtn')?.addEventListener('click', resetGeoView);
    $('geoMapResetFocusBtn')?.addEventListener('click', resetGeoView);

    document.querySelectorAll('[data-geo-scatter-y]').forEach((btn) => {
      btn.addEventListener('click', () => {
        scatterYAxis = btn.getAttribute('data-geo-scatter-y');
        document.querySelectorAll('[data-geo-scatter-y]').forEach((b) => b.classList.toggle('active', b === btn));
        renderQuadrantAndScatter();
      });
    });

    document.querySelectorAll('[data-geo-sku-tab]').forEach((btn) => {
      btn.addEventListener('click', () => {
        activeSkuTab = btn.getAttribute('data-geo-sku-tab');
        document.querySelectorAll('[data-geo-sku-tab]').forEach((b) => b.classList.toggle('active', b === btn));
        if ($('geoLocalHeroPane')) $('geoLocalHeroPane').style.display = activeSkuTab === 'local_hero' ? '' : 'none';
        if ($('geoWhitespacePane')) $('geoWhitespacePane').style.display = activeSkuTab === 'whitespace' ? '' : 'none';
        if (activeSkuTab === 'whitespace' && selectedWhitespaceSku) {
          loadSkuWhitespace(selectedWhitespaceSku);
        }
      });
    });

    $('geoWsSkuSelect')?.addEventListener('change', (e) => {
      loadSkuWhitespace(e.target.value);
    });

    $('geoTblTierFilter')?.addEventListener('change', (e) => {
      tblTier = e.target.value;
      tblPage = 1;
      renderDistrictTable();
    });

    $('geoTblProvFilter')?.addEventListener('change', (e) => {
      tblProvince = e.target.value;
      tblPage = 1;
      renderDistrictTable();
    });

    $('geoTblSearch')?.addEventListener('input', (e) => {
      tblSearch = e.target.value;
      tblPage = 1;
      renderDistrictTable();
    });

    $('geoTblPrev')?.addEventListener('click', () => {
      if (tblPage > 1) { tblPage--; renderDistrictTable(); }
    });
    $('geoTblNext')?.addEventListener('click', () => {
      tblPage++;
      renderDistrictTable();
    });
    $('geoExportExcelBtn')?.addEventListener('click', exportDistrictExcel);

    document.querySelectorAll('#geoDistrictTable thead th[data-sort]').forEach((th) => {
      th.addEventListener('click', () => {
        const key = th.getAttribute('data-sort');
        if (tblSortKey === key) tblSortDir = tblSortDir === 'desc' ? 'asc' : 'desc';
        else { tblSortKey = key; tblSortDir = 'desc'; }
        tblPage = 1;
        renderDistrictTable();
      });
    });

    // Re-render all Geo ECharts (map, SKU-First map, trends, scatter) on Dark/Light theme toggle
    const onThemeChange = () => {
      if (overviewData) {
        renderMap({ preserveCamera: true });
        renderTierTrendChart();
        renderChannelDominanceAndGaps();
        renderQuadrantAndScatter();
        if (selectedDistrictCode && cachedDistrictDetail[selectedDistrictCode]) {
          renderInspectorMiniTrend(cachedDistrictDetail[selectedDistrictCode].daily_trend || []);
        }
      }
      if (sfData && sfData.has_data) {
        renderSkuFirstMap({ preserveCamera: true });
      }
    };
    document.addEventListener('bithemechange', onThemeChange);
    if (global.BITheme && typeof global.BITheme.onChange === 'function') {
      global.BITheme.onChange(onThemeChange);
    }
    window.addEventListener('resize', () => {
      if (mapChart) try { mapChart.resize(); } catch (_) {}
      if (scatterChart) try { scatterChart.resize(); } catch (_) {}
      if (sfMapChart) try { sfMapChart.resize(); } catch (_) {}
      if (tierTrendChart) try { tierTrendChart.resize(); } catch (_) {}
      if (inspTrendChart) try { inspTrendChart.resize(); } catch (_) {}
    }, { passive: true });
  }

  global.BPGeoDistrict = {
    init(options) {
      cfg = options;
      bindControls();
    },
    ensureLoaded() {
      if (!isLoaded) {
        loadOverview();
      } else {
        requestAnimationFrame(() => {
          if (mapChart) try { mapChart.resize(); } catch (_) {}
          if (scatterChart) try { scatterChart.resize(); } catch (_) {}
          if (sfMapChart) try { sfMapChart.resize(); } catch (_) {}
          if (tierTrendChart) try { tierTrendChart.resize(); } catch (_) {}
          if (inspTrendChart) try { inspTrendChart.resize(); } catch (_) {}
        });
      }
    },
    onFilterChanged(isActiveTab) {
      isLoaded = false;
      cachedDistrictDetail = {};
      cachedWhitespaceDetail = {};
      cachedSkuGeoMap = {};
      sfData = null;
      sfLastSearchHits = [];
      closeSkuSuggestions();
      if (isActiveTab) loadOverview();
    },
  };
})(window);
