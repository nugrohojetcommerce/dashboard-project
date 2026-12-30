"""
Bilingual (EN / ID) Structured Content for the Jetcommerce BI Dashboard Guide Book.

Tone: Objective, factual, plain-language internal documentation.
No marketing copy, no buzzwords, no raw SQL/database table names.
"""
from __future__ import annotations

from typing import Any


GUIDE_META: dict[str, Any] = {
    "version": "v2.6",
    "last_updated": "30 Dec 2026",
    "title_en": "Jetcommerce BI Dashboard Guide Book",
    "title_id": "Panduan Dashboard BI Jetcommerce",
    "subtitle_en": (
        "Reference guide explaining the pages, available data, controls, metric formulas, "
        "and how to read reports in the Jetcommerce BI Dashboard."
    ),
    "subtitle_id": (
        "Panduan referensi mengenai halaman yang tersedia, cakupan data, cara penggunaan filter dan fitur, "
        "rumus metrik, serta cara membaca laporan di Jetcommerce BI Dashboard."
    ),
    "platforms": ["Shopee", "TikTok Shop", "Tokopedia", "Lazada"],
    "audience_en": "Brand Managers · Key Account Managers · Commercial · BI Team · Operations",
    "audience_id": "Brand Manager · Key Account Manager · Commercial · Tim BI · Operasional",
}


TOC_GROUPS_META: list[dict[str, str]] = [
    {"key": "foundations", "label_en": "Overview", "label_id": "Dasar"},
    {"key": "modules", "label_en": "Pages & Modules", "label_id": "Halaman & Modul"},
    {"key": "reference", "label_en": "Reference", "label_id": "Referensi"},
]


GUIDE_CHAPTERS: list[dict[str, Any]] = [
    {
        "id": "ch-overview",
        "group": "foundations",
        "num": "01",
        "title_en": "Dashboard overview & structure",
        "title_id": "Ringkasan & struktur dashboard",
        "scope_en": "Menu groups, marketplace coverage & when to use each page",
        "scope_id": "Kelompok menu, cakupan platform & kapan memakai tiap halaman",
        "summary_en": (
            "Jetcommerce BI Dashboard is an internal web application for monitoring e-commerce sales, "
            "Double Date campaigns, Social Commerce (Livestream, Short Video, Affiliate), and brand master data "
            "across Shopee, TikTok Shop, Tokopedia, and Lazada. The application is organized into three menu groups."
        ),
        "summary_id": (
            "Jetcommerce BI Dashboard adalah aplikasi internal untuk memantau data penjualan e-commerce, "
            "campaign Double Date, Social Commerce (Livestream, Short Video, Affiliate), serta master data brand "
            "di Shopee, TikTok Shop, Tokopedia, dan Lazada. Aplikasi ini dibagi menjadi tiga kelompok menu."
        ),
        "diagram": "ecosystem",
        "pillars": [
            {
                "badge_en": "Group 01",
                "badge_id": "Menu 01",
                "name_en": "Brand Performance",
                "name_id": "Performa Brand",
                "desc_en": (
                    "Sales performance tracking: MTD summary, deep-dive analytics across 6 tabs, "
                    "Double Date campaign monitoring, and periodic sales tables."
                ),
                "desc_id": (
                    "Pemantauan performa penjualan: ringkasan MTD, analitik mendalam di 6 tab, "
                    "monitoring campaign Double Date, dan tabel laporan periodik."
                ),
                "modules_en": "Sales Dashboard · Double Date Leaderboard · Periodic Reports",
                "modules_id": "Dashboard Penjualan · Leaderboard Double Date · Laporan Periodik",
            },
            {
                "badge_en": "Group 02",
                "badge_id": "Menu 02",
                "name_en": "Social Commerce",
                "name_id": "Social Commerce",
                "desc_en": (
                    "Sales and traffic performance from Livestream broadcasts, Short Videos, "
                    "and Affiliate accounts on Shopee and TikTok."
                ),
                "desc_id": (
                    "Data penjualan dan traffic dari siaran Livestream, Short Video, "
                    "serta akun Affiliate di Shopee dan TikTok."
                ),
                "modules_en": "Livestream · Short Video · Affiliate Performance",
                "modules_id": "Livestream · Short Video · Performa Affiliate",
            },
            {
                "badge_en": "Group 03",
                "badge_id": "Menu 03",
                "name_en": "Data Management",
                "name_id": "Manajemen Data",
                "desc_en": (
                    "Input and maintenance pages for SKU category mapping "
                    "and daily/monthly sales targets per brand and platform."
                ),
                "desc_id": (
                    "Halaman untuk mengelola pemetaan kategori SKU "
                    "dan target penjualan harian/bulanan per brand dan platform."
                ),
                "modules_en": "Product Mapping · Target Management",
                "modules_id": "Pemetaan Produk · Manajemen Target",
            },
        ],
        "cadence": [
            {
                "freq_en": "Daily check",
                "freq_id": "Cek harian",
                "where_en": "Sales Summary, Double Date (during campaigns)",
                "where_id": "Sales Summary, Double Date (saat hari campaign)",
                "goal_en": "Review MTD NMV against target, check Rebate status, and spot sudden drops in orders or spikes in cancellations.",
                "goal_id": "Cek capaian NMV MTD terhadap target, status Rebate, dan perubahan mendadak pada jumlah order atau pembatalan.",
            },
            {
                "freq_en": "Weekly review",
                "freq_id": "Review mingguan",
                "where_en": "Sales Analytics (6 tabs), Social Commerce",
                "where_id": "Sales Analytics (6 tab), Social Commerce",
                "goal_en": "Inspect underperforming SKUs, cancellation reasons, COD cancel areas, city channel gaps, and Live/Video/Affiliate efficiency.",
                "goal_id": "Periksa SKU dengan diskon tinggi namun NMV rendah, alasan pembatalan, area COD bermasalah, celah channel per kota, serta efisiensi Live/Video/Affiliate.",
            },
            {
                "freq_en": "Monthly planning",
                "freq_id": "Perencanaan bulanan",
                "where_en": "Geo & District, Periodic Reports, Data Management",
                "where_id": "Geo & District, Laporan Periodik, Manajemen Data",
                "goal_en": "Compare city performance, categorize newly launched SKUs in Product Mapping, set next month's targets, and export closing reports.",
                "goal_id": "Bandingkan performa antar kota, petakan kategori SKU baru di Product Mapping, input target bulan berikutnya, dan ekspor laporan bulanan.",
            },
        ],
    },
    {
        "id": "ch-navigation",
        "group": "foundations",
        "num": "02",
        "title_en": "Navigation, filters & shared controls",
        "title_id": "Navigasi, filter & kontrol bersama",
        "scope_en": "Filter bar, brand access, Confidential Mode, AI Insights & exports",
        "scope_id": "Filter bar, hak akses brand, Mode Rahasia, AI Insights & ekspor",
        "summary_en": (
            "All dashboard pages share the same sidebar navigation, top bar utilities, filter behavior, "
            "and export tools. Below is how each shared control works."
        ),
        "summary_id": (
            "Seluruh halaman dashboard menggunakan navigasi sidebar, tombol top bar, perilaku filter, "
            "dan fitur ekspor yang sama. Berikut fungsi masing-masing kontrol."
        ),
        "cards": [
            {
                "title_en": "Filter bar, date range & floating auto-collapse",
                "title_id": "Filter bar, rentang tanggal & floating auto-collapse",
                "body_en": (
                    "Choose Brand or Brand Group, filter by platform, and pick either a preset (7D, 14D, 30D, MTD, Last M) or any custom Start–End date range. "
                    "When you scroll down a page, the filter topbar automatically collapses into a compact floating pill below the navbar so charts stay unobstructed; "
                    "click the pill to expand filters anywhere on the page, or scroll back to the top to auto-dock it in place."
                ),
                "body_id": (
                    "Pilih dimensi Brand atau Brand Group, filter platform, lalu pilih preset (7D, 14D, 30D, MTD, Last M) atau rentang tanggal Start–End kustom. "
                    "Saat halaman di-scroll ke bawah, filter topbar otomatis mengecil menjadi floating pill ringkas di bawah navbar agar grafik tidak tertutup; "
                    "klik pill untuk membuka filter di mana saja, atau scroll kembali ke paling atas agar otomatis kembali ke posisi asalnya."
                ),
                "shots": [
                    {
                        "src": "img/guide/feat_filter_topbar.png",
                        "cap_en": "Docked Filter Topbar — Date Range, Quick Presets & Multi-Selects",
                        "cap_id": "Filter Topbar di Posisi Atas — Rentang Tanggal, Preset & Multi-Select",
                    },
                    {
                        "src": "img/guide/feat_floating_filter.png",
                        "cap_en": "Floating Collapsed Filter Pill while scrolled down — click to expand",
                        "cap_id": "Floating Pill Ringkas saat scroll ke bawah — klik untuk expand",
                    },
                ],
            },
            {
                "title_en": "Interactive growth comparison tooltips",
                "title_id": "Tooltip interaktif detail perbandingan growth",
                "body_en": (
                    "Hover over any growth badge (DoD, 7D Avg, M-1, or Preceding Period) in Sales Summary or Sales Analytics to inspect the exact "
                    "current date range vs baseline date range and values behind the percentage. "
                    "Click the badge to pin the popover open while reviewing numbers, and press Esc or click outside to close."
                ),
                "body_id": (
                    "Arahkan kursor ke badge growth mana pun (DoD, 7D Avg, M-1, atau Periode Sebelumnya) di Sales Summary maupun Sales Analytics "
                    "untuk melihat rentang tanggal aktif vs tanggal pembanding beserta angkanya. "
                    "Klik badge untuk menyematkan (pin) popover saat membaca angka, lalu tekan Esc atau klik di luar untuk menutup."
                ),
                "shot": {
                    "src": "img/guide/feat_growth_tooltip.png",
                    "cap_en": "Pinned Growth Comparison Popover — exact Current vs Baseline dates",
                    "cap_id": "Popover Detail Growth (Tersemat) — rentang tanggal Aktif vs Pembanding",
                },
            },
            {
                "title_en": "Brand access & Confidential Mode",
                "title_id": "Hak akses brand & Mode Rahasia (Confidential)",
                "body_en": (
                    "Data is restricted to the brands assigned to each user account; Administrators can view all brands. "
                    "Confidential Mode in the top bar masks Rupiah values and order counts across KPIs, tables, charts, and tooltips "
                    "for screen sharing or presentations."
                ),
                "body_id": (
                    "Data dibatasi sesuai daftar brand yang terhubung dengan akun pengguna; Administrator dapat melihat semua brand. "
                    "Mode Rahasia (Confidential Mode) di top bar menyamarkan angka Rupiah dan jumlah order di KPI, tabel, grafik, dan tooltip "
                    "saat berbagi layar atau presentasi."
                ),
            },
            {
                "title_en": "AI Insights, theme, language & exports",
                "title_id": "AI Insights, tema, bahasa & ekspor data",
                "body_en": (
                    "Open AI Insights from the floating button for a structured summary based on active filters. "
                    "Switch Light/Dark theme or EN/ID language from the top navbar, press '/' to focus table search, "
                    "and use Excel (.xlsx) or Copy-to-Sheets on supported tables."
                ),
                "body_id": (
                    "Buka AI Insights dari tombol mengambang untuk ringkasan tertulis sesuai filter aktif. "
                    "Ganti tema Terang/Gelap atau bahasa EN/ID dari navbar atas, tekan '/' untuk pencarian tabel, "
                    "dan gunakan ekspor Excel (.xlsx) atau Copy-to-Sheets pada tabel yang mendukung."
                ),
            },
        ],
    },
    {
        "id": "ch-sales-summary",
        "group": "modules",
        "num": "03",
        "title_en": "Sales Dashboard — Summary (MTD & Custom Period)",
        "title_id": "Dashboard Penjualan — Summary (MTD & Periode Kustom)",
        "scope_en": "Adaptive MTD/Period KPIs, Rebate diagnostic rules, Payment/District pulse & leaderboard",
        "scope_id": "KPI MTD/Periode adaptif, aturan diagnosis Rebate, ringkasan Bayar/Kab/Kota & leaderboard",
        "summary_en": (
            "Displays portfolio sales performance in two adaptive modes: Month-to-Date (default, with Today pulse, D-1/7D benchmarks, and monthly run-rate) "
            "or Custom Date Range (switching automatically to Period totals, Avg Daily NMV, and M-1 / Preceding-Period comparison)."
        ),
        "summary_id": (
            "Menampilkan performa penjualan portofolio dalam dua mode adaptif: Month-to-Date (default, lengkap dengan pulse harian, D-1/7D, dan proyeksi run-rate) "
            "atau Rentang Tanggal Kustom (otomatis beralih ke agregat Periode, Rata-rata NMV Harian, dan pembanding M-1 / Periode Sebelumnya)."
        ),
        "sections": [
            {
                "name_en": "1. Main KPIs & target achievement",
                "name_id": "1. KPI utama & pencapaian target",
                "what_en": "Shows Actual NMV, Target NMV, % Target Achievement against the 100% benchmark, and Projected Run-rate NMV (in MTD mode) or Avg Daily NMV (in custom date ranges).",
                "what_id": "Menampilkan NMV Aktual, Target NMV, % Pencapaian Target dibanding benchmark 100%, serta Proyeksi Run-rate NMV (mode MTD) atau Rata-rata NMV Harian (mode rentang kustom).",
                "how_en": "Compare Target Achievement % with Month Elapsed % in MTD mode. Hover or click any growth badge to inspect the exact date windows being compared.",
                "how_id": "Bandingkan % Pencapaian Target dengan % Hari Berjalan di mode MTD. Arahkan kursor atau klik badge growth untuk mengecek rentang tanggal yang dibandingkan.",
                "shot": {
                    "src": "img/guide/sum_kpi_pacing.png",
                    "layout": "wide",
                    "cap_en": "Sales Summary — 4 Executive KPI Cards & Target Pacing Strip (values blurred)",
                    "cap_id": "Sales Summary — 4 Kartu KPI Utama & Bar Pacing Target (angka diburamkan)",
                },
            },
            {
                "name_en": "2. Rebate & promo diagnostics",
                "name_id": "2. Diagnosis rebate & promo",
                "what_en": "Measures 4 rebate components (Platform Voucher, Platform Discount, Seller Voucher, Seller Discount) as a % of NMV. Includes preset buttons (Total, Platform Only, Seller Only, Voucher Only, Discount Only) and custom multi-component combinations.",
                "what_id": "Mengukur 4 komponen rebate (Voucher Platform, Diskon Platform, Voucher Seller, Diskon Seller) sebagai % terhadap NMV. Tersedia tombol preset (Total, Platform, Seller, Voucher, Diskon) maupun pilihan kombinasi kustom.",
                "how_en": "Check the Signal Orange Verdict Card above the horizontal bar to see the current status (Over-Invest, Aggressive Push, Margin Efficient, or Under-Invest). Click the '? Logic' button to inspect the threshold rules.",
                "how_id": "Lihat Kartu Vonis di atas bar horizontal untuk status belanja promo saat ini (Over-Invest, Aggressive Push, Margin Efficient, atau Under-Invest). Klik tombol '? Logic' untuk melihat rincian aturan ambang batas.",
                "shot": {
                    "src": "img/guide/sum_rebate_diagnostics.png",
                    "layout": "wide",
                    "cap_en": "Rebate & Promo Diagnostics — 4 Components, 5-Combo Strip, Verdict Card & NMV Ratio Bar",
                    "cap_id": "Diagnosis Rebate & Promo — 4 Komponen, Strip 5 Kombinasi, Kartu Vonis & Rasio NMV",
                },
            },
            {
                "name_en": "3. Payment/logistics pulse & 514-district pulse",
                "name_id": "3. Ringkasan pembayaran/logistik & 514 Kab/Kota",
                "what_en": "Summary strips showing COD share and cancel rate, Fast Delivery share, Active Districts (out of 514), Top-10 City Concentration, Regional Tier Split (Jabodetabek / Java Non-Jabo / Ex-Java), and Top 5 Rising vs Cancel-Risk districts.",
                "what_id": "Ringkasan porsi & cancel rate COD, porsi Fast Delivery, jumlah Kab/Kota Aktif (dari 514), Konsentrasi Top-10 Kota, porsi Tier Wilayah (Jabodetabek / Jawa Non-Jabo / Luar Jawa), serta Top 5 Kota Tumbuh Tercepat vs Risiko Cancel.",
                "how_en": "If COD cancel rate increases or a major city appears in the Cancel-Risk list, click 'Open Map' or 'Open District Intelligence' to inspect the full breakdown in Sales Analytics with your date range preserved.",
                "how_id": "Jika cancel rate COD meningkat atau kota besar masuk daftar Risiko Cancel, klik 'Open Map' atau 'Buka Intelijen Wilayah' untuk melihat rinciannya di Sales Analytics dengan rentang tanggal yang langsung terbawa.",
                "shot": {
                    "src": "img/guide/sum_payment_geo_pulse.png",
                    "layout": "wide",
                    "cap_en": "514-District Footprint Pulse — Active Reach, Regional Tiers & Top 5 Rising vs Risk",
                    "cap_id": "Ringkasan 514 Kab/Kota — Jangkauan Aktif, Tier Wilayah & Top 5 Tumbuh vs Risiko",
                },
            },
            {
                "name_en": "4. Brand leaderboard & platform matrix",
                "name_id": "4. Peringkat brand & matriks platform",
                "what_en": "Lists authorized brands sorted by NMV, Target Achievement %, or Period Growth, followed by a cross-platform breakdown table (6 daily+MTD columns in MTD mode; 3 clean Period columns in custom range mode).",
                "what_id": "Menampilkan daftar brand yang dapat diakses berdasarkan NMV, Pencapaian Target %, atau Pertumbuhan Periode, diikuti tabel rincian per platform (6 kolom harian+MTD di mode MTD; 3 kolom Periode ringkas di rentang kustom).",
                "how_en": "Switch the sort mode to 'Growth' to spot smaller brands growing fast or large brands declining relative to the comparison period.",
                "how_id": "Ganti mode urutan ke 'Growth' untuk melihat brand skala menengah yang tumbuh cepat atau brand besar yang mengalami penurunan dibanding periode pembanding.",
                "shot": {
                    "src": "img/guide/sum_leaderboard.png",
                    "layout": "split",
                    "cap_en": "Brand Leaderboard — Top 3 Podium, Ranking Mode Toggle & Table",
                    "cap_id": "Peringkat Brand — Podium Top 3, Pilihan Mode Urutan & Tabel",
                },
            },
        ],
        "rebate_rules": [
            {
                "preset_en": "Total Rebate",
                "preset_id": "Total Rebate",
                "signal_en": "Δpp ≥ +5pp & NMV < +2%",
                "signal_id": "Δpp ≥ +5pp & NMV < +2%",
                "status_en": "Over-Invest (Margin Burn)",
                "status_id": "Over-Invest (Bakar Margin)",
                "tone": "danger",
                "action_en": "Check for overlapping vouchers and discounts; reduce promo depth on SKUs with low volume lift.",
                "action_id": "Periksa promo yang bertumpuk (voucher + diskon coret); kurangi kedalaman promo pada SKU yang tidak naik volumenya.",
            },
            {
                "preset_en": "Total Rebate",
                "preset_id": "Total Rebate",
                "signal_en": "Δpp ≥ +5pp & NMV ≥ +2%",
                "signal_id": "Δpp ≥ +5pp & NMV ≥ +2%",
                "status_en": "Aggressive Push",
                "status_id": "Dorongan Agresif",
                "tone": "accent",
                "action_en": "Sales responded to the promo increase; check net margin and plan tapering after campaign days.",
                "action_id": "Penjualan merespons kenaikan promo; cek net margin dan rencanakan penurunan promo setelah periode campaign.",
            },
            {
                "preset_en": "Total Rebate",
                "preset_id": "Total Rebate",
                "signal_en": "Δpp ≤ -5pp & NMV > -5%",
                "signal_id": "Δpp ≤ -5pp & NMV > -5%",
                "status_en": "Margin Efficient",
                "status_id": "Margin Efisien",
                "tone": "positive",
                "action_en": "Rebate ratio decreased while NMV held steady; keep pricing discipline or reallocate budget to traffic/bundles.",
                "action_id": "Rasio rebate turun sementara NMV bertahan; pertahankan disiplin harga atau alihkan anggaran ke ads/bundling.",
            },
            {
                "preset_en": "Total Rebate",
                "preset_id": "Total Rebate",
                "signal_en": "Δpp ≤ -5pp & NMV ≤ -5%",
                "signal_id": "Δpp ≤ -5pp & NMV ≤ -5%",
                "status_en": "Under-Invest (Volume Risk)",
                "status_id": "Under-Invest (Risiko Volume)",
                "tone": "warn",
                "action_en": "Promo reduction coincided with an NMV drop; re-enable targeted promos on key SKUs.",
                "action_id": "Penurunan promo diikuti penurunan NMV; aktifkan kembali promo selektif pada SKU utama.",
            },
            {
                "preset_en": "Platform Only",
                "preset_id": "Khusus Platform",
                "signal_en": "< 8% NMV (norm: 8–17%)",
                "signal_id": "< 8% NMV (norma: 8–17%)",
                "status_en": "Under-Leveraged Co-Funding",
                "status_id": "Subsidi Belum Maksimal",
                "tone": "warn",
                "action_en": "Platform co-funding is low; nominate top SKUs into Mega Voucher, Flash Sale, and co-funded programs.",
                "action_id": "Porsi subsidi platform masih rendah; daftarkan SKU utama ke Mega Voucher, Flash Sale, dan program co-funded.",
            },
            {
                "preset_en": "Seller Only",
                "preset_id": "Khusus Seller",
                "signal_en": "Δpp ≥ +4pp & NMV < +3% (or ≥ 75% share)",
                "signal_id": "Δpp ≥ +4pp & NMV < +3% (atau porsi ≥ 75%)",
                "status_en": "Seller Burn Guardrail",
                "status_id": "Peringatan Beban Seller",
                "tone": "danger",
                "action_en": "Seller-funded promo burden is high without matching NMV lift; shift more share to platform co-funding and tighten voucher caps.",
                "action_id": "Beban promo dari sisi seller tinggi tanpa kenaikan NMV sepadan; seimbangkan dengan subsidi platform dan batasi kuota voucher.",
            },
        ],
    },
    {
        "id": "ch-sales-analytics",
        "group": "modules",
        "num": "04",
        "title_en": "Sales Dashboard — Analytics (6 sub-tabs)",
        "title_id": "Dashboard Penjualan — Analytics (6 sub-tab)",
        "scope_en": "Overview, Product 4-Quadrant, Cancel Forensics, Payment/Logistics, Geo 514 & Raw Daily",
        "scope_id": "Ringkasan, 4 Kuadran Produk, Forensik Cancel, Bayar/Logistik, Geo 514 & Data Harian",
        "route": "/brand_performance_v2/analytics/",
        "route_label_en": "Open Sales Analytics",
        "route_label_id": "Buka Sales Analytics",
        "summary_en": (
            "Detailed sales analysis split into 6 sub-tabs. Filters selected in the top bar apply to all 6 tabs, "
            "allowing you to trace an issue from overall channel trend down to specific SKUs, cancellation reasons, payment/courier types, or districts."
        ),
        "summary_id": (
            "Analisis penjualan mendalam yang dibagi menjadi 6 sub-tab. Filter yang dipilih di bar atas berlaku di keenam tab, "
            "sehingga Anda dapat menelusuri penyebab perubahan dari tren channel hingga ke SKU, alasan pembatalan, metode bayar/kurir, atau Kab/Kota tertentu."
        ),
        "diagram": "quadrant_and_geo",
        "subtabs": [
            {
                "id": "sub-4-1",
                "code": "4.1",
                "name_en": "Overview & Channels",
                "name_id": "Ringkasan & Channel",
                "what_en": "Daily NMV/GMV chart, BAU vs Payday vs Double Date comparison, Platform Mix & Channel Target Pacing, and the Rebate Diagnostic Card.",
                "what_id": "Grafik NMV/GMV harian, perbandingan hari BAU vs Payday vs Double Date, komposisi Platform & Pacing Target per Channel, serta Kartu Diagnosis Rebate.",
                "interpret_en": "Compare BAU days separately from Double Date/Payday spikes. If total NMV is flat only because campaign days rose while BAU days declined, baseline demand is weakening.",
                "interpret_id": "Pisahkan pembacaan hari BAU dari lonjakan Double Date/Payday. Jika total NMV terlihat stabil hanya karena hari campaign naik sementara hari BAU turun, berarti permintaan reguler sedang melemah.",
                "shot": {
                    "src": "img/guide/ana_overview_pulse.png",
                    "layout": "split",
                    "cap_en": "Overview (4.1) — Commercial Pulse Bento Hub & Rebate Investment",
                    "cap_id": "Ringkasan (4.1) — Bento Hub Performa Utama & Investasi Rebate",
                },
            },
            {
                "id": "sub-4-2",
                "code": "4.2",
                "name_en": "Product Analytics",
                "name_id": "Analitik Produk",
                "what_en": "SKU Pareto concentration (Top 5/10 NMV share), Category breakdown, and the 4-Quadrant Discount vs NMV Matrix.",
                "what_id": "Konsentrasi Pareto SKU (pangsa Top 5/10 NMV), rincian per Kategori, dan Matriks 4 Kuadran Diskon vs NMV.",
                "interpret_en": (
                    "• Q1 (High NMV, Low Discount): Strong organic sellers — maintain stock and avoid unnecessary discounting.\n"
                    "• Q2 (High NMV, High Discount): Volume drivers — monitor net margin and test gradual discount reduction.\n"
                    "• Q3 (Low NMV, Low Discount): Potential upside — test targeted promotions or bundling.\n"
                    "• Q4 (Low NMV, High Discount): Promo burn — reduce deep discounts and review pricing, listing, or bundling."
                ),
                "interpret_id": (
                    "• Q1 (NMV Tinggi, Diskon Rendah): Penjual organik kuat — jaga stok dan hindari diskon berlebih.\n"
                    "• Q2 (NMV Tinggi, Diskon Tinggi): Penggerak volume — pantau net margin dan uji pengurangan diskon bertahap.\n"
                    "• Q3 (NMV Rendah, Diskon Rendah): Potensi dorongan — uji promo selektif atau bundling.\n"
                    "• Q4 (NMV Rendah, Diskon Tinggi): Bakar promo — kurangi diskon besar dan evaluasi harga, listing, atau bundling."
                ),
                "shot": {
                    "src": "img/guide/ana_products_matrix.png",
                    "layout": "split",
                    "cap_en": "Product Analytics (4.2) — SKU Pareto & Discount Efficiency Matrix",
                    "cap_id": "Analitik Produk (4.2) — Pareto SKU & Matriks Efisiensi Diskon",
                },
            },
            {
                "id": "sub-4-3",
                "code": "4.3",
                "name_en": "Cancellation Forensics",
                "name_id": "Forensik Pembatalan",
                "what_en": "Platform cancel comparison, Pareto Top Cancellation Reasons, and fault attribution separating Seller-Fault, Logistics-Fault, and Buyer-Fault cancellations.",
                "what_id": "Perbandingan pembatalan per platform, Pareto Alasan Pembatalan Teratas, dan pengelompokan penyebab: Kesalahan Seller, Logistik, dan Pembeli.",
                "interpret_en": "Prioritize Seller-Fault cancellations (out-of-stock, late dispatch, SLA breach) because they are directly controllable. Escalate recurring Logistics-Fault patterns to courier or marketplace contacts.",
                "interpret_id": "Prioritaskan pembatalan Kesalahan Seller (stok kosong, telat kirim, lewat SLA) karena langsung bisa diperbaiki internal. Eskalasi pola Kesalahan Logistik yang berulang ke pihak kurir atau marketplace.",
                "shot": {
                    "src": "img/guide/ana_cancellation_forensics.png",
                    "layout": "split",
                    "cap_en": "Cancellation Forensics (4.3) — Scorecard, Daily Trajectory & Pareto",
                    "cap_id": "Forensik Pembatalan (4.3) — Scorecard, Tren Harian & Pareto Alasan",
                },
            },
            {
                "id": "sub-4-4",
                "code": "4.4",
                "name_en": "Payment & Logistics (514 Districts & 34 Provinces)",
                "name_id": "Pembayaran & Logistik (514 Kab/Kota & 34 Provinsi)",
                "what_en": (
                    "COD share and COD cancel rate, Paylater AOV comparison, Delivery Category trend (Regular, Regular Hemat, Kargo, Instant/Same Day), "
                    "interactive 514-District & 34-Province Choropleth Map (NMV, Orders, AOV, Cancel %, COD %, Fast Deliv % with Province → District drilldown), "
                    "and Payment × Delivery Risk Heatmap."
                ),
                "what_id": (
                    "Porsi COD dan cancel rate khusus COD, perbandingan AOV Paylater, tren Kategori Pengiriman (Regular, Hemat, Kargo, Instant/Same Day), "
                    "Peta Interaktif 514 Kab/Kota & 34 Provinsi (NMV, Orders, AOV, Cancel %, COD %, Fast Deliv % dengan drilldown Provinsi → Kab/Kota), "
                    "serta Heatmap Risiko Pembayaran × Pengiriman."
                ),
                "interpret_en": "Use the map metrics 'COD %' and 'Cancel %' to locate cities with high COD cancellations, check 'Fast Deliv %' for Instant/Same Day coverage in major cities, and use the Heatmap to spot high-cancel pairs such as COD × Regular Hemat.",
                "interpret_id": "Gunakan metrik peta 'COD %' dan 'Cancel %' untuk menemukan kota dengan pembatalan COD tinggi, cek 'Fast Deliv %' untuk cakupan Instant/Same Day di kota besar, dan gunakan Heatmap untuk menemukan kombinasi berisiko seperti COD × Regular Hemat.",
                "shot": {
                    "src": "img/guide/ana_payment_logistics_map.png",
                    "layout": "wide",
                    "cap_en": "Payment & Logistics (4.4) — 514-District Choropleth Map & Region Rollup",
                    "cap_id": "Pembayaran & Logistik (4.4) — Peta 514 Kab/Kota & Ringkasan Wilayah",
                },
            },
            {
                "id": "sub-4-5",
                "code": "4.5",
                "name_en": "Geo & District Intelligence (514 Districts)",
                "name_id": "Intelijen Geo & Kab/Kota (514 Wilayah)",
                "what_en": (
                    "Two exploration modes: Geo-First (click any of 514 districts to inspect Mini Trend, Channel Split, Local Hero SKUs & SKU White-Space) "
                    "and SKU-First (search or pick any SKU to view its 514-district map, Penetration Index & RSP Realization). "
                    "Also includes Channel Winner map view, Regional Expansion Trend, Channel Mix by Tier, Channel Gap Opportunities (Est. Upside Rp), "
                    "Head-to-Head City Comparison (2–3 cities with Shared vs Local SKUs), and 4-Quadrant City Scatter."
                ),
                "what_id": (
                    "Dua mode eksplorasi: Geo-First (klik salah satu dari 514 Kab/Kota untuk melihat Tren Mini, Channel Split, Local Hero SKU & White-Space SKU) "
                    "dan SKU-First (cari atau pilih SKU untuk melihat peta 514 Kab/Kota, Penetration Index & Realisasi Harga RSP). "
                    "Dilengkapi tampilan peta Juara Channel, Tren Ekspansi Regional, Komposisi Channel per Tier, Peluang Celah Channel (Est. Upside Rp), "
                    "Perbandingan 2–3 Kota Head-to-Head (badge SKU Shared vs Local), dan Scatter 4 Kuadran Kota."
                ),
                "interpret_en": (
                    "• City Quadrants: Cash Cow (High NMV, Low Cancel) = maintain; Bleeding Giant (High NMV, High Cancel) = audit COD, SLA & promos; Hidden Gem (Low NMV, Low Cancel) = candidate for geo-targeted ads; Watchlist = fix fulfillment before scaling spend.\n"
                    "• SKU Penetration Index < 0.70× in a Top-35 city indicates under-penetration relative to national mix.\n"
                    "• Channel Gap (≥8pp below national marketplace share) highlights city-level marketplace upside."
                ),
                "interpret_id": (
                    "• 4 Kuadran Kota: Cash Cow (NMV Tinggi, Cancel Rendah) = pertahankan; Bleeding Giant (NMV Tinggi, Cancel Tinggi) = audit COD, SLA & promo; Hidden Gem (NMV Rendah, Cancel Rendah) = kandidat target geo-ads; Watchlist = benahi pengiriman dulu sebelum tambah budget iklan.\n"
                    "• Penetration Index SKU < 0,70× di kota Top-35 menunjukkan penetrasi SKU tersebut masih di bawah rata-rata nasional.\n"
                    "• Channel Gap (tertinggal ≥8pp dari pangsa nasional) menunjukkan potensi peningkatan di marketplace terkait pada kota tersebut."
                ),
                "shot": {
                    "src": "img/guide/ana_geo_district_map.png",
                    "layout": "wide",
                    "cap_en": "Geo & District Intelligence (4.5) — Interactive 514-District Choropleth Map",
                    "cap_id": "Intelijen Geo & Kab/Kota (4.5) — Peta Interaktif 514 Kab/Kota",
                },
            },
            {
                "id": "sub-4-6",
                "code": "4.6",
                "name_en": "Daily Raw Data",
                "name_id": "Data Mentah Harian",
                "what_en": "Paginated daily aggregated sales table (per Date × Brand × Platform) with search, page-size selector (50/100/250), Copy-to-Sheets, and Excel export.",
                "what_id": "Tabel penjualan harian teragregasi (per Tanggal × Brand × Platform) dengan pencarian, pilihan jumlah baris (50/100/250), Copy-to-Sheets, dan ekspor Excel.",
                "interpret_en": "Use this tab when you need daily tabular figures for reconciliation, offline trackers, or custom pivot tables.",
                "interpret_id": "Gunakan tab ini saat membutuhkan angka harian dalam bentuk tabel untuk rekonsiliasi data, laporan offline, atau pivot kustom di Excel/Sheets.",
                "shot": {
                    "src": "img/guide/ana_raw_daily_table.png",
                    "layout": "split",
                    "cap_en": "Daily Raw Data (4.6) — Paginated Table, Search & Excel/Sheets Export",
                    "cap_id": "Data Mentah Harian (4.6) — Tabel Paginasi, Pencarian & Ekspor Excel/Sheets",
                },
            },
        ],
    },
    {
        "id": "ch-campaign-periodic",
        "group": "modules",
        "num": "05",
        "title_en": "Double Date Leaderboard & Periodic Reports",
        "title_id": "Leaderboard Double Date & Laporan Periodik",
        "scope_en": "Campaign monitoring, TV Mode, hourly velocity, traffic funnel & periodic tables",
        "scope_id": "Monitoring campaign, Mode TV, tren per jam, funnel traffic & tabel periodik",
        "summary_en": (
            "Two separate pages: Double Date Leaderboard for campaign-day tracking (1.1–12.12 and Payday) "
            "and Periodic Reports for structured daily, weekly, or monthly sales tables."
        ),
        "summary_id": (
            "Terdiri dari dua halaman: Leaderboard Double Date untuk pemantauan hari campaign (1.1–12.12 dan Payday) "
            "serta Laporan Periodik untuk tabel penjualan harian, mingguan, atau bulanan."
        ),
        "modules": [
            {
                "name_en": "Double Date Leaderboard",
                "name_id": "Leaderboard Double Date",
                "route": "/double_date/",
                "what_en": (
                    "Campaign tracking page showing Brand Podium & Target Achievement, TV Mode (full-screen display, press Esc to exit), "
                    "Hourly GMV Velocity, Traffic & Conversion Funnel (Visitors, Page Views, CVR), "
                    "Rebate Breakdown, and a Growth Calculation Detail modal (MoM / YoY)."
                ),
                "what_id": (
                    "Halaman pemantauan campaign berisi Podium Brand & Pencapaian Target, Mode TV (tampilan layar penuh, tekan Esc untuk keluar), "
                    "Tren GMV per Jam, Funnel Traffic & Konversi (Pengunjung, Views, CVR), "
                    "Rincian Rebate, serta modal Detail Perhitungan Pertumbuhan (MoM / YoY)."
                ),
                "how_en": (
                    "On campaign days, monitor Hourly GMV across peak slots (00:00–02:00, 12:00, 20:00–23:00). "
                    "If Visitors are high but CVR drops, check voucher quota exhaustion, flash-sale stockouts, or checkout pricing."
                ),
                "how_id": (
                    "Pada hari campaign, pantau GMV per Jam di jam puncak (00:00–02:00, 12:00, 20:00–23:00). "
                    "Jika Pengunjung tinggi tetapi CVR turun, periksa apakah kuota voucher habis, stok flash sale kosong, atau harga kurang kompetitif."
                ),
                "shot": {
                    "src": "img/guide/mod_double_date.png",
                    "layout": "split",
                    "cap_en": "Double Date Leaderboard — Campaign KPIs & Champions Podium",
                    "cap_id": "Leaderboard Double Date — KPI Campaign & Podium Brand",
                },
            },
            {
                "name_en": "Periodic Reports",
                "name_id": "Laporan Periodik",
                "route": "/order_mart/",
                "what_en": (
                    "Multi-period sales report table showing GMV, NMV, Orders, AOV, ASP, Discounts, and Vouchers by brand and platform "
                    "with period comparisons and Excel export."
                ),
                "what_id": (
                    "Tabel laporan penjualan multi-periode untuk GMV, NMV, Orders, AOV, ASP, Diskon, dan Voucher per brand dan platform "
                    "dengan perbandingan periode dan ekspor Excel."
                ),
                "how_en": (
                    "Useful for weekly review decks and monthly closing packs that require side-by-side tabular figures."
                ),
                "how_id": (
                    "Digunakan untuk materi review mingguan dan laporan closing bulanan yang memerlukan perbandingan angka dalam bentuk tabel."
                ),
                "shot": {
                    "src": "img/guide/mod_periodic_reports.png",
                    "layout": "split",
                    "cap_en": "Periodic Reports — Multi-Period Sales Summary & Channel Trajectory",
                    "cap_id": "Laporan Periodik — Ringkasan Penjualan Multi-Periode & Tren Channel",
                },
            },
        ],
    },
    {
        "id": "ch-social-commerce",
        "group": "modules",
        "num": "06",
        "title_en": "Social Commerce (Livestream, Short Video, Affiliate)",
        "title_id": "Social Commerce (Livestream, Short Video, Affiliate)",
        "scope_en": "Funnel metrics (Views → CTR → CTOR → GPM) & affiliate ROI",
        "scope_id": "Metrik funnel (Views → CTR → CTOR → GPM) & ROI affiliate",
        "summary_en": (
            "Three pages tracking sales generated via Livestream, Short Video, and Affiliate accounts on Shopee and TikTok. "
            "Each page includes summary metrics, account-level breakdown, and Verdict & Mitigation cards."
        ),
        "summary_id": (
            "Tiga halaman untuk memantau penjualan dari Livestream, Short Video, dan akun Affiliate di Shopee dan TikTok. "
            "Masing-masing halaman menyediakan ringkasan performa, rincian level akun, serta kartu Vonis & Mitigasi."
        ),
        "diagram": "social_funnel",
        "modules": [
            {
                "name_en": "Livestream Performance",
                "name_id": "Performa Livestream",
                "route": "/livestream/",
                "what_en": (
                    "Summary and Account tabs covering Daily Live GMV (Shopee & TikTok), broadcast efficiency (GPM, CTR, CTOR, CVR), "
                    "Official Brand vs Affiliate host mix, Day-of-Week patterns, and per-host performance details."
                ),
                "what_id": (
                    "Tab Summary dan Account yang mencakup GMV Live harian (Shopee & TikTok), efisiensi siaran (GPM, CTR, CTOR, CVR), "
                    "komposisi Host Official vs Affiliate, pola hari tayang, serta detail performa per host."
                ),
                "how_en": (
                    "Read the funnel in order: Low Views points to hook, schedule, or traffic boost; High Views with Low CTR points to product pinning or host CTA; "
                    "High CTR with Low CTOR points to price, voucher, or stock issues. High GPM identifies hosts or scripts worth adding broadcast hours to."
                ),
                "how_id": (
                    "Baca funnel secara berurutan: Views rendah mengarah pada hook, jadwal, atau boost traffic; Views tinggi dengan CTR rendah mengarah pada pinning produk atau CTA host; "
                    "CTR tinggi dengan CTOR rendah mengarah pada harga, voucher, atau stok. GPM tinggi menunjukkan host/skrip yang efektif untuk ditambah jam tayangnya."
                ),
                "shot": {
                    "src": "img/guide/mod_livestream.png",
                    "layout": "split",
                    "cap_en": "Livestream Performance — Live GMV Pulse, Funnel Metrics & Verdict Cards",
                    "cap_id": "Performa Livestream — Ringkasan GMV Live, Metrik Funnel & Kartu Vonis",
                },
            },
            {
                "name_en": "Short Video Performance",
                "name_id": "Performa Short Video",
                "route": "/short_video_performance/",
                "what_en": (
                    "Summary and Analytics/Account tabs tracking Video GMV, Views, Clicks, Orders, GPM, CTR, CTOR, "
                    "and account rankings."
                ),
                "what_id": (
                    "Tab Summary dan Analitik/Akun untuk memantau GMV Video, Views, Klik, Order, GPM, CTR, CTOR, "
                    "serta peringkat kontribusi akun."
                ),
                "how_en": (
                    "Evaluate videos by GPM (GMV per 1,000 views) and CTOR rather than views alone, "
                    "then prioritize high-converting formats for replication or paid video boost."
                ),
                "how_id": (
                    "Evaluasi video berdasarkan GPM (GMV per 1.000 views) dan CTOR, bukan hanya jumlah views, "
                    "lalu jadikan format berkonversi tinggi sebagai acuan konten berikutnya atau kandidat iklan berbayar."
                ),
                "shot": {
                    "src": "img/guide/mod_short_video.png",
                    "layout": "split",
                    "cap_en": "Short Video Performance — MTD Snapshot, GPM/CTR/CTOR & Contributors",
                    "cap_id": "Performa Short Video — Ringkasan MTD, GPM/CTR/CTOR & Kontributor",
                },
            },
            {
                "name_en": "Affiliate Performance",
                "name_id": "Performa Affiliate",
                "route": "/affiliate/",
                "what_en": (
                    "Summary and Account-level tabs tracking Affiliate Universe vs Affiliates with Sale (Active Rate %), "
                    "GMV source split (Live vs Video vs Showcase/Other), Target Collab vs Open Collab efficiency, "
                    "Commissions, CPS %, ROI, Est. Flat Fee, Refunded GMV, and New Buyers. "
                    "(Note: On TikTok, Account ID is displayed when account names are unavailable.)"
                ),
                "what_id": (
                    "Tab Summary dan Account Level untuk memantau Affiliate Universe vs Affiliate dengan Penjualan (Active Rate %), "
                    "sumber GMV (Live vs Video vs Showcase/Lainnya), efisiensi Target Collab vs Open Collab, "
                    "Komisi, CPS %, ROI, Estimasi Flat Fee, GMV Refund, dan Pembeli Baru. "
                    "(Catatan: Untuk TikTok, Account ID digunakan saat nama akun tidak tersedia.)"
                ),
                "how_en": (
                    "Check Active Rate first—a large Affiliate Universe with low Active Rate indicates products in showcases are not generating active content. "
                    "Compare Target Collab vs Open Collab CPS and ROI to check whether flat-fee deals outperform open commission."
                ),
                "how_id": (
                    "Periksa Active Rate terlebih dahulu—Affiliate Universe besar dengan Active Rate rendah menunjukkan produk di showcase belum menghasilkan konten aktif. "
                    "Bandingkan CPS dan ROI Target Collab vs Open Collab untuk menilai apakah kerja sama flat fee lebih efektif dibanding komisi terbuka."
                ),
                "shot": {
                    "src": "img/guide/mod_affiliate.png",
                    "layout": "split",
                    "cap_en": "Affiliate Performance — Affiliate GMV, Commissions, ROI & Verdict Cards",
                    "cap_id": "Performa Affiliate — GMV Affiliate, Komisi, ROI & Kartu Vonis",
                },
            },
        ],
    },
    {
        "id": "ch-data-management",
        "group": "modules",
        "num": "07",
        "title_en": "Data Management (Product Mapping & Targets)",
        "title_id": "Manajemen Data (Pemetaan Produk & Target)",
        "scope_en": "SKU categorization, Excel bulk import & daily/monthly sales targets",
        "scope_id": "Kategorisasi SKU, impor massal Excel & input target harian/bulanan",
        "summary_en": (
            "Two maintenance pages used to keep SKU categories and sales targets up to date so reports and target pacing calculate accurately."
        ),
        "summary_id": (
            "Dua halaman pemeliharaan data untuk menjaga kategori SKU dan target penjualan tetap akurat agar laporan dan pacing target terhitung dengan benar."
        ),
        "modules": [
            {
                "name_en": "Product Mapping",
                "name_id": "Pemetaan Produk",
                "route": "/data_management/product_mapping/",
                "what_en": (
                    "SKU-to-Category registry supporting single-row edits, multi-row batch assignment, "
                    "category management, template download, and bulk Excel import."
                ),
                "what_id": (
                    "Halaman pemetaan SKU ke Kategori yang mendukung edit per baris, pemetaan massal (batch), "
                    "pengelolaan kategori, unduh template, dan impor massal lewat Excel."
                ),
                "how_en": (
                    "Check 'Unmapped SKUs' regularly—especially after launching new SKUs or bundles—"
                    "so Category Mix and Product Analytics do not accumulate 'Uncategorized' sales."
                ),
                "how_id": (
                    "Periksa daftar SKU yang belum terpetakan secara rutin—terutama setelah rilis SKU atau bundle baru—"
                    "agar penjualan tidak menumpuk di kategori 'Uncategorized' pada Analitik Produk."
                ),
                "shot": {
                    "src": "img/guide/mod_product_mapping.png",
                    "layout": "split",
                    "cap_en": "Product Mapping — Category Completeness, Unmapped Filter & Bulk Table",
                    "cap_id": "Pemetaan Produk — Kelengkapan Kategori, Filter Belum Terpetakan & Tabel",
                },
            },
            {
                "name_en": "Target Management",
                "name_id": "Manajemen Target",
                "route": "/data_management/target_management/",
                "what_en": (
                    "Daily and monthly sales target ledger per Brand × Platform, showing Portfolio Scope, "
                    "Active Combinations, and Schedule Coverage across BAU, Payday, and Double Date days."
                ),
                "what_id": (
                    "Ledger target penjualan harian dan bulanan per Brand × Platform, menampilkan Cakupan Portofolio, "
                    "Kombinasi Aktif, dan Kelengkapan Jadwal untuk hari BAU, Payday, dan Double Date."
                ),
                "how_en": (
                    "Input monthly targets before the start of the month and confirm 100% Schedule Coverage "
                    "so Target Achievement and Pacing figures in Sales Summary and Double Date display accurately."
                ),
                "how_id": (
                    "Masukkan target sebelum awal bulan dan pastikan Cakupan Jadwal 100% "
                    "agar angka Pencapaian Target dan Pacing di Sales Summary serta Double Date terhitung tepat."
                ),
                "shot": {
                    "src": "img/guide/mod_target_management.png",
                    "layout": "split",
                    "cap_en": "Target Management — Aggregate Monthly Target, Schedule Coverage & Ledger",
                    "cap_id": "Manajemen Target — Total Target Bulanan, Cakupan Jadwal & Ledger",
                },
            },
        ],
    },
]


PLAYBOOK_RECIPES: list[dict[str, str]] = [
    {
        "signal_en": "GMV looks healthy, but NMV is falling behind target",
        "signal_id": "GMV terlihat normal, tetapi NMV tertinggal dari target",
        "where_en": "Sales Analytics → Cancellation Forensics + Payment & Logistics",
        "where_id": "Sales Analytics → Forensik Pembatalan + Pembayaran & Logistik",
        "diagnosis_en": "Orders are leaking between checkout (GMV) and completed sales (NMV) due to cancellations or COD returns.",
        "diagnosis_id": "Terjadi kebocoran antara transaksi kotor (GMV) dan pesanan selesai (NMV) akibat pembatalan atau retur COD.",
        "action_en": "Check Seller-Fault reasons first (SLA/stockout), then inspect high-COD cancel districts on the 514-District map.",
        "action_id": "Cek alasan Kesalahan Seller dulu (SLA/stok), lalu periksa Kab/Kota dengan cancel COD tertinggi di peta 514 wilayah.",
    },
    {
        "signal_en": "Rebate % NMV increased ≥ +5pp, but NMV grew < +2%",
        "signal_id": "Rebate % NMV naik ≥ +5pp, tetapi NMV tumbuh < +2%",
        "where_en": "Sales Summary (Rebate Card) → Sales Analytics → Product Analytics (Q4)",
        "where_id": "Sales Summary (Kartu Rebate) → Sales Analytics → Analitik Produk (Q4)",
        "diagnosis_en": "Over-Invest / Margin Burn: promotions are increasing cost without lifting sales volume.",
        "diagnosis_id": "Over-Invest / Bakar Margin: biaya promo naik tanpa mendorong pertumbuhan volume penjualan.",
        "action_en": "Check 'Seller Only' preset to verify brand cost burden, then trim discount depth on Q4 Promo Burn SKUs.",
        "action_id": "Cek preset 'Seller Only' untuk melihat beban biaya brand, lalu kurangi diskon pada SKU kuadran Q4.",
    },
    {
        "signal_en": "Platform Subsidy is below 8% of NMV",
        "signal_id": "Subsidi Platform berada di bawah 8% NMV",
        "where_en": "Sales Summary / Analytics → Rebate Card ('Platform Only' preset)",
        "where_id": "Sales Summary / Analytics → Kartu Rebate (preset 'Platform Only')",
        "diagnosis_en": "Platform co-funding participation is below portfolio norm (8–17% NMV).",
        "diagnosis_id": "Pemanfaatan co-funding platform berada di bawah norma portofolio (8–17% NMV).",
        "action_en": "Register top Q1/Q2 SKUs into Mega Vouchers, Flash Sales, and co-funded marketplace campaigns.",
        "action_id": "Daftarkan SKU utama (Q1/Q2) ke Mega Voucher, Flash Sale, dan program co-funded marketplace.",
    },
    {
        "signal_en": "A major city falls into the 'Bleeding Giant' quadrant",
        "signal_id": "Kota besar masuk ke kuadran 'Bleeding Giant'",
        "where_en": "Sales Analytics → Geo & District (Map + Inspector + Compare)",
        "where_id": "Sales Analytics → Geo & Kab/Kota (Peta + Inspektor + Perbandingan Kota)",
        "diagnosis_en": "High sales volume exists in that city, but elevated cancellations or rebate spend are hurting net results.",
        "diagnosis_id": "Volume penjualan di kota tersebut besar, tetapi tingkat pembatalan atau biaya promo terlalu tinggi.",
        "action_en": "Inspect the city's Mini Trend and Channel Split, compare Head-to-Head with a healthier peer city, and isolate the leaking channel or SKU.",
        "action_id": "Cek Tren Mini dan Channel Split kota tersebut, bandingkan Head-to-Head dengan kota sehat setara, lalu identifikasi channel atau SKU penyebabnya.",
    },
    {
        "signal_en": "A marketplace lags ≥8pp behind its national share in a Top-30 city",
        "signal_id": "Satu marketplace tertinggal ≥8pp dari pangsa nasional di kota Top-30",
        "where_en": "Sales Analytics → Geo & District → Channel Winner Map & Channel Gap Table",
        "where_id": "Sales Analytics → Geo & Kab/Kota → Peta Juara Channel & Tabel Channel Gap",
        "diagnosis_en": "Brand demand already exists in that city on other platforms, leaving an under-indexed channel gap.",
        "diagnosis_id": "Permintaan brand sudah ada di kota tersebut pada platform lain, sehingga ada celah pertumbuhan di platform yang tertinggal.",
        "action_en": "Focus geo-targeted ads, shipping vouchers, or local live/affiliate pushes on the lagging marketplace in that city.",
        "action_id": "Arahkan geo-ads, voucher ongkir, atau dorongan live/affiliate lokal pada marketplace yang tertinggal di kota tersebut.",
    },
    {
        "signal_en": "Key SKU has Penetration Index < 0.70× in major cities",
        "signal_id": "SKU utama memiliki Penetration Index < 0,70× di kota-kota besar",
        "where_en": "Sales Analytics → Geo & District → SKU-First Flow (or White-Space tab)",
        "where_id": "Sales Analytics → Geo & Kab/Kota → Mode SKU-First (atau tab White-Space)",
        "diagnosis_en": "The brand sells well in those cities overall, but that specific SKU is under-represented compared to its national share.",
        "diagnosis_id": "Penjualan brand di kota tersebut sudah besar, tetapi SKU spesifik itu masih jauh di bawah porsi nasionalnya.",
        "action_en": "Include the SKU in city-targeted ads, regional bundles, or local account showcases.",
        "action_id": "Masukkan SKU tersebut dalam iklan bertarget kota, paket bundling regional, atau showcase akun lokal.",
    },
    {
        "signal_en": "Livestream or Short Video has high Views, but low GMV",
        "signal_id": "Livestream atau Short Video punya Views tinggi, tetapi GMV rendah",
        "where_en": "Social Commerce → Livestream / Short Video (Funnel & Trend)",
        "where_id": "Social Commerce → Livestream / Short Video (Funnel & Tren)",
        "diagnosis_en": "Drop-off is happening either between Views → Clicks (CTR) or between Clicks → Orders (CTOR).",
        "diagnosis_id": "Penurunan terjadi antara Views → Klik (CTR) atau antara Klik → Order (CTOR).",
        "action_en": "Low CTR: adjust product pinning, offer framing, and host CTA. Low CTOR: review price, voucher, and stock availability.",
        "action_id": "CTR rendah: benahi pinning produk, tampilan promo, dan CTA host. CTOR rendah: cek harga, voucher, dan ketersediaan stok.",
    },
    {
        "signal_en": "Affiliate Universe is large, but Active Rate or ROI is low",
        "signal_id": "Affiliate Universe besar, tetapi Active Rate atau ROI rendah",
        "where_en": "Social Commerce → Affiliate Performance (Summary + Account Level)",
        "where_id": "Social Commerce → Performa Affiliate (Summary + Account Level)",
        "diagnosis_en": "Accounts added products to showcases without actively selling, or flat-fee retainers exceed sales return.",
        "diagnosis_id": "Banyak akun hanya menaruh produk tanpa menghasilkan penjualan, atau biaya flat fee melebihi hasil GMV.",
        "action_en": "Compare Target Collab vs Open Collab CPS and ROI; re-engage dormant accounts and review negative-ROI flat fees.",
        "action_id": "Bandingkan CPS dan ROI Target Collab vs Open Collab; aktifkan ulang akun pasif dan evaluasi ulang flat fee ber-ROI rendah.",
    },
]


FORMULA_REFERENCE: list[dict[str, Any]] = [
    {
        "metric": "GMV",
        "name_en": "Gross Merchandise Value",
        "name_id": "Nilai Transaksi Kotor",
        "formula_lines": ["Total gross transaction value before cancellations & returns"],
        "meaning_en": "Total checkout value before cancellations and order leakage.",
        "meaning_id": "Total nilai transaksi checkout kotor sebelum pembatalan dan kebocoran pesanan.",
    },
    {
        "metric": "NMV",
        "name_en": "Net Merchandise Value",
        "name_id": "Nilai Penjualan Bersih",
        "formula_lines": ["Net sales revenue after cancellations, returns & seller discounts"],
        "meaning_en": "Primary net sales metric used for targets, growth, and market share.",
        "meaning_id": "Metrik utama penjualan bersih yang dipakai untuk target, pertumbuhan, dan pangsa pasar.",
    },
    {
        "metric": "Cancel Rate %",
        "name_en": "Order / GMV Leakage Rate",
        "name_id": "Rasio Pembatalan",
        "formula_lines": [
            "(Gross Orders − Net Orders) ÷ Gross Orders × 100%",
            "GMV Leakage: (GMV − NMV) ÷ GMV × 100%",
        ],
        "meaning_en": "Percentage of gross orders or GMV lost before completion.",
        "meaning_id": "Persentase pesanan atau GMV kotor yang batal sebelum selesai.",
    },
    {
        "metric": "AOV",
        "name_en": "Average Order Value",
        "name_id": "Rata-rata Nilai Pesanan",
        "formula_lines": ["NMV ÷ Net Orders"],
        "meaning_en": "Average Rupiah value per completed order.",
        "meaning_id": "Rata-rata nilai Rupiah per pesanan bersih.",
    },
    {
        "metric": "ASP",
        "name_en": "Average Selling Price",
        "name_id": "Rata-rata Harga Jual per Unit",
        "formula_lines": ["NMV ÷ Net Quantity Sold"],
        "meaning_en": "Average net realized price per unit sold.",
        "meaning_id": "Rata-rata harga jual bersih per unit yang terjual.",
    },
    {
        "metric": "ABS",
        "name_en": "Average Basket Size",
        "name_id": "Rata-rata Unit per Pesanan",
        "formula_lines": ["Net Quantity Sold ÷ Net Orders"],
        "meaning_en": "Average number of units purchased per completed order.",
        "meaning_id": "Rata-rata jumlah unit barang dalam satu pesanan bersih.",
    },
    {
        "metric": "Rebate % NMV",
        "name_en": "Promo Investment Ratio",
        "name_id": "Rasio Investasi Promo",
        "formula_lines": ["(Selected Platform/Seller Vouchers + Discounts) ÷ NMV × 100%"],
        "meaning_en": "Total selected voucher and discount spend relative to NMV.",
        "meaning_id": "Total nilai voucher dan diskon yang dipilih dibandingkan terhadap NMV.",
    },
    {
        "metric": "RSP Realization %",
        "name_en": "Price Realization vs Retail Price",
        "name_id": "Realisasi Harga terhadap RSP",
        "formula_lines": ["Total Selling Price ÷ Total RSP × 100%"],
        "meaning_en": "Ratio of actual selling price to recommended retail price (higher indicates less markdown).",
        "meaning_id": "Perbandingan harga jual aktual terhadap harga ritel acuan (makin tinggi berarti diskon makin kecil).",
    },
    {
        "metric": "Penetration Index",
        "name_en": "Local SKU Over/Under-Index",
        "name_id": "Indeks Penetrasi SKU Lokal",
        "formula_lines": ["(SKU NMV Share in City) ÷ (SKU National NMV Share)"],
        "meaning_en": "1.00× = national average; < 0.70× = under-indexed (White-Space); > 1.30× = over-indexed (Stronghold).",
        "meaning_id": "1,00× = rata-rata nasional; < 0,70× = di bawah rata-rata (White-Space); > 1,30× = di atas rata-rata (Stronghold).",
    },
    {
        "metric": "Channel Gap Upside",
        "name_en": "Estimated City Marketplace Upside",
        "name_id": "Estimasi Potensi Celah Channel",
        "formula_lines": ["City NMV × (National Platform Share % − City Platform Share %)"],
        "meaning_en": "Estimated additional NMV if an under-indexed marketplace in a major city matches its national share.",
        "meaning_id": "Estimasi tambahan NMV jika marketplace yang tertinggal di kota besar menyamai pangsa nasionalnya.",
    },
    {
        "metric": "CVR / CTR / CTOR",
        "name_en": "Conversion & Click Funnel Rates",
        "name_id": "Rasio Konversi & Klik Funnel",
        "formula_lines": [
            "CVR = Orders ÷ Visitors",
            "CTR = Product Clicks ÷ Views",
            "CTOR = Orders ÷ Product Clicks",
        ],
        "meaning_en": "Measures conversion efficiency at each stage of the traffic-to-order funnel.",
        "meaning_id": "Mengukur tingkat konversi pada setiap tahap funnel dari kunjungan/tayangan sampai pesanan.",
    },
    {
        "metric": "GPM",
        "name_en": "GMV per 1,000 Views",
        "name_id": "GMV per 1.000 Tayangan",
        "formula_lines": ["(Live or Video GMV ÷ Views) × 1,000"],
        "meaning_en": "Revenue efficiency per 1,000 views for Livestream broadcasts and Short Videos.",
        "meaning_id": "Efisiensi pendapatan per 1.000 tayangan pada Livestream dan Short Video.",
    },
    {
        "metric": "Active Rate / CPS / ROI",
        "name_en": "Affiliate Program Metrics",
        "name_id": "Metrik Program Affiliate",
        "formula_lines": [
            "Active Rate = Active Accounts ÷ Affiliate Universe",
            "CPS = Commissions ÷ GMV",
            "ROI = GMV ÷ Total Affiliate Cost",
        ],
        "meaning_en": "Measures account activation rate, commission share of GMV, and return on total affiliate cost.",
        "meaning_id": "Mengukur tingkat aktivasi akun, porsi komisi terhadap GMV, dan rasio GMV terhadap total biaya affiliate.",
    },
]


DATA_COVERAGE: list[dict[str, str]] = [
    {
        "dataset_en": "Daily Brand & Platform Sales",
        "dataset_id": "Penjualan Harian per Brand & Platform",
        "granularity_en": "Daily × Brand × Platform",
        "granularity_id": "Harian × Brand × Platform",
        "contains_en": "GMV, NMV, Net/Gross Orders, Quantities, Platform & Seller Discounts, Platform & Seller Vouchers, and Day Type (BAU/Payday/DD).",
        "contains_id": "GMV, NMV, Pesanan Bersih/Kotor, Kuantitas, Diskon Platform & Seller, Voucher Platform & Seller, dan Tipe Hari (BAU/Payday/DD).",
        "used_in_en": "Sales Summary, Sales Analytics (Overview & Raw Daily), Periodic Reports",
        "used_in_id": "Sales Summary, Sales Analytics (Ringkasan & Data Mentah), Laporan Periodik",
    },
    {
        "dataset_en": "SKU-Level Product & Promo",
        "dataset_id": "Produk & Promo Level SKU",
        "granularity_en": "Daily × Brand × Platform × SKU",
        "granularity_id": "Harian × Brand × Platform × SKU",
        "contains_en": "SKU revenue, unit quantity, discount depth, and mapped product category.",
        "contains_id": "Pendapatan per SKU, jumlah unit, kedalaman diskon, dan kategori produk terpetakan.",
        "used_in_en": "Sales Analytics → Product Analytics",
        "used_in_id": "Sales Analytics → Analitik Produk",
    },
    {
        "dataset_en": "Order Cancellations & Fault Attribution",
        "dataset_id": "Pembatalan Pesanan & Penyebab",
        "granularity_en": "Daily × Brand × Platform × Standardized Reason",
        "granularity_id": "Harian × Brand × Platform × Alasan Terstandar",
        "contains_en": "Gross vs Net order leakage, standardized cancellation reasons, and Seller / Logistics / Buyer fault grouping.",
        "contains_id": "Selisih pesanan kotor vs bersih, alasan pembatalan terstandar, dan kelompok penyebab (Seller, Logistik, Pembeli).",
        "used_in_en": "Sales Analytics → Cancellation Forensics",
        "used_in_id": "Sales Analytics → Forensik Pembatalan",
    },
    {
        "dataset_en": "Payment, Delivery & 514-District Logistics",
        "dataset_id": "Pembayaran, Pengiriman & Logistik 514 Kab/Kota",
        "granularity_en": "Daily × Brand × Platform × Payment × Delivery × 514 Districts",
        "granularity_id": "Harian × Brand × Platform × Metode Bayar × Tipe Kirim × 514 Kab/Kota",
        "contains_en": "COD, Paylater, E-Wallet, VA/Bank Transfer crossed with Regular, Hemat, Kargo, Instant & Same Day across 34 provinces and 514 BPS districts.",
        "contains_id": "Data COD, Paylater, E-Wallet, Transfer Bank yang disilangkan dengan Regular, Hemat, Kargo, Instant & Same Day di 34 provinsi dan 514 Kab/Kota BPS.",
        "used_in_en": "Sales Summary (Payment/Logistics Pulse) & Sales Analytics → Payment & Logistics",
        "used_in_id": "Sales Summary (Ringkasan Bayar/Kirim) & Sales Analytics → Pembayaran & Logistik",
    },
    {
        "dataset_en": "514-District Geographic & SKU Footprint",
        "dataset_id": "Geografis 514 Kab/Kota & Sebaran SKU",
        "granularity_en": "Daily × Brand × Platform × 4-Digit BPS District (and × SKU)",
        "granularity_id": "Harian × Brand × Platform × Kode 4-Digit Kab/Kota BPS (dan × SKU)",
        "contains_en": "Standardized Kab/Kota revenue, unique buyers, repeat intensity, Platform/Seller rebates, RSP realization, and city-by-SKU sales.",
        "contains_id": "Pendapatan baku per Kab/Kota, pembeli unik, rasio order/pembeli, rebate Platform/Seller, realisasi RSP, dan penjualan SKU per kota.",
        "used_in_en": "Sales Summary (District Pulse) & Sales Analytics → Geo & District",
        "used_in_id": "Sales Summary (Ringkasan Kab/Kota) & Sales Analytics → Geo & Kab/Kota",
    },
    {
        "dataset_en": "Double Date Campaign Hourly & Traffic",
        "dataset_id": "Campaign Double Date per Jam & Traffic",
        "granularity_en": "Campaign Date × Hour × Brand × Platform",
        "granularity_id": "Tanggal Campaign × Jam × Brand × Platform",
        "contains_en": "Hourly GMV/NMV, campaign visitors, page views, conversion rate, and rebate composition during Double Date & Payday.",
        "contains_id": "GMV/NMV per jam, pengunjung campaign, tayangan halaman, rasio konversi, dan rincian rebate saat Double Date & Payday.",
        "used_in_en": "Double Date Leaderboard",
        "used_in_id": "Leaderboard Double Date",
    },
    {
        "dataset_en": "Social Commerce (Livestream, Short Video, Affiliate)",
        "dataset_id": "Social Commerce (Livestream, Short Video, Affiliate)",
        "granularity_en": "Daily × Brand × Platform (Summary & Account Level)",
        "granularity_id": "Harian × Brand × Platform (Ringkasan & Level Akun)",
        "contains_en": "Views, clicks, orders, GPM/CTR/CTOR, affiliate universe & active accounts, Live/Video/Showcase split, commissions, CPS, ROI, flat fees, refunds & new buyers.",
        "contains_id": "Views, klik, order, GPM/CTR/CTOR, affiliate universe & aktif, porsi Live/Video/Showcase, komisi, CPS, ROI, flat fee, refund & pembeli baru.",
        "used_in_en": "Livestream Performance, Short Video Performance, Affiliate Performance",
        "used_in_id": "Performa Livestream, Performa Short Video, Performa Affiliate",
    },
    {
        "dataset_en": "Master Data (Category Mapping & Sales Targets)",
        "dataset_id": "Master Data (Pemetaan Kategori & Target Penjualan)",
        "granularity_en": "SKU → Category Registry & Daily Brand × Platform Targets",
        "granularity_id": "Daftar SKU → Kategori & Target Harian Brand × Platform",
        "contains_en": "User-maintained SKU category classifications and daily/monthly target schedules for BAU, Payday, and Double Date.",
        "contains_id": "Klasifikasi kategori SKU yang dikelola pengguna serta jadwal target harian/bulanan untuk BAU, Payday, dan Double Date.",
        "used_in_en": "Product Mapping, Target Management, and Target Pacing across Dashboards",
        "used_in_id": "Pemetaan Produk, Manajemen Target, serta Pacing Target di seluruh Dashboard",
    },
]


GOVERNANCE_NOTES: list[dict[str, str]] = [
    {
        "title_en": "Aggregated data vs individual orders",
        "title_id": "Data teragregasi vs pesanan individual",
        "body_en": (
            "All pages display pre-aggregated data (daily, SKU, district, or account level) rather than individual order IDs or customer records. "
            "No customer personal data (phone numbers, street addresses) is stored or displayed in the dashboard."
        ),
        "body_id": (
            "Seluruh halaman menampilkan data yang sudah diagregasi (level harian, SKU, Kab/Kota, atau akun), bukan nomor pesanan atau data pelanggan individual. "
            "Data pribadi pembeli (nomor HP, alamat lengkap) tidak ditampilkan di dashboard."
        ),
    },
    {
        "title_en": "Brand access isolation",
        "title_id": "Isolasi hak akses brand",
        "body_en": (
            "Every chart, map, Excel export, and AI Insights output is filtered strictly to the brands assigned to your account. "
            "Selecting 'All Brands' aggregates only the brands authorized for your user."
        ),
        "body_id": (
            "Setiap grafik, peta, ekspor Excel, dan hasil AI Insights difilter ketat sesuai daftar brand milik akun Anda. "
            "Memilih 'All Brands' hanya menggabungkan brand yang menjadi hak akses akun tersebut."
        ),
    },
    {
        "title_en": "Unmapped districts & 'Others' values",
        "title_id": "Wilayah tidak terpetakan & kategori 'Others'",
        "body_en": (
            "Orders with masked buyer addresses from marketplaces are grouped under 'Unknown' (district) or 'Other' (province) "
            "so total NMV and orders match Sales Summary. In Payment & Logistics, the 'Exclude Others' checkbox hides unidentified payment/delivery entries."
        ),
        "body_id": (
            "Pesanan yang alamat pembelinya disamarkan oleh marketplace tetap dihitung pada kategori 'Unknown' (Kab/Kota) atau 'Other' (provinsi) "
            "agar total NMV dan order tetap cocok dengan Sales Summary. Di Payment & Logistics, centang 'Exclude Others' untuk menyembunyikan entri yang tidak teridentifikasi."
        ),
    },
]
