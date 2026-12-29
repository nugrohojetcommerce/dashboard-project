(function (window) {
  'use strict';

  let searchHits = [];
  let currentHitIdx = -1;
  let pdfScope = 'all'; // 'all' | 'custom'
  let lastTriggerBeforeModal = null;

  function getLang() {
    if (window.BII18n && window.BII18n.current) return window.BII18n.current;
    return document.documentElement.getAttribute('lang') === 'id' ? 'id' : 'en';
  }

  function syncLangUI() {
    const lang = getLang();
    document.documentElement.setAttribute('lang', lang);
    const inp = document.getElementById('gbSearchInput');
    if (inp) {
      inp.placeholder = lang === 'id'
        ? 'Cari panduan (mis. COD, Rebate, Penetration Index, Affiliate)…'
        : 'Search guide (e.g. COD, Rebate, Penetration Index, Affiliate)…';
    }
    syncPdfModalState();
  }

  /* ── Safe In-Page Text Highlighting (<mark class="gb-hl">) ── */
  function clearHighlights() {
    const marks = document.querySelectorAll('.gb-sheet mark.gb-hl');
    marks.forEach((mark) => {
      const parent = mark.parentNode;
      if (!parent) return;
      parent.replaceChild(document.createTextNode(mark.textContent || ''), mark);
      parent.normalize();
    });
    searchHits = [];
    currentHitIdx = -1;
  }

  function isVisibleForLang(node, lang) {
    let el = node.parentElement;
    while (el && !el.classList.contains('gb-sheet')) {
      if (lang === 'id' && el.classList.contains('gb-en')) return false;
      if (lang !== 'id' && el.classList.contains('gb-id')) return false;
      if (el.classList.contains('gb-web-only') && el.tagName === 'BUTTON') return false;
      el = el.parentElement;
    }
    return true;
  }

  function highlightMatchesIn(container, query, lang) {
    const safeQ = query.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const regex = new RegExp(safeQ, 'gi');
    const walker = document.createTreeWalker(container, NodeFilter.SHOW_TEXT, null);
    const textNodes = [];
    let n;
    while ((n = walker.nextNode())) {
      if (!n.nodeValue || !n.nodeValue.trim()) continue;
      if (!isVisibleForLang(n, lang)) continue;
      if (regex.test(n.nodeValue)) {
        textNodes.push(n);
      }
      regex.lastIndex = 0;
    }

    let count = 0;
    textNodes.forEach((node) => {
      const text = node.nodeValue;
      const frag = document.createDocumentFragment();
      let lastIdx = 0;
      let match;
      regex.lastIndex = 0;
      while ((match = regex.exec(text)) !== null) {
        if (match.index > lastIdx) {
          frag.appendChild(document.createTextNode(text.slice(lastIdx, match.index)));
        }
        const mark = document.createElement('mark');
        mark.className = 'gb-hl';
        mark.textContent = match[0];
        frag.appendChild(mark);
        searchHits.push(mark);
        count++;
        lastIdx = match.index + match[0].length;
      }
      if (lastIdx < text.length) {
        frag.appendChild(document.createTextNode(text.slice(lastIdx)));
      }
      node.parentNode.replaceChild(frag, node);
    });
    return count;
  }

  function focusSearchHit(idx, shouldScroll) {
    if (!searchHits.length) return;
    searchHits.forEach((m) => m.classList.remove('is-current-hit'));
    currentHitIdx = ((idx % searchHits.length) + searchHits.length) % searchHits.length;
    const target = searchHits[currentHitIdx];
    target.classList.add('is-current-hit');
    if (shouldScroll) {
      target.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
    updateSearchMetaText();
  }

  function updateSearchMetaText() {
    const metaEl = document.getElementById('gbSearchMeta');
    const navEl = document.getElementById('gbSearchNav');
    const q = (document.getElementById('gbSearchInput')?.value || '').trim();
    if (!metaEl || !navEl) return;

    if (!q) {
      navEl.classList.remove('is-visible');
      metaEl.textContent = '';
      return;
    }
    navEl.classList.add('is-visible');
    if (!searchHits.length) {
      metaEl.textContent = '0';
    } else {
      metaEl.textContent = `${currentHitIdx + 1}/${searchHits.length}`;
    }
  }

  function runSearch() {
    const inp = document.getElementById('gbSearchInput');
    const clearBtn = document.getElementById('gbSearchClear');
    const emptyEl = document.getElementById('gbEmptySearch');
    if (!inp) return;

    clearHighlights();

    const q = (inp.value || '').trim();
    const ql = q.toLowerCase();
    const lang = getLang();
    if (clearBtn) clearBtn.style.display = q ? 'inline-flex' : 'none';

    const chapters = Array.from(document.querySelectorAll('.gb-chapter'));
    let visibleChapters = 0;

    chapters.forEach((ch) => {
      const tocLink = document.querySelector(`[data-toc-link="${ch.id}"]`);
      const badge = document.querySelector(`[data-toc-badge="${ch.id}"]`);
      const searchableItems = Array.from(ch.querySelectorAll('[data-searchable="1"]'));

      if (!q) {
        ch.classList.remove('is-hidden-search');
        searchableItems.forEach((el) => el.classList.remove('is-hidden-search'));
        if (tocLink) tocLink.classList.remove('is-dimmed');
        if (badge) { badge.textContent = ''; badge.classList.remove('is-visible'); }
        visibleChapters++;
        return;
      }

      // First highlight matches across the chapter in active language
      const hitsInChapter = highlightMatchesIn(ch, q, lang);
      const matched = hitsInChapter > 0;
      ch.classList.toggle('is-hidden-search', !matched);

      // Filter granular subsection blocks/rows inside matching chapters so relevant answers jump out
      if (matched && searchableItems.length) {
        const headerHasHit = !!(ch.querySelector('.gb-ch-head mark.gb-hl') || ch.querySelector('.gb-ch-summary mark.gb-hl'));
        const anyItemHit = searchableItems.some((el) => el.querySelector('mark.gb-hl'));
        searchableItems.forEach((el) => {
          if (headerHasHit && !anyItemHit) {
            el.classList.remove('is-hidden-search');
          } else {
            el.classList.toggle('is-hidden-search', !el.querySelector('mark.gb-hl'));
          }
        });
      } else {
        searchableItems.forEach((el) => el.classList.remove('is-hidden-search'));
      }

      if (tocLink) tocLink.classList.toggle('is-dimmed', !matched);
      if (badge) {
        if (matched) {
          badge.textContent = String(hitsInChapter);
          badge.classList.add('is-visible');
        } else {
          badge.textContent = '';
          badge.classList.remove('is-visible');
        }
      }
      if (matched) visibleChapters++;
    });

    if (emptyEl) {
      emptyEl.classList.toggle('is-visible', Boolean(q && visibleChapters === 0));
    }
    if (searchHits.length) {
      focusSearchHit(0, false);
    } else {
      updateSearchMetaText();
    }
  }

  function resetSearch(focusInput) {
    const inp = document.getElementById('gbSearchInput');
    if (inp) {
      inp.value = '';
      if (focusInput) inp.focus();
    }
    runSearch();
  }

  /* ── Reliable Scroll-Position ScrollSpy (Handles Tall & Bottom Chapters) ── */
  function initScrollSpy() {
    const chapters = Array.from(document.querySelectorAll('.gb-chapter'));
    const subAnchors = Array.from(document.querySelectorAll('.gb-toc-sublink'));
    if (!chapters.length) return;

    let rafPending = false;

    const updateActive = () => {
      rafPending = false;
      const visibleChs = chapters.filter((c) => !c.classList.contains('is-hidden-search'));
      if (!visibleChs.length) return;

      const scrollY = window.scrollY || window.pageYOffset;
      const nearBottom = (window.innerHeight + scrollY) >= (document.documentElement.scrollHeight - 48);
      let activeCh = visibleChs[0];

      if (nearBottom) {
        activeCh = visibleChs[visibleChs.length - 1];
      } else {
        const threshold = 150;
        for (let i = 0; i < visibleChs.length; i++) {
          const rect = visibleChs[i].getBoundingClientRect();
          if (rect.top <= threshold) {
            activeCh = visibleChs[i];
          } else {
            break;
          }
        }
      }

      document.querySelectorAll('[data-toc-link]').forEach((link) => {
        const isAct = link.getAttribute('data-toc-link') === activeCh.id;
        link.classList.toggle('is-active', isAct);
        if (isAct) link.setAttribute('aria-current', 'location');
        else link.removeAttribute('aria-current');
      });

      document.querySelectorAll('[data-toc-item]').forEach((li) => {
        li.classList.toggle('is-expanded', li.getAttribute('data-toc-item') === activeCh.id);
      });

      // Highlight active nested sub-anchor if inside Ch 04 or Ch 08
      let activeSubId = null;
      subAnchors.forEach((a) => {
        const id = a.getAttribute('data-toc-sublink');
        const el = document.getElementById(id);
        if (el && el.getBoundingClientRect().top <= 165) {
          activeSubId = id;
        }
      });
      subAnchors.forEach((a) => {
        a.classList.toggle('is-active', a.getAttribute('data-toc-sublink') === activeSubId);
      });

      // Back to top button visibility
      const backBtn = document.getElementById('gbBackTopBtn');
      if (backBtn) backBtn.classList.toggle('is-visible', scrollY > 420);
    };

    const onScroll = () => {
      if (!rafPending) {
        rafPending = true;
        requestAnimationFrame(updateActive);
      }
    };

    window.addEventListener('scroll', onScroll, { passive: true });
    updateActive();
  }

  /* ── Export PDF Modal Dialog & Clean Print Execution ── */
  function openExportModal() {
    const modal = document.getElementById('gbExportModal');
    if (!modal) return;
    lastTriggerBeforeModal = document.activeElement;
    modal.classList.add('is-open');
    syncPdfModalState();
    document.getElementById('gbConfirmExportBtn')?.focus();
  }

  function closeExportModal() {
    const modal = document.getElementById('gbExportModal');
    if (!modal) return;
    modal.classList.remove('is-open');
    if (lastTriggerBeforeModal && typeof lastTriggerBeforeModal.focus === 'function') {
      lastTriggerBeforeModal.focus();
    }
  }

  function syncPdfModalState() {
    const listWrap = document.getElementById('gbPdfChapterList');
    const countEl = document.getElementById('gbPdfSelCount');
    const toggleBtn = document.getElementById('gbPdfToggleAll');
    const errEl = document.getElementById('gbPdfError');
    const confirmBtn = document.getElementById('gbConfirmExportBtn');
    const lang = getLang();

    document.querySelectorAll('[data-pdf-scope]').forEach((btn) => {
      const sel = btn.getAttribute('data-pdf-scope') === pdfScope;
      btn.classList.toggle('is-selected', sel);
      btn.setAttribute('aria-checked', sel ? 'true' : 'false');
    });

    if (listWrap) listWrap.classList.toggle('is-visible', pdfScope === 'custom');

    const cbs = Array.from(document.querySelectorAll('.gb-pdf-cb'));
    const checkedCount = pdfScope === 'all' ? cbs.length : cbs.filter((cb) => cb.checked).length;

    if (countEl) {
      countEl.textContent = lang === 'id'
        ? `${checkedCount} / ${cbs.length} bab dipilih`
        : `${checkedCount} / ${cbs.length} chapters selected`;
    }
    if (toggleBtn) {
      const allOn = cbs.every((cb) => cb.checked);
      toggleBtn.innerHTML = allOn
        ? '<span class="gb-en">Clear all</span><span class="gb-id">Kosongkan</span>'
        : '<span class="gb-en">Select all</span><span class="gb-id">Pilih semua</span>';
    }
    const invalid = pdfScope === 'custom' && checkedCount === 0;
    if (errEl) errEl.classList.toggle('is-visible', invalid);
    if (confirmBtn) confirmBtn.disabled = invalid;
  }

  function executePrintPdf() {
    const cbs = Array.from(document.querySelectorAll('.gb-pdf-cb'));
    let selectedIds;
    if (pdfScope === 'all') {
      selectedIds = cbs.map((cb) => cb.getAttribute('data-ch-id'));
    } else {
      selectedIds = cbs.filter((cb) => cb.checked).map((cb) => cb.getAttribute('data-ch-id'));
    }
    if (!selectedIds.length) {
      syncPdfModalState();
      return;
    }

    const selectedSet = new Set(selectedIds);
    let markedFirst = false;
    document.querySelectorAll('.gb-chapter').forEach((ch) => {
      const include = selectedSet.has(ch.id);
      ch.setAttribute('data-print-selected', include ? '1' : '0');
      ch.classList.remove('is-first-print-ch');
      if (include && !markedFirst) {
        ch.classList.add('is-first-print-ch');
        markedFirst = true;
      }
    });

    document.querySelectorAll('.gb-ptoc-row').forEach((row) => {
      const include = selectedSet.has(row.getAttribute('data-ptoc-id'));
      row.style.display = include ? '' : 'none';
    });

    closeExportModal();

    const lang = getLang().toUpperCase();
    const origTitle = document.title;
    const today = new Date().toISOString().slice(0, 10);
    document.title = `Jetcommerce_BI_Guide_Book_${lang}_${today}`;

    const restore = () => {
      document.title = origTitle;
      window.removeEventListener('afterprint', restore);
    };
    window.addEventListener('afterprint', restore);

    requestAnimationFrame(() => window.print());
  }

  /* ── Screenshot Lightbox (Click-to-Enlarge) ── */
  let lastTriggerBeforeLightbox = null;

  function openLightbox(btn) {
    const lb = document.getElementById('gbLightbox');
    const body = document.getElementById('gbLightboxBody');
    const cap = document.getElementById('gbLightboxCap');
    if (!lb || !body || !btn) return;
    lastTriggerBeforeLightbox = btn;
    const src = btn.getAttribute('data-shot-src') || '';
    const caption = getLang() === 'id'
      ? (btn.getAttribute('data-shot-cap-id') || btn.getAttribute('data-shot-cap-en') || '')
      : (btn.getAttribute('data-shot-cap-en') || '');
    let img = document.getElementById('gbLightboxImg');
    if (!img) {
      img = document.createElement('img');
      img.id = 'gbLightboxImg';
      body.appendChild(img);
    }
    img.src = src;
    img.alt = caption || 'Screenshot preview';
    if (cap) cap.textContent = caption;
    lb.classList.add('is-open');
    document.getElementById('gbLightboxClose')?.focus();
  }

  function closeLightbox() {
    const lb = document.getElementById('gbLightbox');
    if (!lb || !lb.classList.contains('is-open')) return;
    lb.classList.remove('is-open');
    if (lastTriggerBeforeLightbox && typeof lastTriggerBeforeLightbox.focus === 'function') {
      lastTriggerBeforeLightbox.focus();
    }
  }

  /* ── Copy Section Anchor Link Helper ── */
  function copySectionLink(hash, btn) {
    const url = `${window.location.origin}${window.location.pathname}${hash}`;
    const done = () => {
      if (window.BIToast) {
        window.BIToast(
          getLang() === 'id' ? 'Tautan bagian disalin.' : 'Section link copied.',
          'success'
        );
      } else if (btn) {
        btn.title = 'Copied!';
      }
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(url).then(done).catch(() => {});
    }
  }

  document.addEventListener('DOMContentLoaded', () => {
    syncLangUI();

    document.addEventListener('bilangchange', () => {
      syncLangUI();
      runSearch();
    });

    // Search input + Prev/Next Match + keyboard shortcuts
    const inp = document.getElementById('gbSearchInput');
    let searchTimer = null;
    if (inp) {
      inp.addEventListener('input', () => {
        if (searchTimer) clearTimeout(searchTimer);
        searchTimer = setTimeout(runSearch, 110);
      });
      inp.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && searchHits.length) {
          e.preventDefault();
          focusSearchHit(currentHitIdx + (e.shiftKey ? -1 : 1), true);
        } else if (e.key === 'Escape') {
          resetSearch(false);
          inp.blur();
        }
      });
    }

    document.getElementById('gbSearchClear')?.addEventListener('click', () => resetSearch(true));
    document.getElementById('gbResetSearchBtn')?.addEventListener('click', () => resetSearch(true));
    document.getElementById('gbMatchPrev')?.addEventListener('click', () => focusSearchHit(currentHitIdx - 1, true));
    document.getElementById('gbMatchNext')?.addEventListener('click', () => focusSearchHit(currentHitIdx + 1, true));

    // Global '/' and 'Escape' shortcuts
    document.addEventListener('keydown', (e) => {
      const lb = document.getElementById('gbLightbox');
      if (e.key === 'Escape' && lb && lb.classList.contains('is-open')) {
        e.preventDefault();
        closeLightbox();
        return;
      }
      const modal = document.getElementById('gbExportModal');
      if (e.key === 'Escape' && modal && modal.classList.contains('is-open')) {
        e.preventDefault();
        closeExportModal();
        return;
      }
      if (
        e.key === '/' &&
        inp &&
        document.activeElement !== inp &&
        !['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement?.tagName)
      ) {
        e.preventDefault();
        e.stopPropagation();
        inp.focus();
      }
    }, true);

    // Smooth TOC & pager scrolling (without silently wiping search unless clicking hidden chapter)
    document.querySelectorAll('.gb-toc-link, .gb-toc-sublink, .gb-pager-link').forEach((a) => {
      a.addEventListener('click', (e) => {
        const href = a.getAttribute('href') || '';
        if (!href.startsWith('#')) return;
        const target = document.querySelector(href);
        if (!target) return;
        e.preventDefault();
        if (target.classList.contains('is-hidden-search')) {
          resetSearch(false);
        }
        const mob = document.getElementById('gbMobileToc');
        if (mob && mob.open) mob.open = false;
        target.scrollIntoView({ behavior: 'smooth', block: 'start' });
        history.replaceState(null, '', href);
      });
    });

    // Copy section anchor buttons
    document.querySelectorAll('[data-copy-anchor]').forEach((btn) => {
      btn.addEventListener('click', () => copySectionLink(btn.getAttribute('data-copy-anchor'), btn));
    });

    // Back to top button
    document.getElementById('gbBackTopBtn')?.addEventListener('click', () => {
      window.scrollTo({ top: 0, behavior: 'smooth' });
    });

    // Export PDF Modal controls
    document.getElementById('gbOpenExportModalBtn')?.addEventListener('click', openExportModal);
    document.getElementById('gbCloseExportModalBtn')?.addEventListener('click', closeExportModal);
    document.getElementById('gbCancelExportBtn')?.addEventListener('click', closeExportModal);
    document.getElementById('gbConfirmExportBtn')?.addEventListener('click', executePrintPdf);

    document.getElementById('gbExportModal')?.addEventListener('click', (e) => {
      if (e.target.id === 'gbExportModal') closeExportModal();
    });

    document.querySelectorAll('[data-pdf-scope]').forEach((btn) => {
      btn.addEventListener('click', () => {
        pdfScope = btn.getAttribute('data-pdf-scope') === 'custom' ? 'custom' : 'all';
        syncPdfModalState();
      });
    });

    document.querySelectorAll('.gb-pdf-cb').forEach((cb) => {
      cb.addEventListener('change', syncPdfModalState);
    });

    document.getElementById('gbPdfToggleAll')?.addEventListener('click', () => {
      const cbs = Array.from(document.querySelectorAll('.gb-pdf-cb'));
      const allOn = cbs.every((cb) => cb.checked);
      cbs.forEach((cb) => { cb.checked = !allOn; });
      syncPdfModalState();
    });

    // Screenshot Lightbox controls
    document.querySelectorAll('.gb-shot-trigger').forEach((btn) => {
      btn.addEventListener('click', () => openLightbox(btn));
    });
    document.getElementById('gbLightboxClose')?.addEventListener('click', closeLightbox);
    document.getElementById('gbLightbox')?.addEventListener('click', (e) => {
      if (e.target.id === 'gbLightbox') closeLightbox();
    });

    initScrollSpy();
  });
})(window);
