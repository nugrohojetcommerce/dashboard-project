/* ==========================================================================
   Jetcommerce BI — Single-Element Morphing Floating Filter Controller
   One physical container (.jc-ftb-shell) morphs seamlessly via width/height
   physics + live per-frame rAF re-docking so there is ZERO position jump
   or post-dock snap when returning to normal position.
   ========================================================================== */
(function () {
  if (window.JCFloatingTopbar) return;

  const NAVBAR_H = 52;
  const AUTO_COLLAPSE_SCROLL_DELTA = 180;
  const MORPH_MS = 490;
  const REDOCK_FROM_COLLAPSED_MS = 385;
  const REDOCK_FROM_EXPANDED_MS = 260;

  function isId() {
    return !!(window.BII18n && window.BII18n.current === 'id');
  }

  function getViewportWidth() {
    // CRITICAL: position:fixed `right` is relative to layout viewport width
    // (excludes vertical scrollbar!), NOT window.innerWidth!
    return document.documentElement.clientWidth || window.innerWidth;
  }

  function getFloatTop() {
    return document.body.classList.contains('tv-mode-active') ? 12 : (NAVBAR_H + 8);
  }

  function hasOpenControlInside(bar) {
    if (bar.querySelector('.bp2-dropdown-wrap.open, .pr-dropdown-wrap.open, .af-dd-wrap.open, .svp-ms.open, .open')) return true;
    const active = document.activeElement;
    if (active && bar.contains(active) && (active.tagName === 'INPUT' || active.tagName === 'SELECT')) {
      return true;
    }
    if (document.querySelector('.bp2-cselect-portal.open')) return true;
    return false;
  }

  function hasOpenDropdownMenu(bar) {
    return !!bar.querySelector('.bp2-dropdown-wrap.open, .pr-dropdown-wrap.open, .af-dd-wrap.open, .svp-ms.open, .dropdown-menu.show');
  }

  function enhanceTopbar(bar) {
    if (!bar || bar.dataset.jcFtbInit === '1') return;
    bar.dataset.jcFtbInit = '1';
    bar.classList.add('jc-ftb-bar');

    const parent = bar.parentNode;
    if (!parent) return;

    // Detect if the original topbar has a transparent background (e.g. Livestream, Short Video, Periodic)
    const initBarBg = window.getComputedStyle(bar).backgroundColor || '';
    const isBareBar = initBarBg === 'rgba(0, 0, 0, 0)' || initBarBg === 'transparent';

    // 1. Sentinel + Height-preserving slot + Single Morphing Shell
    const sentinel = document.createElement('div');
    sentinel.className = 'jc-ftb-sentinel';
    sentinel.setAttribute('aria-hidden', 'true');

    const slot = document.createElement('div');
    slot.className = 'jc-ftb-slot';

    const shell = document.createElement('div');
    shell.className = 'jc-ftb-shell' + (isBareBar ? ' is-bare-bar' : '');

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

    // Inline collapse button inside the bar's right end (only shown when floating-expanded)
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
    let redockRafId = null;
    let cachedMt = 0;
    let cachedMb = 0;

    function clearTimersAndRaf() {
      if (morphTimer) { clearTimeout(morphTimer); morphTimer = null; }
      if (redockRafId !== null) { cancelAnimationFrame(redockRafId); redockRafId = null; }
    }

    function refreshLang() {
      const txt = isId() ? 'Filter Data' : 'Filters';
      if (badgeTitleEl && badgeTitleEl.textContent !== txt) badgeTitleEl.textContent = txt;
      collapseBtn.setAttribute('title', isId() ? 'Lipat filter' : 'Collapse filters');
      const pillW = isId() ? 136 : 112;
      shell.style.setProperty('--ftb-pill-w', `${pillW}px`);
    }

    function getHomeRect() {
      const slotRect = slot.getBoundingClientRect();
      const vw = getViewportWidth();
      return {
        top: slotRect.top + cachedMt,
        right: Math.max(0, vw - slotRect.right),
        width: slotRect.width,
        slotRect,
      };
    }

    const FIT_LEVELS = ['', 'compact', 'tight', 'micro'];

    function fitBarHorizontally() {
      if (window.innerWidth < 768) {
        if (bar.hasAttribute('data-ftb-fit')) bar.removeAttribute('data-ftb-fit');
        return;
      }
      // CRITICAL: Never re-measure scrollWidth while a dropdown popover is open!
      // An open position:absolute menu extends past bar bounds and would falsely trigger compression.
      if (hasOpenDropdownMenu(bar)) return;

      // Step through density levels until all controls fit cleanly on 1 single horizontal row
      let chosen = 'micro';
      const innerGroup = bar.querySelector('.bp2-topbar-filters, .af-topbar-filters');
      for (let i = 0; i < FIT_LEVELS.length; i++) {
        const lvl = FIT_LEVELS[i];
        if (lvl) {
          bar.setAttribute('data-ftb-fit', lvl);
        } else {
          bar.removeAttribute('data-ftb-fit');
        }
        const barFits = bar.scrollWidth <= bar.clientWidth + 1;
        const innerFits = !innerGroup || innerGroup.scrollWidth <= innerGroup.clientWidth + 1;
        if (barFits && innerFits) {
          chosen = lvl;
          break;
        }
      }
      if (chosen) {
        bar.setAttribute('data-ftb-fit', chosen);
      } else {
        bar.removeAttribute('data-ftb-fit');
      }
    }

    function measureDockedGeometry() {
      fitBarHorizontally();
      const barStyle = window.getComputedStyle(bar);
      cachedMt = parseFloat(barStyle.marginTop) || 0;
      cachedMb = parseFloat(barStyle.marginBottom) || 0;

      const slotRect = slot.getBoundingClientRect();
      const barRect = bar.getBoundingClientRect();
      const h = barRect.height;
      const w = slotRect.width;
      const vw = getViewportWidth();
      const rightOffset = Math.max(0, vw - slotRect.right);
      const floatTop = getFloatTop();

      if (h > 0 && w > 0) {
        slot.style.minHeight = `${(h + cachedMt + cachedMb).toFixed(2)}px`;
        shell.style.setProperty('--ftb-full-w', `${w.toFixed(2)}px`);
        shell.style.setProperty('--ftb-full-h', `${h.toFixed(2)}px`);
        shell.style.setProperty('--ftb-pill-h', `${Math.min(44, Math.max(38, Math.round(h)))}px`);
        shell.style.setProperty('--ftb-float-right', `${rightOffset.toFixed(2)}px`);
        shell.style.setProperty('--ftb-float-top', `${floatTop}px`);
      }
      return { barTop: barRect.top, rightOffset, h, w, floatTop };
    }

    function finishMorphLater(ms) {
      if (morphTimer) clearTimeout(morphTimer);
      morphTimer = setTimeout(() => {
        shell.classList.remove('is-morphing');
      }, ms);
    }

    function releaseToStaticDock() {
      shell.classList.remove('is-floating', 'is-expanded', 'is-collapsed', 'is-morphing', 'is-redocking');
      slot.style.minHeight = '';
      fitBarHorizontally();
    }

    function setMode(next) {
      if (mode === next) return;
      const prevMode = mode;
      const wasRedocking = shell.classList.contains('is-redocking');
      clearTimersAndRaf();

      // A. Docked -> Floating Collapsed (or interrupted mid-redock!)
      if (prevMode === 'docked' && next === 'collapsed') {
        const floatTop = getFloatTop();
        let startTop;
        if (wasRedocking) {
          // Interrupted mid-redock: continue smoothly from current visual rect
          startTop = shell.getBoundingClientRect().top;
        } else {
          const geom = measureDockedGeometry();
          startTop = geom.barTop;
        }
        mode = 'collapsed';
        shell.style.setProperty('--ftb-float-top', `${startTop.toFixed(2)}px`);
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

      // C. Floating Collapsed -> Floating Expanded: same element springs open to exact 1:1 full size
      if (next === 'expanded') {
        if (prevMode === 'docked') {
          measureDockedGeometry();
        } else {
          // Ensure full-w & float-right are freshly synced to layout viewport before expanding
          const home = getHomeRect();
          if (home.width > 0) {
            shell.style.setProperty('--ftb-full-w', `${home.width.toFixed(2)}px`);
            shell.style.setProperty('--ftb-float-right', `${home.right.toFixed(2)}px`);
          }
          shell.style.setProperty('--ftb-float-top', `${getFloatTop()}px`);
        }
        mode = 'expanded';
        expandedAtScrollY = window.scrollY;
        shell.classList.remove('is-redocking', 'is-collapsed');
        shell.classList.add('is-floating', 'is-expanded', 'is-morphing');
        // Ensure inline collapse button fits cleanly on 1 single horizontal row without overflow
        fitBarHorizontally();
        finishMorphLater(MORPH_MS);
        return;
      }

      // D. Floating (Collapsed or Expanded) -> Docked at top of page:
      // Live per-frame rAF glide tracks slot's EXACT moving rect during scroll so handoff is 0.00px!
      if (next === 'docked') {
        mode = 'docked';
        const startTop = shell.getBoundingClientRect().top;
        const home0 = getHomeRect();

        if (home0.width > 0) {
          shell.style.setProperty('--ftb-full-w', `${home0.width.toFixed(2)}px`);
          shell.style.setProperty('--ftb-float-right', `${home0.right.toFixed(2)}px`);
        }

        // If already expanded AND practically flush with its home slot (<= 1.5px), release instantly
        if (prevMode === 'expanded' && Math.abs(startTop - home0.top) <= 1.5) {
          releaseToStaticDock();
          return;
        }

        const duration = prevMode === 'collapsed' ? REDOCK_FROM_COLLAPSED_MS : REDOCK_FROM_EXPANDED_MS;

        // Lock current top before switching to is-redocking (which hides collapseBtn & turns off CSS top transition)
        shell.style.setProperty('--ftb-float-top', `${startTop.toFixed(2)}px`);
        shell.classList.add('is-morphing', 'is-redocking');
        fitBarHorizontally();
        void shell.offsetWidth;
        shell.classList.remove('is-collapsed');
        shell.classList.add('is-expanded');

        const t0 = performance.now();
        const stepRedock = (now) => {
          if (mode !== 'docked') {
            redockRafId = null;
            return;
          }
          const u = Math.min(1, (now - t0) / duration);
          // Smooth velvety deceleration matching --ftb-redock-ease (zero overshoot)
          const eased = 1 - Math.pow(1 - u, 3.5);
          const liveHome = getHomeRect();
          const curTop = startTop + (liveHome.top - startTop) * eased;

          shell.style.setProperty('--ftb-float-top', `${curTop.toFixed(2)}px`);
          shell.style.setProperty('--ftb-float-right', `${liveHome.right.toFixed(2)}px`);
          if (liveHome.width > 0) {
            shell.style.setProperty('--ftb-full-w', `${liveHome.width.toFixed(2)}px`);
          }

          if (u < 1) {
            redockRafId = requestAnimationFrame(stepRedock);
          } else {
            redockRafId = null;
            // Final frame sits at exact 0.00px parity with static slot -> seamless release!
            releaseToStaticDock();
          }
        };
        redockRafId = requestAnimationFrame(stepRedock);
      }
    }

    function evaluateDock() {
      const floatTop = getFloatTop();
      const homeTop = slot.getBoundingClientRect().top + cachedMt;

      // Hysteresis anchored around floatTop so the floating bar & home slot meet seamlessly
      const shouldFloat =
        mode === 'docked'
          ? (window.scrollY > 12 && homeTop < floatTop - 10)
          : (window.scrollY > 6 && homeTop < floatTop - 2);

      if (!shouldFloat) {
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

    // Collapse pill -> shrinks same shell back into orange pill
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

    // Sync floating width/right & single-row compression when sidebar toggles or window resizes
    function syncResponsiveWidth() {
      if (mode === 'docked' && redockRafId === null) {
        fitBarHorizontally();
        slot.style.minHeight = '';
      } else {
        const home = getHomeRect();
        if (home.width > 0) {
          shell.style.setProperty('--ftb-full-w', `${home.width.toFixed(2)}px`);
          shell.style.setProperty('--ftb-float-right', `${home.right.toFixed(2)}px`);
          fitBarHorizontally();
          const h = bar.getBoundingClientRect().height;
          if (h > 0) {
            shell.style.setProperty('--ftb-full-h', `${h.toFixed(2)}px`);
            slot.style.minHeight = `${(h + cachedMt + cachedMb).toFixed(2)}px`;
          }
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

    // Live ResizeObserver on slot: instantly compresses/expands bar horizontally as sidebar animates!
    if (typeof ResizeObserver !== 'undefined') {
      let roRaf = null;
      const ro = new ResizeObserver(() => {
        if (roRaf !== null) return;
        roRaf = requestAnimationFrame(() => {
          roRaf = null;
          syncResponsiveWidth();
        });
      });
      ro.observe(slot);
    }

    // Re-fit ONLY when structural visibility toggles (e.g. Livestream Tab 2 Account Type `d-none`),
    // NEVER when dropdown `.open` / `.active` classes change!
    const barVisMo = new MutationObserver((mutations) => {
      if (hasOpenDropdownMenu(bar)) return;
      const hasVisibilityToggle = mutations.some((m) => {
        if (m.type !== 'attributes' || !m.target) return false;
        const oldCls = m.oldValue || '';
        const newCls = m.target.className || '';
        const hadDNone = /\bd-none\b/.test(oldCls);
        const hasDNone = /\bd-none\b/.test(newCls);
        return hadDNone !== hasDNone;
      });
      if (!hasVisibilityToggle) return;
      requestAnimationFrame(() => {
        fitBarHorizontally();
        if (mode !== 'docked') {
          const h = bar.getBoundingClientRect().height;
          if (h > 0) {
            shell.style.setProperty('--ftb-full-h', `${h.toFixed(2)}px`);
            slot.style.minHeight = `${(h + cachedMt + cachedMb).toFixed(2)}px`;
          }
        }
      });
    });
    barVisMo.observe(bar, { attributes: true, attributeFilter: ['class'], attributeOldValue: true, subtree: true });

    // Re-sync width when sidebar collapses/expands
    const bodyMo = new MutationObserver(() => {
      setTimeout(syncResponsiveWidth, 260);
    });
    bodyMo.observe(document.body, { attributes: true, attributeFilter: ['class'] });

    document.addEventListener('bilangchange', () => {
      refreshLang();
      requestAnimationFrame(fitBarHorizontally);
    });

    refreshLang();
    fitBarHorizontally();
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
