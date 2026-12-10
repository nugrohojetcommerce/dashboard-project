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

  function buildRichWordTokens(str) {
    const tokens = [];
    const src = String(str || '');
    const re = /\*\*(.+?)\*\*/g;
    let lastIdx = 0;
    let match;
    const pushSegment = (seg, bold) => {
      const parts = seg.match(/\S+\s*/g) || [];
      parts.forEach((p) => tokens.push({ text: p, bold }));
    };
    while ((match = re.exec(src)) !== null) {
      if (match.index > lastIdx) pushSegment(src.slice(lastIdx, match.index), false);
      pushSegment(match[1], true);
      lastIdx = re.lastIndex;
    }
    if (lastIdx < src.length) pushSegment(src.slice(lastIdx), false);
    return tokens;
  }

  function renderRichTokensHtml(tokens, count) {
    let html = '';
    let inBold = false;
    const n = Math.min(count, tokens.length);
    for (let i = 0; i < n; i++) {
      const t = tokens[i];
      if (t.bold && !inBold) { html += '<strong>'; inBold = true; }
      else if (!t.bold && inBold) { html += '</strong>'; inBold = false; }
      html += esc(t.text);
    }
    if (inBold) html += '</strong>';
    return html;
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

  const CHAT_STORAGE_KEY = 'jc_ai_chat_session_v1';
  const MAX_STORED_TURNS = 20;

  window.JCAIInsights = {
    _cfg: null,
    _busy: false,
    _chartSeq: 0,
    _chartInstances: new Map(),
    _history: [],
    _turns: [],
    _sessionToken: '',
    _activeStream: null,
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

      this._sessionToken = (drawer.dataset.sessionToken || '').trim();
      this._turns = [];
      this._history = [];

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
      this._restoreSessionChat();
      this._syncInputPlaceholder();
      this._updateQuotaUI(this._quota);

      const openDrawer = () => {
        drawer.classList.add('open');
        drawer.setAttribute('aria-hidden', 'false');
        if (backdrop) backdrop.classList.add('open');
        fab.setAttribute('aria-expanded', 'true');
        document.body.classList.add('jc-ai-drawer-open');
        setTimeout(() => {
          this._chartInstances.forEach(({ instance }) => {
            try { instance.resize(); } catch (e) {}
          });
          const stream = document.getElementById('jcAiChatStream');
          if (stream && this._turns.length > 0) stream.scrollTop = stream.scrollHeight;
          input?.focus();
        }, 180);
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
          if (this._activeStream) {
            this._activeStream.cancelled = true;
            this._activeStream = null;
          }
          this._destroyAllCharts();
          this._history = [];
          this._turns = [];
          this._clearSessionChatStorage();
          this._updateFabBadge();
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

    _updateFabBadge() {
      const badgeEl = document.getElementById('jcAiFabCount');
      if (!badgeEl) return;
      const count = this._turns.length;
      if (count > 0) {
        badgeEl.textContent = String(count);
        badgeEl.classList.remove('d-none');
      } else {
        badgeEl.textContent = '';
        badgeEl.classList.add('d-none');
      }
    },

    _saveSessionChat() {
      if (!this._sessionToken) return;
      try {
        const payload = {
          token: this._sessionToken,
          history: this._history.slice(-8),
          turns: this._turns.slice(-MAX_STORED_TURNS),
          updatedAt: Date.now(),
        };
        localStorage.setItem(CHAT_STORAGE_KEY, JSON.stringify(payload));
      } catch (e) {
        // If quota exceeded, trim older turns and retry once
        try {
          const compact = {
            token: this._sessionToken,
            history: this._history.slice(-6),
            turns: this._turns.slice(-8),
            updatedAt: Date.now(),
          };
          localStorage.setItem(CHAT_STORAGE_KEY, JSON.stringify(compact));
        } catch (err) {}
      }
    },

    _clearSessionChatStorage() {
      try { localStorage.removeItem(CHAT_STORAGE_KEY); } catch (e) {}
    },

    _appendUserBubble(promptText, forceRefresh, originScopeLabel) {
      const stream = document.getElementById('jcAiChatStream');
      if (!stream) return;
      const currentScope = (this._cfg && this._cfg.scopeLabel) || '';
      const showScope = originScopeLabel && currentScope && originScopeLabel !== currentScope;
      const userEl = document.createElement('div');
      userEl.className = 'jc-chat-msg is-user';
      userEl.innerHTML = `
        <div class="jc-chat-user-bubble">
          ${showScope ? `<span class="jc-chat-user-scope">${esc(originScopeLabel)}</span>` : ''}
          <span>${esc(promptText)}${forceRefresh ? ' (Regenerate)' : ''}</span>
        </div>
      `;
      stream.appendChild(userEl);
    },

    _restoreSessionChat() {
      if (!this._sessionToken) return;
      let stored = null;
      try {
        const raw = localStorage.getItem(CHAT_STORAGE_KEY);
        if (!raw) return;
        stored = JSON.parse(raw);
      } catch (e) {
        this._clearSessionChatStorage();
        return;
      }

      // Different login session (logout -> login or different user): immediately wipe old chat!
      if (!stored || stored.token !== this._sessionToken) {
        this._clearSessionChatStorage();
        this._updateFabBadge();
        return;
      }

      const turns = Array.isArray(stored.turns) ? stored.turns.slice(-MAX_STORED_TURNS) : [];
      if (!turns.length) {
        this._updateFabBadge();
        return;
      }

      this._history = Array.isArray(stored.history) ? stored.history.slice(-8) : [];
      this._turns = turns;

      turns.forEach((turn) => {
        if (!turn || !turn.prompt || !turn.resp) return;
        this._appendUserBubble(turn.prompt, !!turn.forceRefresh, turn.scopeLabel || '');
        this._appendAiResponse(turn.resp, turn.prompt, { instant: true });
      });

      this._updateFabBadge();
      const stream = document.getElementById('jcAiChatStream');
      if (stream) stream.scrollTop = stream.scrollHeight;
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
        ? 'Hi! Ask me **anything** — active page metrics, historical months, or cross-module insights across **Sales, Livestream, Short Video, Double Date, Targets, and Catalog**.'
        : 'Halo! Tanya **apa saja** — data halaman ini, histori bulan/tanggal lalu, sampai analisis lintas modul (**Sales, Livestream, Short Video, Double Date, Target, & Katalog**).';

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
      if (this._activeStream) {
        this._activeStream.skip = true;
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
      const activeScope = (this._cfg && this._cfg.scopeLabel) || '';
      this._appendUserBubble(promptText, forceRefresh, activeScope);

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

        // Persist full turn for current Django login session (survives page navigation, resets on logout/login)
        this._turns.push({
          prompt: promptText,
          forceRefresh: !!forceRefresh,
          scopeLabel: activeScope,
          resp: {
            data: resp.data || {},
            cached: !!resp.cached,
            tools_used: Array.isArray(resp.tools_used) ? resp.tools_used : [],
          },
        });
        if (this._turns.length > MAX_STORED_TURNS) {
          this._turns = this._turns.slice(-MAX_STORED_TURNS);
        }
        this._saveSessionChat();
        this._updateFabBadge();

        await this._appendAiResponse(resp, promptText, { instant: false });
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

    async _appendAiResponse(resp, originalPrompt, opts = {}) {
      const stream = document.getElementById('jcAiChatStream');
      if (!stream) return;
      const isInstant = !!(opts && opts.instant);
      const d = resp.data || {};
      const titleText = (d.title || '').trim();
      const rawHealth = (d.health_status || '').trim();
      const healthRaw = (rawHealth && rawHealth.toLowerCase() !== 'none') ? rawHealth : '';
      const hs = healthRaw.toLowerCase();
      const introText = (d.intro_text || '').trim();
      const footNote = resp.cached ? 'Cached · exp 00:00 WIB' : '';

      const reducedMotion = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
      const ctrl = { cancelled: false, skip: isInstant || reducedMotion };
      if (!isInstant) this._activeStream = ctrl;

      const sleep = (ms) => (ctrl.skip || ctrl.cancelled)
        ? Promise.resolve()
        : new Promise((resolve) => setTimeout(resolve, ms));

      const scrollIfNear = () => {
        const dist = stream.scrollHeight - stream.scrollTop - stream.clientHeight;
        if (dist < 160) stream.scrollTop = stream.scrollHeight;
      };

      const streamRichInto = async (el, rawText, wordsPerTick = 1, tickMs = 46) => {
        const tokens = buildRichWordTokens(rawText);
        if (!tokens.length || ctrl.skip) {
          el.innerHTML = fmtRichText(rawText);
          scrollIfNear();
          return;
        }
        const caret = '<span class="jc-stream-caret" aria-hidden="true"></span>';
        for (let i = wordsPerTick; i <= tokens.length; i += wordsPerTick) {
          if (ctrl.cancelled) return;
          if (ctrl.skip) break;
          el.innerHTML = renderRichTokensHtml(tokens, i) + caret;
          scrollIfNear();
          const lastWord = (tokens[Math.min(i, tokens.length) - 1]?.text || '').trim();
          const extraPause = /[.!?:]$/.test(lastWord) ? 75 : 0;
          await sleep(tickMs + extraPause);
        }
        if (!ctrl.cancelled) {
          el.innerHTML = fmtRichText(rawText);
          scrollIfNear();
        }
      };

      const msgEl = document.createElement('div');
      msgEl.className = 'jc-chat-msg is-ai';
      msgEl.innerHTML = `
        <div class="jc-chat-avatar"><i class="bi bi-stars"></i></div>
        <div class="jc-chat-bubble">
          <div class="jc-chat-stream-body" style="display:flex; flex-direction:column; gap:10px;"></div>
          <div class="jc-chat-msg-foot">
            <span class="jc-chat-meta-note mono">${getLang() === 'en' ? 'Writing…' : 'Menulis…'}</span>
            <button type="button" class="jc-chat-regen-link jc-chat-skip-link">
              <i class="bi bi-fast-forward"></i> <span>${getLang() === 'en' ? 'Skip' : 'Selesai cepat'}</span>
            </button>
          </div>
        </div>
      `;
      stream.appendChild(msgEl);
      stream.scrollTop = stream.scrollHeight;

      const bodyWrap = msgEl.querySelector('.jc-chat-stream-body');
      const footEl = msgEl.querySelector('.jc-chat-msg-foot');
      footEl?.querySelector('.jc-chat-skip-link')?.addEventListener('click', () => {
        ctrl.skip = true;
      });

      const bindBrandClicks = (root) => {
        root.querySelectorAll('[data-ai-focus-brand]').forEach(btn => {
          btn.addEventListener('click', () => {
            const b = btn.getAttribute('data-ai-focus-brand');
            if (b && typeof this._cfg?.onFocusBrand === 'function') {
              this._cfg.onFocusBrand(b);
            }
          });
        });
      };

      // 0. Cross-Page / Historical Tool Source Pills (if agent fetched extra modules)
      const toolsUsed = Array.isArray(resp.tools_used) ? resp.tools_used.filter(Boolean) : [];
      if (!ctrl.cancelled && toolsUsed.length) {
        const strip = document.createElement('div');
        strip.className = 'jc-ai-tools-strip jc-stream-in';
        const lbl = getLang() === 'en' ? 'Cross-page data:' : 'Sumber data tambahan:';
        strip.innerHTML = `
          <span class="jc-ai-tools-lbl"><i class="bi bi-database-check"></i> ${esc(lbl)}</span>
          ${toolsUsed.map(t => `<span class="jc-ai-tool-pill">${esc(t)}</span>`).join('')}
        `;
        bodyWrap.appendChild(strip);
        scrollIfNear();
        await sleep(160);
      }

      // 1. Header (Title + Health Status)
      if (!ctrl.cancelled && (titleText || healthRaw)) {
        const head = document.createElement('div');
        head.className = 'jc-chat-meta-top jc-stream-in';
        head.innerHTML = `
          ${titleText ? `<span class="jc-chat-msg-title">${esc(titleText)}</span>` : '<span></span>'}
          ${healthRaw ? `<span class="jc-chat-status is-${esc(hs)}">${esc(healthRaw)}</span>` : ''}
        `;
        bodyWrap.appendChild(head);
        scrollIfNear();
        await sleep(180);
      }

      // 2. Intro Text (streamed word-by-word)
      if (!ctrl.cancelled && introText) {
        const p = document.createElement('p');
        p.className = 'jc-chat-para is-lead';
        bodyWrap.appendChild(p);
        await streamRichInto(p, introText, 1, 46);
        await sleep(200);
      }

      // 3. Highlights (staggered graphic cards)
      const toneMap = { primary: '', alert: 'tone-alert', warm: 'tone-warm', deep: 'tone-deep' };
      const highlights = (d.highlights || []).slice(0, 2);
      if (!ctrl.cancelled && highlights.length) {
        const hlGrid = document.createElement('div');
        hlGrid.className = 'jc-chat-highlights';
        bodyWrap.appendChild(hlGrid);
        for (let i = 0; i < highlights.length; i++) {
          if (ctrl.cancelled) break;
          const h = highlights[i];
          const card = document.createElement('article');
          card.className = `jc-gcard jc-chat-gcard jc-stream-in ${toneMap[h.tone] || ''}`;
          card.innerHTML = `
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
          `;
          hlGrid.appendChild(card);
          bindBrandClicks(card);
          scrollIfNear();
          await sleep(260);
        }
      }

      // 4. Inline Chart (mounts right in sequence so Chart.js animates organically)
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
      if (!ctrl.cancelled && d.chart && Array.isArray(d.chart.labels) && d.chart.labels.length >= 2) {
        this._chartSeq += 1;
        const chartCanvasId = `jcAiChart_${this._chartSeq}`;
        const rawType = d.chart.type || 'bar';
        const isRadial = ['doughnut', 'pie', 'polarArea', 'radar'].includes(rawType);
        const typeLabel = (rawType === 'bar' && Array.isArray(d.chart.series) && d.chart.series.length > 1)
          ? 'Grouped Bar'
          : (chartTypeLabels[rawType] || rawType);
        const chartCard = document.createElement('div');
        chartCard.className = 'jc-chat-chart-card jc-stream-in';
        chartCard.innerHTML = `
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
        `;
        bodyWrap.appendChild(chartCard);
        this._mountChart(chartCanvasId, d.chart);
        scrollIfNear();
        await sleep(380);
      }

      // 5. Analysis Sections (heading -> streamed body -> streamed bullets)
      const sections = d.analysis_sections || [];
      for (const sec of sections) {
        if (ctrl.cancelled) break;
        const secEl = document.createElement('div');
        secEl.className = 'jc-chat-sec';
        bodyWrap.appendChild(secEl);

        if (sec.heading) {
          const sh = document.createElement('div');
          sh.className = 'jc-chat-sec-head jc-stream-in';
          sh.textContent = sec.heading;
          secEl.appendChild(sh);
          scrollIfNear();
          await sleep(150);
        }
        if (sec.body) {
          const sp = document.createElement('p');
          sp.className = 'jc-chat-para';
          secEl.appendChild(sp);
          await streamRichInto(sp, sec.body, 1, 42);
        }
        const bullets = sec.bullets || [];
        if (bullets.length && !ctrl.cancelled) {
          const ul = document.createElement('ul');
          ul.className = 'jc-chat-bullets';
          secEl.appendChild(ul);
          for (const b of bullets) {
            if (ctrl.cancelled) break;
            const li = document.createElement('li');
            ul.appendChild(li);
            await streamRichInto(li, b, 1, 40);
            await sleep(90);
          }
        }
        await sleep(140);
      }

      // 6. Mitigations (staggered P1/P2/P3 rows)
      const mits = d.mitigations || [];
      if (!ctrl.cancelled && mits.length) {
        const mitBlock = document.createElement('div');
        mitBlock.className = 'jc-chat-mit-block';
        mitBlock.innerHTML = `
          <div class="jc-chat-sec-head jc-stream-in">${getLang() === 'en' ? 'Prioritized Mitigation & Actions' : 'Rencana Mitigasi & Aksi Prioritas'}</div>
          <div class="jc-ai-plan-list"></div>
        `;
        bodyWrap.appendChild(mitBlock);
        const listEl = mitBlock.querySelector('.jc-ai-plan-list');
        scrollIfNear();
        await sleep(160);

        for (const m of mits) {
          if (ctrl.cancelled) break;
          const row = document.createElement('div');
          row.className = 'jc-ai-plan-row jc-stream-in';
          row.innerHTML = `
            <span class="jc-ai-prio is-${esc((m.priority || 'p2').toLowerCase())} mono">${esc(m.priority)}</span>
            <div class="jc-ai-plan-main">
              <div class="jc-ai-plan-top">
                <strong>${fmtRichText(m.action)}</strong>
                <span class="jc-ai-owner-pill">${esc(m.owner)}</span>
              </div>
              <div class="jc-ai-plan-impact">${fmtRichText(m.impact)}</div>
            </div>
          `;
          listEl.appendChild(row);
          scrollIfNear();
          await sleep(240);
        }
      }

      // 7. Cross-Page Quick Actions (deep-links to any page with pre-applied filters) & In-Page Brand Filters
      const quickActions = Array.isArray(d.quick_actions) ? d.quick_actions.filter(a => a && a.url) : [];
      const coveredBrands = new Set(quickActions.map(a => (a.in_page_brand || '').toLowerCase()).filter(Boolean));
      const focusBrands = (d.focus_brands || []).filter(
        b => b && typeof this._cfg?.onFocusBrand === 'function' && !coveredBrands.has(String(b).toLowerCase())
      );

      if (!ctrl.cancelled && (quickActions.length || focusBrands.length)) {
        const bar = document.createElement('div');
        bar.className = 'jc-ai-actions-bar jc-stream-in';
        const lbl = quickActions.length
          ? (getLang() === 'en' ? 'Quick Actions:' : 'Aksi Cepat:')
          : (getLang() === 'en' ? 'Quick Filter:' : 'Filter Cepat:');

        const actionsHtml = quickActions.map((a) => {
          if (a.is_same_page && a.in_page_brand && typeof this._cfg?.onFocusBrand === 'function') {
            return `
              <button type="button" class="jc-ai-action-pill is-inpage" data-ai-focus-brand="${esc(a.in_page_brand)}" title="Filter di halaman ini">
                <i class="bi ${esc(a.icon || 'bi-funnel')}"></i>
                <span>${esc(a.label)}</span>
                <i class="bi bi-arrow-right jc-ai-action-arrow"></i>
              </button>
            `;
          }
          return `
            <a href="${esc(a.url)}" class="jc-ai-action-pill" title="Buka ${esc(a.page_name || 'halaman')} dengan filter ini">
              <i class="bi ${esc(a.icon || 'bi-box-arrow-up-right')}"></i>
              <span>${esc(a.label)}</span>
              <i class="bi bi-arrow-up-right jc-ai-action-arrow"></i>
            </a>
          `;
        }).join('');

        const brandsHtml = focusBrands.map((b) => `
          <button type="button" class="jc-gcard-cta" data-ai-focus-brand="${esc(b)}">
            <span>${esc(b)}</span> <i class="bi bi-arrow-right"></i>
          </button>
        `).join('');

        bar.innerHTML = `<span class="jc-ai-focus-lbl">${esc(lbl)}</span>${actionsHtml}${brandsHtml}`;
        bodyWrap.appendChild(bar);
        bindBrandClicks(bar);
        scrollIfNear();
      }

      // 8. Final Footer (Cached label + Regenerate)
      if (!ctrl.cancelled && footEl) {
        footEl.innerHTML = `
          <span class="jc-chat-meta-note mono">${esc(footNote)}</span>
          <button type="button" class="jc-chat-regen-link">
            <i class="bi bi-arrow-clockwise"></i> <span>Regenerate</span>
          </button>
        `;
        footEl.querySelector('.jc-chat-regen-link')?.addEventListener('click', () => {
          this.askFreeText(originalPrompt, true);
        });
        scrollIfNear();
      }

      if (this._activeStream === ctrl) {
        this._activeStream = null;
      }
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
