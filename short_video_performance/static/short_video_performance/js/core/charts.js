/**
 * Chart.js lifecycle helper that cleanly manages instances and syncs with base.html's BITheme.
 */
export class ChartManager {
  constructor() {
    this.instances = new Map();
    this.renderCallbacks = new Map();
    this.observers = new Map();

    document.addEventListener('bithemechange', () => {
      this.renderCallbacks.forEach((cb) => {
        try { cb(); } catch (_) { /* ignore */ }
      });
    });
  }

  getThemeColors() {
    if (window.BITheme && typeof window.BITheme.getColors === 'function') {
      return window.BITheme.getColors();
    }
    const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
    return {
      text: isDark ? '#F8FAFC' : '#0F172A',
      textMuted: isDark ? '#94A3B8' : '#64748B',
      grid: isDark ? 'rgba(255,255,255,0.08)' : 'rgba(15,23,42,0.07)',
    };
  }

  render(canvasId, configFactory) {
    const canvas = document.getElementById(canvasId);
    if (!canvas || typeof window.Chart === 'undefined') return null;

    const draw = () => {
      const existing = this.instances.get(canvasId);
      if (existing) existing.destroy();
      const colors = this.getThemeColors();
      const config = configFactory(colors);
      const chart = new window.Chart(canvas.getContext('2d'), config);
      this.instances.set(canvasId, chart);

      if (typeof ResizeObserver !== 'undefined' && canvas.parentElement) {
        const prevObs = this.observers.get(canvasId);
        if (prevObs) prevObs.disconnect();
        const obs = new ResizeObserver(() => {
          const inst = this.instances.get(canvasId);
          if (inst) {
            try { inst.resize(); } catch (_) { /* ignore */ }
          }
        });
        obs.observe(canvas.parentElement);
        this.observers.set(canvasId, obs);
      }

      return chart;
    };

    this.renderCallbacks.set(canvasId, draw);
    return draw();
  }
}
