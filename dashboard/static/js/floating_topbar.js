/* ==========================================================================
   Jetcommerce BI — Single-Element Morphing Floating Filter Controller
   One physical container (.jc-ftb-shell) morphs seamlessly via width/height
   spring physics between Docked <-> Floating Collapsed Pill <-> Floating Expanded.
   ========================================================================== */
(function () {
  if (window.JCFloatingTopbar) return;

  const NAVBAR_H = 52;
  const AUTO_COLLAPSE_SCROLL_DELTA = 180;
  const MORPH_MS = 350;
  const REDOCK_MS = 230;

  function isId() {
    return !!(window.BII18n && window.BII18n.current === 'id');
  }

  function hasOpenControlInside(bar) {
    if (bar.querySelector('.bp2-dropdown-wrap.open, .af-dd-wrap.open, .open')) return true;
    const active = document.activeElement;
    if (active && bar.contains(active) && (active.tagName === 'INPUT' || active.tagName === 'SELECT')) {
      return true;
    }
    if (document.querySelector('.bp2-cselect-portal.open')) return true;
    return false;
  }

  function enhanceTopbar(bar) {
    if (!bar || bar.dataset.jcFtbInit === '1') return;
    bar.dataset.jcFtbInit = '1';
    bar.classList.add('jc-ftb-bar');

    const parent = bar.parentNode;
    if (!parent) return;

    // 1. Sentinel + Height-preserving slot + Single Morphing Shell
    const sentinel = document.createElement('div');
    sentinel.className = 'jc-ftb-sentinel';
    sentinel.setAttribute('aria-hidden', 'true');

    const slot = document.createElement('div');
    slot.className = 'jc-ftb-slot';

    const shell = document.createElement('div');
    shell.className = 'jc-ftb-shell';

    const content = document.createElement('div');
    content.className = 'jc-ftb-content';

    // Compact badge inside the EXACT SAME shell (zero separate floating element!)
    const badge = document.createElement('div');
    badge.className = 'jc-ftb-badge';
    badge.setAttribute('role', 'button');
    badge.setAttribute('tabindex', '0');
    badge.setAttribute('aria-label', 'Expand filters');
    badge.setAttribute('data-html2canvas-ignore', 'true');
    badge.innerHTML = `
      <span class="jc-ftb-badge-icon-wrap" aria-hidden="true"><i class="bi bi-sliders2"></i></span>
      <span class="jc-ftb-badge-title">${isId() ? 'Filter Data' : 'Filters'}</span>
    `;

    // Compact collapse button inside the bar (only visible when floating-expanded)
    const collapseBtn = document.createElement('button');
    collapseBtn.type = 'button';
    collapseBtn.className = 'jc-ftb-collapse-btn';
    collapseBtn.setAttribute('data-html2canvas-ignore', 'true');
    collapseBtn.setAttribute('title', isId() ? 'Lipat filter' : 'Collapse filters');
    collapseBtn.setAttribute('aria-label', 'Collapse floating filter bar');
    collapseBtn.innerHTML = '<i class="bi bi-chevron-right" aria-hidden="true"></i>';

    parent.insertBefore(sentinel, bar);
    parent.insertBefore(slot, bar);
    slot.appendChild(shell);
    shell.appendChild(content);
    content.appendChild(bar);
    bar.appendChild(collapseBtn);
    shell.appendChild(badge);

    const badgeTitleEl = badge.querySelector('.jc-ftb-badge-title');

    let mode = 'docked'; // 'docked' | 'collapsed' | 'expanded'
    let expandedAtScrollY = 0;
    let morphTimer = null;
    let redockTimer = null;

    function clearTimers() {
      if (morphTimer) { clearTimeout(morphTimer); morphTimer = null; }
      if (redockTimer) { clearTimeout(redockTimer); redockTimer = null; }
    }

    function refreshLang() {
      const txt = isId() ? 'Filter Data' : 'Filters';
      if (badgeTitleEl && badgeTitleEl.textContent !== txt) badgeTitleEl.textContent = txt;
      collapseBtn.setAttribute('title', isId() ? 'Lipat filter' : 'Collapse filters');
      const pillW = isId() ? 136 : 112;
      shell.style.setProperty('--ftb-pill-w', `${pillW}px`);
    }

    function measureGeometry() {
      const slotRect = slot.getBoundingClientRect();
      const barStyle = window.getComputedStyle(bar);
      const mb = parseFloat(barStyle.marginBottom) || 0;
      const mt = parseFloat(barStyle.marginTop) || 0;
      const h = Math.ceil(bar.offsetHeight);
      const w = Math.ceil(slotRect.width);
      const rightOffset = Math.max(12, Math.round(window.innerWidth - slotRect.right));
      const floatTop = document.body.classList.contains('tv-mode-active') ? 12 : (NAVBAR_H + 8);

      if (h > 0 && w > 0) {
        slot.style.minHeight = `${Math.ceil(h + mt + mb)}px`;
        shell.style.setProperty('--ftb-full-w', `${w}px`);
        shell.style.setProperty('--ftb-full-h', `${h + 2}px`);
        shell.style.setProperty('--ftb-pill-h', `${Math.min(44, Math.max(38, h))}px`);
        shell.style.setProperty('--ftb-float-right', `${rightOffset}px`);
        shell.style.setProperty('--ftb-float-top', `${floatTop}px`);
      }
      return { slotRect, h, w, floatTop };
    }

    function finishMorphLater(ms) {
      if (morphTimer) clearTimeout(morphTimer);
      morphTimer = setTimeout(() => {
        shell.classList.remove('is-morphing');
      }, ms);
    }

    function setMode(next) {
      if (mode === next) return;
      const prevMode = mode;
      clearTimers();

      // A. Docked -> Floating Collapsed: ONE element shrinks seamlessly from fullWidth -> pillWidth!
      if (prevMode === 'docked' && next === 'collapsed') {
        const { slotRect, floatTop } = measureGeometry();
        mode = 'collapsed';
        // Pin starting frame at exact docked screen rect (full width, exact top, expanded look)
        const startTop = Math.max(floatTop, Math.round(slotRect.top));
        shell.style.setProperty('--ftb-float-top', `${startTop}px`);
        shell.classList.remove('is-redocking');
        shell.classList.add('is-floating', 'is-expanded', 'is-morphing');
        // Commit frame 0 so browser interpolates width/height/top smoothly in one physical motion
        void shell.offsetWidth;
        shell.style.setProperty('--ftb-float-top', `${floatTop}px`);
        shell.classList.remove('is-expanded');
        shell.classList.add('is-collapsed');
        finishMorphLater(MORPH_MS);
        return;
      }

      // B. Floating Expanded -> Floating Collapsed: same element shrinks back into pill
      if (prevMode === 'expanded' && next === 'collapsed') {
        mode = 'collapsed';
        shell.classList.remove('is-redocking');
        shell.classList.add('is-morphing');
        void shell.offsetWidth;
        shell.classList.remove('is-expanded');
        shell.classList.add('is-collapsed');
        finishMorphLater(MORPH_MS);
        return;
      }

      // C. Floating Collapsed -> Floating Expanded: same element springs open to exact full size
      if (next === 'expanded') {
        if (prevMode === 'docked') measureGeometry();
        mode = 'expanded';
        expandedAtScrollY = window.scrollY;
        shell.classList.remove('is-redocking', 'is-collapsed');
        shell.classList.add('is-floating', 'is-expanded', 'is-morphing');
        // Once settled, remove is-morphing so overflow becomes visible for dropdowns!
        finishMorphLater(MORPH_MS);
        return;
      }

      // D. Floating (Collapsed or Expanded) -> Docked at top of page: FAST snappy morph back to home slot!
      if (next === 'docked') {
        mode = 'docked';
        const homeRect = slot.getBoundingClientRect();
        const homeTop = Math.max(NAVBAR_H, Math.round(homeRect.top));
        const homeW = Math.ceil(homeRect.width);
        const homeRight = Math.max(12, Math.round(window.innerWidth - homeRect.right));
        if (homeW > 0) {
          shell.style.setProperty('--ftb-full-w', `${homeW}px`);
          shell.style.setProperty('--ftb-float-right', `${homeRight}px`);
        }

        if (prevMode === 'collapsed') {
          // Rapidly expand the SAME shell back to home width + home top, then release into normal static flow
          shell.style.setProperty('--ftb-float-top', `${homeTop}px`);
          shell.classList.add('is-morphing', 'is-redocking');
          shell.classList.remove('is-collapsed');
          shell.classList.add('is-expanded');
          redockTimer = setTimeout(() => {
            if (mode !== 'docked') return;
            shell.classList.remove('is-floating', 'is-expanded', 'is-collapsed', 'is-morphing', 'is-redocking');
            slot.style.minHeight = '';
          }, REDOCK_MS);
        } else {
          // Already expanded -> instantly dock cleanly with zero lag
          shell.classList.remove('is-floating', 'is-expanded', 'is-collapsed', 'is-morphing', 'is-redocking');
          slot.style.minHeight = '';
        }
      }
    }

    function evaluateDock() {
      const rect = sentinel.getBoundingClientRect();
      const navH = document.body.classList.contains('tv-mode-active') ? 0 : NAVBAR_H;
      const scrolledPast = window.scrollY > 16 && rect.top < (navH - 6);

      if (!scrolledPast) {
        setMode('docked');
      } else {
        if (mode === 'docked') {
          setMode('collapsed');
        } else if (mode === 'expanded') {
          if (Math.abs(window.scrollY - expandedAtScrollY) > AUTO_COLLAPSE_SCROLL_DELTA && !hasOpenControlInside(bar)) {
            setMode('collapsed');
          }
        }
      }
    }

    // Clicking the collapsed shell/badge expands the EXACT SAME shell
    shell.addEventListener('click', (ev) => {
      if (mode === 'collapsed') {
        ev.stopPropagation();
        setMode('expanded');
      }
    });

    badge.addEventListener('keydown', (ev) => {
      if ((ev.key === 'Enter' || ev.key === ' ') && mode === 'collapsed') {
        ev.preventDefault();
        setMode('expanded');
      }
    });

    // Collapse button -> shrinks same shell back into pill
    collapseBtn.addEventListener('click', (ev) => {
      ev.stopPropagation();
      setMode('collapsed');
    });

    // Click outside expanded floating bar -> auto-collapse
    document.addEventListener('click', (ev) => {
      if (mode !== 'expanded') return;
      if (shell.contains(ev.target)) return;
      if (ev.target.closest('.bp2-cselect-portal, .swal2-container, #bp2GrowthTipPopover')) return;
      setMode('collapsed');
    });

    // Auto-collapse smoothly after clicking Apply or quick Preset while floating expanded
    bar.addEventListener('click', (ev) => {
      if (mode !== 'expanded') return;
      const actionBtn = ev.target.closest(
        '.bp2-preset-pill, .af-preset-pill, [onclick*="applyFilters"], [onclick*="resetFilters"], #btnApplyFilters, #prApplyBtn, #afApplyBtn, #lsApplyBtn'
      );
      if (actionBtn) {
        setTimeout(() => {
          if (mode === 'expanded') setMode('collapsed');
        }, 160);
      }
    });

    document.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape' && mode === 'expanded') {
        setMode('collapsed');
      }
    });

    // Sync floating width/right when sidebar toggles or window resizes
    function syncResponsiveWidth() {
      if (mode === 'docked') {
        slot.style.minHeight = '';
      } else {
        const slotRect = slot.getBoundingClientRect();
        const w = Math.ceil(slotRect.width);
        const rightOffset = Math.max(12, Math.round(window.innerWidth - slotRect.right));
        if (w > 0) {
          shell.style.setProperty('--ftb-full-w', `${w}px`);
          shell.style.setProperty('--ftb-float-right', `${rightOffset}px`);
        }
      }
      evaluateDock();
    }

    let ticking = false;
    const onScroll = () => {
      if (ticking) return;
      ticking = true;
      requestAnimationFrame(() => {
        ticking = false;
        evaluateDock();
      });
    };
    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', syncResponsiveWidth, { passive: true });

    // Re-sync width when sidebar collapses/expands
    const bodyMo = new MutationObserver(() => {
      if (mode !== 'docked') setTimeout(syncResponsiveWidth, 240);
    });
    bodyMo.observe(document.body, { attributes: true, attributeFilter: ['class'] });

    document.addEventListener('bilangchange', refreshLang);

    refreshLang();
    evaluateDock();
  }

  function initAll() {
    const main = document.getElementById('mainContent') || document.body;
    const candidates = main.querySelectorAll('.bp2-topbar, .af-topbar');
    candidates.forEach((el) => {
      if (el.hasAttribute('data-no-floating')) return;
      enhanceTopbar(el);
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initAll);
  } else {
    initAll();
  }

  window.JCFloatingTopbar = { initAll, enhanceTopbar };
})();
