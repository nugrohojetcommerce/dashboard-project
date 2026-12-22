/**
 * Shared Rebate & Promo Investment Diagnostic Rules Engine + Interactive Rules Popover
 * Used by Sales Summary (brand_performance_v2/summary.html) and Sales Analytics (brand_performance_v2/analytics.html).
 *
 * Hybrid methodology grounded in portfolio distribution (order_mart_summary):
 *   1. Baseline Shift (deltaPp = current % NMV - prior % NMV)
 *   2. NMV Growth Elasticity (nmvGrowthPct vs comparison period)
 *   3. Structural Guardrails (Platform subsidy P25-P75 band, Seller share >75%, Channel voucher schema)
 */
(function (global) {
  'use strict';

  function esc(str) {
    return String(str == null ? '' : str)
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

  function getLang() {
    try {
      if (global.BII18n && typeof global.BII18n.getLang === 'function') {
        return global.BII18n.getLang() === 'id' ? 'id' : 'en';
      }
    } catch (_) {}
    return 'id';
  }

  function fmtPct(v) {
    if (isConf()) return '•••%';
    if (v == null || !isFinite(v)) return '—';
    return `${Number(v).toFixed(1)}%`;
  }

  function fmtSignedPct(v) {
    if (isConf()) return '•••%';
    if (v == null || !isFinite(v)) return '—';
    const n = Number(v);
    if (Math.abs(n) < 0.05) return '0.0%';
    return `${n > 0 ? '+' : ''}${n.toFixed(1)}%`;
  }

  function fmtSignedPp(v) {
    if (isConf()) return '•••pp';
    if (v == null || !isFinite(v)) return '—';
    const n = Number(v);
    if (Math.abs(n) < 0.05) return '0.0pp';
    return `${n > 0 ? '+' : ''}${n.toFixed(1)}pp`;
  }

  const PRESET_DEFS = {
    total: {
      tab: 'Total',
      title: 'Total Rebate (All 4 Components)',
      focus_id: 'Mengukur efisiensi seluruh investasi promo & proteksi margin menggunakan pergeseran baseline (Δpp) + elastisitas NMV.',
      focus_en: 'Measures overall promo efficiency & margin protection via baseline shift (Δpp) + NMV elasticity.',
      rules: [
        {
          id: 'tot_over',
          cond: 'Δpp ≥ +5pp & NMV < +2%',
          status: 'Over-Invest (Margin Burn)',
          tone: 'danger',
          mitigation_id: 'Audit promo overlap (stacking voucher + diskon coret); potong promo di SKU volume tinggi dengan elastisitas rendah.',
          mitigation_en: 'Audit overlapping promos (stacked voucher + strikethrough); trim depth on low-elasticity high-volume SKUs.',
        },
        {
          id: 'tot_push',
          cond: 'Δpp ≥ +5pp & NMV ≥ +2%',
          status: 'Aggressive Push',
          tone: 'accent',
          mitigation_id: 'Investasi berhasil mengangkat volume — pastikan incremental profit tetap positif & siapkan tapering pasca campaign.',
          mitigation_en: 'Spend is lifting volume — verify positive incremental margin and schedule post-campaign tapering.',
        },
        {
          id: 'tot_under',
          cond: 'Δpp ≤ -5pp & NMV ≤ -5%',
          status: 'Under-Invest (Volume Risk)',
          tone: 'warn',
          mitigation_id: 'Penarikan promo terlalu drastis menekan traksi; aktifkan ulang promo selektif di hero SKU / jam peak traffic.',
          mitigation_en: 'Sharp promo pullback is hurting traction; reactivate targeted promos on hero SKUs during peak traffic.',
        },
        {
          id: 'tot_eff',
          cond: 'Δpp ≤ -5pp & NMV > -5%',
          status: 'Margin Efficient',
          tone: 'positive',
          mitigation_id: 'Pertahankan pricing power saat ini; alihkan sisa budget promo ke akuisisi traffic/ads atau bundling AOV.',
          mitigation_en: 'Maintain current pricing power; reallocate saved promo budget toward traffic/ads or AOV bundles.',
        },
        {
          id: 'tot_heavy',
          cond: 'Stabil & Total > 80% NMV',
          status: 'On Baseline · Heavy Markdown',
          tone: 'neutral',
          mitigation_id: 'Rasio stabil namun struktur harga coret dalam (>80% NMV). Monitor Net ASP & porsi Seller vs Platform agar margin terjaga.',
          mitigation_en: 'Stable ratio but deep strikethrough structure (>80% NMV). Track Net ASP & Seller vs Platform share closely.',
        },
        {
          id: 'tot_base',
          cond: '-5pp < Δpp < +5pp',
          status: 'On Baseline',
          tone: 'neutral',
          mitigation_id: 'Rasio promo stabil dibanding periode pembanding; monitor porsi Seller vs Platform agar beban tetap seimbang.',
          mitigation_en: 'Promo ratio is stable vs comparison period; keep Seller vs Platform subsidy split balanced.',
        },
      ],
    },
    platform: {
      tab: 'Platform',
      title: 'Platform Only (Platform Voucher + Discount)',
      focus_id: 'Subsidi marketplace = co-funding gratis. Norma portfolio: 10.7%–15.3% NMV (Lazada 14%–22.6%). Rendah = peluang terlewat; terlalu tinggi = rawan ketergantungan.',
      focus_en: 'Marketplace subsidy = co-funding. Portfolio norm: 10.7%–15.3% NMV (Lazada 14%–22.6%). Low = missed co-funding; very high = cliff risk.',
      rules: [
        {
          id: 'pl_under',
          cond: '< 8% NMV (atau Δpp ≤ -2.5pp & < 10%)',
          status: 'Under-Leveraged',
          tone: 'warn',
          mitigation_id: 'Ruang subsidi platform belum tergarap maksimal — daftarkan hero SKU ke Mega Voucher, Flash Sale, & program co-funded platform.',
          mitigation_en: 'Untapped platform co-funding — nominate hero SKUs into Mega Voucher, Flash Sale, and co-funded platform programs.',
        },
        {
          id: 'pl_dep',
          cond: '> 17% NMV (Lazada > 23%)',
          status: 'High Platform Dependency',
          tone: 'accent',
          mitigation_id: 'Margin terbantu subsidi platform, tapi rawan revenue cliff jika subsidi dipangkas. Bangun organic/repeat demand sebagai bantalan.',
          mitigation_en: 'Subsidies lift near-term margin, but create revenue cliff risk if pulled. Build organic & repeat demand as a cushion.',
        },
        {
          id: 'pl_ok',
          cond: '8% – 17% NMV (Lazada ≤ 23%)',
          status: 'Healthy Capture',
          tone: 'positive',
          mitigation_id: 'Pemanfaatan subsidi platform berada di rentang sehat (norma portfolio ~11%–15%). Pertahankan partisipasi campaign rutin.',
          mitigation_en: 'Platform subsidy capture is within healthy portfolio norm (~11%–15%). Maintain steady campaign participation.',
        },
      ],
    },
    seller: {
      tab: 'Seller',
      title: 'Seller Only (Seller Voucher + Discount)',
      focus_id: 'Mengontrol biaya promo langsung dari kantong brand via elastisitas NMV + guardrail dominasi beban seller (≥75% dari total rebate).',
      focus_en: 'Controls direct brand-funded promo cost via NMV elasticity + seller burden guardrail (≥75% of total rebate).',
      rules: [
        {
          id: 'sl_over',
          cond: 'Δpp ≥ +4pp & NMV < +3%',
          status: 'Over-Invest (Seller Burn)',
          tone: 'danger',
          mitigation_id: 'Kenaikan promo seller tidak mengangkat NMV — turunkan depth seller discount, naikkan min-spend voucher toko, atau matikan promo SKU margin tipis.',
          mitigation_en: 'Higher seller promo is not lifting NMV — reduce seller discount depth, raise voucher min-spend, or pause low-margin SKUs.',
        },
        {
          id: 'sl_heavy',
          cond: 'Seller Share ≥ 75% & ≥ 35% NMV',
          status: 'Seller-Heavy Burden',
          tone: 'warn',
          mitigation_id: 'Beban promo didominasi kantong seller (≥75% total rebate). Negosiasikan co-funding dengan KAM platform agar sebagian beban pindah ke platform.',
          mitigation_en: 'Promo cost is heavily seller-funded (≥75% of total rebate). Negotiate platform KAM co-funding to shift subsidy share.',
        },
        {
          id: 'sl_under',
          cond: 'Δpp ≤ -4pp & NMV ≤ -5%',
          status: 'Under-Invest (Under-Funded)',
          tone: 'warn',
          mitigation_id: 'Pemangkasan promo seller menahan konversi; uji seller voucher berbasis min-basket (dorong AOV) dibanding potong harga unit langsung.',
          mitigation_en: 'Seller promo cuts are dragging conversion; test min-basket seller vouchers to lift AOV rather than cutting unit price.',
        },
        {
          id: 'sl_eff',
          cond: 'Δpp ≤ -4pp & NMV > -5%',
          status: 'Cost Efficient',
          tone: 'positive',
          mitigation_id: 'Penghematan biaya seller berhasil tanpa mengorbankan NMV — kunci struktur harga ini sebagai baseline margin baru.',
          mitigation_en: 'Seller promo savings achieved without hurting NMV — lock this pricing structure as the new margin baseline.',
        },
        {
          id: 'sl_bal',
          cond: 'Lainnya (stabil)',
          status: 'Balanced Spend',
          tone: 'neutral',
          mitigation_id: 'Beban promo seller terkendali dibanding periode pembanding; jaga disiplin min-spend & monitoring margin per SKU.',
          mitigation_en: 'Seller promo spend is controlled vs prior period; maintain min-spend discipline and SKU-level margin checks.',
        },
      ],
    },
    voucher: {
      tab: 'Voucher',
      title: 'Voucher Only (Platform + Seller Voucher)',
      focus_id: 'Efektivitas konversi & pengungkit AOV. Catatan schema: hanya Shopee memisahkan kolom voucher; TikTok/Tokped/Lazada masuk di Discount.',
      focus_en: 'Conversion & AOV lever. Schema note: only Shopee splits voucher columns; TikTok/Tokopedia/Lazada book subsidies under Discount.',
      rules: [
        {
          id: 'vc_na',
          cond: '0% NMV & Total Rebate > 0',
          status: 'Not Split by Channel',
          tone: 'neutral',
          mitigation_id: 'Channel ini (TikTok/Tokopedia/Lazada) membukukan subsidi di kolom Discount, bukan Voucher terpisah — evaluasi lewat preset Discount Only / Platform vs Seller.',
          mitigation_en: 'Selected channel books subsidies under Discount rather than separate Voucher fields — evaluate via Discount Only or Platform vs Seller.',
        },
        {
          id: 'vc_under',
          cond: '> 0% & < 8% NMV',
          status: 'Under-Utilized',
          tone: 'warn',
          mitigation_id: 'Kontribusi voucher rendah (<8% NMV). Tambah tier voucher toko (min-spend ~1.2× AOV) & opt-in program voucher platform untuk naikkan checkout rate.',
          mitigation_en: 'Low voucher contribution (<8% NMV). Add tiered shop vouchers (~1.2× AOV min-spend) and opt into platform voucher programs.',
        },
        {
          id: 'vc_sv_hi',
          cond: '8%–20% NMV & Seller Vouch > 3.5%',
          status: 'High Seller Voucher',
          tone: 'warn',
          mitigation_id: 'Total voucher sehat, namun porsi Seller Voucher >3.5% NMV (di atas P90 portfolio). Perketat kuota klaim & naikkan syarat minimum belanja.',
          mitigation_en: 'Total voucher is healthy, but Seller Voucher exceeds 3.5% NMV (>P90 norm). Tighten claim caps and raise min-spend thresholds.',
        },
        {
          id: 'vc_heavy',
          cond: '> 20% NMV',
          status: 'Voucher-Heavy',
          tone: 'danger',
          mitigation_id: 'Ketergantungan tinggi pada voucher — cek double-stacking voucher toko + platform di order yang sama; batasi kuota voucher toko saat peak.',
          mitigation_en: 'Heavy voucher reliance — check for shop + platform voucher double-stacking; cap shop voucher quota during peak campaigns.',
        },
        {
          id: 'vc_opt',
          cond: '8% – 20% NMV',
          status: 'Optimal Voucher Mix',
          tone: 'positive',
          mitigation_id: 'Porsi voucher di rentang sehat (median Shopee ~14.7% NMV). Pertahankan tier min-spend untuk menjaga pertumbuhan AOV.',
          mitigation_en: 'Voucher intensity is in the healthy range (Shopee median ~14.7% NMV). Keep min-spend tiers tuned to protect AOV.',
        },
      ],
    },
    discount: {
      tab: 'Discount',
      title: 'Discount Only (Platform + Seller Discount)',
      focus_id: 'Disiplin harga coret (markdown) & integritas harga. Membedakan lonjakan markdown yang membakar ASP vs struktur harga coret normal kategori.',
      focus_en: 'Strikethrough markdown discipline & price integrity. Separates ASP-eroding spikes from normal category RRP markdown structures.',
      rules: [
        {
          id: 'dc_over',
          cond: 'Δpp ≥ +5pp & NMV < +2%',
          status: 'Over-Discounting',
          tone: 'danger',
          mitigation_id: 'Markdown makin dalam tapi volume stagnan (erosi ASP & persepsi brand). Kurangi diskon langsung dan alihkan sebagian ke tiered voucher atau bundle.',
          mitigation_en: 'Deeper markdowns with stagnant volume (ASP erosion risk). Dial back direct discounts and shift part of budget to tiered vouchers or bundles.',
        },
        {
          id: 'dc_res',
          cond: 'Δpp ≤ -5pp & NMV ≤ -5%',
          status: 'Price Resistance',
          tone: 'warn',
          mitigation_id: 'Pengurangan diskon menekan volume; evaluasi gap harga vs kompetitor di SKU utama atau kembalikan promo selektif di SKU traffic driver.',
          mitigation_en: 'Discount pullback triggered volume drop; audit competitor price gaps on core SKUs or restore selective promos on traffic drivers.',
        },
        {
          id: 'dc_rec',
          cond: 'Δpp ≤ -5pp & NMV > -5%',
          status: 'Healthy Price Recovery',
          tone: 'positive',
          mitigation_id: 'Harga jual efektif membaik tanpa kehilangan volume — lanjutkan normalisasi diskon bertahap untuk mempertebal margin.',
          mitigation_en: 'Effective selling price improved without losing volume — continue gradual discount normalization to expand margin.',
        },
        {
          id: 'dc_deep',
          cond: 'Stabil & ≥ 75% NMV',
          status: 'Deep Markdown Model',
          tone: 'accent',
          mitigation_id: 'Struktur harga coret sangat dalam (≥75% NMV, setara >43% off RRP). Pastikan RRP valid & fokus kawal Net ASP agar margin tetap aman.',
          mitigation_en: 'Very deep strikethrough model (≥75% NMV, ~43%+ off RRP). Keep RRP compliant and prioritize Net ASP margin checks.',
        },
        {
          id: 'dc_ctrl',
          cond: 'Lainnya (stabil)',
          status: 'Controlled Markdown',
          tone: 'neutral',
          mitigation_id: 'Kedalaman diskon konsisten dibanding periode sebelumnya; pastikan tidak ada overlap diskon produk dengan flash sale tanpa batas kuota.',
          mitigation_en: 'Markdown depth is consistent vs prior period; avoid uncapped overlaps between catalog discounts and flash sales.',
        },
      ],
    },
    custom: {
      tab: 'Custom',
      title: 'Custom Component Selection',
      focus_id: 'Evaluasi dinamis kombinasi kartu yang dipilih manual menggunakan Baseline Shift (Δpp ±4pp) + NMV Elasticity.',
      focus_en: 'Dynamic evaluation for manually selected cards using Baseline Shift (Δpp ±4pp) + NMV Elasticity.',
      rules: [
        {
          id: 'cu_over',
          cond: 'Δpp ≥ +4pp & NMV < +2%',
          status: 'Over-Invest (Low Lift)',
          tone: 'danger',
          mitigation_id: 'Porsi komponen terpilih melonjak tanpa dorongan NMV yang sepadan — review cap/kuota pada komponen promo ini.',
          mitigation_en: 'Selected promo components spiked without matching NMV lift — review budget caps or discount depth on these levers.',
        },
        {
          id: 'cu_push',
          cond: 'Δpp ≥ +4pp & NMV ≥ +2%',
          status: 'Growth-Backed Spend',
          tone: 'accent',
          mitigation_id: 'Kenaikan komponen promo diikuti pertumbuhan NMV — pantau incremental margin agar ekspansi tetap profitabel.',
          mitigation_en: 'Component spend increase is backed by NMV growth — verify incremental margin remains profitable.',
        },
        {
          id: 'cu_under',
          cond: 'Δpp ≤ -4pp & NMV ≤ -5%',
          status: 'Under-Invest (Drag)',
          tone: 'warn',
          mitigation_id: 'Penurunan komponen ini berbarengan dengan turunnya NMV — pertimbangkan reaktivasi bertarget di SKU prioritas.',
          mitigation_en: 'Pullback on these components coincides with lower NMV — consider targeted reactivation on priority SKUs.',
        },
        {
          id: 'cu_eff',
          cond: 'Δpp ≤ -4pp & NMV > -5%',
          status: 'Efficient Pullback',
          tone: 'positive',
          mitigation_id: 'Efisiensi komponen promo tercapai sambil menjaga stabilitas NMV — pertahankan kalibrasi saat ini.',
          mitigation_en: 'Component spend trimmed while preserving NMV stability — maintain this calibrated setup.',
        },
        {
          id: 'cu_base',
          cond: '-4pp < Δpp < +4pp',
          status: 'On Baseline',
          tone: 'neutral',
          mitigation_id: 'Kontribusi komponen terpilih stabil dibanding periode pembanding; bandingkan dengan preset lain untuk cek komposisi subsidi.',
          mitigation_en: 'Selected component mix is stable vs comparison period; compare against presets to check subsidy balance.',
        },
      ],
    },
  };

  function pickRule(presetKey, ruleId) {
    const def = PRESET_DEFS[presetKey] || PRESET_DEFS.custom;
    return def.rules.find((r) => r.id === ruleId) || def.rules[def.rules.length - 1];
  }

  /**
   * Evaluate active preset/custom selection against hybrid rules.
   * ctx = {
   *   presetKey: 'total'|'platform'|'seller'|'voucher'|'discount'|'custom',
   *   scopeLabel: string,
   *   currPct: number,
   *   prevPct: number,
   *   hasPrev: boolean,
   *   nmvCurr: number,
   *   nmvPrev: number,
   *   compLbl: string,            // e.g. 'D-1' or 'M-1'
   *   totalRebateCurr: number,
   *   sellerShareOfRebate: number,// 0..100
   *   sellerVouchPct: number,     // % of NMV
   *   isLazadaOnly: boolean
   * }
   */
  function evaluate(ctx) {
    const key = PRESET_DEFS[ctx.presetKey] ? ctx.presetKey : 'custom';
    const currPct = Number(ctx.currPct || 0);
    const prevPct = Number(ctx.prevPct || 0);
    const hasPrev = Boolean(ctx.hasPrev && ctx.nmvPrev > 0);
    const deltaPp = hasPrev ? (currPct - prevPct) : null;
    const nmvGrowth = (ctx.nmvPrev > 0) ? ((ctx.nmvCurr - ctx.nmvPrev) / ctx.nmvPrev * 100) : null;
    const sellerShare = Number(ctx.sellerShareOfRebate || 0);
    const svPct = Number(ctx.sellerVouchPct || 0);
    const totalRebate = Number(ctx.totalRebateCurr || 0);
    const isLazadaOnly = Boolean(ctx.isLazadaOnly);

    let ruleId = null;

    if (key === 'total') {
      if (hasPrev && deltaPp >= 5 && (nmvGrowth === null || nmvGrowth < 2)) ruleId = 'tot_over';
      else if (hasPrev && deltaPp >= 5 && nmvGrowth >= 2) ruleId = 'tot_push';
      else if (hasPrev && deltaPp <= -5 && nmvGrowth !== null && nmvGrowth <= -5) ruleId = 'tot_under';
      else if (hasPrev && deltaPp <= -5 && (nmvGrowth === null || nmvGrowth > -5)) ruleId = 'tot_eff';
      else if (currPct > 80) ruleId = 'tot_heavy';
      else ruleId = 'tot_base';
    } else if (key === 'platform') {
      const hiCap = isLazadaOnly ? 23 : 17;
      if (currPct < 8 || (hasPrev && deltaPp <= -2.5 && currPct < 10)) ruleId = 'pl_under';
      else if (currPct > hiCap) ruleId = 'pl_dep';
      else ruleId = 'pl_ok';
    } else if (key === 'seller') {
      if (hasPrev && deltaPp >= 4 && (nmvGrowth === null || nmvGrowth < 3)) ruleId = 'sl_over';
      else if (sellerShare >= 75 && currPct >= 35) ruleId = 'sl_heavy';
      else if (hasPrev && deltaPp <= -4 && nmvGrowth !== null && nmvGrowth <= -5) ruleId = 'sl_under';
      else if (hasPrev && deltaPp <= -4 && (nmvGrowth === null || nmvGrowth > -5)) ruleId = 'sl_eff';
      else ruleId = 'sl_bal';
    } else if (key === 'voucher') {
      if (currPct <= 0.001 && totalRebate > 0) ruleId = 'vc_na';
      else if (currPct > 0.001 && currPct < 8) ruleId = 'vc_under';
      else if (currPct > 20) ruleId = 'vc_heavy';
      else if (currPct >= 8 && svPct > 3.5) ruleId = 'vc_sv_hi';
      else ruleId = 'vc_opt';
    } else if (key === 'discount') {
      if (hasPrev && deltaPp >= 5 && (nmvGrowth === null || nmvGrowth < 2)) ruleId = 'dc_over';
      else if (hasPrev && deltaPp <= -5 && nmvGrowth !== null && nmvGrowth <= -5) ruleId = 'dc_res';
      else if (hasPrev && deltaPp <= -5 && (nmvGrowth === null || nmvGrowth > -5)) ruleId = 'dc_rec';
      else if (currPct >= 75) ruleId = 'dc_deep';
      else ruleId = 'dc_ctrl';
    } else {
      if (hasPrev && deltaPp >= 4 && (nmvGrowth === null || nmvGrowth < 2)) ruleId = 'cu_over';
      else if (hasPrev && deltaPp >= 4 && nmvGrowth >= 2) ruleId = 'cu_push';
      else if (hasPrev && deltaPp <= -4 && nmvGrowth !== null && nmvGrowth <= -5) ruleId = 'cu_under';
      else if (hasPrev && deltaPp <= -4 && (nmvGrowth === null || nmvGrowth > -5)) ruleId = 'cu_eff';
      else ruleId = 'cu_base';
    }

    const rule = pickRule(key, ruleId);
    const lang = getLang();

    // Build concise diagnostic evidence string
    const parts = [];
    const comp = ctx.compLbl || 'Prior';
    if (key === 'platform') {
      parts.push(`${fmtPct(currPct)} NMV`);
      if (hasPrev) parts.push(`vs ${comp}: ${fmtSignedPp(deltaPp)}`);
    } else if (key === 'voucher') {
      parts.push(`${fmtPct(currPct)} NMV`);
      if (currPct > 0.001) parts.push(`Seller Vouch: ${fmtPct(svPct)}`);
    } else if (key === 'seller') {
      if (hasPrev) parts.push(`vs ${comp}: ${fmtSignedPp(deltaPp)}`);
      if (nmvGrowth !== null) parts.push(`NMV ${fmtSignedPct(nmvGrowth)}`);
      parts.push(`Seller share: ${fmtPct(sellerShare)}`);
    } else {
      if (hasPrev) parts.push(`vs ${comp}: ${fmtSignedPp(deltaPp)}`);
      if (nmvGrowth !== null) parts.push(`NMV ${fmtSignedPct(nmvGrowth)}`);
      if (!parts.length) parts.push(`${fmtPct(currPct)} NMV`);
    }

    return {
      presetKey: key,
      ruleId: rule.id,
      status: rule.status,
      tone: rule.tone,
      scopeLabel: ctx.scopeLabel || PRESET_DEFS[key].tab,
      signal: parts.join(' · '),
      mitigation: lang === 'en' ? rule.mitigation_en : rule.mitigation_id,
    };
  }

  /* ── Singleton Floating Popover for Rules & Logic Guide ── */
  let popEl = null;
  let popPinned = false;
  let popTrigger = null;
  let popContainerId = null;
  let popActiveTab = 'total';
  let popMatchedPreset = 'total';
  let popMatchedRuleId = null;
  let closeTimer = null;

  function ensurePopover() {
    if (popEl) return popEl;
    popEl = document.createElement('div');
    popEl.id = 'jcRebateRulesPopover';
    popEl.className = 'jc-rv-popover';
    popEl.setAttribute('role', 'dialog');
    popEl.setAttribute('aria-label', 'Rebate Diagnostic Rules & Logic');
    popEl.style.display = 'none';
    document.body.appendChild(popEl);

    popEl.addEventListener('click', (ev) => {
      const tabBtn = ev.target.closest('[data-rv-tab]');
      if (tabBtn) {
        ev.stopPropagation();
        popActiveTab = tabBtn.dataset.rvTab;
        renderPopoverContent();
        positionPopover(popTrigger);
        return;
      }
      if (ev.target.closest('.jc-rv-pop-close')) {
        ev.stopPropagation();
        closePopover();
      }
    });

    document.addEventListener('click', (ev) => {
      if (!popEl || popEl.style.display === 'none') return;
      if (popEl.contains(ev.target)) return;
      if (popTrigger && popTrigger.contains(ev.target)) return;
      if (popPinned && ev.target.closest('.jc-pulse-rebate')) return;
      closePopover();
    });
    document.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape' && popEl && popEl.style.display !== 'none') {
        closePopover();
      }
    });
    window.addEventListener('resize', () => {
      if (popEl && popEl.style.display !== 'none' && popTrigger) {
        positionPopover(popTrigger);
      }
    }, { passive: true });
    window.addEventListener('scroll', () => {
      if (popEl && popEl.style.display !== 'none' && popTrigger) {
        positionPopover(popTrigger);
      }
    }, { passive: true });

    return popEl;
  }

  function renderPopoverContent() {
    if (!popEl) return;
    const lang = getLang();
    const def = PRESET_DEFS[popActiveTab] || PRESET_DEFS.total;
    const tabsHtml = Object.keys(PRESET_DEFS).map((k) => {
      const isAct = k === popActiveTab;
      const isLive = k === popMatchedPreset;
      return `<button type="button" class="jc-rv-pop-tab${isAct ? ' is-active' : ''}" data-rv-tab="${k}">${esc(PRESET_DEFS[k].tab)}${isLive ? '<span class="jc-rv-live-dot" title="Active preset"></span>' : ''}</button>`;
    }).join('');

    const rowsHtml = def.rules.map((r) => {
      const isMatched = (popActiveTab === popMatchedPreset && r.id === popMatchedRuleId);
      const mit = lang === 'en' ? r.mitigation_en : r.mitigation_id;
      return `
        <tr class="${isMatched ? 'is-matched' : ''}">
          <td class="jc-rv-td-cond mono">${esc(r.cond)}</td>
          <td class="jc-rv-td-stat">
            <span class="jc-rv-pill tone-${r.tone} sm">${esc(r.status)}</span>
            ${isMatched ? '<span class="jc-rv-now-tag">Active</span>' : ''}
          </td>
          <td class="jc-rv-td-mit">${esc(mit)}</td>
        </tr>
      `;
    }).join('');

    popEl.innerHTML = `
      <div class="jc-rv-pop-head">
        <div>
          <div class="jc-rv-pop-title">${lang === 'en' ? 'Rebate Rules & Mitigation Logic' : 'Aturan Status & Mitigasi Rebate'}</div>
          <div class="jc-rv-pop-sub">${lang === 'en' ? 'Hybrid engine: Baseline Shift (Δpp) + NMV Elasticity + Portfolio Guardrails' : 'Engine hybrid: Pergeseran Baseline (Δpp) + Elastisitas NMV + Guardrail Portfolio'}</div>
        </div>
        <button type="button" class="jc-rv-pop-close" aria-label="Close rules">
          <svg viewBox="0 0 12 12" width="10" height="10" fill="none" aria-hidden="true"><path d="M3 3l6 6M9 3l-6 6" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>
        </button>
      </div>
      <div class="jc-rv-pop-tabs" role="tablist">${tabsHtml}</div>
      <div class="jc-rv-pop-focus">
        <strong>${esc(def.title)}:</strong> ${esc(lang === 'en' ? def.focus_en : def.focus_id)}
      </div>
      <div class="jc-rv-pop-table-wrap">
        <table class="jc-rv-pop-table">
          <thead>
            <tr>
              <th>${lang === 'en' ? 'Condition' : 'Kondisi'}</th>
              <th>Status</th>
              <th>${lang === 'en' ? 'Mitigation' : 'Mitigasi'}</th>
            </tr>
          </thead>
          <tbody>${rowsHtml}</tbody>
        </table>
      </div>
      <div class="jc-rv-pop-foot">
        <span><strong>Δpp</strong> = % NMV kini − % NMV pembanding · <strong>NMV</strong> = % growth NMV</span>
        <span>${lang === 'en' ? 'Click outside or Esc to close' : 'Klik di luar atau Esc untuk tutup'}</span>
      </div>
    `;
  }

  function positionPopover(trigger) {
    if (!popEl || !trigger) return;
    const rect = trigger.getBoundingClientRect();
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const popW = Math.min(540, vw - 24);
    popEl.style.width = `${popW}px`;

    // Measure height while visible
    const popH = popEl.offsetHeight || 340;
    const gap = 8;

    let top = rect.bottom + gap;
    if (top + popH > vh - 12 && rect.top - popH - gap > 12) {
      top = rect.top - popH - gap;
    } else if (top + popH > vh - 12) {
      top = Math.max(12, vh - popH - 12);
    }

    let left = rect.right - popW;
    if (left < 12) left = 12;
    if (left + popW > vw - 12) left = Math.max(12, vw - popW - 12);

    popEl.style.top = `${Math.round(top)}px`;
    popEl.style.left = `${Math.round(left)}px`;
  }

  function openPopover(trigger, presetKey, matchedRuleId, pin) {
    if (closeTimer) {
      clearTimeout(closeTimer);
      closeTimer = null;
    }
    ensurePopover();
    if (popTrigger && popTrigger !== trigger) {
      popTrigger.classList.remove('is-pinned');
      popTrigger.setAttribute('aria-expanded', 'false');
    }
    popTrigger = trigger;
    popContainerId = trigger.closest('.jc-rebate-verdict')?.id || null;
    popMatchedPreset = PRESET_DEFS[presetKey] ? presetKey : 'custom';
    popMatchedRuleId = matchedRuleId || null;
    popActiveTab = popMatchedPreset;
    if (pin !== undefined) popPinned = Boolean(pin);

    popTrigger.classList.toggle('is-pinned', popPinned);
    popTrigger.setAttribute('aria-expanded', 'true');

    popEl.style.display = 'flex';
    renderPopoverContent();
    positionPopover(trigger);
  }

  function closePopover() {
    if (closeTimer) {
      clearTimeout(closeTimer);
      closeTimer = null;
    }
    popPinned = false;
    popContainerId = null;
    if (popTrigger) {
      popTrigger.classList.remove('is-pinned');
      popTrigger.setAttribute('aria-expanded', 'false');
    }
    if (popEl) popEl.style.display = 'none';
  }

  function scheduleClose() {
    if (closeTimer) clearTimeout(closeTimer);
    closeTimer = setTimeout(() => {
      if (!popPinned) closePopover();
    }, 180);
  }

  /**
   * Render highlighted Signal Orange split designer Verdict & Mitigation card + interactive ? rules button.
   */
  function renderVerdict(containerEl, ctx) {
    if (!containerEl) return null;
    const res = evaluate(ctx);
    const lang = getLang();
    const mitEyebrow = lang === 'en' ? 'Recommended Mitigation' : 'Rekomendasi Mitigasi';
    const rulesLbl = lang === 'en' ? 'Rules' : 'Logic';

    containerEl.className = `jc-rebate-verdict rv-tone-${res.tone}`;
    containerEl.innerHTML = `
      <div class="jc-rv-hero">
        <svg class="jc-rv-wave" viewBox="0 0 360 120" preserveAspectRatio="none" aria-hidden="true">
          <path d="M-20,24 Q140,98 380,14" fill="none" stroke="#FFFFFF" stroke-width="1.6"/>
          <path d="M-20,54 Q160,118 380,42" fill="none" stroke="#FFFFFF" stroke-width="1.1"/>
        </svg>
        <div class="jc-rv-hero-inner">
          <span class="jc-rv-hero-badge">${esc(res.scopeLabel)}</span>
          <div class="jc-rv-hero-status">${esc(res.status)}</div>
          <div class="jc-rv-hero-signal mono">${esc(res.signal)}</div>
        </div>
        <div class="jc-rv-slash-v" aria-hidden="true">
          <svg viewBox="0 0 36 120" preserveAspectRatio="none">
            <polygon class="jc-rv-slash-ribbon" points="28,0 36,0 14,120 6,120"></polygon>
            <polygon class="jc-rv-slash-surface" points="35,0 36,0 36,120 13,120"></polygon>
          </svg>
        </div>
        <div class="jc-rv-slash-h" aria-hidden="true">
          <svg viewBox="0 0 400 26" preserveAspectRatio="none">
            <polygon class="jc-rv-slash-ribbon" points="0,18 400,2 400,10 0,26"></polygon>
            <polygon class="jc-rv-slash-surface" points="0,24 400,8 400,26 0,26"></polygon>
          </svg>
        </div>
      </div>
      <div class="jc-rv-body">
        <div class="jc-rv-body-head">
          <span class="jc-rv-eyebrow">${mitEyebrow}</span>
          <button type="button" class="jc-rv-help-btn" aria-label="View Rebate Rules & Logic" aria-expanded="false" title="Click to view Rules & Mitigation Logic">
            <svg viewBox="0 0 16 16" width="13" height="13" fill="none" aria-hidden="true">
              <path d="M6.1 5.8a2 2 0 1 1 3.2 1.6c-.6.45-1.3.9-1.3 1.85V9.7" stroke="currentColor" stroke-width="1.65" stroke-linecap="round"/>
              <circle cx="8" cy="12.2" r="0.95" fill="currentColor"/>
            </svg>
            <span>${rulesLbl}</span>
          </button>
        </div>
        <div class="jc-rv-mitigation">${esc(res.mitigation)}</div>
      </div>
    `;

    const helpBtn = containerEl.querySelector('.jc-rv-help-btn');
    if (helpBtn) {
      helpBtn.addEventListener('click', (ev) => {
        ev.stopPropagation();
        const isSameOpen = popEl && popEl.style.display !== 'none' && popTrigger === helpBtn;
        if (isSameOpen) {
          closePopover();
        } else {
          openPopover(helpBtn, res.presetKey, res.ruleId, true);
        }
      });
    }

    // If popover is currently pinned for this verdict container, keep it synced live when preset changes
    if (popEl && popEl.style.display !== 'none' && popPinned && popContainerId && popContainerId === containerEl.id && helpBtn) {
      popTrigger = helpBtn;
      helpBtn.classList.add('is-pinned');
      helpBtn.setAttribute('aria-expanded', 'true');
      popMatchedPreset = res.presetKey;
      popMatchedRuleId = res.ruleId;
      popActiveTab = res.presetKey;
      renderPopoverContent();
      positionPopover(helpBtn);
    }

    return res;
  }

  global.BP2RebateRules = {
    PRESET_DEFS,
    evaluate,
    renderVerdict,
    closePopover,
  };
})(window);
