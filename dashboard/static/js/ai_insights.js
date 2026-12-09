/**
 * Reusable Jetcommerce Floating AI Insight & Right-Side Free-Text Chat Drawer Controller.
 * - Free-text prompting with sliding-window multi-turn context (last 6 turns)
 * - Live per-message & cumulative session token counter (prompt + output + total)
 * - Midnight WIB (00:00 Asia/Jakarta) daily cache + per-message Regenerate
 * - Flexible rich blocks: narrative text (**bold**), selective highlight graphic cards,
 *   dynamic inline Chart.js visualizations, prioritized mitigations, and brand filters.
 */
(function () {
  'use strict';

  function getCookie(name) {
    let val = null;
    if (document.cookie && document.cookie !== '') {
      const parts = document.cookie.split(';');
      for (let i = 0; i < parts.length; i++) {
        const c = parts[i].trim();
        if (c.substring(0, name.length + 1) === (name + '=')) {
          val = decodeURIComponent(c.substring(name.length + 1));
          break;
        }
      }
    }
    return val;
  }

  function esc(str) {
    return String(str === null || str === undefined ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function fmtRichText(str) {
    return esc(str).replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
  }

  function getLang() {
    if (window.BII18n && window.BII18n.current) return window.BII18n.current;
    try { return localStorage.getItem('jetcommerce-bi-lang') || 'id'; } catch (e) { return 'id'; }
  }

  function fmtChartVal(val, unit) {
    const n = Number(val || 0);
    if (unit === 'pct') return `${n.toFixed(1)}%`;
    if (unit === 'idr') {
      const abs = Math.abs(n);
      const sign = n < 0 ? '-' : '';
      if (abs >= 1e12) return `${sign}Rp ${(abs / 1e12).toFixed(2)}T`;
      if (abs >= 1e9) return `${sign}Rp ${(abs / 1e9).toFixed(2)}B`;
      if (abs >= 1e6) return `${sign}Rp ${(abs / 1e6).toFixed(1)}M`;
      if (abs >= 1e3) return `${sign}Rp ${(abs / 1e3).toFixed(0)}K`;
      return `${sign}Rp ${Math.round(abs).toLocaleString('id-ID')}`;
    }
    if (Math.abs(n) >= 1e6) return `${(n / 1e6).toFixed(1)}M`;
    if (Math.abs(n) >= 1e3) return `${(n / 1e3).toFixed(1)}K`;
    return n.toLocaleString('id-ID');
  }

  window.JCAIInsights = {
    _cfg: null,
    _busy: false,
    _chartSeq: 0,
    _chartInstances: new Map(),
    _history: [],
    _quota: {
      used: 0,
      limit: 15,
      is_unlimited: false,
      is_exhausted: false,
      badge_text: '0/15 calls',
    },

    init(cfg) {
      this._cfg = cfg || {};
      const fab = document.getElementById('btnFloatingAiInsight');
      const drawer = document.getElementById('jcAiDrawer');
      const backdrop = document.getElementById('jcAiDrawerBackdrop');
      const closeBtn = document.getElementById('jcAiCloseBtn');
      const clearBtn = document.getElementById('jcAiClearBtn');
      const scopeChip = document.getElementById('jcAiScopeChip');
      const form = document.getElementById('jcAiComposerForm');
      const input = document.getElementById('jcAiPromptInput');

      if (!fab || !drawer) return;
      if (scopeChip && cfg.scopeLabel) scopeChip.textContent = cfg.scopeLabel;

      const isUnlim = drawer.dataset.quotaUnlimited === 'true';
      const usedInit = parseInt(drawer.dataset.quotaUsed || '0', 10) || 0;
      const limInit = isUnlim ? null : (parseInt(drawer.dataset.quotaLimit || '15', 10) || 15);
      this._quota = {
        used: usedInit,
        limit: limInit,
        is_unlimited: isUnlim,
        is_exhausted: drawer.dataset.quotaExhausted === 'true',
        badge_text: drawer.dataset.quotaBadge || (isUnlim ? `${usedInit}/∞ calls` : `${usedInit}/${limInit} calls`),
      };

      this._renderStarterChips();
      this._renderWelcomeMessage();
      this._syncInputPlaceholder();
      this._updateQuotaUI(this._quota);

      const openDrawer = () => {
        drawer.classList.add('open');
        drawer.setAttribute('aria-hidden', 'false');
        if (backdrop) backdrop.classList.add('open');
        fab.setAttribute('aria-expanded', 'true');
        document.body.classList.add('jc-ai-drawer-open');
        setTimeout(() => input?.focus(), 180);
      };

      const closeDrawer = () => {
        drawer.classList.remove('open');
        drawer.setAttribute('aria-hidden', 'true');
        if (backdrop) backdrop.classList.remove('open');
        fab.setAttribute('aria-expanded', 'false');
        document.body.classList.remove('jc-ai-drawer-open');
      };

      fab.addEventListener('click', openDrawer);
      if (closeBtn) closeBtn.addEventListener('click', closeDrawer);
      if (backdrop) backdrop.addEventListener('click', closeDrawer);

      if (clearBtn) {
        clearBtn.addEventListener('click', () => {
          this._destroyAllCharts();
          this._history = [];
          this._renderWelcomeMessage();
        });
      }

      if (form && input) {
        form.addEventListener('submit', (e) => {
          e.preventDefault();
          const text = (input.value || '').trim();
          if (!text || this._busy) return;
          input.value = '';
          input.style.height = 'auto';
          this.askFreeText(text, false);
        });

        input.addEventListener('keydown', (e) => {
          if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            form.dispatchEvent(new Event('submit', { cancelable: true }));
          }
        });

        input.addEventListener('input', () => {
          input.style.height = 'auto';
          input.style.height = Math.min(110, input.scrollHeight) + 'px';
        });
      }

      document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && drawer.classList.contains('open')) {
          closeDrawer();
        }
      });

      document.addEventListener('bilangchange', () => {
        this._renderStarterChips();
        this._syncInputPlaceholder();
      });

      document.addEventListener('bithemechange', () => {
        this._rethemeCharts();
      });
    },

    _syncInputPlaceholder() {
      const input = document.getElementById('jcAiPromptInput');
      if (!input) return;
      input.placeholder = getLang() === 'en'
        ? 'Ask anything about this dashboard data… (Enter to send)'
        : 'Tanya apa saja tentang data dashboard ini… (Enter untuk kirim)';
    },

    _updateQuotaUI(quotaObj) {
      if (quotaObj && typeof quotaObj === 'object') {
        this._quota = { ...this._quota, ...quotaObj };
      }
      const q = this._quota;
      const el = document.getElementById('jcAiSessionTokens');
      const badge = q.badge_text || (q.is_unlimited ? `${q.used}/∞ calls` : `${q.used}/${q.limit} calls`);
      if (el) el.textContent = badge;

      const banner = document.getElementById('jcAiQuotaBanner');
      const bannerTxt = document.getElementById('jcAiQuotaBannerText');
      const sendBtn = document.getElementById('jcAiSendBtn');
      const input = document.getElementById('jcAiPromptInput');
      const exhausted = !q.is_unlimited && !!q.is_exhausted;

      if (banner) banner.classList.toggle('d-none', !exhausted);
      if (bannerTxt && exhausted) {
        bannerTxt.textContent = getLang() === 'en'
          ? `Daily AI Insight limit reached (${badge}). Resets automatically at 00:00 WIB.`
          : `Jatah AI Insight harian habis (${badge}). Reset otomatis pukul 00:00 WIB.`;
      }
      if (!this._busy) {
        if (sendBtn) sendBtn.disabled = exhausted;
        if (input) input.disabled = exhausted;
      }
      document.querySelectorAll('#jcAiStarterChips .jc-ai-starter-chip').forEach((btn) => {
        btn.disabled = exhausted;
        btn.style.opacity = exhausted ? '0.45' : '';
      });
    },

    _destroyAllCharts() {
      this._chartInstances.forEach(({ instance }) => {
        try { instance.destroy(); } catch (e) {}
      });
      this._chartInstances.clear();
    },

    _rethemeCharts() {
      this._chartInstances.forEach((entry, canvasId) => {
        try { entry.instance.destroy(); } catch (e) {}
        this._mountChart(canvasId, entry.spec);
      });
    },

    _renderStarterChips() {
      const wrap = document.getElementById('jcAiStarterChips');
      if (!wrap) return;
      const lang = getLang();
      const starters = (this._cfg && this._cfg.templates) || [];
      wrap.innerHTML = starters.map(t => {
        const lbl = lang === 'en' ? (t.label_en || t.label) : (t.label_id || t.label);
        return `
          <button type="button" class="jc-ai-starter-chip" data-starter-text="${esc(lbl)}">
            <i class="bi ${esc(t.icon || 'bi-stars')}"></i>
            <span>${esc(lbl)}</span>
          </button>
        `;
      }).join('');

      wrap.querySelectorAll('.jc-ai-starter-chip').forEach(btn => {
        btn.addEventListener('click', () => {
          const text = btn.getAttribute('data-starter-text');
          if (text && !this._busy) this.askFreeText(text, false);
        });
      });
    },

    _renderWelcomeMessage() {
      const stream = document.getElementById('jcAiChatStream');
      if (!stream) return;
      const lang = getLang();
      const greet = lang === 'en'
        ? 'Hi! Ask me **anything** about the active dashboard data — quick facts, anomalies, comparisons, mitigation plans, or request any chart.'
        : 'Halo! Tanya **apa saja** soal data dashboard yang sedang aktif — angka spesifik, anomali, perbandingan, rencana mitigasi, sampai bikin chart.';

      stream.innerHTML = `
        <div class="jc-chat-msg is-ai">
          <div class="jc-chat-avatar"><i class="bi bi-stars"></i></div>
          <div class="jc-chat-bubble is-welcome">
            <p class="jc-chat-para">${fmtRichText(greet)}</p>
          </div>
        </div>
      `;
    },

    markStale() {
      if (this._history.length === 0) return;
      const bar = document.getElementById('jcAiStaleBar');
      if (bar) bar.classList.remove('d-none');
    },

    async _postPrompt(promptText, forceRefresh, historySnapshot) {
      const cfg = this._cfg || {};
      const params = typeof cfg.getParams === 'function' ? (cfg.getParams() || {}) : {};
      const body = {
        ...params,
        prompt: promptText,
        history: historySnapshot || [],
        lang: getLang(),
        force_refresh: !!forceRefresh,
      };

      const res = await fetch(cfg.endpoint, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': getCookie('csrftoken') || '',
          'X-Requested-With': 'XMLHttpRequest',
        },
        credentials: 'same-origin',
        body: JSON.stringify(body),
      });
      const json = await res.json().catch(() => ({}));
      if (!res.ok || json.status !== 'ok') {
        const err = new Error(json.message || `HTTP ${res.status}`);
        if (json.quota) err.quota = json.quota;
        if (json.code) err.code = json.code;
        throw err;
      }
      return json;
    },

    async askFreeText(promptText, forceRefresh) {
      if (this._busy || !promptText) return;
      if (!this._quota.is_unlimited && this._quota.is_exhausted) {
        this._updateQuotaUI(this._quota);
        return;
      }
      this._busy = true;

      const stream = document.getElementById('jcAiChatStream');
      const sendBtn = document.getElementById('jcAiSendBtn');
      const input = document.getElementById('jcAiPromptInput');
      const staleBar = document.getElementById('jcAiStaleBar');
      if (staleBar) staleBar.classList.add('d-none');
      if (sendBtn) sendBtn.disabled = true;
      if (input) input.disabled = true;

      const historySnapshot = this._history.slice(-6);

      if (stream) {
        const userEl = document.createElement('div');
        userEl.className = 'jc-chat-msg is-user';
        userEl.innerHTML = `
          <div class="jc-chat-user-bubble">
            <span>${esc(promptText)}${forceRefresh ? ' (Regenerate)' : ''}</span>
          </div>
        `;
        stream.appendChild(userEl);
      }

      const typingId = `jcAiTyping_${Date.now()}`;
      if (stream) {
        const typingEl = document.createElement('div');
        typingEl.id = typingId;
        typingEl.className = 'jc-chat-msg is-ai';
        typingEl.innerHTML = `
          <div class="jc-chat-avatar"><i class="bi bi-stars"></i></div>
          <div class="jc-chat-bubble is-loading">
            <span class="jc-chat-dots"><i></i><i></i><i></i></span>
            <span class="jc-chat-loading-lbl">${getLang() === 'en' ? 'Analyzing active data…' : 'Menganalisis data aktif…'}</span>
          </div>
        `;
        stream.appendChild(typingEl);
        stream.scrollTop = stream.scrollHeight;
      }

      try {
        const resp = await this._postPrompt(promptText, forceRefresh, historySnapshot);
        const typingNode = document.getElementById(typingId);
        if (typingNode) typingNode.remove();

        // Sync authoritative daily quota from server (cache hits don't deduct calls)
        if (resp.quota) {
          this._updateQuotaUI(resp.quota);
        } else if (!resp.cached) {
          this._quota.used = (this._quota.used || 0) + 1;
          this._quota.badge_text = this._quota.is_unlimited
            ? `${this._quota.used}/∞ calls`
            : `${this._quota.used}/${this._quota.limit} calls`;
          this._quota.is_exhausted = !this._quota.is_unlimited && this._quota.used >= this._quota.limit;
          this._updateQuotaUI(this._quota);
        }

        // Record compact turn in sliding window history for follow-ups
        const d = resp.data || {};
        const modelSummary = `${d.title || ''}: ${d.intro_text || ''}`.slice(0, 500);
        this._history.push({ role: 'user', text: promptText });
        this._history.push({ role: 'model', text: modelSummary });
        if (this._history.length > 8) this._history = this._history.slice(-8);

        this._appendAiResponse(resp, promptText);
      } catch (err) {
        console.error('AI Insight error:', err);
        if (err.quota) this._updateQuotaUI(err.quota);
        const typingNode = document.getElementById(typingId);
        if (typingNode) {
          const isQuotaErr = err.code === 'QUOTA_EXCEEDED' || err.code === 'AI_DISABLED';
          typingNode.innerHTML = `
            <div class="jc-chat-avatar"><i class="bi bi-exclamation-triangle"></i></div>
            <div class="jc-chat-bubble is-error">
              <div>${esc(err.message || 'Gagal memuat AI Insight.')}</div>
              ${isQuotaErr ? '' : `<button type="button" class="jc-chat-retry-btn"><i class="bi bi-arrow-clockwise"></i> Retry</button>`}
            </div>
          `;
          typingNode.querySelector('.jc-chat-retry-btn')?.addEventListener('click', () => {
            this.askFreeText(promptText, forceRefresh);
          });
        }
      } finally {
        this._busy = false;
        const exhausted = !this._quota.is_unlimited && !!this._quota.is_exhausted;
        if (sendBtn) sendBtn.disabled = exhausted;
        if (input) {
          input.disabled = exhausted;
          if (!exhausted) input.focus();
        }
      }
    },

    _appendAiResponse(resp, originalPrompt) {
      const stream = document.getElementById('jcAiChatStream');
      if (!stream) return;
      const d = resp.data || {};
      const titleText = (d.title || '').trim();
      const rawHealth = (d.health_status || '').trim();
      const healthRaw = (rawHealth && rawHealth.toLowerCase() !== 'none') ? rawHealth : '';
      const hs = healthRaw.toLowerCase();
      const introText = (d.intro_text || '').trim();
      const footNote = resp.cached ? 'Cached · exp 00:00 WIB' : '';

      const toneMap = { primary: '', alert: 'tone-alert', warm: 'tone-warm', deep: 'tone-deep' };
      const highlights = (d.highlights || []).slice(0, 2);
      const highlightsHtml = highlights.length ? `
        <div class="jc-chat-highlights">
          ${highlights.map((h, i) => `
            <article class="jc-gcard jc-chat-gcard ${toneMap[h.tone] || ''}">
              <div class="jc-gcard-hero">
                <svg class="jc-gcard-wave" viewBox="0 0 320 140" preserveAspectRatio="none" aria-hidden="true">
                  <path d="M-20,${90 - i * 12} C70,${28 + i * 10} 165,${115 - i * 10} 340,${22 + i * 12}" fill="none" stroke="#FFFFFF" stroke-width="1.4"/>
                </svg>
                <span class="jc-gcard-badge">${esc(h.badge)}</span>
                <div class="jc-gcard-val mono">${esc(h.metric)}</div>
                <div class="jc-gcard-sub">${esc(h.label)}</div>
                <div class="jc-gcard-slash" aria-hidden="true">
                  <svg viewBox="0 0 400 24" preserveAspectRatio="none">
                    <polygon class="jc-gcard-slash-ribbon" points="0,12 400,2 400,10 0,22"></polygon>
                    <polygon class="jc-gcard-slash-surface" points="0,22 400,10 400,24 0,24"></polygon>
                  </svg>
                </div>
              </div>
              <div class="jc-gcard-body">
                <p class="jc-gcard-desc">${fmtRichText(h.note)}</p>
                ${(h.focus_brand && typeof this._cfg?.onFocusBrand === 'function') ? `
                  <div class="jc-gcard-foot align-end">
                    <button type="button" class="jc-gcard-cta" data-ai-focus-brand="${esc(h.focus_brand)}">
                      <span>Filter ${esc(h.focus_brand)}</span> <i class="bi bi-arrow-right"></i>
                    </button>
                  </div>` : ''}
              </div>
            </article>
          `).join('')}
        </div>` : '';

      const chartTypeLabels = {
        bar: 'Bar',
        horizontalBar: 'Horizontal Bar',
        stackedBar: 'Stacked Bar',
        line: 'Line',
        area: 'Area',
        doughnut: 'Doughnut',
        pie: 'Pie',
        polarArea: 'Polar Area',
        radar: 'Radar',
      };
      let chartCanvasId = null;
      let chartHtml = '';
      if (d.chart && Array.isArray(d.chart.labels) && d.chart.labels.length >= 2) {
        this._chartSeq += 1;
        chartCanvasId = `jcAiChart_${this._chartSeq}`;
        const rawType = d.chart.type || 'bar';
        const isRadial = ['doughnut', 'pie', 'polarArea', 'radar'].includes(rawType);
        const typeLabel = (rawType === 'bar' && Array.isArray(d.chart.series) && d.chart.series.length > 1)
          ? 'Grouped Bar'
          : (chartTypeLabels[rawType] || rawType);
        chartHtml = `
          <div class="jc-chat-chart-card">
            <div class="jc-chat-chart-head">
              <div class="jc-chat-chart-title-wrap">
                <strong>${esc(d.chart.title)}</strong>
                ${d.chart.subtitle ? `<span>${esc(d.chart.subtitle)}</span>` : ''}
              </div>
              <span class="jc-chat-chart-type-pill">${esc(typeLabel)}</span>
            </div>
            <div class="jc-chat-chart-wrap${isRadial ? ' is-radial' : ''}">
              <canvas id="${chartCanvasId}"></canvas>
            </div>
          </div>
        `;
      }

      const sectionsHtml = (d.analysis_sections || []).map(sec => {
        const bullets = (sec.bullets || []).length
          ? `<ul class="jc-chat-bullets">${sec.bullets.map(b => `<li>${fmtRichText(b)}</li>`).join('')}</ul>`
          : '';
        return `
          <div class="jc-chat-sec">
            <div class="jc-chat-sec-head">${esc(sec.heading)}</div>
            <p class="jc-chat-para">${fmtRichText(sec.body)}</p>
            ${bullets}
          </div>
        `;
      }).join('');

      const mits = d.mitigations || [];
      const mitsHtml = mits.length ? `
        <div class="jc-chat-mit-block">
          <div class="jc-chat-sec-head">${getLang() === 'en' ? 'Prioritized Mitigation & Actions' : 'Rencana Mitigasi & Aksi Prioritas'}</div>
          <div class="jc-ai-plan-list">
            ${mits.map(m => `
              <div class="jc-ai-plan-row">
                <span class="jc-ai-prio is-${esc((m.priority || 'p2').toLowerCase())} mono">${esc(m.priority)}</span>
                <div class="jc-ai-plan-main">
                  <div class="jc-ai-plan-top">
                    <strong>${fmtRichText(m.action)}</strong>
                    <span class="jc-ai-owner-pill">${esc(m.owner)}</span>
                  </div>
                  <div class="jc-ai-plan-impact">${fmtRichText(m.impact)}</div>
                </div>
              </div>
            `).join('')}
          </div>
        </div>` : '';

      const focusBrands = (d.focus_brands || []).filter(b => b && typeof this._cfg?.onFocusBrand === 'function');
      const brandsHtml = focusBrands.length ? `
        <div class="jc-ai-focus-bar">
          <span class="jc-ai-focus-lbl">${getLang() === 'en' ? 'Quick Filter:' : 'Filter Cepat:'}</span>
          ${focusBrands.map(b => `
            <button type="button" class="jc-gcard-cta" data-ai-focus-brand="${esc(b)}">
              <span>${esc(b)}</span> <i class="bi bi-arrow-right"></i>
            </button>
          `).join('')}
        </div>` : '';

      const headerHtml = (titleText || healthRaw) ? `
        <div class="jc-chat-meta-top">
          ${titleText ? `<span class="jc-chat-msg-title">${esc(titleText)}</span>` : '<span></span>'}
          ${healthRaw ? `<span class="jc-chat-status is-${esc(hs)}">${esc(healthRaw)}</span>` : ''}
        </div>` : '';

      const introHtml = introText ? `<p class="jc-chat-para is-lead">${fmtRichText(introText)}</p>` : '';

      const msgEl = document.createElement('div');
      msgEl.className = 'jc-chat-msg is-ai';
      msgEl.innerHTML = `
        <div class="jc-chat-avatar"><i class="bi bi-stars"></i></div>
        <div class="jc-chat-bubble">
          ${headerHtml}
          ${introHtml}
          ${highlightsHtml}
          ${chartHtml}
          ${sectionsHtml}
          ${mitsHtml}
          ${brandsHtml}
          <div class="jc-chat-msg-foot">
            <span class="jc-chat-meta-note mono">${esc(footNote)}</span>
            <button type="button" class="jc-chat-regen-link">
              <i class="bi bi-arrow-clockwise"></i> <span>Regenerate</span>
            </button>
          </div>
        </div>
      `;

      stream.appendChild(msgEl);

      if (chartCanvasId && d.chart) {
        this._mountChart(chartCanvasId, d.chart);
      }

      msgEl.querySelectorAll('[data-ai-focus-brand]').forEach(btn => {
        btn.addEventListener('click', () => {
          const b = btn.getAttribute('data-ai-focus-brand');
          if (b && typeof this._cfg?.onFocusBrand === 'function') {
            this._cfg.onFocusBrand(b);
          }
        });
      });
      msgEl.querySelector('.jc-chat-regen-link')?.addEventListener('click', () => {
        this.askFreeText(originalPrompt, true);
      });

      stream.scrollTop = stream.scrollHeight;
    },

    _mountChart(canvasId, spec) {
      const canvas = document.getElementById(canvasId);
      if (!canvas || typeof window.Chart === 'undefined') return;

      const ctx2d = canvas.getContext('2d');
      const dark = document.documentElement.getAttribute('data-theme') === 'dark';
      const orangePalette = dark
        ? ['#FF7A1A', '#EA580C', '#FDBA74', '#C2410C', '#FED7AA', '#9A3412', '#FB923C']
        : ['#FF6B00', '#C2410C', '#FB923C', '#9A3412', '#FDBA74', '#EA580C', '#FED7AA'];
      const multiPalette = dark
        ? ['#FF7A1A', '#38BDF8', '#34D399', '#A78BFA', '#FBBF24', '#F87171', '#2DD4BF']
        : ['#FF6B00', '#2563EB', '#059669', '#7C3AED', '#D97706', '#DC2626', '#0891B2'];
      const hexToRgba = (hex, a) => {
        const h = hex.replace('#', '');
        const r = parseInt(h.slice(0, 2), 16);
        const g = parseInt(h.slice(2, 4), 16);
        const b = parseInt(h.slice(4, 6), 16);
        return `rgba(${r}, ${g}, ${b}, ${a})`;
      };

      const textMuted = dark ? '#A1A1AA' : '#71717A';
      const gridColor = dark ? 'rgba(255,255,255,0.07)' : 'rgba(9,9,11,0.07)';
      const surfaceBg = dark ? '#111113' : '#FFFFFF';
      const tooltipBg = dark ? '#18181B' : '#FFFFFF';
      const tooltipBorder = dark ? '#27272A' : '#E8EAEE';
      const tooltipText = dark ? '#FAFAFA' : '#09090B';

      const rawType = spec.type || 'bar';
      const isHoriz = rawType === 'horizontalBar';
      const isStacked = rawType === 'stackedBar';
      const isArea = rawType === 'area';
      const isLine = rawType === 'line' || isArea;
      const isPieLike = rawType === 'doughnut' || rawType === 'pie';
      const isPolar = rawType === 'polarArea';
      const isRadar = rawType === 'radar';
      const isCircular = isPieLike || isPolar;
      const chartType = (isHoriz || isStacked) ? 'bar' : (isArea ? 'line' : rawType);
      const unit = spec.unit || 'count';

      const seriesList = (Array.isArray(spec.series) && spec.series.length > 0)
        ? spec.series
        : [{ label: spec.title || 'Value', values: spec.values || [] }];
      const isMulti = seriesList.length > 1;

      const datasets = seriesList.map((s, sIdx) => {
        const baseColor = multiPalette[sIdx % multiPalette.length];
        if (isPieLike) {
          return {
            label: s.label,
            data: s.values,
            backgroundColor: spec.labels.map((_, i) => multiPalette[i % multiPalette.length]),
            borderColor: surfaceBg,
            borderWidth: 2,
            hoverOffset: 6,
          };
        }
        if (isPolar) {
          return {
            label: s.label,
            data: s.values,
            backgroundColor: spec.labels.map((_, i) => hexToRgba(multiPalette[i % multiPalette.length], dark ? 0.72 : 0.78)),
            borderColor: surfaceBg,
            borderWidth: 2,
          };
        }
        if (isRadar) {
          return {
            label: s.label,
            data: s.values,
            backgroundColor: hexToRgba(baseColor, dark ? 0.22 : 0.18),
            borderColor: baseColor,
            pointBackgroundColor: baseColor,
            pointBorderColor: surfaceBg,
            pointRadius: 3,
            borderWidth: 2,
          };
        }
        if (isLine) {
          let bg = hexToRgba(baseColor, 0.16);
          if (isArea && ctx2d) {
            const grad = ctx2d.createLinearGradient(0, 0, 0, 185);
            grad.addColorStop(0, hexToRgba(baseColor, dark ? 0.36 : 0.32));
            grad.addColorStop(1, hexToRgba(baseColor, 0.02));
            bg = grad;
          }
          return {
            label: s.label,
            data: s.values,
            backgroundColor: bg,
            borderColor: baseColor,
            borderWidth: 2.2,
            pointRadius: 3,
            pointHoverRadius: 5,
            pointBackgroundColor: baseColor,
            pointBorderColor: surfaceBg,
            pointBorderWidth: 1.5,
            fill: isArea,
            tension: 0.36,
          };
        }
        // Bar / HorizontalBar / StackedBar
        return {
          label: s.label,
          data: s.values,
          backgroundColor: (isMulti || isStacked)
            ? baseColor
            : spec.labels.map((_, i) => orangePalette[i % orangePalette.length]),
          borderWidth: 0,
          borderRadius: isStacked ? 4 : 6,
          maxBarThickness: isMulti ? 20 : 28,
        };
      });

      const showLegend = isCircular || isMulti || isRadar;
      let scales = {};
      if (isPolar || isRadar) {
        scales = {
          r: {
            angleLines: { color: gridColor },
            grid: { color: gridColor },
            pointLabels: {
              color: textMuted,
              font: { size: 10, family: 'Plus Jakarta Sans', weight: '600' },
            },
            ticks: {
              color: textMuted,
              backdropColor: 'transparent',
              font: { size: 9, family: 'JetBrains Mono' },
              maxTicksLimit: 4,
              callback: (v) => fmtChartVal(v, unit),
            },
          },
        };
      } else if (!isPieLike) {
        scales = {
          x: {
            stacked: isStacked,
            grid: { display: isHoriz, color: gridColor },
            border: { display: false },
            ticks: {
              color: textMuted,
              font: { size: 10, family: isHoriz ? 'JetBrains Mono' : 'Plus Jakarta Sans' },
              callback: isHoriz ? (v) => fmtChartVal(v, unit) : undefined,
            },
          },
          y: {
            stacked: isStacked,
            grid: { display: !isHoriz, color: gridColor },
            border: { display: false },
            ticks: {
              color: textMuted,
              font: { size: 10, family: isHoriz ? 'Plus Jakarta Sans' : 'JetBrains Mono' },
              callback: !isHoriz ? (v) => fmtChartVal(v, unit) : undefined,
            },
          },
        };
      }

      const instance = new window.Chart(ctx2d, {
        type: chartType,
        data: { labels: spec.labels, datasets },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          indexAxis: isHoriz ? 'y' : 'x',
          cutout: rawType === 'doughnut' ? '62%' : (rawType === 'pie' ? '0%' : undefined),
          plugins: {
            legend: {
              display: showLegend,
              position: isCircular ? 'right' : 'bottom',
              labels: {
                color: textMuted,
                boxWidth: 10,
                boxHeight: 10,
                padding: 10,
                usePointStyle: isLine || isCircular,
                font: { size: 10.5, family: 'Plus Jakarta Sans', weight: '600' },
              },
            },
            tooltip: {
              backgroundColor: tooltipBg,
              borderColor: tooltipBorder,
              borderWidth: 1,
              titleColor: tooltipText,
              bodyColor: tooltipText,
              padding: 9,
              callbacks: {
                label: (ctx) => {
                  const val = typeof ctx.raw === 'number' ? ctx.raw : (ctx.parsed?.r ?? ctx.parsed?.y ?? ctx.parsed?.x ?? ctx.raw);
                  const prefix = isMulti ? `${ctx.dataset.label}: ` : '';
                  if (isPieLike && unit !== 'pct') {
                    const total = (ctx.dataset.data || []).reduce((a, b) => a + (Number(b) || 0), 0);
                    const pct = total > 0 ? ` (${((Number(val) / total) * 100).toFixed(1)}%)` : '';
                    return ` ${prefix}${fmtChartVal(val, unit)}${pct}`;
                  }
                  return ` ${prefix}${fmtChartVal(val, unit)}`;
                },
              },
            },
          },
          scales,
        },
      });

      this._chartInstances.set(canvasId, { instance, spec });
    },
  };
  window.JCAiInsights = window.JCAIInsights;
})();
