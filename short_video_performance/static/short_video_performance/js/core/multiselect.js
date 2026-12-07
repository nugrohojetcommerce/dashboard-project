/**
 * Reusable Multi-Select Dropdown Controller using event delegation.
 * Keeps trigger labels synced and supports instant client-side option search.
 */
export class MultiSelectGroup {
  constructor(rootEl, onChange = null) {
    this.root = rootEl;
    this.onChange = onChange;
    this.widgets = new Map();

    this.root.querySelectorAll('.svp-ms').forEach((el) => {
      const name = el.dataset.ms;
      this.widgets.set(name, el);
      this._bindWidget(el, name);
      this.updateLabel(name);
    });

    document.addEventListener('click', (e) => {
      if (!e.target.closest('.svp-ms')) {
        this.closeAll();
      }
    });
  }

  _bindWidget(el, name) {
    const trigger = el.querySelector('.svp-ms-trigger');
    const searchInput = el.querySelector('.svp-ms-search input');

    trigger?.addEventListener('click', (e) => {
      e.stopPropagation();
      const wasOpen = el.classList.contains('open');
      this.closeAll();
      if (!wasOpen) {
        el.classList.add('open');
        searchInput?.focus();
      }
    });

    el.addEventListener('change', (e) => {
      if (e.target.matches('input[type="checkbox"]')) {
        this.updateLabel(name);
        if (this.onChange) this.onChange(name, this.getValues(name));
      }
    });

    el.addEventListener('click', (e) => {
      const actionBtn = e.target.closest('[data-ms-action]');
      if (!actionBtn) return;
      const action = actionBtn.dataset.msAction;
      const boxes = el.querySelectorAll('.svp-ms-list input[type="checkbox"]');
      boxes.forEach((cb) => {
        cb.checked = action === 'all';
      });
      this.updateLabel(name);
      if (this.onChange) this.onChange(name, this.getValues(name));
    });

    searchInput?.addEventListener('input', (e) => {
      const q = e.target.value.trim().toLowerCase();
      el.querySelectorAll('.svp-ms-item').forEach((item) => {
        const text = item.textContent.toLowerCase();
        item.style.display = !q || text.includes(q) ? '' : 'none';
      });
    });
  }

  closeAll() {
    this.widgets.forEach((el) => el.classList.remove('open'));
  }

  getValues(name) {
    const el = this.widgets.get(name);
    if (!el) return [];
    const checked = Array.from(el.querySelectorAll('.svp-ms-list input[type="checkbox"]:checked')).map((cb) => cb.value);
    const total = el.querySelectorAll('.svp-ms-list input[type="checkbox"]').length;
    // All selected == no restriction (empty array)
    return checked.length === total ? [] : checked;
  }

  updateLabel(name) {
    const el = this.widgets.get(name);
    if (!el) return;
    const textEl = el.querySelector('.svp-ms-trigger-text');
    if (!textEl) return;

    const boxes = el.querySelectorAll('.svp-ms-list input[type="checkbox"]');
    const checked = Array.from(boxes).filter((cb) => cb.checked);
    const defaults = {
      brand: 'All Brands',
      brand_group: 'All Brand Groups',
      platform: 'All Platforms',
    };

    if (checked.length === 0 || checked.length === boxes.length) {
      textEl.textContent = defaults[name] || 'All';
    } else if (checked.length === 1) {
      textEl.textContent = checked[0].closest('label')?.textContent.trim() || checked[0].value;
    } else {
      textEl.textContent = `${checked.length} selected`;
    }
  }
}
