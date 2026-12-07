from __future__ import annotations

import calendar
from collections import defaultdict
from datetime import date, timedelta
from typing import Any

from dateutil.relativedelta import relativedelta
from django.db.models import Sum

from dashboard.models import User
from ..models import VideoDailyPerformance
from .common import (
    DAILY_AGG_FIELDS,
    calc_growth,
    compute_video_metrics,
    format_brand_group_label,
    get_brand_group_for_brand,
    get_brand_group_maps,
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


def _safe_year_shift(d: date) -> date:
    """Shift a date back by 1 year safely (handles Feb 29 -> Feb 28)."""
    try:
        return d.replace(year=d.year - 1)
    except ValueError:
        return d.replace(year=d.year - 1, day=28)


def _build_period_ranges(as_of: date) -> dict[str, tuple[date, date]]:
    """Build Yesterday (as_of), DoD, WTD, WoW, MTD, MoM, MTD YoY, YTD, YTD YoY ranges."""
    dod = as_of - timedelta(days=1)

    wtd_start = as_of - timedelta(days=as_of.weekday())  # Monday
    wow_start = wtd_start - timedelta(days=7)
    wow_end = as_of - timedelta(days=7)

    mtd_start = as_of.replace(day=1)
    prev_month_start = (as_of - relativedelta(months=1)).replace(day=1)
    _, max_prev_day = calendar.monthrange(prev_month_start.year, prev_month_start.month)
    prev_month_end = prev_month_start.replace(day=min(as_of.day, max_prev_day))

    mtd_yoy_start = _safe_year_shift(mtd_start)
    mtd_yoy_end = _safe_year_shift(as_of)

    ytd_start = date(as_of.year, 1, 1)
    ytd_yoy_start = date(as_of.year - 1, 1, 1)
    ytd_yoy_end = _safe_year_shift(as_of)

    return {
        "day": (as_of, as_of),
        "dod": (dod, dod),
        "wtd": (wtd_start, as_of),
        "wow": (wow_start, wow_end),
        "mtd": (mtd_start, as_of),
        "mom": (prev_month_start, prev_month_end),
        "mtd_yoy": (mtd_yoy_start, mtd_yoy_end),
        "ytd": (ytd_start, as_of),
        "ytd_yoy": (ytd_yoy_start, ytd_yoy_end),
    }


def _aggregate_range(qs, start_d: date, end_d: date) -> dict[str, float]:
    agg = qs.filter(report_date__range=(start_d, end_d)).aggregate(**DAILY_AGG_FIELDS)
    return compute_video_metrics(agg)


def _empty_summary_response(as_of_str: str, dimension: str) -> dict[str, Any]:
    empty_m = compute_video_metrics({})
    return {
        "status": "ok",
        "meta": {
            "as_of_date": as_of_str,
            "dimension": dimension,
            "periods": {},
        },
        "kpis": {
            "mtd": empty_m,
            "mom_growth": {},
            "yoy_growth": {},
            "day": empty_m,
            "dod_growth": {},
        },
        "executive_matrix": [],
        "platform_comparison": [],
        "breakdown": [],
        "breakdown_totals": {"metrics": empty_m, "mom_growth": {}},
        "daily_trend": [],
    }


def get_summary_performance_data(
    user: User,
    as_of_date_str: str | None = None,
    selected_brand_groups: list[str] | None = None,
    selected_brands: list[str] | None = None,
    selected_platforms: list[str] | None = None,
    selected_channels: list[str] | None = None,
    dimension: str = "brand",
) -> dict[str, Any]:
    """
    Calculate executive summary performance from `video_daily_performance`:
    - Headline MTD KPIs with MoM & YoY growth
    - Multi-period Executive Matrix (Day/DoD, WTD/WoW, MTD/MoM/YoY, YTD/YoY)
    - Platform Comparison (TikTok vs Shopee)
    - Brand or Brand Group breakdown table
    - 30-day rolling daily trend
    """
    dim = validate_dimension(dimension)
    opts = get_filter_options(user)
    default_as_of = date.fromisoformat(opts["latest_date"])
    as_of = parse_date(as_of_date_str, default_as_of)

    target_brands = resolve_target_brands(
        user=user,
        dimension=dim,
        selected_brand_groups=selected_brand_groups,
        selected_brands=selected_brands,
    )
    if not target_brands:
        return _empty_summary_response(as_of.isoformat(), dim)

    base_qs = VideoDailyPerformance.objects.filter(brand__in=target_brands)
    if selected_platforms:
        base_qs = base_qs.filter(platform__in=selected_platforms)
    if selected_channels:
        base_qs = base_qs.filter(channel_type__in=selected_channels)

    periods = _build_period_ranges(as_of)
    period_metrics = {
        key: _aggregate_range(base_qs, start_d, end_d)
        for key, (start_d, end_d) in periods.items()
    }

    # Build executive matrix rows (key metrics across Day / WTD / MTD / YTD)
    matrix_spec = [
        ("video_gmv", "Video GMV", "currency"),
        ("video_sku_orders", "Video Orders", "integer"),
        ("video_items_sold", "Items Sold", "integer"),
        ("unique_customers", "Unique Buyers", "integer"),
        ("views", "Total Views", "integer"),
        ("gpm", "GPM (per 1K Views)", "currency"),
        ("ctr", "CTR (%)", "percent"),
        ("ctor", "CTOR (%)", "percent"),
        ("engagement_rate", "Engagement Rate (%)", "percent"),
        ("engagements", "Total Engagements", "integer"),
        ("new_followers", "New Followers", "integer"),
        ("video_with_sales", "Videos with Sales", "integer"),
        ("aov", "Avg Order Value (AOV)", "currency"),
        ("finish_rate", "Finish Rate — TikTok (%)", "percent"),
        ("avg_view_duration_sec", "Avg View Duration — Shopee (s)", "duration"),
    ]

    executive_matrix: list[dict[str, Any]] = []
    for key, label, fmt in matrix_spec:
        day_v = period_metrics["day"][key]
        dod_v = period_metrics["dod"][key]
        wtd_v = period_metrics["wtd"][key]
        wow_v = period_metrics["wow"][key]
        mtd_v = period_metrics["mtd"][key]
        mom_v = period_metrics["mom"][key]
        mtd_yoy_v = period_metrics["mtd_yoy"][key]
        ytd_v = period_metrics["ytd"][key]
        ytd_yoy_v = period_metrics["ytd_yoy"][key]

        executive_matrix.append(
            {
                "key": key,
                "label": label,
                "format": fmt,
                "day": day_v,
                "dod_growth": calc_growth(day_v, dod_v),
                "wtd": wtd_v,
                "wow_growth": calc_growth(wtd_v, wow_v),
                "mtd": mtd_v,
                "mom_growth": calc_growth(mtd_v, mom_v),
                "mtd_yoy_growth": calc_growth(mtd_v, mtd_yoy_v),
                "ytd": ytd_v,
                "ytd_yoy_growth": calc_growth(ytd_v, ytd_yoy_v),
            }
        )

    # Headline KPIs with growth
    kpi_keys = [
        "video_gmv",
        "video_sku_orders",
        "video_items_sold",
        "views",
        "gpm",
        "ctr",
        "ctor",
        "engagement_rate",
        "new_followers",
        "video_with_sales",
        "finish_rate",
    ]
    mom_growth = {k: calc_growth(period_metrics["mtd"][k], period_metrics["mom"][k]) for k in kpi_keys}
    yoy_growth = {k: calc_growth(period_metrics["mtd"][k], period_metrics["mtd_yoy"][k]) for k in kpi_keys}
    dod_growth = {k: calc_growth(period_metrics["day"][k], period_metrics["dod"][k]) for k in kpi_keys}

    # Platform comparison (MTD vs MoM)
    mtd_start, mtd_end = periods["mtd"]
    mom_start, mom_end = periods["mom"]
    mtd_yoy_start, mtd_yoy_end = periods["mtd_yoy"]

    plat_mtd_rows = {
        r["platform"]: compute_video_metrics(r)
        for r in base_qs.filter(report_date__range=(mtd_start, mtd_end))
        .values("platform")
        .annotate(**DAILY_AGG_FIELDS)
    }
    plat_mom_rows = {
        r["platform"]: compute_video_metrics(r)
        for r in base_qs.filter(report_date__range=(mom_start, mom_end))
        .values("platform")
        .annotate(**DAILY_AGG_FIELDS)
    }

    total_mtd_gmv = period_metrics["mtd"]["video_gmv"] or 0.0
    total_mtd_views = period_metrics["mtd"]["views"] or 0.0

    platform_comparison: list[dict[str, Any]] = []
    for plat in sorted(set(plat_mtd_rows.keys()) | set(plat_mom_rows.keys())):
        curr_m = plat_mtd_rows.get(plat, compute_video_metrics({}))
        prev_m = plat_mom_rows.get(plat, compute_video_metrics({}))
        platform_comparison.append(
            {
                "platform": plat,
                "metrics": curr_m,
                "gmv_share": round((curr_m["video_gmv"] / total_mtd_gmv * 100.0), 1) if total_mtd_gmv > 0 else 0.0,
                "views_share": round((curr_m["views"] / total_mtd_views * 100.0), 1) if total_mtd_views > 0 else 0.0,
                "mom_growth": {
                    k: calc_growth(curr_m[k], prev_m[k])
                    for k in (
                        "video_gmv",
                        "video_sku_orders",
                        "views",
                        "gpm",
                        "ctr",
                        "ctor",
                        "engagement_rate",
                        "new_followers",
                        "video_with_sales",
                        "finish_rate",
                    )
                },
            }
        )
    platform_comparison.sort(key=lambda x: x["metrics"]["video_gmv"], reverse=True)

    # Brand or Brand Group breakdown (MTD vs MoM & YoY)
    brand_to_group, _ = get_brand_group_maps()

    def _group_entities(start_d: date, end_d: date) -> tuple[dict[str, dict[str, float]], dict[str, dict[str, dict[str, float]]]]:
        entity_raw: dict[str, dict[str, float]] = defaultdict(dict)
        entity_plat_raw: dict[str, dict[str, dict[str, float]]] = defaultdict(lambda: defaultdict(dict))
        rows = (
            base_qs.filter(report_date__range=(start_d, end_d))
            .values("brand", "platform")
            .annotate(**DAILY_AGG_FIELDS)
        )
        for r in rows:
            b = r["brand"]
            p = r["platform"]
            entity_key = get_brand_group_for_brand(b, brand_to_group) if dim == "brand_group" else b
            _sum_raw_dicts(entity_raw[entity_key], r)
            _sum_raw_dicts(entity_plat_raw[entity_key][p], r)
        return (
            {k: compute_video_metrics(v) for k, v in entity_raw.items()},
            {
                k: {p: compute_video_metrics(pv) for p, pv in pmap.items()}
                for k, pmap in entity_plat_raw.items()
            },
        )

    mtd_entities, mtd_entity_plats = _group_entities(mtd_start, mtd_end)
    mom_entities, _ = _group_entities(mom_start, mom_end)
    yoy_entities, _ = _group_entities(mtd_yoy_start, mtd_yoy_end)

    breakdown: list[dict[str, Any]] = []
    for entity_key in sorted(set(mtd_entities.keys()) | set(mom_entities.keys())):
        curr_m = mtd_entities.get(entity_key, compute_video_metrics({}))
        prev_m = mom_entities.get(entity_key, compute_video_metrics({}))
        yoy_m = yoy_entities.get(entity_key, compute_video_metrics({}))
        label = format_brand_group_label(entity_key) if dim == "brand_group" else entity_key
        breakdown.append(
            {
                "key": entity_key,
                "label": label,
                "brand_group": format_brand_group_label(get_brand_group_for_brand(entity_key, brand_to_group))
                if dim == "brand"
                else label,
                "metrics": curr_m,
                "gmv_share": round((curr_m["video_gmv"] / total_mtd_gmv * 100.0), 1) if total_mtd_gmv > 0 else 0.0,
                "mom_growth": {
                    k: calc_growth(curr_m[k], prev_m[k])
                    for k in (
                        "video_gmv",
                        "video_sku_orders",
                        "views",
                        "gpm",
                        "ctr",
                        "ctor",
                        "engagement_rate",
                        "new_followers",
                        "video_with_sales",
                        "finish_rate",
                    )
                },
                "yoy_growth": {
                    "video_gmv": calc_growth(curr_m["video_gmv"], yoy_m["video_gmv"]),
                    "views": calc_growth(curr_m["views"], yoy_m["views"]),
                },
                "platforms": mtd_entity_plats.get(entity_key, {}),
            }
        )
    breakdown.sort(key=lambda x: x["metrics"]["video_gmv"], reverse=True)

    # 30-day rolling daily trend
    trend_start = as_of - timedelta(days=29)
    trend_rows = (
        base_qs.filter(report_date__range=(trend_start, as_of))
        .values("report_date")
        .annotate(**DAILY_AGG_FIELDS)
        .order_by("report_date")
    )
    trend_map = {r["report_date"]: compute_video_metrics(r) for r in trend_rows}
    daily_trend: list[dict[str, Any]] = []
    curr_d = trend_start
    while curr_d <= as_of:
        m = trend_map.get(curr_d, compute_video_metrics({}))
        daily_trend.append(
            {
                "date": curr_d.isoformat(),
                "label": curr_d.strftime("%d %b"),
                "video_gmv": m["video_gmv"],
                "views": m["views"],
                "video_sku_orders": m["video_sku_orders"],
                "gpm": m["gpm"],
                "ctr": m["ctr"],
                "ctor": m["ctor"],
            }
        )
        curr_d += timedelta(days=1)

    return {
        "status": "ok",
        "meta": {
            "as_of_date": as_of.isoformat(),
            "dimension": dim,
            "periods": {
                k: {"start": s.isoformat(), "end": e.isoformat()}
                for k, (s, e) in periods.items()
            },
        },
        "kpis": {
            "mtd": period_metrics["mtd"],
            "mom_growth": mom_growth,
            "yoy_growth": yoy_growth,
            "day": period_metrics["day"],
            "dod_growth": dod_growth,
        },
        "executive_matrix": executive_matrix,
        "platform_comparison": platform_comparison,
        "breakdown": breakdown,
        "breakdown_totals": {
            "metrics": period_metrics["mtd"],
            "mom_growth": mom_growth,
        },
        "daily_trend": daily_trend,
    }
