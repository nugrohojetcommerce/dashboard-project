---
name: Jetcommerce BI Dashboard
description: Ultra-clean alabaster-white & Carbon Zinc shadcn/ui operating desk with strict Monochrome Signal Orange data visuals and borderless green/red up-down delta badges.
colors:
  signal-orange: "#FF6B00"
  signal-orange-hover: "#E55E00"
  signal-orange-deep: "#C2410C"
  signal-orange-warm: "#FB923C"
  signal-orange-soft: "#FDBA74"
  canvas-light: "#F7F8FA"
  surface-light: "#FFFFFF"
  muted-light: "#F4F5F7"
  border-light: "#E8EAEE"
  ink-light: "#09090B"
  ink-muted-light: "#71717A"
  canvas-dark: "#09090B"
  surface-dark: "#111113"
  muted-dark: "#18181B"
  border-dark: "#27272A"
  ink-dark: "#FAFAFA"
  ink-muted-dark: "#A1A1AA"
  positive: "#15803D"
  warning: "#B45309"
  destructive: "#DC2626"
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
  xs: "7px"
  sm: "10px"
  md: "14px"
  lg: "18px"
  full: "999px"
spacing:
  xs: "6px"
  sm: "10px"
  md: "14px"
  lg: "18px"
  xl: "28px"
components:
  button-primary:
    backgroundColor: "{colors.signal-orange}"
    textColor: "{colors.surface-light}"
    rounded: "{rounded.sm}"
    padding: "0 13px"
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
    padding: "16px 20px"
  badge-positive:
    backgroundColor: "rgba(22, 163, 74, 0.11)"
    textColor: "{colors.positive}"
    rounded: "999px"
    padding: "2px 8px"
    height: "20px"
---

# Design System: Jetcommerce BI Dashboard

## Overview

**Creative North Star: "The Precision Operating Desk"**

Jetcommerce BI Dashboard is an internal e-commerce analytics and master-data operating system modeled directly on **shadcn/ui (`radix-nova`)** primitives adapted to Vanilla HTML/CSS/JS inside Django templates. The visual rules below were refined and locked on the **Sales Dashboard (`Summary` + `Analytics`)** pilot and serve as the binding standard across every page in the application.

**Core Pillars Locked on Sales Dashboard:**
- **Ultra-Clean Neutral Canvas + Pure White Floating Cards**: Light mode uses a whisper-tinted `#F7F8FA` canvas so `#FFFFFF` cards (`18px` rounded edges, `1px solid #E8EAEE` hairlines, whisper `0 1px 2px rgba(9,9,11,0.025)` elevation) sit with effortless clarity; Dark mode uses crisp Carbon Zinc (`#09090B` canvas, `#111113` cards, `#27272A` borders).
- **Strict Monochrome Signal Orange Discipline**:
  - **One Primary Signal Orange (`#FF6B00` light / `#FF7A1A` dark)** for everything that does NOT require multi-category color differentiation: bar charts, progress bars, target pacing bars, checklist/checkbox controls, sliders, active navigation/buttons, and primary metric emphasis.
  - **Shades of Orange** (`#FF6B00`, `#C2410C`, `#FB923C`, `#9A3412`, `#FDBA74`, `#EA580C`, `#FED7AA`, `#7C2D12`) strictly for visualizations that genuinely require category differentiation (Pie/Donut slices, Multi-line trends, 4-Quadrant scatter plots, 2-segment Platform vs Seller split bars), paired with neutral Zinc for `M-1` baseline comparisons and `Others / Unmapped`.
  - **Borderless Soft-Fill Green & Red** exclusively for Up/Down delta badges (`.chip.up`, `.chip.down`, `.pill-up`, `.pill-down`, `.ach-badge`) — zero outlines (`border: 0`).
- **Zero Card Fatigue & Zero Decorative Noise**: Sibling KPIs combine into single hairline-divided strips (`1px solid var(--border)` grid cells). No decorative icons on KPI labels, section titles, card headers, tabs, or recovery callouts; icons are reserved strictly for utility controls (sidebar nav, search, calendar, download/export, eye mask, zoom, reset, close).
- **Symmetrical Multi-Segment Pulse Layout**: Executive/Daily pulse containers align on a 4-axis grid (`50% / 50%` top body with `2 × 2` metric pairs aligned vertically with a 4-column recessed bottom band and full-width split bar underneath).
- **Cardless Spinning-Logo Loader**: Full-page loading overlay uses a clean frosted backdrop (`rgba(255,255,255,0.84)` / `rgba(9,9,11,0.80)` + `blur(8px)`) with a smoothly rotating `48px` Jetcommerce logo, muted status text, and slim `2px` orange progress track — no modal card box or blur glow.
- **Full Dual-Mode & Bilingual Parity**: Every page supports Light/Dark themes (`window.BITheme`) and full `EN / ID` switching (`window.BII18n`, `data-i18n`, `data-i18n-placeholder`, `data-i18n-title`, and `bilangchange`).

## Colors

### Primary & Monochrome Orange Tonal Ramp
- **Primary Signal Orange**: `#FF6B00` (Light) / `#FF7A1A` (Dark), hover `#E55E00` / `#FF8124`. Used alone for all bar charts, checklist/checkbox controls, progress bars, sliders, active nav/links, and primary buttons.
- **Orange Tonal Ramp (for multi-category differentiation only)**:
  - Light: `['#FF6B00', '#C2410C', '#FB923C', '#9A3412', '#FDBA74', '#EA580C', '#FED7AA', '#7C2D12']`
  - Dark: `['#FF7A1A', '#C2410C', '#FDBA74', '#EA580C', '#FED7AA', '#9A3412', '#FB923C', '#FFEDD5']`
- **2-Segment Split Bars (Platform vs Seller)**: `--orange-500` (`#FF6B00`/`#FF7A1A`) vs `--orange-300` (`#FDBA74` light) / `--orange-800` (`#9A3412` dark).

### Neutral Base (White & Zinc)
- **Light Mode**: Canvas `#F7F8FA` (`--background`), pure white cards & sidebar `#FFFFFF` (`--card`, `--sidebar`), recessed bands/headers `#F4F5F7` (`--muted`), hairlines `#E8EAEE` (`--border`), primary ink `#09090B` (`--foreground`), muted labels `#71717A` (`--muted-foreground`).
- **Dark Mode**: Carbon Zinc canvas `#09090B` (`--background`), card `#111113` (`--card`), sidebar `#0C0C0E` (`--sidebar`), recessed controls `#18181B` (`--muted`), dividers `#27272A` (`--border`), primary ink `#FAFAFA` (`--foreground`), muted labels `#A1A1AA` (`--muted-foreground`).

### Semantic Up / Down Delta Badges (Rule of Thumb)
- **Borderless Soft-Fill Rule**: Every growth/status pill uses `border: 0` (soft fill only, never an outline stroke).
- **Up / Positive Green**: `#15803D` on `rgba(22, 163, 74, 0.11)` (Light) / `#22C55E` on `rgba(34, 197, 94, 0.14)` (Dark).
- **Down / Negative Red**: `#DC2626` on `rgba(220, 38, 38, 0.10)` (Light) / `#F87171` on `rgba(248, 113, 113, 0.14)` (Dark).
- **Warning Amber**: `#B45309` on `rgba(217, 119, 6, 0.11)` (Light) / `#F59E0B` on `rgba(245, 158, 11, 0.14)` (Dark).
- **Flat / Neutral**: `--muted-foreground` on `--muted`.

## Typography

- **UI & Headings**: `Plus Jakarta Sans` (`-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`)
- **Numbers & KPIs**: `JetBrains Mono` with `font-variant-numeric: tabular-nums`
- **Minimum UI Floor**: Never below `0.72rem`–`0.75rem` for readable captions/headers; sentence case for table headers and labels (no shouting all-caps eyebrows).

## Shapes & Concentric Radii

- **Cards, Unified Strips, Topbars, Modals**: `18px` (`--radius-lg`)
- **Inner Panels, Dropdown Popovers, Callout Boxes**: `14px` (`--radius-md`)
- **Buttons, Inputs, Filter Pills, Segmented Controls, Sidebar Links**: `10px` (`--radius-sm`)
- **Active Nested Tab Triggers**: `7px` (`--radius-xs`, concentric inside `10px` track with `3px` padding)
- **Status Pills & Badges**: `999px`

## Layout & Navigation

- **Docked Collapsible Sidebar**: `248px` expanded / `64px` icon rail collapsed (centered `40×40px` icon hitboxes, `display: none !important` on collapsed labels/badges), persisted in `localStorage`. Never force-collapse via legacy `lte.sidebar.state`.
- **Sticky `52px` Header**: Sidebar toggle, `Section / Page` breadcrumb, `EN | ID` toggle, Fullscreen button, Light/Dark theme toggle.
- **Single-Row Control Strip**: Tabs, inline dimension toggles (`flex: 0 0 auto; white-space: nowrap` — never line-wrapping!), filters, Apply, Confidential Mask, and Export in one `32px`-height bar.
- **Domain Sections**: `28px` vertical rhythm (`bp2-sec-block` / `jc-sec-block`) with clean bottom-bordered `.bp2-sec-head` / `.jc-sec-head`.

## Do's and Don'ts

### Do:
- **Do** use single Primary Signal Orange (`#FF6B00`) for all bar charts, checklist buttons, progress bars, sliders, and active controls.
- **Do** use stepped Shades of Orange strictly for multi-category charts (pies, donuts, multi-line trends, scatter quadrants, 2-segment split bars).
- **Do** keep Up/Down delta badges soft-fill Green/Red with `border: 0`.
- **Do** consolidate sibling KPIs into hairline-divided strips (`1px solid var(--border)`).
- **Do** preserve all unmanaged PostgreSQL models (`managed = False`), `UserBrand` authorization, and existing API/DOM contracts.

### Don't:
- **Don't** introduce rainbow hues (`indigo`, `blue`, `purple`, `pink`, `cyan`, `lime`) in charts, badges, or UI accents.
- **Don't** put decorative icons on KPI headers, section headings, card titles, tabs, or callout boxes.
- **Don't** wrap the loading spinner in a modal card box or add glow halos.
- **Don't** let segmented toggle buttons (like `Brand Group`) wrap to two lines.
- **Don't** add colored left/top accent strips, gradient card washes, or hover bounce lifts to cards.
