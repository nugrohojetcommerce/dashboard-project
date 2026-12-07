---
name: Jetcommerce BI Dashboard
description: Zinc-neutral shadcn/ui operating desk with selective Signal Orange accents for internal e-commerce analytics.
colors:
  signal-orange: "#FF6B00"
  signal-orange-hover: "#E55E00"
  canvas-light: "#FAFAFA"
  surface-light: "#FFFFFF"
  muted-light: "#F4F4F5"
  border-light: "#E4E4E7"
  ink-light: "#09090B"
  ink-muted-light: "#71717A"
  canvas-dark: "#09090B"
  surface-dark: "#111113"
  muted-dark: "#18181B"
  border-dark: "#27272A"
  ink-dark: "#FAFAFA"
  ink-muted-dark: "#A1A1AA"
  positive: "#059669"
  warning: "#D97706"
  destructive: "#DC2626"
  info: "#0284C7"
typography:
  title:
    fontFamily: "Plus Jakarta Sans, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 700
    lineHeight: 1.3
    letterSpacing: "-0.02em"
  subtitle:
    fontFamily: "Plus Jakarta Sans, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 600
    lineHeight: 1.25
    letterSpacing: "-0.015em"
  body:
    fontFamily: "Plus Jakarta Sans, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif"
    fontSize: "0.8125rem"
    fontWeight: 500
    lineHeight: 1.45
    letterSpacing: "0em"
  label:
    fontFamily: "Plus Jakarta Sans, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 500
    lineHeight: 1.3
    letterSpacing: "0em"
  badge:
    fontFamily: "Plus Jakarta Sans, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif"
    fontSize: "0.6875rem"
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: "0em"
  metric:
    fontFamily: "JetBrains Mono, ui-monospace, SFMono-Regular, Menlo, monospace"
    fontSize: "1.5rem"
    fontWeight: 700
    lineHeight: 1.1
    letterSpacing: "-0.025em"
rounded:
  xs: "6px"
  sm: "8px"
  md: "10px"
  lg: "12px"
  full: "999px"
spacing:
  xs: "6px"
  sm: "10px"
  md: "14px"
  lg: "18px"
  xl: "26px"
components:
  button-primary:
    backgroundColor: "{colors.signal-orange}"
    textColor: "{colors.surface-light}"
    rounded: "{rounded.sm}"
    padding: "0 12px"
    height: "32px"
  button-primary-hover:
    backgroundColor: "{colors.signal-orange-hover}"
  button-outline:
    backgroundColor: "{colors.surface-light}"
    textColor: "{colors.ink-light}"
    rounded: "{rounded.sm}"
    padding: "0 12px"
    height: "32px"
  card-default:
    backgroundColor: "{colors.surface-light}"
    textColor: "{colors.ink-light}"
    rounded: "{rounded.lg}"
    padding: "16px 18px"
  badge-positive:
    backgroundColor: "{colors.muted-light}"
    textColor: "{colors.positive}"
    rounded: "999px"
    padding: "0 8px"
    height: "20px"
---

# Design System: Jetcommerce BI Dashboard

## Overview

**Creative North Star: "The Precision Operating Desk"**

Jetcommerce BI Dashboard is an internal e-commerce analytics and master-data operating system modeled directly on **shadcn/ui (`radix-nova`)** primitives adapted to Vanilla HTML/CSS/JS inside Django templates. The system prioritizes calm scanability, high information density, and unmistakable structural hierarchy over decorative flair. Surfaces remain zinc-neutral so numbers, deltas, and domain sections do the talking.

Jetcommerce Signal Orange (`#FF6B00`) is preserved as the unmistakable brand pointer, but simplified and used selectively—reserved for primary actions, active navigation, active selections, and the primary data series. Rainbow KPI cards, one-sided colored accent bars, backdrop-blurred overlay sidebars, and gradient card washes are explicitly rejected.

**Key Characteristics:**
- **Shadcn `radix-nova` discipline**: Crisp `1px` borders, quiet neutral layering (`--background`, `--card`, `--muted`), consistent `32px` control heights, and standardized interactive states (`hover`, `focus-visible`, `active`, `disabled`).
- **Domain-grouped storytelling**: Every page organizes modules into clear, bottom-bordered sections (`Sales Summary & Pacing`, `Trajectory & Channel Mix`, `Portfolio Health & Order Leakage`, `Leaderboards & Matrices`).
- **Dual-mode & bilingual parity**: Native Light and Dark themes (`BITheme`) and EN/ID language switching (`BII18n`) built into the shared shell.
- **Canonical reference**: All component anatomy, spacing, variants, and ARIA semantics originate from `design-reference/shadcn/INDEX.md` and live in `dashboard/static/css/variables.css` and `dashboard/static/css/shadcn-ui.css`.

## Colors

A strictly restrained zinc-neutral palette anchored by a single Signal Orange brand pointer and selective semantic status tones.

### Primary
- **Jetcommerce Signal Orange** (`#FF6B00`, hover `#E55E00` light / `#FF8124` dark): Primary buttons (`Apply`, `Export` primary), active sidebar link tint/text, active chart primary series (`--chart-1`), focus rings (`--ring`), and primary progress indicators.

### Neutral
- **Light Mode Surfaces**: Canvas `#FAFAFA` (`--background`), elevated card `#FFFFFF` (`--card`), recessed controls/table headers `#F4F4F5` (`--muted`), crisp hairline dividers `#E4E4E7` (`--border`), primary ink `#09090B` (`--foreground`), muted labels `#71717A` (`--muted-foreground`).
- **Dark Mode Surfaces**: Carbon Zinc canvas `#09090B` (`--background`), card `#111113` (`--card`), sidebar `#0C0C0E` (`--sidebar`), recessed controls `#18181B` (`--muted`), crisp dividers `#27272A` (`--border`), primary ink `#FAFAFA` (`--foreground`), muted labels `#A1A1AA` (`--muted-foreground`).

### Semantic & Data Status (Selective Use Only)
- **Positive Emerald** (`#059669` light / `#10B981` dark): Positive YoY/MoM growth chips, on-target status, revenue recovery highlights.
- **Warning Amber** (`#D97706` light / `#F59E0B` dark): Watchlist pacing, moderate concentration, below-benchmark warnings.
- **Destructive Rose** (`#DC2626` light / `#F43F5E` dark): Negative growth, lost GMV / cancellation leakage, bottom-performer indicators.
- **Info Sky** (`#0284C7` light / `#38BDF8` dark): Secondary chart series and informational diagnostics.

### Named Rules
**The Selective Signal Rule.** Signal Orange (`#FF6B00`) and semantic status colors carry meaning—never decoration. Inactive icons, card containers, section headers, and secondary controls stay zinc-neutral.

## Typography

**UI & Heading Font:** `Plus Jakarta Sans` (fallback: `-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`)
**Numeric / Metric Font:** `JetBrains Mono` (strictly with `font-variant-numeric: tabular-nums`)

**Character:** Clean geometric clarity for dense BI navigation and labels, paired with tabular monospace strictly for financial figures, percentages, and aligned table columns—never as decorative tech-costume prose.

### Hierarchy
- **Page / Navbar Title** (`600`, `0.875rem`, `1.2`, `-0.015em`): Breadcrumb leaf in the `52px` top inset header.
- **Section Heading** (`700`, `0.9375rem`, `1.3`, `-0.02em`): Domain section titles (`Sales Summary & Pacing`, `Trajectory & Channel Mix`) paired with a concise muted subtitle.
- **Card Title** (`600`, `0.9375rem`, `1.3`, `-0.015em`): Chart, spotlight, and table card headers.
- **Metric Value** (`700`, `1.5rem`, `1.1`, `-0.025em`, `JetBrains Mono` tabular-nums): Primary KPI numerals.
- **Body & Table Cells** (`500`, `0.8125rem`, `1.45`): Standard table rows, controls, and descriptions.
- **Labels & Table Headers** (`500`–`600`, `0.75rem`, sentence case): Calm muted labels—avoid loud all-caps tracked eyebrows above headings.

### Named Rules
**The Tabular Figures Rule.** Every currency amount, percentage, rank, and right-aligned table column uses `tabular-nums` so rows align vertically without jitter when values update.

## Layout

- **Docked Collapsible Shell**: Fixed left shadcn sidebar (`248px` expanded, `64px` icon rail collapsed via `.jc-sidebar-collapsed`, persisted in `localStorage`) paired with a sticky `52px` top inset header (`.jc-navbar`) and a centered fluid workspace (`.jc-content`, `max-width: 1600px`, `20px 24px` desktop padding). On `< 992px`, the sidebar switches to a clean slide-over drawer without blurring page content.
- **Single-Row Control Strip**: Page-level tabs, dimension toggles, date/combobox filters, and export actions sit in one compact `.bp2-topbar` bar (`32px` unified control height) so KPI summaries stay visible above the fold.
- **Section Spacing Rhythm**: `26px`–`28px` vertical separation between domain sections (`.bp2-sec-block` / `.ui-section`), `14px` grid gaps inside a section, and `16px 18px` card padding.

## Elevation & Depth

This system is **border-first and flat-by-default**. Tonal contrast (`--background` vs `--card` vs `--muted`) and `1px solid var(--border)` lines establish containment without muddy drop shadows.

### Shadow Vocabulary
- **Card Subtle** (`--shadow-xs`: `0 1px 2px rgba(9, 9, 11, 0.04)` light / `0 1px 2px rgba(0, 0, 0, 0.35)` dark): Barely-there crispness on resting cards and active tab triggers.
- **Popover / Modal** (`--shadow-popover`: `0 10px 25px -5px rgba(9, 9, 11, 0.10), 0 4px 10px -6px rgba(9, 9, 11, 0.06)`): Reserved strictly for floating overlays (dropdown menus, modals, slide-over drawers).

### Named Rules
**The Single-Border Rule.** Declare containment once with a clean `1px` border and subtle tonal fill. Never stack colored left/top accent bars, gradient borders, or wide ambient drop shadows on cards.

## Shapes

- **Cards & Modals**: `12px` (`--radius-lg`).
- **Dropdown Popovers & Alerts**: `10px` (`--radius-md`).
- **Buttons, Inputs, TabsList, Sidebar Links**: `8px` (`--radius-sm`).
- **Nested Tab Triggers & Small Controls**: `6px` (`--radius-xs`).
- **Badges & Status Chips**: Full pill (`999px`), compact `20px` height.

## Components

All primitives are implemented in `dashboard/static/css/shadcn-ui.css` using tokens from `dashboard/static/css/variables.css`, matching `design-reference/shadcn/components/`.

### Buttons (`.ui-btn`)
- **Shape**: `8px` radius, `32px` default height (`28px` sm, `36px` lg), `500` weight.
- **Primary (`.ui-btn-primary`)**: `--primary` (`#FF6B00`) fill with white text, hover `--primary-hover`. Reserved for the single primary action per toolbar/dialog.
- **Outline (`.ui-btn-outline`)**: `--card` fill, `1px solid var(--border)`, hover `--muted`. Default for secondary actions (Export, Fullscreen, Theme toggle, Close).
- **Ghost (`.ui-btn-ghost`)**: Transparent fill, `--muted-foreground` ink, hover `--muted`. Used for sidebar toggle and inline utility buttons.

### Tabs & Segmented Controls (`.ui-tabs-list`, `.bp2-segment`)
- **Style**: `32px`–`34px` recessed `--muted` track with `1px solid var(--border)` and `2px`–`3px` inner padding.
- **Active Trigger**: `--card` surface, `--foreground` (or `--primary` for dimension indicator), `600` weight, `--shadow-xs`.

### Cards (`.ui-card`, `.bp2-card`)
- **Corner Style**: `12px` radius.
- **Background & Border**: `--card` fill with `1px solid var(--border)`. No decorative top/left bars or hover lift-jumping.
- **Hero Metric Distinction**: The primary KPI card may use `--primary-subtle-border` and a subtle `--primary-subtle` icon container without breaking neutral discipline.

### Inputs & Multi-Select Comboboxes (`.bp2-filter-pill`, `.bp2-dropdown-menu`)
- **Style**: `32px` height, `8px` radius, `--card` fill, `1px solid var(--input)`. Never use unstyled native `<select>` dropdowns.
- **Focus**: `border-color: var(--primary)` + `0 0 0 3px var(--ring)`.
- **Popover**: `--popover` background, `1px solid var(--border)`, `--shadow-popover`, searchable options with custom checkboxes and brand/platform logos.

### Tables (`.bp2-table`, `.ui-table`)
- **Header**: `--muted` surface, `0.72rem` `600` weight sentence-case muted labels, `1px solid var(--border)` bottom divider.
- **Rows**: Clean `1px` row separators, subtle `--muted` hover highlight, `tabular-nums` right-aligned numeric columns.

### Navigation (`.jc-sidebar`, `.jc-navbar`)
- **Sidebar**: Docked collapsible rail (`248px` / `64px`), grouped cleanly (`Brand Performance`, `Social Commerce`, `Data Management`), active item highlighted with `--primary-subtle` background and `--primary` text/icon.
- **Header**: `52px` sticky inset bar with sidebar toggle icon, contextual `Section / Page` breadcrumb, compact `EN | ID` toggle, fullscreen toggle, and Light/Dark theme icon button.

## Do's and Don'ts

### Do:
- **Do** source every new component's DOM anatomy, spacing, states, and ARIA attributes from `design-reference/shadcn/` and style exclusively through `variables.css` / `shadcn-ui.css` tokens.
- **Do** group related analytics into clear domain sections (`.bp2-sec-block` / `.ui-section`) with concise sentence-case headings and muted descriptions.
- **Do** test every revamped page in both Light and Dark mode (`data-theme="light" | "dark"`) and attach `data-i18n` keys to primary headings and navigation labels.
- **Do** preserve all PostgreSQL unmanaged model boundaries, `UserBrand` filters, and existing chart/API DOM hooks.

### Don't:
- **Don't** add colored left/top accent bars, gradient card washes, or rainbow icon tiles to KPI cards.
- **Don't** place tracked all-caps eyebrow labels above headings or arbitrary step numbers (`01 / 02 / 03`) on non-sequential sections.
- **Don't** use raw native browser `<select>` styling or blur the main content area when opening the sidebar on desktop.
- **Don't** hardcode hex colors inside page templates when a semantic token (`--foreground`, `--muted-foreground`, `--border`, `--primary`, `--positive`, `--destructive`) exists.
