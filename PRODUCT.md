# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Business Intelligence (BI) Team**: Internal analysts monitoring multi-brand, multi-marketplace performance, generating periodic reports, maintaining product mappings/targets, and surfacing actionable insights for stakeholders.
- **Brand Managers**: Internal stakeholders scoped to specific assigned brands (`UserBrand`) who review daily/monthly sales performance, campaign pacing, and livestream ROI for their portfolio.
- **Social Commerce Ops**: Operational leads managing Shopee & TikTok Live broadcasts, creator/host efficiency, and account-level diagnostics.
- **Administrators (`is_superuser`)**: Full-portfolio oversight and cross-brand operational management.

## Product Purpose

Jetcommerce Dashboard is an internal e-commerce analytics, campaign monitoring, and master-data operations portal built by the Business Intelligence team. It turns externally populated PostgreSQL data-warehouse marts into scannable executive summaries, live war-room tracking, creator diagnostics, and structured data-management workflows so teams can spot anomalies, diagnose bottlenecks, and act without switching tools or exporting raw SQL.

## Positioning

A unified internal BI workspace tailored specifically to Jetcommerce's multi-brand, multi-marketplace portfolio (Shopee, TikTok Shop, Tokopedia, Lazada), combining read-only analytical marts with write-enabled operational master data (product mapping and sales target management) under strict per-user brand authorization (`UserBrand`).

## Operating Context

- **Primary environment**: Desktop and laptop monitors in internal office workstations and stakeholder review meetings.
- **Wallboard / War Room mode**: Fullscreen TV / large display monitoring during high-intensity events (e.g., Double Date & Payday War Room).
- **Secondary access**: Responsive mobile web for occasional quick checks by Brand Managers and Ops on the go.
- **Working rituals**: Daily morning sales checks, Double Date / Payday live pacing, weekly Social Commerce livestream reviews, monthly periodic reporting, and ongoing SKU/target maintenance.

## Capabilities and Constraints

### In-Scope Surfaces (Full UI/UX Revamp)
- **Brand Performance**:
  - Sales Dashboard (`/brand_performance_v2/` — Summary & Analytics views)
  - Double Date Leaderboard (`/double_date/` — War Room & TV fullscreen mode)
  - Periodic Reports (`/order_mart/`)
- **Social Commerce**:
  - Livestream Performance (`/livestream/` — Summary & Creator Detail tabs with verdict/mitigation diagnostics and deep-dive drawer)
- **Data Management**:
  - Product Mapping (`/data_management/product_mapping/` — inline editing, batch updates, category management, Excel import/export)
  - Target Management (`/data_management/target_management/`)
- **Account & Auth**:
  - Login (`/login/`), Profile modal, and password change (`/profile/`)

### Out of Scope
- Legacy unlinked routes in `dashboard/` (`brand_performance/`, `consolidate_sales/`, `ads_dashboard/`, `dashboard_insight/`).

### Technical Constraints & Durable Contracts
- **Backend & rendering**: Django 4.2 Templates + Vanilla HTML/CSS/JS (no React or frontend build step).
- **Data visualization**: Apache ECharts and Chart.js (must stay theme-aware across Light and Dark modes).
- **Database**: Externally populated PostgreSQL data-warehouse tables mapped via unmanaged Django models (`managed = False`; never create or run Django migrations for unmanaged models).
- **Authorization**: Strict brand-level data isolation enforced via `UserBrand` across every view and API endpoint; existing backend data contracts and weighted BI calculations must remain intact.
- **Theming**: Full Light Mode and Dark Mode support managed through `BITheme` / `data-theme`.
- **Localization (planned)**: Bilingual UI supporting both **English** and **Bahasa Indonesia**, switchable via a language toggle in Settings or the Profile modal.
- **Domain terminology**: GMV, NMV, AOV, ASP, UPT, GPM, CTR, CTOR, Net Order Rate, Cancellation Leakage, Double Date / Payday, Official vs Affiliate Creator.

## Brand Commitments

- **Identity**: Jetcommerce Dashboard (`by Business Intelligence`).
- **Color commitment**: Retain Jetcommerce Signal Orange (`#FF6B00`) as the primary brand accent, simplified and used selectively—minimize color noise with clean neutral surfaces and restrained semantic/platform colors reserved strictly for meaningful signals.
- **Component & interaction standard**: Full UI/UX revamp aligned to **shadcn/ui** component architecture, states, and ARIA patterns, referencing the local catalog at `design-reference/shadcn/` (`design-reference/shadcn/INDEX.md`, 66 components) adapted to Vanilla HTML/CSS/JS.
- **Layout & IA freedom**: Page layouts may be restructured to maximize UX clarity, visual hierarchy, and cohesive domain-based sectioning within each page (grouping related modules cleanly—e.g., sales summary with sales summary, product insights with product insights, channel metrics together, operational tables clearly separated).
- **Language & voice**: Bilingual English and Bahasa Indonesia with user-controlled switching (not yet implemented; planned for Settings / Profile modal).

## Evidence on Hand

- **Live data marts**: Populated PostgreSQL analytics tables across 4 marketplaces (Shopee, TikTok Shop, Tokopedia, Lazada) and multi-brand portfolios (`order_mart`, `brand_performance_v2`, `double_date`, `livestream`, `data_management`).
- **Brand & marketplace assets**:
  - `dashboard/static/jetcommerce.svg`
  - `dashboard/static/logos/` (`shopee.svg`, `tiktok_shop.svg`, `tokopedia.svg`, `lazada.svg`, `brand-logo/` PNGs)
  - `dashboard/static/js/brand_logos.js`
  - `dashboard/static/mascot/`
- **Local component reference**: `design-reference/shadcn/INDEX.md` and `design-reference/shadcn/components/` (66 shadcn/ui components with docs and TSX structure).
- **Known absences (do not fabricate)**: No React/Tailwind build toolchain; no external customer-facing marketing site; bilingual EN/ID translation dictionary and toggle control are planned and not yet built.

## Product Principles

1. **Decision-first clarity over decoration**: Every metric, chart, and table exists to help internal teams monitor performance, diagnose bottlenecks, and act quickly.
2. **Cohesive domain sectioning & narrative flow**: Group related insights into clear, logical sections on every page so users scan naturally from high-level summary to diagnostics and row-level actions without jumping context.
3. **Strict data integrity & brand isolation**: Preserve `UserBrand` authorization, unmanaged PostgreSQL model boundaries, and accurate weighted BI calculations across all UI changes.
4. **One disciplined system across every module**: Maintain consistent interaction patterns, controls, and restraint across analytics dashboards, war-room displays, and data-management tables in both Light/Dark modes and EN/ID languages.

## Accessibility & Inclusion

- Readable contrast and crisp legibility in both Light Mode and Dark Mode, including dense financial/analytics tables and charts.
- Keyboard-accessible controls for custom dropdowns, tabs, modals, and slide-over drawers, following ARIA patterns from `design-reference/shadcn/`.
- Bilingual accessibility (English and Bahasa Indonesia) via user-selectable language toggle.
