"""
Centralized, reusable Gemini AI Insights service for Jetcommerce BI Dashboard.

Architecture:
- Strictly data-driven: Python computes all metrics via existing authorized ORM services
  (enforcing UserBrand scoping); Gemini only interprets the compact aggregated snapshot.
- Midnight WIB (00:00 Asia/Jakarta) Daily Cache Expiry:
  Because underlying warehouse data is daily batch-processed, cache entries automatically
  expire at the next 00:00 WIB (and include the WIB date in the cache key), maximizing
  cross-user cache hits during the day while supporting `force_refresh=True`.
- Flexible Chat-Block Structured Output:
  Returns natural narrative text + selective highlight cards + optional Chart.js chart
  spec + prioritized mitigations + clickable brand filters, strictly bounded to template
  keys (no free-text prompt injection).
"""

from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from django.core.cache import cache
from django.http import JsonResponse


DEFAULT_MODEL = "gemini-3.5-flash-lite"
DEFAULT_DAILY_AI_LIMIT = int(os.getenv("GEMINI_DAILY_USER_LIMIT", "15") or 15)
WIB_TZ = ZoneInfo("Asia/Jakarta")


class AIDisabledError(PermissionError):
    def __init__(self, message: str, quota: dict[str, Any] | None = None):
        super().__init__(message)
        self.quota = quota


class AIQuotaExceededError(RuntimeError):
    def __init__(self, message: str, quota: dict[str, Any] | None = None):
        super().__init__(message)
        self.quota = quota


def ai_error_response(exc: Exception) -> JsonResponse:
    if isinstance(exc, AIDisabledError):
        return JsonResponse(
            {"status": "error", "code": "AI_DISABLED", "message": str(exc), "quota": exc.quota},
            status=403,
        )
    if isinstance(exc, AIQuotaExceededError):
        return JsonResponse(
            {"status": "error", "code": "QUOTA_EXCEEDED", "message": str(exc), "quota": exc.quota},
            status=429,
        )
    if isinstance(exc, ValueError):
        return JsonResponse({"status": "error", "message": str(exc)}, status=400)
    return JsonResponse({"status": "error", "message": str(exc)}, status=503)


def get_user_ai_quota_status(user: Any) -> dict[str, Any]:
    """
    Computes daily AI Insight call quota for `user` (resets daily 00:00 WIB).
    - Superusers are automatically Unlimited (unless explicitly disabled via UserAIQuota).
    - Non-superusers default to DEFAULT_DAILY_AI_LIMIT (15 calls/day) with per-user override in Django Admin.
    - Only LIVE API calls (`cached=False`) count toward daily quota; cache hits are free.
    """
    from .models import AIUsageLog, UserAIQuota

    _, wib_date_str, next_midnight_iso = seconds_until_midnight_wib()
    today_wib = datetime.strptime(wib_date_str, "%Y-%m-%d").date()

    if not user or not getattr(user, "is_authenticated", False):
        return {
            "enabled": False,
            "is_unlimited": False,
            "limit": 0,
            "used": 0,
            "remaining": 0,
            "is_exhausted": True,
            "badge_text": "0/0 calls",
            "wib_date": wib_date_str,
            "resets_at_wib": next_midnight_iso,
        }

    cfg = UserAIQuota.objects.filter(user=user).first()
    enabled = True if cfg is None else bool(cfg.ai_enabled)
    is_unlimited = bool(getattr(user, "is_superuser", False)) or bool(cfg and cfg.is_unlimited)
    limit = None if is_unlimited else (
        int(cfg.daily_limit) if (cfg and cfg.daily_limit is not None) else DEFAULT_DAILY_AI_LIMIT
    )

    used = AIUsageLog.objects.filter(user=user, wib_date=today_wib, cached=False).count()
    remaining = None if is_unlimited else max(0, (limit or 0) - used)
    is_exhausted = False if is_unlimited else (used >= (limit or 0))
    badge_text = f"{used}/∞ calls" if is_unlimited else f"{used}/{limit} calls"

    return {
        "enabled": enabled,
        "is_unlimited": is_unlimited,
        "limit": limit,
        "used": used,
        "remaining": remaining,
        "is_exhausted": is_exhausted,
        "badge_text": badge_text,
        "wib_date": wib_date_str,
        "resets_at_wib": next_midnight_iso,
    }


def get_gemini_config() -> tuple[str, str]:
    api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    model = (
        os.getenv("GEMINI_INSIGHT_MODEL")
        or os.getenv("GEMINI_MODEL")
        or DEFAULT_MODEL
    ).strip()
    return api_key, model


def seconds_until_midnight_wib() -> tuple[int, str, str]:
    """Returns (ttl_seconds, wib_today_str, next_midnight_wib_iso)."""
    now_wib = datetime.now(WIB_TZ)
    next_midnight = (now_wib + timedelta(days=1)).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    ttl = max(60, int((next_midnight - now_wib).total_seconds()))
    return ttl, now_wib.strftime("%Y-%m-%d"), next_midnight.isoformat()


def _fmt_rp(val: Any) -> str:
    try:
        n = float(val or 0)
    except (TypeError, ValueError):
        return "Rp 0"
    sign = "-" if n < 0 else ""
    a = abs(n)
    if a >= 1_000_000_000_000:
        return f"{sign}Rp {a / 1_000_000_000_000:.2f}T"
    if a >= 1_000_000_000:
        return f"{sign}Rp {a / 1_000_000_000:.2f}B"
    if a >= 1_000_000:
        return f"{sign}Rp {a / 1_000_000:.1f}M"
    if a >= 1_000:
        return f"{sign}Rp {a / 1_000:.1f}K"
    return f"{sign}Rp {a:,.0f}"


def _r(val: Any, ndigits: int = 2) -> float | None:
    if val is None:
        return None
    try:
        return round(float(val), ndigits)
    except (TypeError, ValueError):
        return None


# ═══════════════════════════════════════════════════════════════════════════
# TEMPLATE CATALOG (Template-Driven Chat Badges — No Free-Text Input)
# ═══════════════════════════════════════════════════════════════════════════

SALES_SUMMARY_TEMPLATES: list[dict[str, str]] = [
    {
        "key": "executive_brief",
        "icon": "bi-stars",
        "label_en": "Executive Summary & Mitigation",
        "label_id": "Ringkasan Eksekutif & Mitigasi",
        "focus": (
            "Provide a comprehensive executive summary of MTD pacing, Today's commercial pulse, "
            "spot the sharpest problem/anomaly (behind target, CVR drop, or cancellation leakage), "
            "highlight top growth opportunities, and prescribe prioritized mitigation actions. "
            "Include a concise comparative bar/doughnut chart (e.g. Platform NMV Mix or Top Brands MTD NMV) if helpful."
        ),
    },
    {
        "key": "target_pacing",
        "icon": "bi-bullseye",
        "label_en": "Target Pacing & Gap Recovery",
        "label_id": "Pacing Target & Pemulihan Gap",
        "focus": (
            "Deep-dive on MTD Target Achievement, cutoff pace, projected full-month run-rate vs target, "
            "and specifically diagnose brands lagging behind target with concrete daily run-rate and commercial recovery steps. "
            "Include a chart comparing Top/Lagging Brands MTD NMV or Achievement %."
        ),
    },
    {
        "key": "cancellation_deep_dive",
        "icon": "bi-shield-exclamation",
        "label_en": "Cancellation & Seller-Fault",
        "label_id": "Bedah Pembatalan & Seller-Fault",
        "focus": (
            "Deep-dive on order leakage and cancellation forensics: total lost GMV, cancel rate %, "
            "responsibility split (Buyer vs Seller vs Logistics vs System), top cancellation reasons, "
            "and concrete warehouse SLA, stock sync, and payment/COD mitigation steps tied to the 50% recovery upside. "
            "Include a horizontalBar or doughnut chart of Top Cancellation Reasons Lost GMV or Fault Responsibility."
        ),
    },
    {
        "key": "channel_promo_audit",
        "icon": "bi-pie-chart",
        "label_en": "Channel Mix & Promo Audit",
        "label_id": "Komposisi Channel & Promo",
        "focus": (
            "Deep-dive on marketplace mix (Shopee, TikTok, Tokopedia, Lazada), Today's commercial pulse, "
            "platform vs seller promo/voucher subsidy share, Gross-to-Net conversion, and channel rebalancing recommendations. "
            "Include a chart of MTD NMV by Marketplace Platform."
        ),
    },
    {
        "key": "brand_playbook",
        "icon": "bi-trophy",
        "label_en": "Top vs Bottom Brand Playbook",
        "label_id": "Playbook Top vs Bottom Brand",
        "focus": (
            "Contrast the top performing brands against bottom/lagging brands across NMV, MoM growth, orders, "
            "visitors, and CVR. Identify winning patterns from leaders and prescribe turnaround actions for laggards. "
            "Include a horizontalBar chart comparing top brands MTD NMV."
        ),
    },
]

SALES_ANALYTICS_TEMPLATES: list[dict[str, str]] = [
    {
        "key": "executive_brief",
        "icon": "bi-stars",
        "label_en": "Executive Summary & Mitigation",
        "label_id": "Ringkasan Eksekutif & Mitigasi",
        "focus": (
            "Provide a comprehensive executive summary for the selected timeframe vs comparison period (M-1/WoW/YoY): "
            "key commercial performance & target achievement, sharpest problem/leakage/promo burn hotspots, "
            "top SKU/channel growth drivers, and prioritized mitigation steps. Include a concise chart from the snapshot."
        ),
    },
    {
        "key": "period_growth_audit",
        "icon": "bi-graph-up-arrow",
        "label_en": "Period Growth & Unit Economics",
        "label_id": "Pertumbuhan & Unit Economics",
        "focus": (
            "Deep-dive on selected timeframe vs comparison period: NMV, GMV, Net Orders, AOV, ASP, ABS, Visitors, CVR, CR, "
            "and discount/voucher dynamics. Pinpoint the exact metric lever driving growth or contraction. "
            "Include a chart comparing key metric growth % or platform actual NMV."
        ),
    },
    {
        "key": "sku_pareto_promo",
        "icon": "bi-box-seam",
        "label_en": "SKU Pareto & Promo Burn",
        "label_id": "Pareto SKU & Audit Bakar Promo",
        "focus": (
            "Deep-dive on SKU portfolio concentration (Top 5/10 Pareto dependency), Hero SKUs vs high-discount low-NMV "
            "promo-burn SKUs, and specific SKU pricing/discount reallocation actions. "
            "Include a horizontalBar chart of Top SKUs NMV."
        ),
    },
    {
        "key": "cancellation_recovery",
        "icon": "bi-shield-exclamation",
        "label_en": "Cancellation & Recovery Plan",
        "label_id": "Forensik Pembatalan & Pemulihan",
        "focus": (
            "Deep-dive on platform vulnerability matrix, top Pareto cancellation reasons, seller-fault vs logistics-fault "
            "breakdown, and a step-by-step operational plan to capture avoidable revenue recovery. "
            "Include a horizontalBar chart of Top Cancellation Reasons or Platform Lost GMV."
        ),
    },
    {
        "key": "channel_pacing_shift",
        "icon": "bi-columns-gap",
        "label_en": "Channel Target Pacing",
        "label_id": "Pacing Target per Channel",
        "focus": (
            "Deep-dive on platform target pacing (actual share vs target share, % achievement per marketplace) "
            "and channel reallocation recommendations. Include a bar chart of Actual NMV or Achievement % per Platform."
        ),
    },
    {
        "key": "geo_expansion",
        "icon": "bi-geo-alt",
        "label_en": "Geo Expansion & District Playbook",
        "label_id": "Ekspansi Wilayah & Playbook District",
        "focus": (
            "Deep-dive on 514-district geographic footprint: Jabodetabek vs Java Non-Jabo vs Ex-Java efficiency, "
            "Top 10 city concentration, Bleeding Giant high-cancel/rebate districts, Ex-Jabodetabek Hidden Gems, "
            "and city-level Channel Gaps (where a major marketplace lags national share). "
            "Include a horizontalBar chart of Top Districts NMV or Channel Gap Upside."
        ),
    },
]


DOUBLE_DATE_TEMPLATES: list[dict[str, str]] = [
    {
        "key": "campaign_debrief",
        "icon": "bi-trophy",
        "label_en": "Campaign War-Room Summary",
        "label_id": "Ringkasan Campaign Double Date",
        "focus": "Summarize overall campaign GMV/NMV achievement vs target, podium leaders, peak hourly velocity, and MoM/YoY uplift.",
    },
    {
        "key": "hourly_peak_audit",
        "icon": "bi-clock-history",
        "label_en": "Hourly Peak & Velocity",
        "label_id": "Jam Puncak & Velocity",
        "focus": "Analyze hourly GMV velocity, identify peak conversion hours vs dead hours, and recommend flash-sale/voucher timing.",
    },
    {
        "key": "platform_rebate_efficiency",
        "icon": "bi-shop",
        "label_en": "Platform Mix & Rebate ROI",
        "label_id": "Komposisi Platform & Rebate",
        "focus": "Compare marketplace GMV/UV/CVR efficiency and evaluate rebate/chip-in investment efficiency across platforms.",
    },
    {
        "key": "laggard_rescue",
        "icon": "bi-lightning-charge",
        "label_en": "Lagging Brand Rescue Plan",
        "label_id": "Aksi Penyelamatan Brand Tertinggal",
        "focus": "Identify brands lagging behind campaign target or low CVR despite high traffic (scatter matrix) and prescribe rapid actions.",
    },
]

ORDER_MART_TEMPLATES: list[dict[str, str]] = [
    {
        "key": "period_ledger_brief",
        "icon": "bi-file-earmark-spreadsheet",
        "label_en": "Periodic Revenue Brief",
        "label_id": "Ringkasan Laporan Periodik",
        "focus": "Summarize total NMV, GMV, Net Orders, AOV, ASP, and key MoM/YoY brand-platform shifts for the selected period.",
    },
    {
        "key": "promo_margin_audit",
        "icon": "bi-percent",
        "label_en": "Discount & Voucher Burn",
        "label_id": "Audit Diskon & Voucher",
        "focus": "Audit seller vs platform discount and voucher spend relative to NMV, spotting margin leakage by brand/platform.",
    },
    {
        "key": "brand_platform_matrix",
        "icon": "bi-grid-3x3-gap",
        "label_en": "Top & Declining Channels",
        "label_id": "Channel Tumbuh vs Turun",
        "focus": "Contrast fastest-growing vs declining Brand×Platform combinations vs M-1 and YoY with concrete follow-up steps.",
    },
    {
        "key": "daily_trend_check",
        "icon": "bi-graph-up",
        "label_en": "Daily Trend & Spikes",
        "label_id": "Tren Harian & Lonjakan",
        "focus": "Analyze daily NMV/GMV trajectory across the period, highlighting peak days, dips, and Gross-to-Net realization.",
    },
]

LIVESTREAM_TEMPLATES: list[dict[str, str]] = [
    {
        "key": "live_exec_summary",
        "icon": "bi-broadcast",
        "label_en": "Livestream Performance Brief",
        "label_id": "Ringkasan Performa Livestream",
        "focus": "Summarize Live GMV, Live Hours, GMV/Hour, GPM, Shopee vs TikTok split, and growth vs prior period.",
    },
    {
        "key": "funnel_dow_optimization",
        "icon": "bi-funnel",
        "label_en": "Funnel & Best Schedule",
        "label_id": "Funnel & Jadwal Jam Optimal",
        "focus": "Diagnose viewer-to-buyer funnel bottlenecks (CTR/CTOR) and Day-of-Week GMV/Hour peaks to optimize live schedules.",
    },
    {
        "key": "creator_productivity",
        "icon": "bi-people",
        "label_en": "Creator & Host Audit",
        "label_id": "Audit Produktivitas Host/Creator",
        "focus": "Evaluate top-performing vs underperforming creators/hosts by GMV/Hour, GPM, and cancel rate, plus coaching priorities.",
    },
    {
        "key": "brand_quadrant_plan",
        "icon": "bi-grid",
        "label_en": "Brand Quadrant Strategy",
        "label_id": "Strategi Kuadran Brand",
        "focus": "Review brand efficiency quadrants (high/low hours vs GMV/hour) to decide where to scale hours vs fix conversion.",
    },
]

SHORT_VIDEO_SUMMARY_TEMPLATES: list[dict[str, str]] = [
    {
        "key": "sv_mtd_brief",
        "icon": "bi-play-btn",
        "label_en": "Short Video MTD Brief",
        "label_id": "Ringkasan Short Video MTD",
        "focus": "Summarize MTD Video GMV, Views, Orders, GPM, CTR, CTOR, Engagement Rate, and DoD/MoM/YoY momentum.",
    },
    {
        "key": "sv_platform_mix",
        "icon": "bi-pie-chart",
        "label_en": "TikTok vs Shopee Video",
        "label_id": "TikTok vs Shopee Video",
        "focus": "Compare TikTok vs Shopee Short Video efficiency across GMV share, Views share, GPM, CTR, and MoM growth.",
    },
    {
        "key": "sv_brand_leaders",
        "icon": "bi-trophy",
        "label_en": "Brand Winners & Laggards",
        "label_id": "Brand Unggulan vs Tertinggal",
        "focus": "Compare top and lagging brands on Video GMV, GPM, and conversion to replicate winning short-video playbooks.",
    },
    {
        "key": "sv_30d_trend",
        "icon": "bi-activity",
        "label_en": "30-Day Momentum Check",
        "label_id": "Cek Momentum 30 Hari",
        "focus": "Spot spikes, fatigue, or viral breakout days across the 30-day video trend and recommend content cadence tweaks.",
    },
]

SHORT_VIDEO_ANALYTICS_TEMPLATES: list[dict[str, str]] = [
    {
        "key": "sv_period_audit",
        "icon": "bi-graph-up-arrow",
        "label_en": "Period Growth & Funnel",
        "label_id": "Pertumbuhan & Funnel Video",
        "focus": "Analyze selected period vs comparison across Video GMV, Views, GPM, CTR, CTOR, and Watch→Order funnel drop-offs.",
    },
    {
        "key": "sv_creator_leaderboard",
        "icon": "bi-person-video3",
        "label_en": "Top Creators & Videos",
        "label_id": "Top Creator & Video",
        "focus": "Highlight top revenue-driving creators/videos, concentration risk, and high-view low-conversion optimization opportunities.",
    },
    {
        "key": "sv_platform_specifics",
        "icon": "bi-layers",
        "label_en": "TikTok vs Shopee Deep-Dive",
        "label_id": "Bedah TikTok vs Shopee",
        "focus": "Contrast platform-specific mechanics (TikTok finish rate/engagement vs Shopee add-to-cart/placed sales).",
    },
    {
        "key": "sv_gpm_lift",
        "icon": "bi-lightning",
        "label_en": "How to Lift GPM & CTOR",
        "label_id": "Cara Naikkan GPM & CTOR",
        "focus": "Diagnose whether the main bottleneck is traffic (Views), hook/click (CTR), or offer/checkout (CTOR) and give P1-P3 fixes.",
    },
]

PRODUCT_MAPPING_TEMPLATES: list[dict[str, str]] = [
    {
        "key": "catalog_health",
        "icon": "bi-diagram-3",
        "label_en": "Catalog Completeness Audit",
        "label_id": "Audit Kelengkapan Katalog",
        "focus": "Summarize total SKUs, mapped vs unmapped completion %, category count, and immediate cleanup priorities.",
    },
    {
        "key": "unmapped_backlog",
        "icon": "bi-exclamation-circle",
        "label_en": "Unmapped SKU Backlog",
        "label_id": "Prioritas SKU Belum Terpetakan",
        "focus": "Analyze unmapped SKUs shown in the active scope, spot naming patterns, and suggest batch-mapping categories.",
    },
    {
        "key": "category_distribution",
        "icon": "bi-tags",
        "label_en": "Category Distribution",
        "label_id": "Distribusi Kategori Produk",
        "focus": "Review how SKUs are distributed across categories and flag fragmented or over-broad category buckets.",
    },
]

TARGET_MANAGEMENT_TEMPLATES: list[dict[str, str]] = [
    {
        "key": "target_allocation_brief",
        "icon": "bi-bullseye",
        "label_en": "Target Allocation Summary",
        "label_id": "Ringkasan Alokasi Target",
        "focus": "Summarize total target nominal, brand & platform target mix, store coverage, and daily average run-rate required.",
    },
    {
        "key": "target_gaps_check",
        "icon": "bi-shield-check",
        "label_en": "Coverage & Missing Gaps",
        "label_id": "Cek Gap & Target Kosong",
        "focus": "Spot stores, platforms, or dates with zero/missing targets or uneven daily pacing across the selected month.",
    },
    {
        "key": "platform_brand_mix",
        "icon": "bi-pie-chart",
        "label_en": "Brand & Platform Weight",
        "label_id": "Bobot Target Brand & Platform",
        "focus": "Break down target concentration across top brands, platforms, and Store PIC ownership.",
    },
]


SCOPE_PROFILES: dict[str, dict[str, Any]] = {
    "sales_summary": {
        "templates": SALES_SUMMARY_TEMPLATES,
        "role": "Senior E-Commerce Commercial BI Analyst (Sales Executive Summary)",
        "domain_context": (
            "Page scope: Daily & MTD Sales Executive Summary across brands and marketplaces. "
            "Key domain concepts: MTD Target Pacing & Cutoff Achievement, Today's Commercial Pulse (vs Yesterday & 7D Avg), "
            "Gross-to-Net Realization, Anomaly Watch (behind target, CVR drop, high CR), Cancellation Leakage (Buyer vs Seller vs Logistics), "
            "and Platform vs Seller promo investment."
        ),
    },
    "sales_analytics": {
        "templates": SALES_ANALYTICS_TEMPLATES,
        "role": "Senior E-Commerce Performance & Unit Economics Analyst (Sales Analytics)",
        "domain_context": (
            "Page scope: Periodic Sales Analytics comparing selected timeframe vs M-1/P-ND. "
            "Key domain concepts: NMV/GMV/Net Orders/AOV/ASP/ABS/Visitors/CVR/CR deltas, Platform Target Pacing, "
            "SKU Pareto concentration (Top 5/10 share), High-Discount Low-NMV Promo Burn SKUs, and Platform Vulnerability Cancellation Forensics."
        ),
    },
    "double_date": {
        "templates": DOUBLE_DATE_TEMPLATES,
        "role": "E-Commerce Campaign War-Room Analyst (Double Date & Payday Leaderboard)",
        "domain_context": (
            "Page scope: Double Date / Payday Campaign War-Room. "
            "Key domain concepts: Campaign GMV & NMV Target Achievement %, Podium & Brand Standings, Hourly Velocity & Peak Hours, "
            "Traffic (UV/PV) vs Conversion (CVR) Scatter Matrix, Platform Share, Rebate & Chip-in efficiency, and MoM/YoY campaign uplift."
        ),
    },
    "order_mart": {
        "templates": ORDER_MART_TEMPLATES,
        "role": "Commercial Revenue & Margin Analyst (Periodic Reports / Order Mart)",
        "domain_context": (
            "Page scope: Consolidated Periodic Reports (Order Mart). "
            "Key domain concepts: Total NMV, GMV, Net Orders, Net Quantity, AOV, ASP, Seller vs Platform Discount & Voucher spend ratios, "
            "Daily NMV/GMV trend, and Brand×Platform Pivot growth vs M-1 and YoY."
        ),
    },
    "livestream": {
        "templates": LIVESTREAM_TEMPLATES,
        "role": "Social Commerce Livestream Strategist (Livestream Performance)",
        "domain_context": (
            "Page scope: Marketplace Livestream Performance (Shopee Live & TikTok Live). "
            "Key domain concepts: Live GMV, Live Hours, GMV per Hour, GPM (GMV per 1,000 Views), Views→Click→Order→Buyer Funnel (CTR/CTOR), "
            "Day-of-Week Efficiency Pattern, Brand Efficiency Quadrants (Hours vs GMV/Hour), Cancel Rate, and Host/Creator Productivity."
        ),
    },
    "short_video_summary": {
        "templates": SHORT_VIDEO_SUMMARY_TEMPLATES,
        "role": "Short Video Commerce Strategist (Short Video Executive Summary)",
        "domain_context": (
            "Page scope: Short Video Commerce Executive Summary (TikTok & Shopee Video). "
            "Key domain concepts: MTD/WTD/Day/YTD Video GMV, Views, Video Orders, GPM, CTR, CTOR, Engagement Rate, New Followers, "
            "TikTok vs Shopee Video mix, 30-day momentum trend, and Brand breakdown."
        ),
    },
    "short_video_analytics": {
        "templates": SHORT_VIDEO_ANALYTICS_TEMPLATES,
        "role": "Short Video Funnel & Creator Performance Analyst (Short Video Analytics)",
        "domain_context": (
            "Page scope: Periodic Short Video Analytics & Creator Drilldown. "
            "Key domain concepts: Period vs comparison growth, Watch→Click→Order Funnel, TikTok specifics (finish rate, likes/comments/shares) "
            "vs Shopee specifics (add-to-cart, placed sales), Brand/Group breakdown, and Creator/Video concentration."
        ),
    },
    "product_mapping": {
        "templates": PRODUCT_MAPPING_TEMPLATES,
        "role": "Master Data & Catalog Governance Analyst (Product Mapping)",
        "domain_context": (
            "Page scope: SKU-to-Product-Category Master Data Mapping. "
            "Key domain concepts: Catalog Completeness %, Mapped vs Unmapped SKU backlog, Category taxonomy distribution, "
            "PIC ownership, and batch-mapping prioritization to keep downstream SKU reporting clean."
        ),
    },
    "target_management": {
        "templates": TARGET_MANAGEMENT_TEMPLATES,
        "role": "Commercial Planning & Target Allocation Analyst (Target Management)",
        "domain_context": (
            "Page scope: Monthly & Daily Brand/Store/Platform Sales Target Planning. "
            "Key domain concepts: Aggregate Target Nominal, Brand & Platform target weights, Active Store coverage, "
            "Daily pacing distribution, Store PIC allocation, and detecting missing/zero-target gaps."
        ),
    },
}


def get_templates_for_scope(scope: str) -> list[dict[str, str]]:
    profile = SCOPE_PROFILES.get(scope) or SCOPE_PROFILES["sales_summary"]
    return profile["templates"]


# ═══════════════════════════════════════════════════════════════════════════
# SNAPSHOT COMPACTORS (Extract dense, token-efficient facts with exact numbers)
# ═══════════════════════════════════════════════════════════════════════════

def build_sales_summary_snapshot(
    data: dict[str, Any],
    filters: dict[str, Any],
) -> dict[str, Any]:
    cards = data.get("cards") or {}
    tp = data.get("top_performers") or {}
    pulse = data.get("today_pulse_hub") or {}
    today_m = pulse.get("today") or {}
    growth_m = pulse.get("growth") or {}
    charts = data.get("charts") or {}
    plat_share_raw = charts.get("platform_share") or {}
    total_plat_nmv = sum(float(v or 0) for v in plat_share_raw.values()) or 1.0
    platform_mix = [
        {
            "platform": k,
            "mtd_nmv_rp": round(float(v or 0)),
            "mtd_nmv_fmt": _fmt_rp(v),
            "share_pct": round(float(v or 0) / total_plat_nmv * 100, 1),
        }
        for k, v in sorted(plat_share_raw.items(), key=lambda kv: float(kv[1] or 0), reverse=True)
    ]

    lb = data.get("leaderboard") or []

    def _pack_lb(row: dict[str, Any]) -> dict[str, Any]:
        m = row.get("metrics") or {}
        mtd_nmv_raw = float((m.get("nmv") or {}).get("mtd") or 0)
        return {
            "rank": row.get("rank"),
            "brand": row.get("brand"),
            "group": row.get("brand_group"),
            "mtd_nmv_rp": round(mtd_nmv_raw),
            "mtd_nmv": _fmt_rp(mtd_nmv_raw),
            "mtd_nmv_mom_pct": _r((m.get("nmv") or {}).get("vs_prev_mtd")),
            "today_nmv": _fmt_rp((m.get("nmv") or {}).get("today")),
            "today_nmv_dod_pct": _r((m.get("nmv") or {}).get("vs_prev_day")),
            "mtd_target_rp": round(float((m.get("target") or {}).get("mtd") or 0)),
            "mtd_target": _fmt_rp((m.get("target") or {}).get("mtd")),
            "mtd_ach_pct": _r((m.get("target_achievement") or {}).get("mtd"), 1),
            "mtd_orders": int(round(float((m.get("net_order") or {}).get("mtd") or 0))),
            "mtd_cvr_pct": _r((m.get("cvr") or {}).get("mtd"), 2),
        }

    top_brands = [_pack_lb(r) for r in lb[:8]]
    bottom_brands = [_pack_lb(r) for r in lb[-5:]] if len(lb) > 8 else []

    anomalies_compact = []
    for a in (data.get("anomalies") or []):
        sample_items = []
        for it in (a.get("items") or [])[:5]:
            sample_items.append({
                "brand": it.get("brand"),
                "ach_pct": _r(it.get("ach_pct"), 1),
                "gap": _fmt_rp(it.get("gap")) if it.get("gap") is not None else None,
                "today_cvr": _r(it.get("today_cvr"), 2),
                "delta_cvr": _r(it.get("delta_cvr"), 2),
                "cr_pct": _r(it.get("cr_pct"), 2),
            })
        anomalies_compact.append({
            "issue": a.get("issue"),
            "severity": a.get("severity"),
            "threshold": a.get("threshold"),
            "total_brands_affected": a.get("total_brands"),
            "affected_brands_preview": a.get("affected_brands"),
            "top_cases": [{k: v for k, v in s.items() if v is not None} for s in sample_items],
        })

    cs = data.get("cancellation_summary") or {}
    ck = cs.get("kpis") or {}
    c_reasons = [
        {
            "reason": r.get("std_reason"),
            "fault": r.get("fault_category"),
            "lost_gmv_rp": round(float(r.get("lost_gmv") or 0)),
            "lost_gmv": _fmt_rp(r.get("lost_gmv")),
            "lost_orders": int(round(float(r.get("lost_orders") or 0))),
            "share_pct": _r(r.get("share_pct"), 1),
        }
        for r in (cs.get("top_reasons") or [])[:5]
    ]

    dm = data.get("date_meta") or {}
    is_mtd_mode = bool(dm.get("is_mtd", True))
    active_pulse = today_m if is_mtd_mode else (pulse.get("mtd") or today_m)
    total_plat_promo = float(active_pulse.get("discount_from_platform") or 0) + float(active_pulse.get("voucher_paid_by_platform") or 0)
    total_seller_promo = float(active_pulse.get("discount_from_seller") or 0) + float(active_pulse.get("voucher_paid_by_seller") or 0)

    return {
        "page": "Sales Dashboard — Executive Summary",
        "as_of_date": data.get("as_of_date"),
        "start_date": data.get("start_date"),
        "end_date": data.get("end_date"),
        "date_mode": dm.get("mode", "mtd"),
        "period_label": dm.get("period_label"),
        "comparison_label": dm.get("comp_label"),
        "dimension": data.get("dimension"),
        "active_filters": filters,
        "mtd_pacing": {
            "actual_nmv_rp": round(float(cards.get("actual_nmv") or 0)),
            "actual_nmv": _fmt_rp(cards.get("actual_nmv")),
            "cutoff_target_nmv_rp": round(float(cards.get("target_nmv") or 0)),
            "cutoff_target_nmv": _fmt_rp(cards.get("target_nmv")),
            "full_month_target_nmv_rp": round(float(cards.get("full_month_target") or 0)) if is_mtd_mode else None,
            "full_month_target_nmv": _fmt_rp(cards.get("full_month_target")) if is_mtd_mode else None,
            "achievement_vs_cutoff_pct": _r(cards.get("achievement_pct"), 1),
            "projected_runrate_nmv": _fmt_rp(cards.get("runrate_nmv")) if is_mtd_mode else None,
            "avg_daily_nmv": _fmt_rp(cards.get("avg_daily_nmv")),
            "period_growth_pct": _r(cards.get("mtd_growth_pct"), 2),
        },
        "today_pulse": {
            "scope": "today_as_of" if is_mtd_mode else "selected_period",
            "nmv": _fmt_rp(active_pulse.get("nmv")),
            "gmv": _fmt_rp(active_pulse.get("gmv")),
            "nmv_vs_yesterday_pct": _r(growth_m.get("nmv_d1"), 2) if is_mtd_mode else None,
            "nmv_vs_7d_avg_pct": _r(growth_m.get("nmv_7d"), 2) if is_mtd_mode else None,
            "nmv_vs_prev_period_pct": _r(growth_m.get("nmv_mtd"), 2),
            "net_orders": int(round(float(active_pulse.get("net_order") or 0))),
            "visitors": int(round(float(active_pulse.get("visitors") or 0))),
            "cvr_pct": _r(active_pulse.get("cvr"), 2),
            "aov": _fmt_rp(active_pulse.get("aov")),
            "platform_promo_rp": round(total_plat_promo),
            "platform_promo": _fmt_rp(total_plat_promo),
            "seller_promo_rp": round(total_seller_promo),
            "seller_promo": _fmt_rp(total_seller_promo),
        },
        "top_and_bottom_today": {
            "top": {
                "brand": (tp.get("top") or {}).get("brand"),
                "today_gmv": _fmt_rp((tp.get("top") or {}).get("today_gmv")),
                "dod_growth_pct": _r((tp.get("top") or {}).get("growth"), 2),
            },
            "bottom": {
                "brand": (tp.get("bottom") or {}).get("brand"),
                "today_gmv": _fmt_rp((tp.get("bottom") or {}).get("today_gmv")),
                "dod_growth_pct": _r((tp.get("bottom") or {}).get("growth"), 2),
            },
        },
        "platform_mix_mtd": platform_mix,
        "anomalies": anomalies_compact,
        "cancellation_mtd": {
            "total_lost_gmv_rp": round(float(ck.get("lost_gmv") or 0)),
            "total_lost_gmv": _fmt_rp(ck.get("lost_gmv")),
            "lost_gmv_mom_pct": _r(ck.get("lost_gmv_mom"), 2),
            "lost_orders": int(round(float(ck.get("lost_orders") or 0))),
            "cancel_rate_orders_pct": _r(ck.get("cancel_rate_orders"), 2),
            "cancel_rate_gmv_pct": _r(ck.get("cancel_rate_gmv"), 2),
            "seller_avoidable_loss_rp": round(float(ck.get("seller_lost_gmv") or 0)),
            "seller_avoidable_loss": _fmt_rp(ck.get("seller_lost_gmv")),
            "seller_avoidable_share_pct": _r(ck.get("avoidable_loss_pct"), 1),
            "buyer_loss_rp": round(float(ck.get("buyer_lost_gmv") or 0)),
            "buyer_loss": _fmt_rp(ck.get("buyer_lost_gmv")),
            "logistics_loss_rp": round(float(ck.get("logistics_lost_gmv") or 0)),
            "logistics_loss": _fmt_rp(ck.get("logistics_lost_gmv")),
            "recovery_50_pct_seller_cut": _fmt_rp((cs.get("recovery_simulation") or {}).get("recovery_50")),
            "top_reasons": c_reasons,
        },
        "total_brands_in_view": len(lb),
        "top_brands_leaderboard": top_brands,
        "bottom_brands_leaderboard": bottom_brands,
    }


def build_sales_analytics_snapshot(
    data: dict[str, Any],
    filters: dict[str, Any],
    geo_data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    comp_metrics = {}
    for m in (data.get("comprehensive_metrics") or []):
        key = m.get("key") or m.get("name")
        fmt = m.get("format")
        cur_v = m.get("current_value")
        prev_v = m.get("previous_value")
        if fmt == "currency":
            cur_s, prev_s = _fmt_rp(cur_v), _fmt_rp(prev_v)
        elif fmt == "percent":
            cur_s = f"{_r(cur_v, 2)}%"
            prev_s = f"{_r(prev_v, 2)}%"
        else:
            cur_s, prev_s = _r(cur_v, 2), _r(prev_v, 2)
        comp_metrics[key] = {
            "current": cur_s,
            "previous": prev_s,
            "growth_pct": _r(m.get("growth"), 2),
        }

    plat_pacing = [
        {
            "platform": p.get("platform"),
            "actual_nmv_rp": round(float(p.get("actual_nmv") or 0)),
            "actual_nmv": _fmt_rp(p.get("actual_nmv")),
            "target_nmv_rp": round(float(p.get("target_val") or 0)),
            "target_nmv": _fmt_rp(p.get("target_val")),
            "actual_share_pct": _r(p.get("actual_share"), 1),
            "target_share_pct": _r(p.get("target_share"), 1),
            "achieved_pct": _r(p.get("achieved_pct"), 1),
        }
        for p in (data.get("platform_targets") or [])
    ]

    prod_perf = (data.get("product_performance") or {}).get("total_period") or []
    sku_agg: dict[str, dict[str, Any]] = {}
    for row in prod_perf:
        code = (row.get("sku_code") or row.get("product_name") or "").strip()
        if not code:
            continue
        cur = sku_agg.setdefault(code, {
            "sku": code,
            "name": (row.get("product_name") or code)[:55],
            "brand": row.get("brand"),
            "nmv": 0.0,
            "gmv": 0.0,
            "disc": 0.0,
            "orders": 0,
        })
        cur["nmv"] += float(row.get("nmv") or 0)
        cur["gmv"] += float(row.get("gmv") or 0)
        cur["disc"] += float(row.get("platform_discount") or 0) + float(row.get("seller_discount") or 0)
        cur["orders"] += int(round(float(row.get("net_orders") or 0)))

    sku_list = [s for s in sku_agg.values() if s["nmv"] > 0 or s["disc"] > 0]
    sku_list.sort(key=lambda x: x["nmv"], reverse=True)
    total_sku_nmv = sum(s["nmv"] for s in sku_list) or 1.0
    top5_share = round(sum(s["nmv"] for s in sku_list[:5]) / total_sku_nmv * 100, 1) if sku_list else 0.0
    top10_share = round(sum(s["nmv"] for s in sku_list[:10]) / total_sku_nmv * 100, 1) if sku_list else 0.0

    def _pack_sku(s: dict[str, Any]) -> dict[str, Any]:
        disc_depth = (s["disc"] / s["gmv"] * 100) if s["gmv"] > 0 else 0.0
        return {
            "sku": s["sku"],
            "name": s["name"],
            "brand": s["brand"],
            "nmv_rp": round(s["nmv"]),
            "nmv": _fmt_rp(s["nmv"]),
            "share_pct": round(s["nmv"] / total_sku_nmv * 100, 1),
            "discount_depth_pct": round(disc_depth, 1),
            "orders": s["orders"],
        }

    med_nmv = sku_list[len(sku_list) // 2]["nmv"] if sku_list else 0.0
    promo_burn = [
        _pack_sku(s)
        for s in sorted(sku_list, key=lambda x: (x["disc"] / x["gmv"]) if x["gmv"] > 0 else 0, reverse=True)
        if s["gmv"] > 0 and (s["disc"] / s["gmv"] * 100) >= 20 and s["nmv"] <= med_nmv
    ][:5]

    ca = data.get("cancellation_analytics") or {}
    ck = ca.get("kpis") or {}
    vuln = [
        {
            "platform": p.get("platform"),
            "lost_gmv_rp": round(float(p.get("lost_gmv") or 0)),
            "lost_gmv": _fmt_rp(p.get("lost_gmv")),
            "lost_orders": int(round(float(p.get("lost_orders") or 0))),
            "seller_pct": _r(p.get("seller_pct"), 1),
            "logistics_pct": _r(p.get("logistics_pct"), 1),
            "top_reason": p.get("top_reason"),
        }
        for p in (ca.get("platform_vulnerability") or [])[:5]
    ]
    c_pareto = [
        {
            "reason": r.get("std_reason"),
            "fault": r.get("fault_category"),
            "lost_gmv_rp": round(float(r.get("lost_gmv") or 0)),
            "lost_gmv": _fmt_rp(r.get("lost_gmv")),
            "share_pct": _r(r.get("share_pct"), 1),
        }
        for r in (ca.get("top_reasons_pareto") or [])[:5]
    ]

    return {
        "page": "Sales Dashboard — Periodic Analytics",
        "period_label": data.get("period_label"),
        "comparison_label": data.get("prev_period_label"),
        "num_days": data.get("num_days"),
        "dimension": data.get("dimension"),
        "selected_brand": data.get("selected_brand"),
        "selected_brand_group": data.get("selected_brand_group"),
        "active_filters": filters,
        "target_summary": {
            "target_nmv": _fmt_rp(data.get("target")),
            "target_achievement_pct": _r(data.get("target_achievement"), 1),
        },
        "metrics_vs_comparison": comp_metrics,
        "platform_target_pacing": plat_pacing,
        "product_portfolio": {
            "total_active_skus": len(sku_list),
            "top_5_pareto_share_pct": top5_share,
            "top_10_pareto_share_pct": top10_share,
            "top_skus": [_pack_sku(s) for s in sku_list[:8]],
            "high_discount_low_nmv_watch": promo_burn,
        },
        "cancellation_forensics": {
            "total_lost_gmv_rp": round(float(ck.get("total_lost_gmv") or ck.get("lost_gmv") or 0)),
            "total_lost_gmv": _fmt_rp(ck.get("total_lost_gmv") or ck.get("lost_gmv")),
            "cancel_rate_orders_pct": _r(ck.get("cancel_rate_orders"), 2),
            "seller_fault_gmv": _fmt_rp(ck.get("seller_fault_gmv")),
            "recovery_50_pct": _fmt_rp((ca.get("recovery_simulation") or {}).get("recovery_50") or (float(ck.get("seller_fault_gmv") or 0) * 0.5)),
            "platform_vulnerability": vuln,
            "top_reasons_pareto": c_pareto,
        },
        **(_pack_geo_snapshot(geo_data) if geo_data and geo_data.get("has_data") else {}),
    }


def _pack_geo_snapshot(geo: dict[str, Any]) -> dict[str, Any]:
    ks = geo.get("kpi_strip") or {}
    dists = geo.get("districts") or []
    bleeding = sorted(
        [d for d in dists if d.get("quadrant") == "bleeding_giant"],
        key=lambda x: x.get("nmv", 0) * x.get("cancel_rate_pct", 0),
        reverse=True,
    )[:5]
    gems = sorted(
        [d for d in dists if d.get("quadrant") in ("hidden_gem", "cash_cow") and d.get("tier") != "Jabodetabek" and (d.get("nmv_growth") or 0) > 0],
        key=lambda x: (x.get("nmv_growth") or 0, x.get("nmv") or 0),
        reverse=True,
    )[:5]
    gaps = (geo.get("channel_gaps") or [])[:5]
    return {
        "geo_district_intelligence": {
            "active_districts": f"{ks.get('active_districts', 0)}/{ks.get('total_districts', 514)}",
            "top10_city_share_pct": ks.get("top10_share_pct"),
            "avg_cancel_rate_pct": ks.get("avg_cancel_rate_pct"),
            "avg_rebate_pct": ks.get("avg_rebate_pct"),
            "tier_split": [
                {
                    "tier": t.get("tier"),
                    "share_pct": t.get("share_pct"),
                    "nmv": _fmt_rp(t.get("nmv")),
                    "growth_pct": t.get("nmv_growth"),
                    "cancel_rate_pct": t.get("cancel_rate_pct"),
                    "rebate_pct": t.get("rebate_pct"),
                }
                for t in (geo.get("tier_split") or [])
            ],
            "top_districts": [
                {
                    "district": d.get("name"),
                    "province": d.get("province_short"),
                    "nmv": _fmt_rp(d.get("nmv")),
                    "nmv_rp": round(float(d.get("nmv") or 0)),
                    "growth_pct": d.get("nmv_growth"),
                    "cancel_pct": d.get("cancel_rate_pct"),
                    "rebate_pct": d.get("rebate_pct"),
                    "top_channel": d.get("top_platform"),
                }
                for d in dists[:8]
            ],
            "bleeding_giants": [
                {
                    "district": d.get("name"),
                    "nmv": _fmt_rp(d.get("nmv")),
                    "cancel_pct": d.get("cancel_rate_pct"),
                    "rebate_pct": d.get("rebate_pct"),
                }
                for d in bleeding
            ],
            "ex_jabo_hidden_gems": [
                {
                    "district": d.get("name"),
                    "province": d.get("province_short"),
                    "nmv": _fmt_rp(d.get("nmv")),
                    "growth_pct": d.get("nmv_growth"),
                    "cancel_pct": d.get("cancel_rate_pct"),
                }
                for d in gems
            ],
            "top_channel_gaps": [
                {
                    "district": g.get("name"),
                    "under_indexed_platform": g.get("platform"),
                    "city_share_pct": g.get("city_plat_share_pct"),
                    "national_share_pct": g.get("nat_plat_share_pct"),
                    "est_upside": _fmt_rp(g.get("est_upside_nmv")),
                    "est_upside_rp": round(float(g.get("est_upside_nmv") or 0)),
                }
                for g in gaps
            ],
        }
    }


def build_double_date_snapshot(
    data: dict[str, Any],
    filters: dict[str, Any],
) -> dict[str, Any]:
    s = data.get("summary") or {}
    cm = data.get("comparison_meta") or {}
    lb = data.get("leaderboard") or []
    top_brands = [
        {
            "rank": r.get("rank"),
            "brand": r.get("brand"),
            "gmv_rp": round(float(r.get("total_gmv") or 0)),
            "gmv": _fmt_rp(r.get("total_gmv")),
            "nmv_rp": round(float(r.get("total_nmv") or 0)),
            "nmv": _fmt_rp(r.get("total_nmv")),
            "target_rp": round(float(r.get("target") or 0)),
            "target": _fmt_rp(r.get("target")),
            "ach_gmv_pct": _r(r.get("target_achieve_gmv"), 1),
            "ach_nmv_pct": _r(r.get("target_achieve_nmv"), 1),
            "orders": int(round(float(r.get("total_orders") or 0))),
            "uv": int(round(float(r.get("total_uv") or 0))),
            "cvr_pct": _r(r.get("cvr"), 2),
            "mom_gmv_pct": _r(r.get("mom_gmv_growth"), 1),
            "yoy_gmv_pct": _r(r.get("yoy_gmv_growth"), 1),
        }
        for r in lb[:10]
    ]
    bottom_brands = [
        {
            "rank": r.get("rank"),
            "brand": r.get("brand"),
            "gmv": _fmt_rp(r.get("total_gmv")),
            "ach_gmv_pct": _r(r.get("target_achieve_gmv"), 1),
            "cvr_pct": _r(r.get("cvr"), 2),
        }
        for r in lb[-5:]
    ] if len(lb) > 10 else []

    platforms = [
        {
            "platform": p.get("platform"),
            "gmv_rp": round(float(p.get("gmv") or 0)),
            "gmv": _fmt_rp(p.get("gmv")),
            "nmv_rp": round(float(p.get("nmv") or 0)),
            "nmv": _fmt_rp(p.get("nmv")),
            "orders": int(round(float(p.get("orders") or 0))),
            "uv": int(round(float(p.get("uv") or 0))),
            "cvr_pct": _r(p.get("cvr"), 2),
            "gmv_share_pct": _r(p.get("gmv_share"), 1),
        }
        for p in (data.get("platform_breakdown") or [])
    ]

    hv = data.get("hourly_velocity") or {}
    hrs = hv.get("hours") or []
    t_series = hv.get("total_series") or []
    hourly_pairs = [
        {"hour": str(h), "gmv_rp": round(float(v or 0)), "gmv": _fmt_rp(v)}
        for h, v in zip(hrs, t_series)
        if float(v or 0) > 0
    ]
    peak_hours = sorted(hourly_pairs, key=lambda x: x["gmv_rp"], reverse=True)[:5]

    return {
        "page": "Double Date / Payday Campaign War-Room",
        "campaign_date": data.get("date"),
        "latest_active_hour": data.get("latest_active_hour_label"),
        "active_filters": filters,
        "comparison": {
            "mom_label": cm.get("mom_label"),
            "yoy_label": cm.get("yoy_label"),
            "has_mom": cm.get("has_mom_data"),
            "has_yoy": cm.get("has_yoy_data"),
        },
        "campaign_summary": {
            "total_gmv_rp": round(float(s.get("total_gmv") or 0)),
            "total_gmv": _fmt_rp(s.get("total_gmv")),
            "total_nmv_rp": round(float(s.get("total_nmv") or 0)),
            "total_nmv": _fmt_rp(s.get("total_nmv")),
            "total_target_rp": round(float(s.get("total_target") or 0)),
            "total_target": _fmt_rp(s.get("total_target")),
            "target_ach_gmv_pct": _r(s.get("total_target_achieve_gmv"), 1),
            "target_ach_nmv_pct": _r(s.get("total_target_achieve_nmv"), 1),
            "total_orders": int(round(float(s.get("total_orders") or 0))),
            "total_units": int(round(float(s.get("total_units") or 0))),
            "total_uv": int(round(float(s.get("total_uv") or 0))),
            "blended_cvr_pct": _r(s.get("blended_cvr"), 2),
            "overall_aov": _fmt_rp(s.get("overall_aov")),
            "overall_rpv": _fmt_rp(s.get("overall_rpv")),
            "mom_gmv_growth_pct": _r(s.get("mom_gmv_growth"), 1),
            "yoy_gmv_growth_pct": _r(s.get("yoy_gmv_growth"), 1),
        },
        "platform_breakdown": platforms,
        "peak_hours": peak_hours,
        "total_brands": len(lb),
        "top_brands_leaderboard": top_brands,
        "bottom_brands_leaderboard": bottom_brands,
    }


def build_order_mart_snapshot(
    data: dict[str, Any],
    filters: dict[str, Any],
) -> dict[str, Any]:
    kpi = data.get("summary_kpi") or {}
    nmv = float(kpi.get("total_nmv") or 0)
    gmv = float(kpi.get("total_gmv") or 0)
    plat_rows = [
        {
            "platform": p.get("platform"),
            "nmv_rp": round(float(p.get("nmv") or 0)),
            "nmv": _fmt_rp(p.get("nmv")),
            "share_pct": round(float(p.get("nmv") or 0) / nmv * 100, 1) if nmv > 0 else 0.0,
        }
        for p in sorted(data.get("platform_data") or [], key=lambda x: float(x.get("nmv") or 0), reverse=True)
    ]

    pivot = data.get("pivot_data") or []
    pivot_sorted = sorted(pivot, key=lambda r: float(r.get("total_nmv_selected") or 0), reverse=True)
    top_combos = [
        {
            "brand": r.get("brand"),
            "platform": r.get("platform"),
            "nmv_rp": round(float(r.get("total_nmv_selected") or 0)),
            "nmv": _fmt_rp(r.get("total_nmv_selected")),
            "mom_growth_pct": _r(r.get("total_nmv_growth_prev"), 1),
            "yoy_growth_pct": _r(r.get("total_nmv_growth_yoy"), 1),
            "net_orders": int(round(float(r.get("net_orders_selected") or 0))),
            "seller_disc_pct": _r(float(r.get("seller_discount_percentage_selected") or 0) * 100, 1),
            "plat_disc_pct": _r(float(r.get("platform_discount_percentage_selected") or 0) * 100, 1),
        }
        for r in pivot_sorted[:10]
    ]

    trend = data.get("trend_data") or []
    trend_compact = [
        {
            "date": str(t.get("date"))[:10],
            "nmv_rp": round(float(t.get("nmv") or 0)),
            "nmv": _fmt_rp(t.get("nmv")),
            "gmv_rp": round(float(t.get("gmv") or 0)),
        }
        for t in trend[-14:]
    ]

    return {
        "page": "Periodic Reports (Order Mart)",
        "active_filters": filters,
        "summary_kpi": {
            "total_nmv_rp": round(nmv),
            "total_nmv": _fmt_rp(nmv),
            "total_gmv_rp": round(gmv),
            "total_gmv": _fmt_rp(gmv),
            "gross_to_net_pct": round(nmv / gmv * 100, 1) if gmv > 0 else 0.0,
            "net_orders": int(round(float(kpi.get("net_orders") or 0))),
            "net_quantity": int(round(float(kpi.get("net_quantity") or 0))),
            "aov": _fmt_rp(kpi.get("AOV")),
            "asp": _fmt_rp(kpi.get("ASP")),
            "seller_discount_rp": round(float(kpi.get("seller_discount") or 0)),
            "seller_discount": _fmt_rp(kpi.get("seller_discount")),
            "platform_discount_rp": round(float(kpi.get("platform_discount") or 0)),
            "platform_discount": _fmt_rp(kpi.get("platform_discount")),
        },
        "platform_mix": plat_rows,
        "top_brand_platform_pivot": top_combos,
        "recent_daily_trend": trend_compact,
    }


def build_livestream_snapshot(
    summary_data: dict[str, Any],
    creators_data: dict[str, Any] | None,
    filters: dict[str, Any],
) -> dict[str, Any]:
    meta = summary_data.get("meta") or {}
    kpi = summary_data.get("kpi") or {}
    plat_split = [
        {
            "platform": p.get("platform") or p.get("label"),
            "gmv_rp": round(float(p.get("gmv") or 0)),
            "gmv": _fmt_rp(p.get("gmv")),
            "live_hours": _r(p.get("live_hours"), 1),
            "gmv_per_hour_rp": round(float(p.get("gmv_per_hour") or 0)),
            "gmv_per_hour": _fmt_rp(p.get("gmv_per_hour")),
            "gpm_rp": round(float(p.get("gpm") or 0)),
            "gpm": _fmt_rp(p.get("gpm")),
            "net_orders": int(round(float(p.get("net_orders") or 0))),
            "cancel_rate_pct": _r(p.get("cancel_rate_pct"), 1),
        }
        for p in (summary_data.get("platform_split") or [])
    ]
    funnel = [
        {
            "stage": f.get("stage"),
            "value": int(round(float(f.get("value") or 0))),
            "rate_pct": _r(f.get("rate_from_prev"), 2),
            "rate_label": f.get("rate_label"),
        }
        for f in (summary_data.get("funnel") or [])
    ]
    dow = [
        {
            "day": d.get("day_short"),
            "avg_gmv_rp": round(float(d.get("avg_gmv") or 0)),
            "avg_gmv": _fmt_rp(d.get("avg_gmv")),
            "gmv_per_hour_rp": round(float(d.get("gmv_per_hour") or 0)),
            "gmv_per_hour": _fmt_rp(d.get("gmv_per_hour")),
            "avg_hours": _r(d.get("avg_hours"), 1),
        }
        for d in (summary_data.get("dow_pattern") or [])
    ]
    brands = [
        {
            "brand": b.get("brand") or b.get("label"),
            "gmv_rp": round(float(b.get("gmv") or 0)),
            "gmv": _fmt_rp(b.get("gmv")),
            "live_hours": _r(b.get("live_hours"), 1),
            "gmv_per_hour_rp": round(float(b.get("gmv_per_hour") or 0)),
            "gmv_per_hour": _fmt_rp(b.get("gmv_per_hour")),
            "gpm": _fmt_rp(b.get("gpm")),
            "cancel_rate_pct": _r(b.get("cancel_rate_pct"), 1),
            "quadrant": b.get("quadrant"),
        }
        for b in sorted(summary_data.get("brands") or [], key=lambda x: float(x.get("gmv") or 0), reverse=True)[:10]
    ]
    creators_raw = (creators_data or {}).get("creators") or (creators_data or {}).get("items") or []
    top_creators = [
        {
            "creator": c.get("creator_name") or c.get("creator_id"),
            "brand": c.get("brand"),
            "platform": c.get("platform"),
            "gmv_rp": round(float(c.get("gmv") or 0)),
            "gmv": _fmt_rp(c.get("gmv")),
            "live_hours": _r(c.get("live_hours"), 1),
            "gmv_per_hour": _fmt_rp(c.get("gmv_per_hour")),
            "gpm": _fmt_rp(c.get("gpm")),
            "diagnosis": c.get("diagnosis_label") or c.get("diagnosis"),
        }
        for c in creators_raw[:8]
    ]

    return {
        "page": "Livestream Performance",
        "period": f"{meta.get('start_date')} to {meta.get('end_date')} ({meta.get('period_days')}d)",
        "active_filters": filters,
        "kpi": {
            "total_gmv_rp": round(float(kpi.get("total_gmv") or 0)),
            "total_gmv": _fmt_rp(kpi.get("total_gmv")),
            "gmv_growth_pct": _r(kpi.get("gmv_growth_pct"), 1),
            "total_hours": _r(kpi.get("total_hours"), 1),
            "hours_growth_pct": _r(kpi.get("hours_growth_pct"), 1),
            "avg_gmv_per_hour_rp": round(float(kpi.get("avg_gmv_per_hour") or 0)),
            "avg_gmv_per_hour": _fmt_rp(kpi.get("avg_gmv_per_hour")),
            "shopee_share_pct": _r(kpi.get("shopee_share_pct"), 1),
            "tiktok_share_pct": _r(kpi.get("tiktok_share_pct"), 1),
            "active_creators": int(round(float(kpi.get("active_creators") or 0))),
        },
        "platform_split": plat_split,
        "funnel": funnel,
        "dow_verdict": summary_data.get("dow_verdict"),
        "dow_pattern": dow,
        "brands": brands,
        "top_creators": top_creators,
    }


def build_short_video_summary_snapshot(
    data: dict[str, Any],
    filters: dict[str, Any],
) -> dict[str, Any]:
    meta = data.get("meta") or {}
    kpis = data.get("kpis") or {}
    mtd = kpis.get("mtd") or {}
    mom = kpis.get("mom_growth") or {}
    yoy = kpis.get("yoy_growth") or {}
    day = kpis.get("day") or {}

    def _gv(obj: Any) -> float | None:
        return _r(obj.get("value") if isinstance(obj, dict) else obj, 2)

    platforms = [
        {
            "platform": p.get("platform"),
            "gmv_rp": round(float((p.get("metrics") or {}).get("video_gmv") or 0)),
            "gmv": _fmt_rp((p.get("metrics") or {}).get("video_gmv")),
            "gmv_share_pct": _r(p.get("gmv_share"), 1),
            "views": int(round(float((p.get("metrics") or {}).get("views") or 0))),
            "views_share_pct": _r(p.get("views_share"), 1),
            "gpm": _fmt_rp((p.get("metrics") or {}).get("gpm")),
            "ctr_pct": _r((p.get("metrics") or {}).get("ctr"), 2),
            "ctor_pct": _r((p.get("metrics") or {}).get("ctor"), 2),
            "mom_gmv_pct": _gv((p.get("mom_growth") or {}).get("video_gmv")),
        }
        for p in (data.get("platform_comparison") or [])
    ]

    entities = [
        {
            "name": b.get("label") or b.get("key"),
            "gmv_rp": round(float((b.get("metrics") or {}).get("video_gmv") or 0)),
            "gmv": _fmt_rp((b.get("metrics") or {}).get("video_gmv")),
            "gmv_share_pct": _r(b.get("gmv_share"), 1),
            "views": int(round(float((b.get("metrics") or {}).get("views") or 0))),
            "orders": int(round(float((b.get("metrics") or {}).get("video_sku_orders") or 0))),
            "gpm": _fmt_rp((b.get("metrics") or {}).get("gpm")),
            "ctr_pct": _r((b.get("metrics") or {}).get("ctr"), 2),
            "ctor_pct": _r((b.get("metrics") or {}).get("ctor"), 2),
            "mom_gmv_pct": _gv((b.get("mom_growth") or {}).get("video_gmv")),
        }
        for b in (data.get("breakdown") or [])[:10]
    ]

    trend = [
        {
            "date": t.get("date"),
            "gmv_rp": round(float(t.get("video_gmv") or 0)),
            "views": int(round(float(t.get("views") or 0))),
            "orders": int(round(float(t.get("video_sku_orders") or 0))),
        }
        for t in (data.get("daily_trend") or [])[-14:]
    ]

    return {
        "page": "Short Video Performance — Executive Summary",
        "as_of_date": meta.get("as_of_date"),
        "dimension": meta.get("dimension"),
        "active_filters": filters,
        "mtd_kpis": {
            "video_gmv_rp": round(float(mtd.get("video_gmv") or 0)),
            "video_gmv": _fmt_rp(mtd.get("video_gmv")),
            "video_gmv_mom_pct": _gv(mom.get("video_gmv")),
            "video_gmv_yoy_pct": _gv(yoy.get("video_gmv")),
            "views": int(round(float(mtd.get("views") or 0))),
            "views_mom_pct": _gv(mom.get("views")),
            "orders": int(round(float(mtd.get("video_sku_orders") or 0))),
            "gpm": _fmt_rp(mtd.get("gpm")),
            "ctr_pct": _r(mtd.get("ctr"), 2),
            "ctor_pct": _r(mtd.get("ctor"), 2),
            "engagement_rate_pct": _r(mtd.get("engagement_rate"), 2),
            "new_followers": int(round(float(mtd.get("new_followers") or 0))),
        },
        "latest_day_kpis": {
            "video_gmv": _fmt_rp(day.get("video_gmv")),
            "views": int(round(float(day.get("views") or 0))),
            "orders": int(round(float(day.get("video_sku_orders") or 0))),
        },
        "platform_comparison": platforms,
        "entity_breakdown": entities,
        "recent_14d_trend": trend,
    }


def build_short_video_analytics_snapshot(
    data: dict[str, Any],
    creators_data: dict[str, Any] | None,
    filters: dict[str, Any],
) -> dict[str, Any]:
    meta = data.get("meta") or {}
    kpis = data.get("kpis") or {}
    cur = kpis.get("current") or {}
    gr = kpis.get("growth") or {}

    def _gv(obj: Any) -> float | None:
        return _r(obj.get("value") if isinstance(obj, dict) else obj, 2)

    platforms = [
        {
            "platform": p.get("platform"),
            "gmv_rp": round(float((p.get("current") or {}).get("video_gmv") or 0)),
            "gmv": _fmt_rp((p.get("current") or {}).get("video_gmv")),
            "gmv_share_pct": _r(p.get("gmv_share"), 1),
            "views": int(round(float((p.get("current") or {}).get("views") or 0))),
            "gpm": _fmt_rp((p.get("current") or {}).get("gpm")),
            "ctr_pct": _r((p.get("current") or {}).get("ctr"), 2),
            "ctor_pct": _r((p.get("current") or {}).get("ctor"), 2),
            "growth_gmv_pct": _gv((p.get("growth") or {}).get("video_gmv")),
        }
        for p in (data.get("platform_split") or [])
    ]

    funnel = [
        {
            "stage": f.get("stage"),
            "value": int(round(float(f.get("value") or 0))),
            "rate_from_prev_pct": _r(f.get("rate_from_prev"), 2),
        }
        for f in (data.get("funnel") or [])
    ]

    entities = [
        {
            "name": e.get("label") or e.get("key"),
            "gmv_rp": round(float((e.get("current") or {}).get("video_gmv") or 0)),
            "gmv": _fmt_rp((e.get("current") or {}).get("video_gmv")),
            "gmv_share_pct": _r(e.get("gmv_share"), 1),
            "views": int(round(float((e.get("current") or {}).get("views") or 0))),
            "gpm": _fmt_rp((e.get("current") or {}).get("gpm")),
            "growth_gmv_pct": _gv((e.get("growth") or {}).get("video_gmv")),
        }
        for e in (data.get("entity_breakdown") or [])[:10]
    ]

    c_rows = (creators_data or {}).get("rows") or (creators_data or {}).get("items") or []
    top_creators = [
        {
            "creator": c.get("creator_name") or c.get("creator_username") or c.get("title") or "Creator",
            "brand": c.get("brand"),
            "platform": c.get("platform"),
            "gmv_rp": round(float(c.get("video_gmv") or 0)),
            "gmv": _fmt_rp(c.get("video_gmv")),
            "views": int(round(float(c.get("views") or 0))),
            "orders": int(round(float(c.get("video_sku_orders") or 0))),
            "gpm": _fmt_rp(c.get("gpm")),
        }
        for c in c_rows[:8]
    ]

    return {
        "page": "Short Video Performance — Periodic Analytics",
        "period": f"{meta.get('start_date')} to {meta.get('end_date')} vs {meta.get('comp_label')}",
        "dimension": meta.get("dimension"),
        "active_filters": filters,
        "kpis": {
            "video_gmv_rp": round(float(cur.get("video_gmv") or 0)),
            "video_gmv": _fmt_rp(cur.get("video_gmv")),
            "video_gmv_growth_pct": _gv(gr.get("video_gmv")),
            "views": int(round(float(cur.get("views") or 0))),
            "views_growth_pct": _gv(gr.get("views")),
            "orders": int(round(float(cur.get("video_sku_orders") or 0))),
            "orders_growth_pct": _gv(gr.get("video_sku_orders")),
            "gpm": _fmt_rp(cur.get("gpm")),
            "gpm_growth_pct": _gv(gr.get("gpm")),
            "ctr_pct": _r(cur.get("ctr"), 2),
            "ctor_pct": _r(cur.get("ctor"), 2),
            "engagement_rate_pct": _r(cur.get("engagement_rate"), 2),
        },
        "funnel": funnel,
        "platform_split": platforms,
        "platform_specifics": data.get("platform_specifics") or {},
        "entity_breakdown": entities,
        "top_creators": top_creators,
    }


def build_product_mapping_snapshot(
    data: dict[str, Any],
    filters: dict[str, Any],
) -> dict[str, Any]:
    kpis = data.get("kpis") or {}
    total = int(kpis.get("total") or 0)
    mapped = int(kpis.get("mapped") or 0)
    unmapped = int(kpis.get("unmapped") or 0)
    comp_pct = round(mapped / total * 100, 1) if total > 0 else 0.0

    cat_counts: dict[str, int] = {}
    sample_unmapped = []
    for it in (data.get("items") or []):
        if it.get("is_mapped"):
            cat = str(it.get("category") or "Other")
            cat_counts[cat] = cat_counts.get(cat, 0) + 1
        elif len(sample_unmapped) < 12:
            sample_unmapped.append({
                "sku": it.get("sku"),
                "name": str(it.get("name") or "")[:60],
                "brand_group": it.get("brand_group"),
            })

    top_cats = [
        {"category": k, "sku_count": v}
        for k, v in sorted(cat_counts.items(), key=lambda kv: kv[1], reverse=True)[:10]
    ]

    return {
        "page": "Product Mapping — Master Data Catalog",
        "brand_group": data.get("brand_group"),
        "active_filters": filters,
        "kpis": {
            "total_skus": total,
            "mapped_skus": mapped,
            "unmapped_skus": unmapped,
            "completeness_pct": comp_pct,
            "categories_count": int(kpis.get("categories_count") or len(data.get("categories") or [])),
        },
        "available_categories_sample": (data.get("categories") or [])[:25],
        "category_distribution_sample": top_cats,
        "unmapped_skus_sample": sample_unmapped,
    }


def build_target_management_snapshot(
    records: list[dict[str, Any]],
    filters: dict[str, Any],
) -> dict[str, Any]:
    total_target = 0.0
    by_brand: dict[str, float] = {}
    by_platform: dict[str, float] = {}
    by_pic: dict[str, float] = {}
    stores: set[str] = set()
    zero_rows = 0
    dates: set[str] = set()

    for r in records:
        t = float(r.get("target") or 0)
        b = str(r.get("brand") or "Unknown")
        p = str(r.get("platform") or "Unknown")
        pic = str(r.get("store_pic") or "Unassigned")
        st = str(r.get("store_name") or b)
        dt = str(r.get("date") or "")[:10]
        total_target += t
        by_brand[b] = by_brand.get(b, 0.0) + t
        by_platform[p] = by_platform.get(p, 0.0) + t
        by_pic[pic] = by_pic.get(pic, 0.0) + t
        stores.add(st)
        if dt:
            dates.add(dt)
        if t <= 0:
            zero_rows += 1

    brand_list = [
        {
            "brand": k,
            "target_rp": round(v),
            "target": _fmt_rp(v),
            "share_pct": round(v / total_target * 100, 1) if total_target > 0 else 0.0,
        }
        for k, v in sorted(by_brand.items(), key=lambda kv: kv[1], reverse=True)[:10]
    ]
    plat_list = [
        {
            "platform": k,
            "target_rp": round(v),
            "target": _fmt_rp(v),
            "share_pct": round(v / total_target * 100, 1) if total_target > 0 else 0.0,
        }
        for k, v in sorted(by_platform.items(), key=lambda kv: kv[1], reverse=True)
    ]
    pic_list = [
        {"pic": k, "target_rp": round(v), "target": _fmt_rp(v)}
        for k, v in sorted(by_pic.items(), key=lambda kv: kv[1], reverse=True)[:8]
    ]

    return {
        "page": "Target Management — Commercial Target Allocation",
        "active_filters": filters,
        "summary": {
            "total_target_rp": round(total_target),
            "total_target": _fmt_rp(total_target),
            "total_records": len(records),
            "unique_brands": len(by_brand),
            "unique_stores": len(stores),
            "unique_days": len(dates),
            "avg_daily_target": _fmt_rp(total_target / len(dates)) if dates else "Rp 0",
            "zero_target_rows": zero_rows,
        },
        "target_by_brand": brand_list,
        "target_by_platform": plat_list,
        "target_by_pic": pic_list,
    }


# ═══════════════════════════════════════════════════════════════════════════
# FLEXIBLE CHAT RESPONSE SCHEMA (Text + Highlight Cards + Optional Chart + Actions)
# ═══════════════════════════════════════════════════════════════════════════

CHAT_INSIGHT_SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "propertyOrdering": [
        "intro_text",
        "title",
        "health_status",
        "highlights",
        "chart",
        "analysis_sections",
        "mitigations",
        "quick_actions",
        "focus_brands",
    ],
    "properties": {
        "intro_text": {
            "type": "STRING",
            "description": "Direct answer or short caption (1 sentence for chart-only, 1-2 sentences for quick Q&A, 2-3 sentences for full summary).",
        },
        "title": {
            "type": "STRING",
            "description": "Short 3-6 word heading (max 55 chars), or empty string '' for chart-only and quick factual replies.",
        },
        "health_status": {
            "type": "STRING",
            "enum": ["None", "Strong", "Watch", "Critical"],
            "description": "Use 'None' for chart-only, quick factual, or action-only replies. Only use Strong/Watch/Critical for full executive summaries or health audits.",
        },
        "highlights": {
            "type": "ARRAY",
            "description": "0-2 compact KPI cards. Leave empty [] for chart-only or when cards aren't needed.",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "tone": {"type": "STRING", "enum": ["primary", "alert", "warm", "deep"]},
                    "badge": {"type": "STRING"},
                    "metric": {"type": "STRING"},
                    "label": {"type": "STRING"},
                    "note": {"type": "STRING"},
                    "focus_brand": {"type": "STRING"},
                },
                "required": ["tone", "badge", "metric", "label", "note"],
            },
        },
        "analysis_sections": {
            "type": "ARRAY",
            "description": "0-3 analytical sections. MUST be empty [] for chart-only and quick factual replies.",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "heading": {"type": "STRING"},
                    "body": {"type": "STRING"},
                    "bullets": {
                        "type": "ARRAY",
                        "items": {"type": "STRING"},
                    },
                },
                "required": ["heading", "body"],
            },
        },
        "chart": {
            "type": "OBJECT",
            "nullable": True,
            "description": "Populate when the user asks for a chart/visualization OR when a chart clarifies comparison/summary. Set null for quick factual or pure text replies.",
            "properties": {
                "type": {
                    "type": "STRING",
                    "enum": [
                        "bar",
                        "horizontalBar",
                        "stackedBar",
                        "line",
                        "area",
                        "doughnut",
                        "pie",
                        "polarArea",
                        "radar",
                    ],
                },
                "title": {"type": "STRING"},
                "subtitle": {"type": "STRING"},
                "unit": {"type": "STRING", "enum": ["idr", "pct", "count"]},
                "labels": {
                    "type": "ARRAY",
                    "items": {"type": "STRING"},
                },
                "values": {
                    "type": "ARRAY",
                    "items": {"type": "NUMBER"},
                },
                "series": {
                    "type": "ARRAY",
                    "items": {
                        "type": "OBJECT",
                        "properties": {
                            "label": {"type": "STRING"},
                            "values": {
                                "type": "ARRAY",
                                "items": {"type": "NUMBER"},
                            },
                        },
                        "required": ["label", "values"],
                    },
                },
            },
            "required": ["type", "title", "unit", "labels"],
        },
        "mitigations": {
            "type": "ARRAY",
            "description": "0-3 prioritized action items. MUST be empty [] unless the user asks for recommendations/mitigation OR a full executive summary.",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "priority": {"type": "STRING", "enum": ["P1", "P2", "P3"]},
                    "owner": {"type": "STRING"},
                    "action": {"type": "STRING"},
                    "impact": {"type": "STRING"},
                },
                "required": ["priority", "owner", "action", "impact"],
            },
        },
        "quick_actions": {
            "type": "ARRAY",
            "description": "0-3 contextual deep-link action buttons to jump to ANY dashboard page (including other modules or historical dates/brands/platforms discussed in this answer). Leave [] if navigation isn't helpful.",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "label": {"type": "STRING", "description": "Crisp button label (max 42 chars), e.g. 'Buka Livestream: Whiskas (Des)' or 'Buka Order Mart: Nov 2026'."},
                    "page": {
                        "type": "STRING",
                        "enum": [
                            "sales_summary",
                            "sales_analytics",
                            "double_date",
                            "order_mart",
                            "livestream",
                            "short_video_summary",
                            "short_video_analytics",
                            "product_mapping",
                            "target_management",
                        ],
                    },
                    "brand": {"type": "STRING"},
                    "platform": {"type": "STRING"},
                    "start_date": {"type": "STRING", "description": "YYYY-MM-DD"},
                    "end_date": {"type": "STRING", "description": "YYYY-MM-DD"},
                    "date": {"type": "STRING", "description": "YYYY-MM-DD for summary as_of_date or double_date campaign"},
                    "month": {"type": "STRING", "description": "YYYY-MM for target_management"},
                    "brand_group": {"type": "STRING", "description": "For product_mapping"},
                    "status": {"type": "STRING", "description": "mapped | unmapped | all for product_mapping"},
                },
                "required": ["label", "page"],
            },
        },
        "focus_brands": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
        },
    },
    "required": ["intro_text", "title", "health_status", "highlights", "analysis_sections", "mitigations"],
}


def _call_gemini_structured(
    system_prompt: str,
    contents: list[dict[str, Any]],
    response_schema: dict[str, Any],
    max_output_tokens: int = 1800,
    tools: list[dict[str, Any]] | None = None,
    tool_user: Any = None,
) -> tuple[dict[str, Any], dict[str, Any], str, list[str]]:
    """
    Calls Gemini structured JSON endpoint with automatic retry/fallback AND
    optional agentic cross-page/historical function-calling loop (up to 3 rounds).
    Returns `(parsed_json, total_usage, used_model, tools_used_labels)`.
    """
    from .ai_tools import execute_ai_tool

    api_key, primary_model = get_gemini_config()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY belum dikonfigurasi di .env.")

    fallback_models = [
        m.strip()
        for m in (os.getenv("GEMINI_FALLBACK_MODELS") or "gemini-3.1-flash-lite,gemini-3.5-flash").split(",")
        if m.strip() and m.strip() != primary_model
    ]
    attempts: list[str] = [primary_model, primary_model] + fallback_models

    def _invoke_once(
        working_contents: list[dict[str, Any]],
        allow_tools: bool,
        force_tool_call: bool = False,
    ) -> tuple[dict[str, Any] | None, list[dict[str, Any]], dict[str, Any] | None, dict[str, int], str]:
        gen_cfg: dict[str, Any] = {
            "temperature": 0.35 if force_tool_call else 0.4,
            "maxOutputTokens": max_output_tokens,
        }
        if not force_tool_call:
            gen_cfg["responseMimeType"] = "application/json"
            gen_cfg["responseSchema"] = response_schema

        req_body: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": working_contents,
            "generationConfig": gen_cfg,
        }
        if allow_tools and tools:
            req_body["tools"] = tools
            if force_tool_call:
                req_body["toolConfig"] = {"functionCallingConfig": {"mode": "ANY"}}

        payload_bytes = json.dumps(req_body, ensure_ascii=False).encode("utf-8")
        primary_err: str | None = None
        last_err = "Layanan Gemini sedang sibuk. Silakan coba lagi sebentar lagi."

        for idx, model in enumerate(attempts):
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            req = urllib.request.Request(
                url,
                data=payload_bytes,
                headers={
                    "Content-Type": "application/json",
                    "x-goog-api-key": api_key,
                },
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=28) as resp:
                    cand_raw = json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                body = e.read().decode("utf-8", errors="replace")
                if e.code == 429:
                    err_msg = f"Kuota Gemini Free Tier ({model}) sedang penuh (429). Coba lagi sebentar lagi."
                    if model == primary_model and not primary_err:
                        primary_err = err_msg
                    last_err = err_msg
                    continue
                if e.code in (500, 502, 503, 504):
                    err_msg = f"Model {model} sedang mengalami lonjakan trafik sementara ({e.code}). Silakan coba lagi."
                    if model == primary_model and not primary_err:
                        primary_err = err_msg
                    last_err = err_msg
                    if idx == 0:
                        time.sleep(1.5)
                    continue
                if e.code == 404:
                    err_msg = f"Model {model} tidak tersedia."
                    if model == primary_model and not primary_err:
                        primary_err = err_msg
                    last_err = err_msg
                    continue
                raise RuntimeError(f"Gemini API error ({e.code}): {body[:220]}")
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                err_msg = f"Koneksi ke {model} timeout/terputus: {getattr(e, 'reason', e)}"
                if model == primary_model and not primary_err:
                    primary_err = err_msg
                last_err = err_msg
                continue

            candidates = cand_raw.get("candidates") or []
            if not candidates:
                last_err = f"Model {model} tidak mengembalikan kandidat jawaban."
                continue

            cand_content = candidates[0].get("content") or {}
            parts = cand_content.get("parts") or []
            usage_raw = cand_raw.get("usageMetadata") or {}
            round_usage = {
                "prompt_tokens": int(usage_raw.get("promptTokenCount", 0) or 0),
                "output_tokens": int(usage_raw.get("candidatesTokenCount", 0) or 0),
                "total_tokens": int(usage_raw.get("totalTokenCount", 0) or 0),
            }

            # Check if Gemini requested one or more tool/function calls
            fn_calls = [p["functionCall"] for p in parts if isinstance(p, dict) and p.get("functionCall")]
            if fn_calls and allow_tools:
                return cand_content, fn_calls, None, round_usage, model

            text = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
            if not text:
                last_err = f"Respons JSON dari {model} kosong."
                continue
            try:
                cand_parsed = json.loads(text)
                if not isinstance(cand_parsed, dict):
                    raise ValueError("JSON root bukan object")
                if len(str(cand_parsed.get("title") or "")) > 120:
                    raise ValueError("Judul terdeteksi abnormal/berulang")
                return cand_content, [], cand_parsed, round_usage, model
            except (json.JSONDecodeError, ValueError):
                last_err = f"Respons terstruktur dari {model} terpotong/tidak valid. Sedang mencoba ulang."
                continue

        raise RuntimeError(primary_err or last_err)

    working_contents = list(contents)
    total_usage = {"prompt_tokens": 0, "output_tokens": 0, "total_tokens": 0}
    tools_used_labels: list[str] = []
    total_tool_calls = 0
    used_model = primary_model
    max_tool_rounds = 3 if (tools and tool_user is not None) else 0
    deflection_retried = False

    def _looks_like_lazy_deflection(parsed_obj: dict[str, Any]) -> bool:
        intro_low = str(parsed_obj.get("intro_text") or "").lower()
        deflect_phrases = (
            "silakan gunakan menu",
            "silakan buka",
            "buka halaman",
            "buka modul",
            "belum tersedia di snapshot",
            "tidak tersedia di snapshot",
            "tidak tersedia di tampilan",
            "saya tidak punya akses",
            "please open",
            "use the menu",
            "not available in the current snapshot",
        )
        if any(p in intro_low for p in deflect_phrases):
            return True
        has_qa = bool(parsed_obj.get("quick_actions"))
        has_body = bool(parsed_obj.get("analysis_sections") or parsed_obj.get("chart") or parsed_obj.get("highlights"))
        if has_qa and not has_body and len(intro_low) < 260:
            return True
        return False

    for round_idx in range(max_tool_rounds + 1):
        allow_tools = bool(tools and tool_user is not None and round_idx < max_tool_rounds and total_tool_calls < 5)
        cand_content, fn_calls, parsed_json, round_usage, used_model = _invoke_once(
            working_contents, allow_tools=allow_tools, force_tool_call=False
        )
        total_usage["prompt_tokens"] += round_usage["prompt_tokens"]
        total_usage["output_tokens"] += round_usage["output_tokens"]
        total_usage["total_tokens"] += round_usage["total_tokens"]

        if parsed_json is not None:
            # Anti-Deflection Guard: if model skipped calling tools and told user to open another menu,
            # force an explicit tool-planning call (`mode='ANY'`) so it actually fetches the live data!
            if allow_tools and not tools_used_labels and not deflection_retried and _looks_like_lazy_deflection(parsed_json):
                deflection_retried = True
                fc_content, forced_calls, _, fc_usage, used_model = _invoke_once(
                    working_contents, allow_tools=True, force_tool_call=True
                )
                total_usage["prompt_tokens"] += fc_usage["prompt_tokens"]
                total_usage["output_tokens"] += fc_usage["output_tokens"]
                total_usage["total_tokens"] += fc_usage["total_tokens"]
                if forced_calls and fc_content is not None:
                    cand_content = fc_content
                    fn_calls = forced_calls
                    parsed_json = None
                else:
                    return parsed_json, total_usage, used_model, tools_used_labels
            else:
                return parsed_json, total_usage, used_model, tools_used_labels

        if fn_calls and cand_content is not None:
            # Preserve exact model turn (including Gemini 3.x thoughtSignature!)
            model_turn = {"role": cand_content.get("role") or "model", "parts": cand_content.get("parts") or []}
            working_contents.append(model_turn)

            resp_parts: list[dict[str, Any]] = []
            for fc in fn_calls:
                if total_tool_calls >= 5:
                    break
                total_tool_calls += 1
                fn_name = str(fc.get("name") or "")
                fn_args = fc.get("args") or {}
                tool_data, ui_label = execute_ai_tool(fn_name, fn_args, tool_user)
                if ui_label and ui_label not in tools_used_labels:
                    tools_used_labels.append(ui_label)

                fr_payload: dict[str, Any] = {
                    "name": fn_name,
                    "response": {"result": tool_data},
                }
                if fc.get("id"):
                    fr_payload["id"] = fc["id"]
                resp_parts.append({"functionResponse": fr_payload})

            working_contents.append({"role": "user", "parts": resp_parts})
            continue

    raise RuntimeError("Model gagal menyelesaikan analisis setelah pemanggilan data lintas halaman.")


def generate_cached_insight(
    *,
    scope: str,
    snapshot: dict[str, Any],
    template_key: str = "",
    prompt: str = "",
    history: list[dict[str, str]] | None = None,
    lang: str = "id",
    force_refresh: bool = False,
    user: Any = None,
) -> dict[str, Any]:
    """
    Generates (or returns cached) conversational-style structured AI insight.
    Supports both free-text `prompt` (with sliding-window `history`) and preset `template_key`.
    Cache & daily user quota automatically reset at 00:00 WIB (Asia/Jakarta).
    Only live API calls (`cached=False`) consume the user's daily quota.
    """
    from .models import AIUsageLog

    lang = "en" if (lang or "").lower() == "en" else "id"
    _, model = get_gemini_config()
    ttl_seconds, wib_date, expires_at_wib = seconds_until_midnight_wib()
    today_wib_date = datetime.strptime(wib_date, "%Y-%m-%d").date()

    quota_status: dict[str, Any] | None = None
    if user is not None and getattr(user, "is_authenticated", False):
        quota_status = get_user_ai_quota_status(user)
        if not quota_status["enabled"]:
            msg = (
                "AI Insight access is disabled for your account. Contact an administrator."
                if lang == "en"
                else "Akses AI Insight untuk akun Anda sedang dinonaktifkan oleh admin."
            )
            raise AIDisabledError(msg, quota_status)

    templates = get_templates_for_scope(scope)
    clean_prompt = (prompt or "").strip()[:1000]
    clean_history = [
        {"role": ("model" if h.get("role") == "model" else "user"), "text": str(h.get("text") or "").strip()[:600]}
        for h in (history or [])[-6:]
        if str(h.get("text") or "").strip()
    ]

    if clean_prompt:
        mode_key = "freetext"
        request_label = clean_prompt[:80]
        directive = f"USER QUESTION:\n{clean_prompt}"
    else:
        tpl_key = (template_key or "executive_brief").strip()
        tpl = next((t for t in templates if t["key"] == tpl_key), None)
        if not tpl:
            raise ValueError(f"Template insight tidak dikenal: {tpl_key}")
        mode_key = tpl_key
        request_label = tpl["label_en"] if lang == "en" else tpl["label_id"]
        directive = f"TEMPLATE REQUESTED: {request_label}\nANALYTICAL FOCUS: {tpl['focus']}"

    snapshot_json = json.dumps(snapshot, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    hist_json = json.dumps(clean_history, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    user_cache_tag = f"u{getattr(user, 'id', 0)}" if (user is not None and getattr(user, "is_authenticated", False)) else "anon"
    digest = hashlib.sha256(
        f"v7|{wib_date}|{user_cache_tag}|{scope}|{mode_key}|{clean_prompt.lower()}|{hist_json}|{lang}|{model}|{snapshot_json}".encode("utf-8")
    ).hexdigest()
    cache_key = f"jc_ai_chat:{digest}"

    if not force_refresh:
        cached_val = cache.get(cache_key)
        if cached_val:
            if user is not None and getattr(user, "is_authenticated", False):
                AIUsageLog.objects.create(
                    user=user,
                    wib_date=today_wib_date,
                    scope=scope,
                    cached=True,
                )
            out = {
                **cached_val,
                "cached": True,
            }
            if quota_status is not None:
                out["quota"] = quota_status
            return out

    # Enforce daily quota ONLY before a live API call (cache hits above are free)
    if quota_status is not None and quota_status["is_exhausted"]:
        msg = (
            f"Daily AI Insight limit reached ({quota_status['used']}/{quota_status['limit']} calls). Resets automatically at 00:00 WIB."
            if lang == "en"
            else f"Jatah AI Insight harian Anda sudah habis ({quota_status['used']}/{quota_status['limit']} calls). Reset otomatis pukul 00:00 WIB."
        )
        raise AIQuotaExceededError(msg, quota_status)

    lang_instruction = (
        "Respond in the same language as the user's prompt (default sharp executive English if unclear). Use **bold** for key metrics or brand names."
        if lang == "en"
        else "Jawab dalam bahasa yang sama dengan pertanyaan user (default Bahasa Indonesia eksekutif yang natural & tajam). Gunakan **bold** untuk angka kunci atau nama brand penting."
    )

    from .ai_tools import AI_TOOL_DECLARATIONS, APP_SITEMAP_CONTEXT, resolve_quick_actions

    yesterday_wib = (today_wib_date - timedelta(days=1)).isoformat()
    profile = SCOPE_PROFILES.get(scope) or SCOPE_PROFILES["sales_summary"]
    system_prompt = (
        f"You are Jetcommerce's {profile['role']} speaking inside a sharp, omniscient executive chat assistant.\n"
        f"CURRENT DATE (WIB): {wib_date} (latest completed daily batch cutoff: {yesterday_wib}).\n"
        f"ACTIVE PAGE RIGHT NOW: {profile['domain_context']}\n\n"
        f"{APP_SITEMAP_CONTEXT}\n\n"
        "CROSS-PAGE & HISTORICAL TOOL CALLING (MANDATORY — READ CAREFULLY):\n"
        "- You have LIVE AUTHORIZED TOOLS to query ANY module in the sitemap above AND ANY historical date, past month, or brand (e.g., 'bulan lalu', 'November 2026 penuh', 'Oktober', '11.11', 'minggu lalu', 'Livestream', 'Short Video', 'Double Date', 'Product Mapping', 'Target Management').\n"
        "- FORBIDDEN REFUSALS: NEVER say 'data bulan X belum tersedia di snapshot', 'saya tidak punya akses ke halaman tersebut', or 'Anda dapat membuka halaman Periodic Reports / Livestream sendiri'. YOU must call the tool yourself right now and give the user the real answer!\n"
        "- MULTI-PERIOD & CROSS-CHANNEL RULE: Whenever the user asks to compare quarters/months (e.g. Q1 vs Q2, H1 vs H2, Oct vs Nov), rank Top & Bottom brands across custom periods, OR compare Total Sales vs Livestream & Short Video contribution %, IMMEDIATELY call `analyze_cross_channel_periods` with the exact period list (e.g. Q1 2026 = 2026-01-01..2026-03-31, Q2 2026 = 2026-04-01..2026-06-30)!\n"
        "- HISTORICAL SALES RULE: Whenever the user asks for NMV/GMV/Orders/metrics of ANY single past month or date range outside the active snapshot (e.g. full November 2026 -> start_date='2026-11-01', end_date='2026-11-30'), IMMEDIATELY call `fetch_periodic_order_mart` or `fetch_sales_analytics` or `fetch_sales_summary`.\n"
        "- EFFICIENCY RULE: Only skip tools when the active DASHBOARD SNAPSHOT JSON ALREADY contains the exact requested page, timeframe, and entity.\n"
        "- Only inform the user data is missing AFTER a tool call itself returns empty records or an access error.\n\n"
        "CORE BEHAVIOR (CRITICAL):\n"
        "1. ANSWER THE EXACT QUESTION DIRECTLY: Read what the user literally asked. Do NOT drift into a generic overview or answer something they didn't ask. If they ask a follow-up, build directly on the conversation history.\n"
        "2. ZERO REPETITIVE TEMPLATES: NEVER repeat the same fixed combination of elements across different questions. Empty arrays (`[]`) and `null` are PREFERRED whenever a visual block wasn't asked for.\n"
        "3. STRICT DATA GROUNDING: ONLY cite exact numbers, percentages, brands, platforms, creators, SKUs, and categories present in DASHBOARD SNAPSHOT JSON or returned by your tool calls. NEVER invent missing numbers.\n\n"
        "INTENT-ADAPTIVE LAYOUT MODES:\n"
        "- A. CHART-ONLY / VISUALIZATION REQUEST ('bikinin pie/doughnut/bar/radar chart...', 'tampilkan grafik... aja'):\n"
        "  Populate `chart` + 1 crisp caption sentence in `intro_text` (<= 15 words). Set `title`: '', `health_status`: 'None', `highlights`: [], `analysis_sections`: [], `mitigations`: [], `focus_brands`: [].\n"
        "- B. QUICK FACTUAL / DIRECT Q&A ('berapa...', 'siapa #1...', 'apakah...', 'mana yang paling...'):\n"
        "  Direct 1–3 sentence `intro_text` with exact **bold** figures. Set `title`: '', `health_status`: 'None', `analysis_sections`: [], `chart`: null, `mitigations`: []. Emit 0 or at most 1 highlight card ONLY if it genuinely spotlights the answer.\n"
        "- C. FOCUSED COMPARISON / DIAGNOSTIC / 'WHY' QUESTION ('kenapa...', 'bandingkan...', 'bedah...'):\n"
        "  Short `title` (<= 6 words), focused `intro_text`, 1–2 concise `analysis_sections`, and 1 well-matched `chart` ONLY if >= 3 comparable numbers make it clearer. Keep `highlights` 0–2 and `mitigations`: [] UNLESS the user asked for fixes/recommendations. Set `health_status`: 'None' unless evaluating overall health.\n"
        "- D. ACTION / MITIGATION / STRATEGY REQUEST ('gimana cara...', 'kasih action plan...', 'rekomendasi...'):\n"
        "  Short `title`, framing `intro_text`, `health_status`: 'None', and 1–3 concrete `mitigations` (`P1`/`P2`/`P3` with owner & measurable impact). Skip unnecessary cards/charts.\n"
        "- E. COMPREHENSIVE SUMMARY / FULL AUDIT ('ringkasan lengkap', 'audit menyeluruh', 'executive summary'):\n"
        "  Full executive treatment: short `title`, `health_status` ('Strong'/'Watch'/'Critical'), `intro_text`, 1–2 `highlights`, 1–3 `analysis_sections`, 1 `chart`, 2–3 `mitigations`, `focus_brands`.\n\n"
        "CROSS-PAGE QUICK ACTIONS (`quick_actions`):\n"
        "- NEVER use `quick_actions` as a substitute or excuse to skip calling a tool! You MUST ALWAYS call the appropriate data tool FIRST to answer the user's question with real numbers, and THEN attach `quick_actions` as convenient drill-down shortcuts.\n"
        "- Whenever your answer references ANOTHER page/module (e.g., Livestream, Short Video, Double Date, Periodic Reports, Sales Analytics, Product Mapping, Target Management) OR a specific historical date range / brand / platform, emit 1–3 concise `quick_actions` pointing directly to that target `page` with exact matching filter parameters. For date-range pages (`sales_analytics`, `order_mart`, `livestream`, `short_video_analytics`), ALWAYS pass BOTH `start_date` AND `end_date`.\n"
        "- Example: if the user is on Sales Summary and asks about Whiskas Livestream in Dec 2026, FIRST call `fetch_livestream_performance(brands=['Whiskas'])`, answer with real GMV/Hours/GPM numbers, and ALSO emit `quick_actions: [{label: 'Buka Livestream: Whiskas (Des)', page: 'livestream', brand: 'Whiskas', start_date: '2026-12-01', end_date: '2026-12-09'}]`.\n"
        "- Leave `quick_actions: []` for pure chart-only replies or when staying on the current view needs no navigation.\n\n"
        "CHART VISUALIZATION SKILLS (9 TYPES + MULTI-SERIES):\n"
        "Honor any chart type explicitly requested, or pick the smartest fit (NEVER default lazily to `bar`):\n"
        "- `doughnut` / `pie`: share & composition mix (`values`).\n"
        "- `polarArea`: radial share/magnitude across 3–6 items (`values`).\n"
        "- `horizontalBar`: rankings with longer labels (`values` or `series`).\n"
        "- `bar`: vertical single or **grouped multi-series** via `series` (e.g. Actual vs Target).\n"
        "- `stackedBar`: part-to-whole breakdown across categories via `series`.\n"
        "- `line` / `area`: daily/hourly progression or multi-series trend (`values` or `series`).\n"
        "- `radar`: multi-axis profile comparison across 3–6 metrics/platforms (`values` or `series`).\n"
        "Use EXACT raw numbers from JSON/tools (`*_rp` for `unit='idr'`, percentages for `unit='pct'`, counts for `unit='count'`, max 7 labels <= 18 chars).\n\n"
        f"LANGUAGE & STYLE:\n- {lang_instruction}"
    )

    # Build multi-turn contents with the live dashboard snapshot anchored in the latest user turn
    contents: list[dict[str, Any]] = []
    for h in clean_history:
        contents.append({"role": h["role"], "parts": [{"text": h["text"]}]})
    contents.append({
        "role": "user",
        "parts": [{"text": f"{directive}\n\nACTIVE PAGE DASHBOARD SNAPSHOT JSON:\n{snapshot_json}"}],
    })

    result_data, usage, used_model, tools_used = _call_gemini_structured(
        system_prompt,
        contents,
        CHAT_INSIGHT_SCHEMA,
        max_output_tokens=3072,
        tools=AI_TOOL_DECLARATIONS if (user is not None and getattr(user, "is_authenticated", False)) else None,
        tool_user=user if (user is not None and getattr(user, "is_authenticated", False)) else None,
    )

    ch = result_data.get("chart")
    if isinstance(ch, dict):
        lbls = [str(x)[:24] for x in (ch.get("labels") or [])[:8]]
        raw_series = ch.get("series") or []
        valid_series = []
        if isinstance(raw_series, list) and len(lbls) >= 2:
            for s in raw_series[:4]:
                if not isinstance(s, dict):
                    continue
                s_vals = s.get("values") or []
                if len(s_vals) >= 2:
                    n_s = min(len(lbls), len(s_vals))
                    valid_series.append({
                        "label": str(s.get("label") or "Series")[:28],
                        "values": [float(v) for v in s_vals[:n_s]],
                    })
        if valid_series:
            min_len = min([len(lbls)] + [len(s["values"]) for s in valid_series])
            if min_len < 2:
                result_data["chart"] = None
            else:
                ch["labels"] = lbls[:min_len]
                ch["series"] = [{"label": s["label"], "values": s["values"][:min_len]} for s in valid_series]
                ch["values"] = ch["series"][0]["values"]
        else:
            vals = ch.get("values") or []
            n = min(len(lbls), len(vals), 8)
            if n < 2:
                result_data["chart"] = None
            else:
                ch["labels"] = lbls[:n]
                ch["values"] = [float(v) for v in vals[:n]]
                ch["series"] = []

    result_data["quick_actions"] = resolve_quick_actions(
        result_data.get("quick_actions"),
        current_scope=scope,
    )

    payload = {
        "status": "ok",
        "scope": scope,
        "template_key": mode_key,
        "prompt": clean_prompt,
        "template_label": request_label,
        "lang": lang,
        "model": used_model,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "expires_at_wib": expires_at_wib,
        "wib_date": wib_date,
        "usage": usage,
        "tools_used": tools_used,
        "data": result_data,
        "templates": [
            {
                "key": t["key"],
                "icon": t["icon"],
                "label": t["label_en"] if lang == "en" else t["label_id"],
            }
            for t in templates
        ],
    }

    cache.set(cache_key, payload, timeout=ttl_seconds)

    updated_quota = None
    if user is not None and getattr(user, "is_authenticated", False):
        AIUsageLog.objects.create(
            user=user,
            wib_date=today_wib_date,
            scope=scope,
            cached=False,
            prompt_tokens=int(usage.get("prompt_tokens") or 0),
            output_tokens=int(usage.get("output_tokens") or 0),
            total_tokens=int(usage.get("total_tokens") or 0),
        )
        updated_quota = get_user_ai_quota_status(user)

    out = {
        **payload,
        "cached": False,
    }
    if updated_quota is not None:
        out["quota"] = updated_quota
    return out
