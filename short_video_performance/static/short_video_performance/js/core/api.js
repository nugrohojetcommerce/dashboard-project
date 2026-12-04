/**
 * Lightweight API client with per-channel AbortController so rapid filter changes
 * cancel stale in-flight requests and prevent out-of-order UI renders.
 */
export class ApiClient {
  constructor() {
    this.controllers = new Map();
  }

  buildUrl(baseUrl, params = {}) {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([key, value]) => {
      if (value === null || value === undefined || value === '') return;
      if (Array.isArray(value)) {
        if (value.length > 0) qs.set(key, value.join(','));
      } else {
        qs.set(key, String(value));
      }
    });
    const str = qs.toString();
    return str ? `${baseUrl}?${str}` : baseUrl;
  }

  async getJson(channel, baseUrl, params = {}) {
    const prev = this.controllers.get(channel);
    if (prev) prev.abort();

    const controller = new AbortController();
    this.controllers.set(channel, controller);

    const url = this.buildUrl(baseUrl, params);
    const res = await fetch(url, {
      method: 'GET',
      credentials: 'same-origin',
      headers: { Accept: 'application/json' },
      signal: controller.signal,
    });

    if (!res.ok) {
      let msg = `Request failed (${res.status})`;
      try {
        const body = await res.json();
        if (body && body.message) msg = body.message;
      } catch (_) { /* ignore non-JSON body */ }
      throw new Error(msg);
    }

    return res.json();
  }
}
