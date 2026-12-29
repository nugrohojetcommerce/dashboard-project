/* ==========================================================================
   BP2 Growth Comparison Tooltip (Hover + Click-to-Pin Portal Popover)
   Shared by Sales Summary (summary.html) and Sales Analytics (analytics.html)
   Shows exact comparison details: Metric, Type (DoD / 7D Avg / M-1 / P-ND),
   Current date range vs Baseline date range, and values/delta.
   ========================================================================== */
(function () {
  if (window.BP2GrowthTip) return;

  const POPOVER_ID = 'bp2GrowthTipPopover';
  const STYLE_ID = 'bp2GrowthTipStyle';

  let popEl = null;
  let activeTrigger = null;
  let pinned = false;
  let openTimer = null;
  let closeTimer = null;

  function isId() {
    return !!(window.BII18n && window.BII18n.current === 'id');
  }

  function isConf() {
    try {
      return localStorage.getItem('bp2_confidential_mode') === 'true';
    } catch (e) {
      return false;
    }
  }

  function esc(s) {
    return String(s ?? '').replace(/[&<>"']/g, (c) => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
    }[c]));
  }

  function fmtDateShort(iso) {
    if (!iso) return '—';
    const d = new Date(String(iso).slice(0, 10) + 'T00:00:00');
    if (isNaN(d.getTime())) return String(iso);
    return d.toLocaleDateString(isId() ? 'id-ID' : 'en-GB', {
      day: '2-digit', month: 'short', year: 'numeric'
    });
  }

  function fmtRange(startIso, endIso, days) {
    if (!startIso && !endIso) return '—';
    const s = startIso || endIso;
    const e = endIso || startIso;
    const daysTxt = days && days > 1
      ? ` (${days} ${isId() ? 'hari' : 'd'})`
      : '';
    if (s === e) return fmtDateShort(s);
    const ds = new Date(String(s).slice(0, 10) + 'T00:00:00');
    const de = new Date(String(e).slice(0, 10) + 'T00:00:00');
    if (!isNaN(ds.getTime()) && !isNaN(de.getTime()) && ds.getFullYear() === de.getFullYear()) {
      const loc = isId() ? 'id-ID' : 'en-GB';
      const sPart = ds.toLocaleDateString(loc, { day: '2-digit', month: 'short' });
      const ePart = de.toLocaleDateString(loc, { day: '2-digit', month: 'short', year: 'numeric' });
      return `${sPart} – ${ePart}${daysTxt}`;
    }
    return `${fmtDateShort(s)} – ${fmtDateShort(e)}${daysTxt}`;
  }

  function ensureStyle() {
    if (document.getElementById(STYLE_ID)) return;
    const st = document.createElement('style');
    st.id = STYLE_ID;
    st.textContent = `
      [data-gtip] {
        cursor: pointer;
        position: relative;
        transition: box-shadow .14s ease, filter .14s ease;
      }
      [data-gtip]:hover,
      [data-gtip].is-gtip-open {
        box-shadow: 0 0 0 1.5px color-mix(in srgb, var(--orange, #FF6B00) 55%, transparent);
      }
      #${POPOVER_ID} {
        position: fixed;
        z-index: 999999;
        width: 308px;
        max-width: calc(100vw - 24px);
        background: var(--card, var(--bp2-surface, #ffffff));
        color: var(--foreground, var(--text-primary, #18181B));
        border: 1px solid var(--border, var(--bp2-border, #E4E4E7));
        border-radius: 12px;
        box-shadow: 0 14px 36px -8px rgba(15, 23, 42, .22), 0 2px 8px rgba(15, 23, 42, .08);
        padding: 11px 13px 10px;
        font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
        font-size: 12px;
        line-height: 1.45;
        opacity: 0;
        transform: translateY(4px);
        pointer-events: none;
        transition: opacity .13s ease, transform .13s ease;
      }
      #${POPOVER_ID}.is-visible {
        opacity: 1;
        transform: translateY(0);
        pointer-events: auto;
      }
      .bp2-gt-head {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
        padding-bottom: 8px;
        margin-bottom: 8px;
        border-bottom: 1px solid var(--border, var(--bp2-border, #E4E4E7));
      }
      .bp2-gt-title {
        font-weight: 700;
        font-size: 12px;
        color: var(--foreground, var(--text-primary, #18181B));
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
      }
      .bp2-gt-head-right {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        flex-shrink: 0;
      }
      .bp2-gt-badge {
        display: inline-flex;
        align-items: center;
        padding: 1px 7px;
        border-radius: 999px;
        font-size: 10px;
        font-weight: 700;
        letter-spacing: .02em;
        background: color-mix(in srgb, var(--orange, #FF6B00) 14%, transparent);
        color: var(--orange-700, #C2410C);
        border: 1px solid color-mix(in srgb, var(--orange, #FF6B00) 28%, transparent);
      }
      html.dark .bp2-gt-badge,
      [data-theme="dark"] .bp2-gt-badge {
        color: #FB923C;
      }
      .bp2-gt-close {
        display: none;
        align-items: center;
        justify-content: center;
        width: 20px;
        height: 20px;
        border-radius: 6px;
        border: 0;
        background: transparent;
        color: var(--muted-foreground, #71717A);
        cursor: pointer;
        padding: 0;
        font-size: 14px;
        line-height: 1;
      }
      .bp2-gt-close:hover {
        background: var(--muted, #F4F4F5);
        color: var(--foreground, #18181B);
      }
      #${POPOVER_ID}.is-pinned .bp2-gt-close {
        display: inline-flex;
      }
      .bp2-gt-rows {
        display: flex;
        flex-direction: column;
        gap: 7px;
      }
      .bp2-gt-row {
        display: flex;
        flex-direction: column;
        gap: 2px;
        padding: 6px 8px;
        border-radius: 8px;
        background: var(--muted, var(--bp2-surface-2, #F4F4F5));
      }
      .bp2-gt-row.is-curr {
        background: color-mix(in srgb, var(--orange, #FF6B00) 8%, var(--muted, #F4F4F5));
      }
      .bp2-gt-row-top {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
      }
      .bp2-gt-lbl {
        font-size: 10.5px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: .04em;
        color: var(--muted-foreground, var(--text-muted, #71717A));
      }
      .bp2-gt-row.is-curr .bp2-gt-lbl {
        color: var(--orange-700, #C2410C);
      }
      html.dark .bp2-gt-row.is-curr .bp2-gt-lbl,
      [data-theme="dark"] .bp2-gt-row.is-curr .bp2-gt-lbl {
        color: #FB923C;
      }
      .bp2-gt-val {
        font-family: 'JetBrains Mono', monospace;
        font-variant-numeric: tabular-nums;
        font-size: 11.5px;
        font-weight: 700;
        color: var(--foreground, var(--text-primary, #18181B));
      }
      .bp2-gt-range {
        font-family: 'JetBrains Mono', monospace;
        font-variant-numeric: tabular-nums;
        font-size: 11px;
        color: var(--muted-foreground, var(--text-sub, #52525B));
      }
      .bp2-gt-foot {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
        margin-top: 8px;
        padding-top: 7px;
        border-top: 1px solid var(--border, var(--bp2-border, #E4E4E7));
        font-size: 11px;
      }
      .bp2-gt-delta {
        font-family: 'JetBrains Mono', monospace;
        font-variant-numeric: tabular-nums;
        font-weight: 700;
      }
      .bp2-gt-delta.up { color: #059669; }
      .bp2-gt-delta.down { color: #DC2626; }
      .bp2-gt-delta.flat { color: var(--muted-foreground, #71717A); }
      .bp2-gt-hint {
        font-size: 10px;
        color: var(--muted-foreground, #71717A);
      }
      .bp2-gt-note {
        margin-top: 6px;
        font-size: 10.5px;
        color: var(--muted-foreground, #71717A);
      }
    `;
    document.head.appendChild(st);
  }

  function ensurePopover() {
    ensureStyle();
    if (popEl && document.body.contains(popEl)) return popEl;
    popEl = document.createElement('div');
    popEl.id = POPOVER_ID;
    popEl.setAttribute('role', 'tooltip');
    popEl.setAttribute('data-html2canvas-ignore', 'true');
    popEl.addEventListener('mouseenter', () => {
      if (closeTimer) { clearTimeout(closeTimer); closeTimer = null; }
    });
    popEl.addEventListener('mouseleave', () => {
      if (!pinned) scheduleClose(130);
    });
    document.body.appendChild(popEl);
    return popEl;
  }

  function parseSpec(el) {
    if (!el) return null;
    const raw = el.getAttribute('data-gtip');
    if (!raw) return null;
    try {
      return JSON.parse(raw);
    } catch (e) {
      return null;
    }
  }

  function renderContent(spec) {
    const idLang = isId();
    const conf = isConf();
    const currLbl = spec.currLabel || (idLang ? 'Periode Aktif' : 'Current');
    const prevLbl = spec.prevLabel || (idLang ? 'Pembanding' : 'Baseline');
    const deltaLbl = idLang ? 'Perubahan' : 'Change';
    const maskVal = (v) => {
      if (v === undefined || v === null || v === '') return '';
      if (!conf) return String(v);
      const s = String(v);
      if (s.includes('Rp')) return 'Rp ••••••';
      if (s.includes('%')) return '•••%';
      return '••••';
    };

    const currRange = spec.currRange || fmtRange(spec.currStart, spec.currEnd, spec.currDays);
    const prevRange = spec.prevRange || fmtRange(spec.prevStart, spec.prevEnd, spec.prevDays);
    const currVal = maskVal(spec.currVal);
    const prevVal = maskVal(spec.prevVal);

    let deltaText = '—';
    let deltaTone = 'flat';
    if (spec.deltaText) {
      deltaText = conf ? '•••' : spec.deltaText;
      deltaTone = spec.deltaTone || 'flat';
    } else if (spec.delta !== null && spec.delta !== undefined && !isNaN(Number(spec.delta))) {
      const n = Number(spec.delta);
      const sfx = spec.suffix || '%';
      const sign = n > 0 ? '+' : '';
      deltaText = conf ? `•••${sfx}` : `${sign}${n.toFixed(Math.abs(n) >= 100 ? 0 : (sfx === 'pp' ? 2 : 1))}${sfx}`;
      const isGood = spec.inverse ? (n < 0) : (n > 0);
      deltaTone = Math.abs(n) < 0.005 ? 'flat' : (isGood ? 'up' : 'down');
    }

    const hintTxt = pinned
      ? (idLang ? 'Tersemat · klik luar / Esc' : 'Pinned · click outside / Esc')
      : (idLang ? 'Klik untuk sematkan' : 'Click to pin');

    return `
      <div class="bp2-gt-head">
        <span class="bp2-gt-title">${esc(spec.metric || (idLang ? 'Detail Pertumbuhan' : 'Growth Breakdown'))}</span>
        <span class="bp2-gt-head-right">
          ${spec.kind ? `<span class="bp2-gt-badge">${esc(spec.kind)}</span>` : ''}
          <button type="button" class="bp2-gt-close" aria-label="Close">&times;</button>
        </span>
      </div>
      <div class="bp2-gt-rows">
        <div class="bp2-gt-row is-curr">
          <div class="bp2-gt-row-top">
            <span class="bp2-gt-lbl">${esc(currLbl)}</span>
            ${currVal ? `<span class="bp2-gt-val">${esc(currVal)}</span>` : ''}
          </div>
          <div class="bp2-gt-range">${esc(currRange)}</div>
        </div>
        <div class="bp2-gt-row">
          <div class="bp2-gt-row-top">
            <span class="bp2-gt-lbl">${esc(prevLbl)}</span>
            ${prevVal ? `<span class="bp2-gt-val">${esc(prevVal)}</span>` : ''}
          </div>
          <div class="bp2-gt-range">${esc(prevRange)}</div>
        </div>
      </div>
      <div class="bp2-gt-foot">
        <span style="color:var(--muted-foreground,#71717A);font-weight:600;">${esc(deltaLbl)}: <span class="bp2-gt-delta ${deltaTone}">${esc(deltaText)}</span></span>
        <span class="bp2-gt-hint">${esc(hintTxt)}</span>
      </div>
      ${spec.note ? `<div class="bp2-gt-note">${esc(spec.note)}</div>` : ''}
    `;
  }

  function positionPopover(trigger) {
    if (!popEl || !trigger) return;
    const r = trigger.getBoundingClientRect();
    const pw = popEl.offsetWidth || 308;
    const ph = popEl.offsetHeight || 160;
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const gap = 8;

    let top = r.top - ph - gap;
    if (top < 12) {
      top = r.bottom + gap;
    }
    if (top + ph > vh - 12) {
      top = Math.max(12, vh - ph - 12);
    }

    let left = r.left + (r.width / 2) - (pw / 2);
    if (left < 12) left = 12;
    if (left + pw > vw - 12) left = Math.max(12, vw - pw - 12);

    popEl.style.top = `${Math.round(top)}px`;
    popEl.style.left = `${Math.round(left)}px`;
  }

  function show(trigger, isPin) {
    const spec = parseSpec(trigger);
    if (!spec) return;
    if (closeTimer) { clearTimeout(closeTimer); closeTimer = null; }
    if (openTimer) { clearTimeout(openTimer); openTimer = null; }

    if (activeTrigger && activeTrigger !== trigger) {
      activeTrigger.classList.remove('is-gtip-open');
    }
    activeTrigger = trigger;
    pinned = !!isPin;
    trigger.classList.add('is-gtip-open');

    const el = ensurePopover();
    el.classList.toggle('is-pinned', pinned);
    el.innerHTML = renderContent(spec);
    const closeBtn = el.querySelector('.bp2-gt-close');
    if (closeBtn) {
      closeBtn.addEventListener('click', (ev) => {
        ev.stopPropagation();
        hide(true);
      });
    }
    el.classList.add('is-visible');
    positionPopover(trigger);
  }

  function hide(force) {
    if (pinned && !force) return;
    if (openTimer) { clearTimeout(openTimer); openTimer = null; }
    if (closeTimer) { clearTimeout(closeTimer); closeTimer = null; }
    pinned = false;
    if (activeTrigger) {
      activeTrigger.classList.remove('is-gtip-open');
      activeTrigger = null;
    }
    if (popEl) {
      popEl.classList.remove('is-visible', 'is-pinned');
    }
  }

  function scheduleClose(ms) {
    if (closeTimer) clearTimeout(closeTimer);
    closeTimer = setTimeout(() => hide(false), ms || 120);
  }

  // Delegated listeners (works automatically for all dynamic re-rendered tables/cards!)
  document.addEventListener('mouseover', (e) => {
    const trigger = e.target.closest && e.target.closest('[data-gtip]');
    if (!trigger) return;
    if (pinned && activeTrigger !== trigger) return;
    if (closeTimer) { clearTimeout(closeTimer); closeTimer = null; }
    if (activeTrigger === trigger && popEl && popEl.classList.contains('is-visible')) return;
    if (openTimer) clearTimeout(openTimer);
    openTimer = setTimeout(() => show(trigger, pinned), 90);
  });

  document.addEventListener('mouseout', (e) => {
    const trigger = e.target.closest && e.target.closest('[data-gtip]');
    if (!trigger) return;
    if (trigger.contains(e.relatedTarget)) return;
    if (openTimer) { clearTimeout(openTimer); openTimer = null; }
    if (!pinned) scheduleClose(130);
  });

  document.addEventListener('click', (e) => {
    const trigger = e.target.closest && e.target.closest('[data-gtip]');
    if (trigger) {
      e.stopPropagation();
      if (pinned && activeTrigger === trigger) {
        hide(true);
      } else {
        show(trigger, true);
      }
      return;
    }
    if (popEl && popEl.contains(e.target)) return;
    if (pinned) hide(true);
  });

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') hide(true);
  });

  window.addEventListener('scroll', () => {
    if (activeTrigger && popEl && popEl.classList.contains('is-visible')) {
      positionPopover(activeTrigger);
    }
  }, { passive: true, capture: true });

  window.addEventListener('resize', () => {
    if (activeTrigger && popEl && popEl.classList.contains('is-visible')) {
      positionPopover(activeTrigger);
    }
  }, { passive: true });

  // Public helpers
  function encode(spec) {
    return esc(JSON.stringify(spec));
  }

  function attr(spec) {
    if (!spec) return '';
    return ` data-gtip="${encode(spec)}" tabindex="0"`;
  }

  function bind(el, spec) {
    if (!el) return;
    if (!spec) {
      el.removeAttribute('data-gtip');
      return;
    }
    el.setAttribute('data-gtip', JSON.stringify(spec));
    if (!el.hasAttribute('tabindex')) el.setAttribute('tabindex', '0');
  }

  window.BP2GrowthTip = {
    attr,
    bind,
    encode,
    fmtRange,
    fmtDateShort,
    hide: () => hide(true),
  };
})();
