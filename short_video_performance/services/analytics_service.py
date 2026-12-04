from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from typing import Any

from django.db.models.functions import TruncMonth

from dashboard.models import User
from ..models import VideoDailyPerformance
from .common import (
    DAILY_AGG_FIELDS,
    calc_growth_obj,
    compute_video_metrics,
    format_brand_group_label,
    get_brand_group_for_brand,
    get_brand_group_maps,
    get_comparison_dates,
    get_filter_options,
    parse_date,
    resolve_target_brands,
    validate_dimension,
)


def _sum_raw_dicts(target: dict[str, float], row: dict[str, Any]) -> None:
    for key in DAILY_AGG_FIELDS:
        val = row.get(key)
        if val is not None:
            target[key] = target.get(key, 0.0) + float(val)


def _build_trend_series(qs, start_d: date, end_d: date, granularity: str) -> list[dict[str, Any]]:
    if granularity == "monthly":
        rows = (
            qs.filter(report_date__range=(start_d, end_d))
            .annotate(bucket=TruncMonth("report_date"))
            .values("bucket")
            .annotate(**DAILY_AGG_FIELDS)
            .order_by("bucket")
        )
        return [
            {
                "key": r["bucket"].strftime("%Y-%m"),
                "label": r["bucket"].strftime("%b %Y"),
                **compute_video_metrics(r),
            }
            for r in rows
            if r["bucket"] is not None
        ]

    rows = (
        qs.filter(report_date__range=(start_d, end_d))
        .values("report_date")
        .annotate(**DAILY_AGG_FIELDS)
        .order_by("report_date")
    )
    by_day = {r["report_date"]: compute_video_metrics(r) for r in rows}
    series: list[dict[str, Any]] = []
    curr = start_d
    while curr <= end_d:
        m = by_day.get(curr, compute_video_metrics({}))
        series.append(
            {
                "key": curr.isoformat(),
                "label": curr.strftime("%d %b"),
                **m,
            }
        )
        curr += timedelta(days=1)
    return series


def get_analytics_performance_data(
    user: User,
    start_date_str: str | None = None,
    end_date_str: str | None = None,
    preset: str | None = None,
    dimension: str = "brand",
    selected_brand_groups: list[str] | None = None,
    selected_brands: list[str] | None = None,
    selected_platforms: list[str] | None = None,
    selected_channels: list[str] | None = None,
) -> dict[str, Any]:
    """
    Periodic analytics data from `video_daily_performance`:
    - Current vs Comparison period (M-1 for <=31 days, P-ND for >31 days)
    - Daily or Monthly time-series trend
    - Conversion Funnel
    - TikTok vs Shopee Platform Split & platform-specific metric strips
    - Brand or Brand Group entity breakdown table
    """
    dim = validate_dimension(dimension)
    opts = get_filter_options(user)
    default_start = date.fromisoformat(opts["default_start_date"])
    default_end = date.fromisoformat(opts["default_end_date"])

    start_d = parse_date(start_date_str, default_start)
    end_d = parse_date(end_date_str, default_end)
    if end_d < start_d:
        start_d, end_d = end_d, start_d

    comp_start, comp_end, comp_type, comp_label = get_comparison_dates(start_d, end_d, preset)
    num_days = (end_d - start_d).days + 1
    granularity = "daily" if num_days <= 62 else "monthly"

    target_brands = resolve_target_brands(
        user=user,
        dimension=dim,
        selected_brand_groups=selected_brand_groups,
        selected_brands=selected_brands,
    )
    if not target_brands:
        empty = compute_video_metrics({})
        return {
            "status": "ok",
            "meta": {
                "start_date": start_d.isoformat(),
                "end_date": end_d.isoformat(),
                "comp_start_date": comp_start.isoformat(),
                "comp_end_date": comp_end.isoformat(),
                "comp_type": comp_type,
                "comp_label": comp_label,
                "dimension": dim,
                "granularity": granularity,
                "num_days": num_days,
            },
            "kpis": {"current": empty, "comparison": empty, "growth": {}},
            "trend": {"current": [], "comparison": []},
            "funnel": [],
            "platform_split": [],
            "platform_specifics": {"tiktok": empty, "shopee": empty},
            "entity_breakdown": [],
            "entity_totals": {"current": empty, "growth": {}},
        }

    base_qs = VideoDailyPerformance.objects.filter(brand__in=target_brands)
    if selected_platforms:
        base_qs = base_qs.filter(platform__in=selected_platforms)
    if selected_channels:
        base_qs = base_qs.filter(channel_type__in=selected_channels)

    curr_agg = base_qs.filter(report_date__range=(start_d, end_d)).aggregate(**DAILY_AGG_FIELDS)
    comp_agg = base_qs.filter(report_date__range=(comp_start, comp_end)).aggregate(**DAILY_AGG_FIELDS)
    curr_m = compute_video_metrics(curr_agg)
    comp_m = compute_video_metrics(comp_agg)

    growth_keys = [
        "video_gmv",
        "video_sku_orders",
        "video_items_sold",
        "unique_customers",
        "views",
        "gpm",
        "ctr",
        "ctor",
        "engagement_rate",
        "engagements",
        "new_followers",
        "video_with_sales",
        "aov",
        "finish_rate",
        "avg_view_duration_sec",
    ]
    growth = {k: calc_growth_obj(curr_m[k], comp_m[k]) for k in growth_keys}

    # Trend series
    curr_trend = _build_trend_series(base_qs, start_d, end_d, granularity)
    comp_trend = _build_trend_series(base_qs, comp_start, comp_end, granularity)

    # Conversion funnel
    views = curr_m["views"]
    # Use product_impressions + effective_views as mid-funnel exposure, product_clicks + add_to_cart as intent
    exposure = curr_m["product_impressions"] + curr_m["effective_views"]
    intent = curr_m["product_clicks"] + curr_m["add_to_cart"]
    orders = curr_m["video_sku_orders"]

    funnel = [
        {
            "stage": "Total Views",
            "value": views,
            "rate_from_prev": 100.0 if views > 0 else 0.0,
            "rate_from_top": 100.0 if views > 0 else 0.0,
        },
        {
            "stage": "Engagements (Likes+Comments+Shares)",
            "value": curr_m["engagements"],
            "rate_from_prev": round(curr_m["engagements"] / views * 100.0, 2) if views > 0 else 0.0,
            "rate_from_top": round(curr_m["engagements"] / views * 100.0, 2) if views > 0 else 0.0,
        },
        {
            "stage": "Product Clicks / Add to Cart",
            "value": intent,
            "rate_from_prev": round(intent / exposure * 100.0, 2) if exposure > 0 else curr_m["ctr"],
            "rate_from_top": round(intent / views * 100.0, 2) if views > 0 else 0.0,
        },
        {
            "stage": "Video Orders",
            "value": orders,
            "rate_from_prev": round(orders / intent * 100.0, 2) if intent > 0 else curr_m["ctor"],
            "rate_from_top": round(orders / views * 100.0, 3) if views > 0 else 0.0,
        },
    ]

    # Platform split & platform-specific KPIs
    plat_curr = {
        r["platform"]: compute_video_metrics(r)
        for r in base_qs.filter(report_date__range=(start_d, end_d))
        .values("platform")
        .annotate(**DAILY_AGG_FIELDS)
    }
    plat_comp = {
        r["platform"]: compute_video_metrics(r)
        for r in base_qs.filter(report_date__range=(comp_start, comp_end))
        .values("platform")
        .annotate(**DAILY_AGG_FIELDS)
    }
    total_gmv = curr_m["video_gmv"] or 0.0
    total_views = curr_m["views"] or 0.0

    platform_split: list[dict[str, Any]] = []
    for plat in sorted(set(plat_curr.keys()) | set(plat_comp.keys())):
        cm = plat_curr.get(plat, compute_video_metrics({}))
        pm = plat_comp.get(plat, compute_video_metrics({}))
        platform_split.append(
            {
                "platform": plat,
                "current": cm,
                "comparison": pm,
                "gmv_share": round(cm["video_gmv"] / total_gmv * 100.0, 1) if total_gmv > 0 else 0.0,
                "views_share": round(cm["views"] / total_views * 100.0, 1) if total_views > 0 else 0.0,
                "growth": {
                    k: calc_growth_obj(cm[k], pm[k])
                    for k in (
                        "video_gmv",
                        "video_sku_orders",
                        "views",
                        "gpm",
                        "ctr",
                        "ctor",
                        "engagement_rate",
                        "new_followers",
                        "finish_rate",
                    )
                },
            }
        )
    platform_split.sort(key=lambda x: x["current"]["video_gmv"], reverse=True)

    platform_specifics = {
        "tiktok": plat_curr.get("TikTok", compute_video_metrics({})),
        "shopee": plat_curr.get("Shopee", compute_video_metrics({})),
    }

    # Entity breakdown (Brand or Brand Group)
    brand_to_group, _ = get_brand_group_maps()

    def _agg_entities(s: date, e: date) -> dict[str, dict[str, float]]:
        bucket: dict[str, dict[str, float]] = defaultdict(dict)
        rows = (
            base_qs.filter(report_date__range=(s, e))
            .values("brand")
            .annotate(**DAILY_AGG_FIELDS)
        )
        for r in rows:
            key = get_brand_group_for_brand(r["brand"], brand_to_group) if dim == "brand_group" else r["brand"]
            _sum_raw_dicts(bucket[key], r)
        return {k: compute_video_metrics(v) for k, v in bucket.items()}

    ent_curr = _agg_entities(start_d, end_d)
    ent_comp = _agg_entities(comp_start, comp_end)

    entity_breakdown: list[dict[str, Any]] = []
    for key in sorted(set(ent_curr.keys()) | set(ent_comp.keys())):
        cm = ent_curr.get(key, compute_video_metrics({}))
        pm = ent_comp.get(key, compute_video_metrics({}))
        label = format_brand_group_label(key) if dim == "brand_group" else key
        entity_breakdown.append(
            {
                "key": key,
                "label": label,
                "brand_group": format_brand_group_label(get_brand_group_for_brand(key, brand_to_group))
                if dim == "brand"
                else label,
                "current": cm,
                "gmv_share": round(cm["video_gmv"] / total_gmv * 100.0, 1) if total_gmv > 0 else 0.0,
                "growth": {
                    k: calc_growth_obj(cm[k], pm[k])
                    for k in (
                        "video_gmv",
                        "video_sku_orders",
                        "views",
                        "gpm",
                        "ctr",
                        "ctor",
                        "engagement_rate",
                        "new_followers",
                        "finish_rate",
                    )
                },
            }
        )
    entity_breakdown.sort(key=lambda x: x["current"]["video_gmv"], reverse=True)

    return {
        "status": "ok",
        "meta": {
            "start_date": start_d.isoformat(),
            "end_date": end_d.isoformat(),
            "comp_start_date": comp_start.isoformat(),
            "comp_end_date": comp_end.isoformat(),
            "comp_type": comp_type,
            "comp_label": comp_label,
            "dimension": dim,
            "granularity": granularity,
            "num_days": num_days,
        },
        "kpis": {
            "current": curr_m,
            "comparison": comp_m,
            "growth": growth,
        },
        "trend": {
            "current": curr_trend,
            "comparison": comp_trend,
        },
        "funnel": funnel,
        "platform_split": platform_split,
        "platform_specifics": platform_specifics,
        "entity_breakdown": entity_breakdown,
        "entity_totals": {
            "current": curr_m,
            "growth": growth,
        },
    }
