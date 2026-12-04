from __future__ import annotations

import calendar
import time
from datetime import date, datetime, timedelta
from typing import Any

from dateutil.relativedelta import relativedelta
from django.db import connection
from django.db.models import Max, Min, Sum
from django.utils import timezone

from dashboard.models import User, UserBrand
from ..models import VideoDailyPerformance

# Lightweight in-process TTL cache (10 minutes) for brand <-> brand_group mapping
_CACHE_TTL_SECONDS = 600
_brand_group_cache: dict[str, Any] = {"ts": 0.0, "brand_to_group": {}, "group_to_brands": {}}
_video_brands_cache: dict[str, Any] = {"ts": 0.0, "brands": []}

UNASSIGNED_GROUP = "unassigned"


def validate_dimension(dimension: str | None) -> str:
    dim = (dimension or "brand").strip().lower()
    return dim if dim in ("brand", "brand_group") else "brand"


def parse_multi_param(raw_values: list[str] | None) -> list[str]:
    """Normalize Django request.GET.getlist() supporting both repeated and comma-separated params."""
    if not raw_values:
        return []
    result: list[str] = []
    seen: set[str] = set()
    for raw in raw_values:
        if not raw:
            continue
        for part in raw.split(","):
            cleaned = part.strip()
            if cleaned and cleaned.lower() != "all" and cleaned not in seen:
                seen.add(cleaned)
                result.append(cleaned)
    return result


def parse_date(date_str: str | None, default: date) -> date:
    if not date_str:
        return default
    try:
        return datetime.strptime(date_str.strip(), "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return default


def get_brand_group_maps() -> tuple[dict[str, str], dict[str, list[str]]]:
    """
    Read-only cached lookup of brand <-> brand_group from `order_mart_summary`.
    Translates brand_group filters into `brand__in=[...]` so PostgreSQL uses existing
    (brand, report_date) indexes without cross-table JOINs.
    """
    now = time.monotonic()
    if _brand_group_cache["brand_to_group"] and (now - _brand_group_cache["ts"]) < _CACHE_TTL_SECONDS:
        return _brand_group_cache["brand_to_group"], _brand_group_cache["group_to_brands"]

    brand_to_group: dict[str, str] = {}
    group_to_brands_set: dict[str, set[str]] = {}

    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT DISTINCT brand, brand_group
            FROM order_mart_summary
            WHERE brand IS NOT NULL AND brand != ''
              AND brand_group IS NOT NULL AND brand_group != ''
            """
        )
        for brand_val, group_val in cur.fetchall():
            b = str(brand_val).strip()
            g = str(group_val).strip().lower()
            brand_to_group[b] = g
            group_to_brands_set.setdefault(g, set()).add(b)

    group_to_brands = {g: sorted(bset) for g, bset in group_to_brands_set.items()}
    _brand_group_cache["ts"] = now
    _brand_group_cache["brand_to_group"] = brand_to_group
    _brand_group_cache["group_to_brands"] = group_to_brands
    return brand_to_group, group_to_brands


def get_brand_group_for_brand(brand: str, brand_to_group: dict[str, str] | None = None) -> str:
    b2g = brand_to_group if brand_to_group is not None else get_brand_group_maps()[0]
    if brand in b2g:
        return b2g[brand]
    lower = brand.lower().strip()
    for k, v in b2g.items():
        if k.lower().strip() == lower:
            return v
    return UNASSIGNED_GROUP


def format_brand_group_label(group_key: str) -> str:
    """Display-friendly title case for lowercase brand_group keys (e.g. 'finetoday' -> 'Finetoday')."""
    if not group_key:
        return "Unassigned"
    return " ".join(w.capitalize() for w in group_key.strip().split())


def get_all_video_brands() -> list[str]:
    now = time.monotonic()
    if _video_brands_cache["brands"] and (now - _video_brands_cache["ts"]) < _CACHE_TTL_SECONDS:
        return _video_brands_cache["brands"]

    brands = sorted(
        list(
            VideoDailyPerformance.objects.exclude(brand__isnull=True)
            .exclude(brand="")
            .values_list("brand", flat=True)
            .distinct()
        )
    )
    _video_brands_cache["ts"] = now
    _video_brands_cache["brands"] = brands
    return brands


def get_user_video_brands(user: User) -> list[str]:
    """Return sorted list of video brands the user is authorized to view."""
    if not user or not user.is_authenticated:
        return []
    all_brands = get_all_video_brands()
    if user.is_superuser:
        return all_brands

    assigned = tuple(
        UserBrand.objects.filter(user_id=user.id)
        .exclude(brand__name__iexact="Finetoday")
        .values_list("brand__name", flat=True)
    )
    if not assigned:
        return []

    return sorted(
        [
            b
            for b in all_brands
            if any(b.lower().startswith(ub.lower()) for ub in assigned)
        ]
    )


def resolve_target_brands(
    user: User,
    dimension: str = "brand",
    selected_brand_groups: list[str] | None = None,
    selected_brands: list[str] | None = None,
) -> list[str]:
    """
    Resolve the exact list of `brand` values to query with `brand__in=...`,
    combining UserBrand access control with the selected Brand or Brand Group filter.
    """
    allowed = get_user_video_brands(user)
    if not allowed:
        return []

    allowed_set = set(allowed)

    if dimension == "brand_group":
        if not selected_brand_groups:
            return allowed
        brand_to_group, _ = get_brand_group_maps()
        wanted_groups = {g.lower().strip() for g in selected_brand_groups if g and g.lower().strip() != "all"}
        if not wanted_groups:
            return allowed
        return sorted(
            [b for b in allowed if get_brand_group_for_brand(b, brand_to_group) in wanted_groups]
        )

    # dimension == "brand"
    if not selected_brands:
        return allowed
    wanted = {b for b in selected_brands if b and b.lower() != "all"}
    if not wanted:
        return allowed
    return sorted([b for b in allowed if b in wanted or b in allowed_set and b.lower() in {w.lower() for w in wanted}])


def get_filter_options(user: User) -> dict[str, Any]:
    """Retrieve available filter dropdown options and default date bounds for the user."""
    brands = get_user_video_brands(user)
    brand_to_group, _ = get_brand_group_maps()

    brand_groups = sorted({get_brand_group_for_brand(b, brand_to_group) for b in brands if b})

    if brands:
        base_qs = VideoDailyPerformance.objects.filter(brand__in=brands)
        bounds = base_qs.aggregate(min_d=Min("report_date"), max_d=Max("report_date"))
        platforms = sorted(
            list(
                base_qs.exclude(platform__isnull=True)
                .exclude(platform="")
                .values_list("platform", flat=True)
                .distinct()
            )
        )
        channel_types = sorted(
            list(
                base_qs.exclude(channel_type__isnull=True)
                .exclude(channel_type="")
                .values_list("channel_type", flat=True)
                .distinct()
            )
        )
    else:
        bounds = {"min_d": None, "max_d": None}
        platforms = []
        channel_types = []

    yesterday = timezone.localdate() - timedelta(days=1)
    max_d = bounds.get("max_d")
    min_d = bounds.get("min_d") or date(2025, 1, 1)
    latest_date = min(max_d, yesterday) if max_d else yesterday

    default_end = latest_date
    default_start = max(min_d, latest_date.replace(day=1))

    return {
        "brands": brands,
        "brand_groups": brand_groups,
        "brand_group_labels": {g: format_brand_group_label(g) for g in brand_groups},
        "platforms": platforms,
        "channel_types": channel_types,
        "min_date": min_d.isoformat(),
        "latest_date": latest_date.isoformat(),
        "default_start_date": default_start.isoformat(),
        "default_end_date": default_end.isoformat(),
    }


def calc_growth(curr: float | int | None, prev: float | int | None) -> float | None:
    """Percentage growth rounded to 2 decimals; returns None when baseline is 0 or missing."""
    if curr is None or prev is None:
        return None
    p = float(prev)
    c = float(curr)
    if p == 0:
        return None
    return round(((c - p) / p) * 100.0, 2)


def calc_growth_obj(curr: float | int | None, prev: float | int | None) -> dict[str, Any]:
    """Structured growth badge object matching brand_performance_v2 analytics style."""
    val = calc_growth(curr, prev)
    if val is None:
        return {"value": None, "is_positive": None, "formatted": "—"}
    return {
        "value": val,
        "is_positive": val >= 0,
        "formatted": f"{'+' if val > 0 else ''}{val:,.2f}%",
    }


def get_comparison_dates(
    start_d: date,
    end_d: date,
    preset: str | None = None,
) -> tuple[date, date, str, str]:
    """
    Comparison period rules (identical to brand_performance_v2):
    - <= 31 days or monthly presets -> Month-on-Month (M-1) via relativedelta(months=1)
    - > 31 days -> Preceding period of identical length (P-ND)
    """
    num_days = (end_d - start_d).days + 1
    preset_lower = (preset or "").strip().lower()

    if num_days <= 31 or preset_lower in ("mtd", "this_month", "last_month", "prev_month", "7d", "14d", "30d", "1d"):
        _, max_curr_day = calendar.monthrange(start_d.year, start_d.month)
        is_full_month = (
            start_d.day == 1
            and start_d.month == end_d.month
            and start_d.year == end_d.year
            and end_d.day == max_curr_day
        )
        is_mtd = start_d.day == 1 and start_d.month == end_d.month and start_d.year == end_d.year

        prev_start_d = start_d - relativedelta(months=1)
        prev_end_d = end_d - relativedelta(months=1)

        if is_full_month:
            prev_start_d = prev_start_d.replace(day=1)
            _, max_prev_day = calendar.monthrange(prev_start_d.year, prev_start_d.month)
            prev_end_d = prev_start_d.replace(day=max_prev_day)
        elif is_mtd:
            prev_start_d = prev_start_d.replace(day=1)
            _, max_prev_day = calendar.monthrange(prev_start_d.year, prev_start_d.month)
            prev_end_d = prev_start_d.replace(day=min(end_d.day, max_prev_day))

        comp_type = "M-1"
        if prev_start_d == prev_end_d:
            comp_label = f"M-1 ({prev_start_d.strftime('%d %b %Y')})"
        else:
            comp_label = f"M-1 ({prev_start_d.strftime('%d %b %Y')} – {prev_end_d.strftime('%d %b %Y')})"
        return prev_start_d, prev_end_d, comp_type, comp_label

    prev_end_d = start_d - timedelta(days=1)
    prev_start_d = start_d - timedelta(days=num_days)
    comp_type = f"P-{num_days}D"
    comp_label = f"Prev {num_days}D ({prev_start_d.strftime('%d %b %Y')} – {prev_end_d.strftime('%d %b %Y')})"
    return prev_start_d, prev_end_d, comp_type, comp_label


DAILY_AGG_FIELDS = {
    "video_gmv": Sum("video_gmv"),
    "video_sku_orders": Sum("video_sku_orders"),
    "video_items_sold": Sum("video_items_sold"),
    "unique_customers": Sum("unique_customers"),
    "views": Sum("views"),
    "likes": Sum("likes"),
    "comments": Sum("comments"),
    "shares": Sum("shares"),
    "new_followers": Sum("new_followers"),
    "video_with_sales": Sum("video_with_sales"),
    "weighted_ctr_num": Sum("weighted_ctr_num"),
    "weighted_ctor_num": Sum("weighted_ctor_num"),
    "weighted_finish_views": Sum("weighted_finish_views"),
    # Shopee-specific
    "placed_sales": Sum("placed_sales"),
    "placed_orders": Sum("placed_orders"),
    "placed_items_sold": Sum("placed_items_sold"),
    "placed_buyers": Sum("placed_buyers"),
    "add_to_cart": Sum("add_to_cart"),
    "effective_views": Sum("effective_views"),
    "viewers": Sum("viewers"),
    "weighted_view_duration_sec": Sum("weighted_view_duration_sec"),
    "video_with_products": Sum("video_with_products"),
    # TikTok-specific
    "active_videos": Sum("active_videos"),
    "active_creators": Sum("active_creators"),
    "v_to_l_clicks": Sum("v_to_l_clicks"),
    "product_impressions": Sum("product_impressions"),
    "product_clicks": Sum("product_clicks"),
    "video_attributed_gmv": Sum("video_attributed_gmv"),
    "video_indirect_gmv": Sum("video_indirect_gmv"),
    "shoppable_video_attributed_gmv": Sum("shoppable_video_attributed_gmv"),
}


def compute_video_metrics(raw: dict[str, Any] | None) -> dict[str, float]:
    """
    Compute all derived short-video KPIs from an aggregated raw sum dict.
    Uses weighted numerators so CTR, CTOR, Finish Rate, and Avg View Duration
    stay mathematically accurate across arbitrary date/brand rollups.
    """
    d = raw or {}
    gmv = float(d.get("video_gmv") or 0)
    orders = float(d.get("video_sku_orders") or 0)
    items = float(d.get("video_items_sold") or 0)
    customers = float(d.get("unique_customers") or 0)
    views = float(d.get("views") or 0)
    likes = float(d.get("likes") or 0)
    comments = float(d.get("comments") or 0)
    shares = float(d.get("shares") or 0)
    followers = float(d.get("new_followers") or 0)
    video_with_sales = float(d.get("video_with_sales") or 0)

    w_ctr = float(d.get("weighted_ctr_num") or 0)
    w_ctor = float(d.get("weighted_ctor_num") or 0)
    w_finish = float(d.get("weighted_finish_views") or 0)
    w_duration = float(d.get("weighted_view_duration_sec") or 0)

    # Shopee-specific
    placed_sales = float(d.get("placed_sales") or 0)
    placed_orders = float(d.get("placed_orders") or 0)
    add_to_cart = float(d.get("add_to_cart") or 0)
    effective_views = float(d.get("effective_views") or 0)
    viewers = float(d.get("viewers") or 0)

    # TikTok-specific
    active_videos = float(d.get("active_videos") or 0)
    active_creators = float(d.get("active_creators") or 0)
    v_to_l_clicks = float(d.get("v_to_l_clicks") or 0)
    product_impressions = float(d.get("product_impressions") or 0)
    product_clicks = float(d.get("product_clicks") or 0)
    attributed_gmv = float(d.get("video_attributed_gmv") or 0)
    indirect_gmv = float(d.get("video_indirect_gmv") or 0)
    shoppable_gmv = float(d.get("shoppable_video_attributed_gmv") or 0)

    engagements = likes + comments + shares
    gpm = (gmv / views * 1000.0) if views > 0 else 0.0
    ctr = (w_ctr / views * 100.0) if views > 0 else 0.0
    ctor = (w_ctor / w_ctr * 100.0) if w_ctr > 0 else 0.0
    finish_rate = (w_finish / views * 100.0) if views > 0 and w_finish > 0 else 0.0
    avg_view_duration_sec = (w_duration / views) if views > 0 and w_duration > 0 else 0.0
    engagement_rate = (engagements / views * 100.0) if views > 0 else 0.0
    aov = (gmv / orders) if orders > 0 else 0.0
    abs_val = (items / orders) if orders > 0 else 0.0

    return {
        "video_gmv": round(gmv, 2),
        "video_sku_orders": int(round(orders)),
        "video_items_sold": int(round(items)),
        "unique_customers": int(round(customers)),
        "views": int(round(views)),
        "likes": int(round(likes)),
        "comments": int(round(comments)),
        "shares": int(round(shares)),
        "engagements": int(round(engagements)),
        "new_followers": int(round(followers)),
        "video_with_sales": int(round(video_with_sales)),
        "gpm": round(gpm, 2),
        "ctr": round(ctr, 2),
        "ctor": round(ctor, 2),
        "finish_rate": round(finish_rate, 2),
        "engagement_rate": round(engagement_rate, 2),
        "avg_view_duration_sec": round(avg_view_duration_sec, 1),
        "aov": round(aov, 0),
        "abs": round(abs_val, 2),
        # Platform specifics
        "placed_sales": round(placed_sales, 2),
        "placed_orders": int(round(placed_orders)),
        "add_to_cart": int(round(add_to_cart)),
        "effective_views": int(round(effective_views)),
        "viewers": int(round(viewers)),
        "active_videos": int(round(active_videos)),
        "active_creators": int(round(active_creators)),
        "v_to_l_clicks": int(round(v_to_l_clicks)),
        "product_impressions": int(round(product_impressions)),
        "product_clicks": int(round(product_clicks)),
        "video_attributed_gmv": round(attributed_gmv, 2),
        "video_indirect_gmv": round(indirect_gmv, 2),
        "shoppable_video_attributed_gmv": round(shoppable_gmv, 2),
    }


def build_tiktok_creator_url(creator_name: str | None) -> str | None:
    """Return clickable TikTok creator profile URL, or None if handle is missing."""
    handle = (creator_name or "").strip().lstrip("@")
    if not handle:
        return None
    return f"https://www.tiktok.com/@{handle}"


def build_tiktok_video_url(creator_name: str | None, video_id: str | None) -> str | None:
    """Return clickable TikTok video URL with universal /video/{id} fallback."""
    vid = (video_id or "").strip()
    if not vid:
        return None
    handle = (creator_name or "").strip().lstrip("@")
    if handle:
        return f"https://www.tiktok.com/@{handle}/video/{vid}"
    return f"https://www.tiktok.com/video/{vid}"
