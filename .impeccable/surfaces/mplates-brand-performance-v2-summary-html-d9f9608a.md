---
version: 1
slug: "mplates-brand-performance-v2-summary-html-d9f9608a"
primary_target: "brand_performance_v2/templates/brand_performance_v2/summary.html"
related_targets: ["dashboard/templates/base.html","dashboard/templates/partials/sidebar.html","dashboard/templates/partials/navbar.html"]
---

# Surface Brief — Jetcommerce Shell & Sales Dashboard Pilot

- **Scope**: Shared shell (`dashboard/templates/base.html`, `partials/sidebar.html`, `partials/navbar.html`, `partials/profile_modal.html`), foundation stylesheets (`dashboard/static/css/variables.css`, `dashboard/static/css/shadcn-ui.css`, `dashboard/static/js/i18n.js`), and Phase 1 Pilot (`brand_performance_v2/templates/brand_performance_v2/summary.html`).
- **Visitor Mode**: `Operate`
- **Audience & Job**: Internal BI analysts, Brand Managers (`UserBrand`-scoped), and Social Commerce Ops reviewing MTD/daily sales pacing, channel mix, order leakage/anomalies, and brand leaderboards across Shopee, TikTok Shop, Tokopedia, and Lazada.
- **Constraints**: Django 4.2 Templates + Vanilla HTML/CSS/JS, ECharts/Chart.js theme-aware, Light & Dark modes (`BITheme`), EN/ID language toggle (`BII18n`), zero changes to PostgreSQL unmanaged models or API contracts, backward-compatible CSS variables for un-migrated pages.

## Direction contract

- **THESIS**: A disciplined, zinc-neutral shadcn/ui operating desk where Jetcommerce Signal Orange (`#FF6B00`) acts strictly as the precision pointer for active state and primary actions—refusing rainbow KPI cards, colored accent stripes, backdrop-blurred overlay sidebars, and scattered metric blocks in favor of clearly grouped domain sections.
- **OWN-WORLD**: Crisp neutral surfaces (`#FAFAFA` / `#FFFFFF` light; `#09090B` / `#111113` dark), single-layer `1px` borders (`#E4E4E7` / `#27272A`) with minimal structural shadows, `Plus Jakarta Sans` UI typography paired with `JetBrains Mono` strictly for tabular numeric data, selective Signal Orange (`#FF6B00`) primary accent, and restrained semantic badges (emerald/amber/rose) reserved only for status and deltas.
- **STORY**: Users open Sales Dashboard into an immediately scannable docked workspace, set date/dimension/brand/platform filters once in a compact top control bar, read MTD & Today sales pulse first, follow trajectory & channel mix, inspect unified health & cancellation forensics, and drill into sortable leaderboards or export reports.
- **FIRST VIEWPORT**: Left docked collapsible shadcn sidebar (`248px` expanded / `64px` icon rail) beside a clean `52px` top header bar (sidebar trigger, breadcrumb/page title, compact EN/ID switch, fullscreen, theme toggle), followed immediately by a single-row filter toolbar (Summary/Analytics tabs, inline Brand vs Brand Group toggle, Date & multi-select comboboxes, primary Apply button, Export menu) and the 4-column Sales Summary KPI strip visible above the fold.
- **FORM**: `seed: none (pinned)` — "revamp WHOLE uiux design yang ada di web ini pake shadcn. komponen shadcnnya udah ada di design-reference, soal warna gua mau tetep pertahanin TAPI disimplify, jangan terlalu banyak warna, selective aja maybe oranye dan beberapa warna key lainnya. layout gapapa diubah demi kenyamanan UX dan makesure visual hierarchynya itu rapi, sectioned" + "Docked collapsible sidebar ala shadcn" + "Sales Dashboard (/brand_performance_v2/)".
- **FINISH**: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance.
