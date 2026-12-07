/**
 * Jetcommerce Bilingual Engine (EN / ID)
 * Lightweight client-side i18n persisted in localStorage.
 * Elements declare data-i18n="key" or data-i18n-placeholder="key".
 */
(function (window) {
  'use strict';

  const LANG_KEY = 'jetcommerce-bi-lang';

  const DICT = {
    en: {
      // Sidebar Groups & Items
      'nav.group.brand': 'Brand Performance',
      'nav.group.social': 'Social Commerce',
      'nav.group.data': 'Data Management',
      'nav.sales': 'Sales Dashboard',
      'nav.double_date': 'Double Date Leaderboard',
      'nav.periodic': 'Periodic Reports',
      'nav.livestream': 'Livestream Performance',
      'nav.product_mapping': 'Product Mapping',
      'nav.target_management': 'Target Management',
      'nav.admin': 'Administrator',

      // Navbar & Profile
      'navbar.fullscreen': 'Toggle Fullscreen',
      'navbar.theme': 'Toggle Light/Dark Theme',
      'profile.brands': 'Brands',
      'profile.edit': 'Edit Profile',
      'profile.password': 'Password',
      'profile.language': 'Interface Language',
      'profile.language_desc': 'Switch dashboard labels between English and Bahasa Indonesia',
      'profile.signout': 'Sign Out',

      // Sales Dashboard (Summary Pilot)
      'bp2.tab.summary': 'Summary',
      'bp2.tab.analytics': 'Analytics',
      'bp2.dim.brand': 'Brand',
      'bp2.dim.brand_group': 'Brand Group',
      'bp2.filter.apply': 'Apply',
      'bp2.filter.reset': 'Reset filters',
      'bp2.filter.export': 'Export',
      'bp2.sec.sales_summary': 'Sales Summary & Pacing',
      'bp2.sec.sales_summary_desc': 'Month-to-date target velocity and today\'s revenue pulse',
      'bp2.sec.trajectory': 'Trajectory & Channel Mix',
      'bp2.sec.trajectory_desc': 'Daily MTD vs M-1 comparison, brand share, and marketplace distribution',
      'bp2.sec.health': 'Portfolio Health, Anomalies & Order Leakage',
      'bp2.sec.health_desc': 'Top/bottom performers, gross-to-net conversion, anomaly watch, and cancellation root causes',
      'bp2.sec.tables': 'Brand Leaderboard & Metrics Matrix',
      'bp2.sec.tables_desc': 'Ranked brand standings and cross-platform metric table',
      'bp2.kpi.mtd_nmv': 'MTD Actual NMV',
      'bp2.kpi.mtd_target': 'MTD Target NMV',
      'bp2.kpi.achievement': 'Target Achievement',
      'bp2.kpi.runrate': 'Projected Run-rate NMV',
      'bp2.chart.daily_trend': 'Daily Trend — MTD vs M-1',
      'bp2.chart.brand_share': 'NMV Share by Brand',
      'bp2.chart.platform': 'Platform Contribution',
      'bp2.cancel.lost_gmv': 'Total Lost GMV',
      'bp2.cancel.orders': 'Cancelled Orders',
      'bp2.cancel.rate': 'Cancellation Rate',
      'bp2.cancel.seller': 'Avoidable Loss (Seller)',
      'bp2.table.leaderboard': 'MTD Brand Leaderboard',
      'bp2.table.matrix': 'Executive Performance Matrix',
    },
    id: {
      // Sidebar Groups & Items
      'nav.group.brand': 'Performa Brand',
      'nav.group.social': 'Social Commerce',
      'nav.group.data': 'Manajemen Data',
      'nav.sales': 'Dashboard Penjualan',
      'nav.double_date': 'Leaderboard Double Date',
      'nav.periodic': 'Laporan Periodik',
      'nav.livestream': 'Performa Livestream',
      'nav.product_mapping': 'Pemetaan Produk',
      'nav.target_management': 'Manajemen Target',
      'nav.admin': 'Administrator',

      // Navbar & Profile
      'navbar.fullscreen': 'Layar Penuh',
      'navbar.theme': 'Ganti Tema Terang/Gelap',
      'profile.brands': 'Brand',
      'profile.edit': 'Edit Profil',
      'profile.password': 'Kata Sandi',
      'profile.language': 'Bahasa Antarmuka',
      'profile.language_desc': 'Ganti label dashboard antara English dan Bahasa Indonesia',
      'profile.signout': 'Keluar',

      // Sales Dashboard (Summary Pilot)
      'bp2.tab.summary': 'Ringkasan',
      'bp2.tab.analytics': 'Analitik',
      'bp2.dim.brand': 'Brand',
      'bp2.dim.brand_group': 'Grup Brand',
      'bp2.filter.apply': 'Terapkan',
      'bp2.filter.reset': 'Reset filter',
      'bp2.filter.export': 'Ekspor',
      'bp2.sec.sales_summary': 'Ringkasan Penjualan & Pacing',
      'bp2.sec.sales_summary_desc': 'Kecepatan pencapaian target MTD dan denyut penjualan hari ini',
      'bp2.sec.trajectory': 'Tren Penjualan & Komposisi Channel',
      'bp2.sec.trajectory_desc': 'Perbandingan harian MTD vs bulan lalu, porsi brand, dan distribusi marketplace',
      'bp2.sec.health': 'Kesehatan Portofolio, Anomali & Pembatalan',
      'bp2.sec.health_desc': 'Performer tertinggi/terendah, konversi gross-to-net, pantauan anomali, dan analisis pembatalan',
      'bp2.sec.tables': 'Leaderboard Brand & Matriks Metrik',
      'bp2.sec.tables_desc': 'Peringkat brand MTD dan tabel metrik lintas platform',
      'bp2.kpi.mtd_nmv': 'Aktual NMV (MTD)',
      'bp2.kpi.mtd_target': 'Target NMV (MTD)',
      'bp2.kpi.achievement': 'Pencapaian Target',
      'bp2.kpi.runrate': 'Proyeksi Run-rate NMV',
      'bp2.chart.daily_trend': 'Tren Harian — MTD vs Bulan Lalu',
      'bp2.chart.brand_share': 'Kontribusi NMV per Brand',
      'bp2.chart.platform': 'Kontribusi Marketplace',
      'bp2.cancel.lost_gmv': 'Total GMV Hilang',
      'bp2.cancel.orders': 'Pesanan Dibatalkan',
      'bp2.cancel.rate': 'Rasio Pembatalan',
      'bp2.cancel.seller': 'Kerugian Internal (Seller)',
      'bp2.table.leaderboard': 'Leaderboard Brand MTD',
      'bp2.table.matrix': 'Matriks Performa Eksekutif',
    }
  };

  function getStoredLang() {
    try {
      const saved = localStorage.getItem(LANG_KEY);
      if (saved === 'en' || saved === 'id') return saved;
    } catch (e) {}
    return 'en';
  }

  function translate(key, fallback) {
    const lang = window.BII18n ? window.BII18n.current : getStoredLang();
    return (DICT[lang] && DICT[lang][key]) || (DICT.en && DICT.en[key]) || fallback || key;
  }

  function applyDom(lang) {
    document.documentElement.setAttribute('lang', lang);
    document.querySelectorAll('[data-i18n]').forEach(el => {
      const key = el.getAttribute('data-i18n');
      const val = (DICT[lang] && DICT[lang][key]) || (DICT.en && DICT.en[key]);
      if (val) el.textContent = val;
    });
    document.querySelectorAll('[data-i18n-placeholder]').forEach(el => {
      const key = el.getAttribute('data-i18n-placeholder');
      const val = (DICT[lang] && DICT[lang][key]) || (DICT.en && DICT.en[key]);
      if (val) el.setAttribute('placeholder', val);
    });
    document.querySelectorAll('[data-lang-choice]').forEach(btn => {
      const active = btn.getAttribute('data-lang-choice') === lang;
      btn.classList.toggle('active', active);
      btn.setAttribute('aria-pressed', active ? 'true' : 'false');
    });
  }

  window.BII18n = {
    current: getStoredLang(),
    t: translate,
    extend: function (lang, entries) {
      if (!DICT[lang]) DICT[lang] = {};
      Object.assign(DICT[lang], entries);
      applyDom(window.BII18n.current);
    },
    apply: function (lang) {
      const next = lang === 'id' ? 'id' : 'en';
      window.BII18n.current = next;
      try { localStorage.setItem(LANG_KEY, next); } catch (e) {}
      applyDom(next);
      document.dispatchEvent(new CustomEvent('bilangchange', { detail: { lang: next } }));
    },
    toggle: function () {
      window.BII18n.apply(window.BII18n.current === 'en' ? 'id' : 'en');
    }
  };

  document.addEventListener('DOMContentLoaded', function () {
    applyDom(window.BII18n.current);
  });
})(window);
