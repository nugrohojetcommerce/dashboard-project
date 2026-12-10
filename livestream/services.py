from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta
from functools import lru_cache
from typing import Any, Optional

from django.db.models import Max, Min
from django.utils import timezone

from dashboard.models import User, UserBrand
from double_date.services import CANONICAL_BRAND_MAP, standardize_brand_name
from .insight_engine import (
    TARGET_CTOR_PCT,
    TARGET_CTR_PCT,
    build_executive_verdicts,
    classify_brand_quadrants,
    classify_efficiency_verdict,
    diagnose_creators,
    fmt_duration,
    fmt_rp,
)
from .models import LivestreamMartCreatorDaily, LivestreamMartDailySummary


DOW_LABELS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
DOW_FULL_NAMES = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
DOW_FULL_NAMES_EN = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


@lru_cache(maxsize=256)
def _get_user_brand_names_cached(user_id: int) -> tuple[str, ...]:
    return tuple(
        UserBrand.objects.filter(user_id=user_id).values_list("brand__name", flat=True)
    )


@lru_cache(maxsize=1)
def _get_raw_brand_mapping() -> dict[str, tuple[str, ...]]:
    """
    Maps canonical brand name -> tuple of exact raw brand strings present in the livestream tables.
    Prevents missing DB variants like 'ColgatePalmolive' -> 'Colgate'.
    """
    raw_summary = set(
        LivestreamMartDailySummary.objects.exclude(brand__isnull=True)
        .exclude(brand="")
        .values_list("brand", flat=True)
        .distinct()
    )
    raw_creator = set(
        LivestreamMartCreatorDaily.objects.exclude(brand__isnull=True)
        .exclude(brand="")
        .values_list("brand", flat=True)
        .distinct()
    )
    grouped: dict[str, set[str]] = defaultdict(set)
    for raw in raw_summary | raw_creator:
        if raw and raw.strip():
            canon = standardize_brand_name(raw)
            grouped[canon].add(raw)
    return {canon: tuple(sorted(raws)) for canon, raws in sorted(grouped.items())}


def get_user_livestream_brands(user: User) -> list[str]:
    """Returns canonical livestream brands accessible by the user based on UserBrand."""
    if not user.is_authenticated:
        return []
    brand_map = _get_raw_brand_mapping()
    all_brands = sorted(brand_map.keys())
    if user.is_superuser:
        return all_brands
    user_brands = _get_user_brand_names_cached(user.id)
    if not user_brands:
        return []
    return sorted(
        [
            brand
            for brand in all_brands
            if any(
                brand.lower().startswith(ub.lower())
                or ub.lower() in brand.lower()
                or standardize_brand_name(ub).lower() == brand.lower()
                for ub in user_brands
            )
        ]
    )


def _resolve_raw_brands(user: User, selected_brands: Optional[list[str]]) -> tuple[list[str], list[str]]:
    """
    Returns (authorized_canonical_brands_selected, raw_db_brand_strings_to_query).
    Strictly enforces UserBrand access.
    """
    authorized = get_user_livestream_brands(user)
    if not authorized:
        return [], []
    authorized_set = set(authorized)

    if selected_brands:
        chosen = [
            standardize_brand_name(b)
            for b in selected_brands
            if standardize_brand_name(b) in authorized_set
        ]
        chosen = list(dict.fromkeys(chosen))
    else:
        chosen = authorized

    if not chosen:
        return [], []

    brand_map = _get_raw_brand_mapping()
    raw_values: list[str] = []
    for canon in chosen:
        raw_values.extend(brand_map.get(canon, (canon,)))
        for variant_lower, mapped_canon in CANONICAL_BRAND_MAP.items():
            if mapped_canon == canon:
                raw_values.append(variant_lower)
    return chosen, list(dict.fromkeys(raw_values))


def get_filter_metadata(user: User) -> dict[str, Any]:
    """Returns authorized brands, available platforms, creator types, and date bounds (clamped to yesterday H-1)."""
    completed_yesterday = timezone.localdate() - timedelta(days=1)
    brands, raw_brands = _resolve_raw_brands(user, None)
    if not raw_brands:
        return {
            "brands": [],
            "platforms": ["Shopee", "TikTok"],
            "creator_types": ["official"],
            "min_date": (completed_yesterday - timedelta(days=30)).isoformat(),
            "max_date": completed_yesterday.isoformat(),
            "default_start": completed_yesterday.replace(day=1).isoformat(),
            "default_end": completed_yesterday.isoformat(),
        }

    bounds = LivestreamMartDailySummary.objects.filter(brand__in=raw_brands).aggregate(
        min_d=Min("date"), max_d=Max("date")
    )
    raw_max = bounds["max_d"]
    max_d = min(raw_max, completed_yesterday) if raw_max else completed_yesterday
    min_d = bounds["min_d"] or (max_d - timedelta(days=30))
    default_start = max(min_d, max_d.replace(day=1))

    platforms = list(
        LivestreamMartDailySummary.objects.filter(brand__in=raw_brands)
        .exclude(platform__isnull=True)
        .exclude(platform="")
        .values_list("platform", flat=True)
        .distinct()
        .order_by("platform")
    )
    creator_types = list(
        LivestreamMartCreatorDaily.objects.filter(brand__in=raw_brands)
        .exclude(creator_type__isnull=True)
        .exclude(creator_type="")
        .values_list("creator_type", flat=True)
        .distinct()
        .order_by("creator_type")
    )

    return {
        "brands": brands,
        "platforms": platforms or ["Shopee", "TikTok"],
        "creator_types": creator_types or ["official"],
        "min_date": min_d.isoformat(),
        "max_date": max_d.isoformat(),
        "default_start": default_start.isoformat(),
        "default_end": max_d.isoformat(),
    }


def parse_date_range(
    start_str: Optional[str],
    end_str: Optional[str],
    meta: dict[str, Any],
) -> tuple[date, date]:
    def _parse(s: Optional[str]) -> Optional[date]:
        if not s:
            return None
        try:
            return datetime.strptime(s.strip(), "%Y-%m-%d").date()
        except ValueError:
            return None

    end_d = _parse(end_str) or datetime.strptime(meta["default_end"], "%Y-%m-%d").date()
    start_d = _parse(start_str) or datetime.strptime(meta["default_start"], "%Y-%m-%d").date()
    if start_d > end_d:
        start_d, end_d = end_d, start_d
    return start_d, end_d


class _MetricsAccumulator:
    """Single-pass weighted accumulator for livestream metrics (avoids unweighted rate bias)."""

    __slots__ = (
        "gmv",
        "live_hours",
        "live_duration_min",
        "gross_orders",
        "net_orders",
        "items_sold",
        "buyers",
        "viewers",
        "views",
        "comments",
        "shares",
        "likes",
        "new_followers",
        "est_clicks",
        "ctr_views_weight",
        "ctor_clicks_num",
        "ctor_clicks_den",
        "ctor_views_num",
        "ctor_views_den",
        "watch_num",
        "watch_den",
        "row_count",
    )

    def __init__(self) -> None:
        self.gmv = 0.0
        self.live_hours = 0.0
        self.live_duration_min = 0.0
        self.gross_orders = 0
        self.net_orders = 0
        self.items_sold = 0
        self.buyers = 0
        self.viewers = 0
        self.views = 0
        self.comments = 0
        self.shares = 0
        self.likes = 0
        self.new_followers = 0
        self.est_clicks = 0.0
        self.ctr_views_weight = 0.0
        self.ctor_clicks_num = 0.0
        self.ctor_clicks_den = 0.0
        self.ctor_views_num = 0.0
        self.ctor_views_den = 0.0
        self.watch_num = 0.0
        self.watch_den = 0.0
        self.row_count = 0

    def add(self, row: dict[str, Any]) -> None:
        gmv = float(row.get("gmv") or 0)
        hrs = float(row.get("live_hours") or 0)
        dur_min = float(row.get("live_duration_min") or 0)
        gross = int(row.get("gross_orders") or 0)
        net = int(row.get("net_orders") or 0)
        items = int(row.get("items_sold") or 0)
        buyers = int(row.get("buyers") or 0)
        viewers = int(row.get("viewers") or 0)
        views = int(row.get("views") or 0)
        comments = int(row.get("comments") or 0)
        shares = int(row.get("shares") or 0)
        likes = int(row.get("likes") or 0)
        followers = int(row.get("new_followers") or 0)
        ctr = row.get("ctr")
        ctor = row.get("ctor")
        watch = row.get("avg_viewing_duration_sec")

        self.gmv += gmv
        self.live_hours += hrs
        self.live_duration_min += dur_min
        self.gross_orders += gross
        self.net_orders += net
        self.items_sold += items
        self.buyers += buyers
        self.viewers += viewers
        self.views += views
        self.comments += comments
        self.shares += shares
        self.likes += likes
        self.new_followers += followers
        if hrs > 0 or gmv > 0:
            self.row_count += 1

        row_clicks = 0.0
        if ctr is not None and views > 0:
            ctr_f = float(ctr)
            row_clicks = views * ctr_f
            self.est_clicks += row_clicks
            self.ctr_views_weight += views

        if ctor is not None and views > 0:
            ctor_f = float(ctor)
            self.ctor_views_num += views * ctor_f
            self.ctor_views_den += views
            if row_clicks > 0:
                self.ctor_clicks_num += row_clicks * ctor_f
                self.ctor_clicks_den += row_clicks

        if watch is not None and float(watch) > 0:
            w = viewers if viewers > 0 else views
            if w > 0:
                self.watch_num += float(watch) * w
                self.watch_den += w

    def to_metrics(self) -> dict[str, Any]:
        gmv_per_hour = (self.gmv / self.live_hours) if self.live_hours > 0 else 0.0
        gpm = (self.gmv / self.views * 1000.0) if self.views > 0 else 0.0
        weighted_ctr_pct = (
            (self.est_clicks / self.ctr_views_weight * 100.0)
            if self.ctr_views_weight > 0
            else 0.0
        )
        if self.ctor_clicks_den > 0:
            weighted_ctor_pct = self.ctor_clicks_num / self.ctor_clicks_den * 100.0
        elif self.ctor_views_den > 0:
            weighted_ctor_pct = self.ctor_views_num / self.ctor_views_den * 100.0
        else:
            weighted_ctor_pct = 0.0

        avg_watch_sec = (self.watch_num / self.watch_den) if self.watch_den > 0 else 0.0
        net_rate_pct = (
            (self.net_orders / self.gross_orders * 100.0)
            if self.gross_orders > 0
            else 0.0
        )
        cancel_rate_pct = max(0.0, 100.0 - net_rate_pct) if self.gross_orders > 0 else 0.0
        aov = (self.gmv / self.gross_orders) if self.gross_orders > 0 else 0.0
        upt = (self.items_sold / self.gross_orders) if self.gross_orders > 0 else 0.0
        orders_per_buyer = (self.gross_orders / self.buyers) if self.buyers > 0 else 0.0
        total_interactions = self.comments + self.shares + self.likes
        engagement_rate_pct = (
            (total_interactions / self.views * 100.0) if self.views > 0 else 0.0
        )
        follower_conv_pct = (
            (self.new_followers / self.viewers * 100.0) if self.viewers > 0 else 0.0
        )
        views_per_viewer = (self.views / self.viewers) if self.viewers > 0 else 0.0

        return {
            "gmv": round(self.gmv, 2),
            "live_hours": round(self.live_hours, 2),
            "live_duration_min": round(self.live_duration_min, 1),
            "gmv_per_hour": round(gmv_per_hour, 2),
            "gpm": round(gpm, 2),
            "gross_orders": self.gross_orders,
            "net_orders": self.net_orders,
            "canceled_orders": max(0, self.gross_orders - self.net_orders),
            "net_order_rate_pct": round(net_rate_pct, 2),
            "cancel_rate_pct": round(cancel_rate_pct, 2),
            "items_sold": self.items_sold,
            "buyers": self.buyers,
            "aov": round(aov, 2),
            "upt": round(upt, 2),
            "orders_per_buyer": round(orders_per_buyer, 2),
            "viewers": self.viewers,
            "views": self.views,
            "views_per_viewer": round(views_per_viewer, 2),
            "est_clicks": int(round(self.est_clicks)),
            "ctr_pct": round(weighted_ctr_pct, 2),
            "ctor_pct": round(weighted_ctor_pct, 2),
            "avg_watch_sec": round(avg_watch_sec, 1),
            "avg_watch_fmt": fmt_duration(avg_watch_sec),
            "comments": self.comments,
            "shares": self.shares,
            "likes": self.likes,
            "new_followers": self.new_followers,
            "total_interactions": total_interactions,
            "engagement_rate_pct": round(engagement_rate_pct, 2),
            "follower_conv_pct": round(follower_conv_pct, 2),
        }


def _pct_growth(curr: float, prev: float) -> Optional[float]:
    if prev is None or prev <= 0:
        return None
    return round(((curr - prev) / prev) * 100.0, 1)


def _summary_row_fields() -> tuple[str, ...]:
    return (
        "date",
        "brand",
        "platform",
        "active_creators",
        "live_duration_min",
        "live_hours",
        "gmv",
        "gross_orders",
        "net_orders",
        "items_sold",
        "buyers",
        "viewers",
        "views",
        "avg_viewing_duration_sec",
        "comments",
        "shares",
        "likes",
        "new_followers",
        "ctr",
        "ctor",
    )


def get_summary_payload(
    user: User,
    start_date: date,
    end_date: date,
    selected_brands: Optional[list[str]] = None,
    selected_platforms: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Computes complete payload for Tab 1 (Summary — Daily & Brand Level)."""
    chosen_brands, raw_brands = _resolve_raw_brands(user, selected_brands)
    period_days = max(1, (end_date - start_date).days + 1)
    prior_end = start_date - timedelta(days=1)
    prior_start = prior_end - timedelta(days=period_days - 1)

    if not raw_brands:
        return _empty_summary_payload(start_date, end_date, prior_start, prior_end, period_days)

    qs = LivestreamMartDailySummary.objects.filter(
        brand__in=raw_brands,
        date__gte=start_date,
        date__lte=end_date,
    )
    prior_qs = LivestreamMartDailySummary.objects.filter(
        brand__in=raw_brands,
        date__gte=prior_start,
        date__lte=prior_end,
    )
    creator_qs = LivestreamMartCreatorDaily.objects.filter(
        brand__in=raw_brands,
        date__gte=start_date,
        date__lte=end_date,
    )

    if selected_platforms:
        qs = qs.filter(platform__in=selected_platforms)
        prior_qs = prior_qs.filter(platform__in=selected_platforms)
        creator_qs = creator_qs.filter(platform__in=selected_platforms)

    rows = list(qs.values(*_summary_row_fields()))
    prior_rows = list(prior_qs.values(*_summary_row_fields()))

    # Distinct creator counts & creator-live-days from creator daily table (prevents double-count across days)
    creator_pairs = list(
        creator_qs.values("brand", "platform", "creator_id", "live_hours", "gmv")
    )
    total_distinct_creators: set[str] = set()
    brand_distinct_creators: dict[str, set[str]] = defaultdict(set)
    brand_plat_distinct_creators: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    active_creator_days = 0
    for cp in creator_pairs:
        hrs = float(cp.get("live_hours") or 0)
        gmv = float(cp.get("gmv") or 0)
        cid = cp.get("creator_id")
        if hrs > 0 or gmv > 0:
            active_creator_days += 1
            if cid:
                c_brand = standardize_brand_name(cp.get("brand"))
                c_plat = (cp.get("platform") or "").strip() or "Other"
                total_distinct_creators.add(cid)
                brand_distinct_creators[c_brand].add(cid)
                brand_plat_distinct_creators[c_plat][c_brand].add(cid)

    # Accumulate current period
    total_acc = _MetricsAccumulator()
    platform_acc: dict[str, _MetricsAccumulator] = defaultdict(_MetricsAccumulator)
    brand_acc: dict[str, _MetricsAccumulator] = defaultdict(_MetricsAccumulator)
    brand_plat_acc: dict[str, dict[str, _MetricsAccumulator]] = defaultdict(lambda: defaultdict(_MetricsAccumulator))
    brand_platforms: dict[str, set[str]] = defaultdict(set)
    daily_acc: dict[date, _MetricsAccumulator] = defaultdict(_MetricsAccumulator)
    daily_plat_gmv: dict[date, dict[str, float]] = defaultdict(lambda: {"Shopee": 0.0, "TikTok": 0.0})
    dow_acc: dict[int, _MetricsAccumulator] = defaultdict(_MetricsAccumulator)
    dow_dates: dict[int, set[date]] = defaultdict(set)

    for r in rows:
        d = r["date"]
        canon_brand = standardize_brand_name(r.get("brand"))
        plat = (r.get("platform") or "").strip() or "Other"

        total_acc.add(r)
        platform_acc[plat].add(r)
        brand_acc[canon_brand].add(r)
        brand_plat_acc[plat][canon_brand].add(r)
        if float(r.get("live_hours") or 0) > 0 or float(r.get("gmv") or 0) > 0:
            brand_platforms[canon_brand].add(plat)
        if d:
            daily_acc[d].add(r)
            if plat in ("Shopee", "TikTok"):
                daily_plat_gmv[d][plat] += float(r.get("gmv") or 0)
            wd = d.weekday()
            dow_acc[wd].add(r)
            dow_dates[wd].add(d)

    # Accumulate prior period
    prior_acc = _MetricsAccumulator()
    for r in prior_rows:
        prior_acc.add(r)

    curr = total_acc.to_metrics()
    prev = prior_acc.to_metrics()

    # Platform split breakdown
    platform_rows: list[dict[str, Any]] = []
    for plat_name in ("Shopee", "TikTok"):
        if plat_name in platform_acc or (not selected_platforms or plat_name in selected_platforms):
            m = platform_acc[plat_name].to_metrics() if plat_name in platform_acc else _MetricsAccumulator().to_metrics()
            m["platform"] = plat_name
            m["gmv_share_pct"] = round((m["gmv"] / curr["gmv"] * 100.0) if curr["gmv"] > 0 else 0.0, 1)
            platform_rows.append(m)

    shopee_share = next((p["gmv_share_pct"] for p in platform_rows if p["platform"] == "Shopee"), 0.0)
    tiktok_share = next((p["gmv_share_pct"] for p in platform_rows if p["platform"] == "TikTok"), 0.0)

    eff_verdict = classify_efficiency_verdict(curr["gmv_per_hour"])

    kpi = {
        "total_gmv": curr["gmv"],
        "prior_gmv": prev["gmv"],
        "gmv_growth_pct": _pct_growth(curr["gmv"], prev["gmv"]),
        "shopee_share_pct": shopee_share,
        "tiktok_share_pct": tiktok_share,
        "total_hours": curr["live_hours"],
        "prior_hours": prev["live_hours"],
        "hours_growth_pct": _pct_growth(curr["live_hours"], prev["live_hours"]),
        "avg_hours_per_day": round(curr["live_hours"] / period_days, 1),
        "active_creators": len(total_distinct_creators),
        "active_creator_days": active_creator_days,
        "avg_gmv_per_hour": curr["gmv_per_hour"],
        "prior_gmv_per_hour": prev["gmv_per_hour"],
        "gmv_per_hour_growth_pct": _pct_growth(curr["gmv_per_hour"], prev["gmv_per_hour"]),
        "efficiency_verdict": eff_verdict,
        "total_views": curr["views"],
        "total_viewers": curr["viewers"],
        "views_per_viewer": curr["views_per_viewer"],
        "gpm": curr["gpm"],
        "prior_gpm": prev["gpm"],
        "gpm_growth_pct": _pct_growth(curr["gpm"], prev["gpm"]),
        "avg_watch_sec": curr["avg_watch_sec"],
        "avg_watch_fmt": curr["avg_watch_fmt"],
        "weighted_ctr_pct": curr["ctr_pct"],
        "est_clicks": curr["est_clicks"],
        "ctr_on_target": curr["ctr_pct"] >= TARGET_CTR_PCT,
        "weighted_ctor_pct": curr["ctor_pct"],
        "ctor_on_target": curr["ctor_pct"] >= TARGET_CTOR_PCT,
        "gross_orders": curr["gross_orders"],
        "net_orders": curr["net_orders"],
        "canceled_orders": curr["canceled_orders"],
        "net_order_rate_pct": curr["net_order_rate_pct"],
        "cancel_rate_pct": curr["cancel_rate_pct"],
        "items_sold": curr["items_sold"],
        "buyers": curr["buyers"],
        "aov": curr["aov"],
        "upt": curr["upt"],
        "orders_per_buyer": curr["orders_per_buyer"],
        "comments": curr["comments"],
        "shares": curr["shares"],
        "likes": curr["likes"],
        "new_followers": curr["new_followers"],
        "total_interactions": curr["total_interactions"],
        "engagement_rate_pct": curr["engagement_rate_pct"],
        "follower_conv_pct": curr["follower_conv_pct"],
    }

    # Daily trend series (continuous calendar days in selected range)
    daily_trend: list[dict[str, Any]] = []
    cur_d = start_date
    while cur_d <= end_date:
        dm = daily_acc[cur_d].to_metrics() if cur_d in daily_acc else _MetricsAccumulator().to_metrics()
        daily_trend.append(
            {
                "date": cur_d.isoformat(),
                "label": cur_d.strftime("%d %b"),
                "shopee_gmv": round(daily_plat_gmv[cur_d]["Shopee"], 2),
                "tiktok_gmv": round(daily_plat_gmv[cur_d]["TikTok"], 2),
                "total_gmv": dm["gmv"],
                "live_hours": dm["live_hours"],
                "gmv_per_hour": dm["gmv_per_hour"],
                "views": dm["views"],
                "gpm": dm["gpm"],
            }
        )
        cur_d += timedelta(days=1)

    # Conversion funnel
    views_val = curr["views"]
    viewers_val = curr["viewers"]
    clicks_val = curr["est_clicks"]
    buyers_val = curr["buyers"]
    gross_val = curr["gross_orders"]
    net_val = curr["net_orders"]

    funnel_steps = [
        {"stage": "Total Views", "value": views_val, "rate_from_prev": 100.0, "rate_label": "Traffic Pool"},
        {
            "stage": "Unique Viewers",
            "value": viewers_val,
            "rate_from_prev": round((viewers_val / views_val * 100.0) if views_val > 0 else 0.0, 1),
            "rate_label": f"{curr['views_per_viewer']:.2f}x views/viewer",
        },
        {
            "stage": "Est. Product Clicks",
            "value": clicks_val,
            "rate_from_prev": curr["ctr_pct"],
            "rate_label": f"CTR {curr['ctr_pct']:.2f}%",
        },
        {
            "stage": "Unique Buyers",
            "value": buyers_val,
            "rate_from_prev": round((buyers_val / clicks_val * 100.0) if clicks_val > 0 else 0.0, 1),
            "rate_label": f"{(buyers_val / clicks_val * 100.0) if clicks_val > 0 else 0.0:.1f}% click→buyer",
        },
        {
            "stage": "Gross Orders",
            "value": gross_val,
            "rate_from_prev": curr["ctor_pct"],
            "rate_label": f"CTOR {curr['ctor_pct']:.2f}%",
        },
        {
            "stage": "Net Orders",
            "value": net_val,
            "rate_from_prev": curr["net_order_rate_pct"],
            "rate_label": f"Net Rate {curr['net_order_rate_pct']:.1f}%",
        },
    ]

    # Day-of-week performance pattern
    dow_rows: list[dict[str, Any]] = []
    for wd in range(7):
        day_count = max(1, len(dow_dates[wd]))
        m = dow_acc[wd].to_metrics() if wd in dow_acc else _MetricsAccumulator().to_metrics()
        dow_rows.append(
            {
                "weekday": wd,
                "day_short": DOW_LABELS[wd],
                "day_name": DOW_FULL_NAMES[wd],
                "day_name_en": DOW_FULL_NAMES_EN[wd],
                "sample_days": len(dow_dates[wd]),
                "avg_gmv": round(m["gmv"] / day_count, 2) if wd in dow_acc else 0.0,
                "avg_hours": round(m["live_hours"] / day_count, 1) if wd in dow_acc else 0.0,
                "gmv_per_hour": m["gmv_per_hour"],
                "gpm": m["gpm"],
                "avg_views": round(m["views"] / day_count) if wd in dow_acc else 0,
            }
        )

    active_dows = [d for d in dow_rows if d["avg_hours"] > 0]
    dow_verdict = ""
    dow_verdict_en = ""
    if len(active_dows) >= 2:
        best_d = max(active_dows, key=lambda x: x["gmv_per_hour"])
        worst_d = min(active_dows, key=lambda x: x["gmv_per_hour"])
        dow_verdict = (
            f"Peak efficiency di {best_d['day_name']} ({fmt_rp(best_d['gmv_per_hour'])}/jam); "
            f"terendah di {worst_d['day_name']} ({fmt_rp(worst_d['gmv_per_hour'])}/jam) — "
            f"pertimbangkan geser sebagian jam tayang ke {best_d['day_name']}."
        )
        dow_verdict_en = (
            f"Peak efficiency on {best_d['day_name_en']} ({fmt_rp(best_d['gmv_per_hour'])}/hr); "
            f"lowest on {worst_d['day_name_en']} ({fmt_rp(worst_d['gmv_per_hour'])}/hr) — "
            f"consider shifting some broadcast hours to {best_d['day_name_en']}."
        )

    # Brand leaderboard (combined + per-platform breakdowns)
    def _build_brand_rows(
        acc_map: dict[str, _MetricsAccumulator],
        creators_map: dict[str, set[str]],
        total_gmv_ref: float,
        fixed_platform: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for canon_brand, acc in acc_map.items():
            bm = acc.to_metrics()
            bm["brand"] = canon_brand
            bm["creators_count"] = len(creators_map.get(canon_brand, set()))
            bm["platforms"] = (
                [fixed_platform]
                if fixed_platform
                else sorted(brand_platforms.get(canon_brand, set()))
            )
            bm["gmv_share_pct"] = round(
                (bm["gmv"] / total_gmv_ref * 100.0) if total_gmv_ref > 0 else 0.0, 1
            )
            out.append(bm)
        out.sort(key=lambda x: x["gmv"], reverse=True)
        for idx, b in enumerate(out, start=1):
            b["rank"] = idx
        return out

    brand_rows = _build_brand_rows(brand_acc, brand_distinct_creators, curr["gmv"])
    quadrant_meta = classify_brand_quadrants(brand_rows)

    brands_by_platform: dict[str, list[dict[str, Any]]] = {}
    brands_split_raw: list[dict[str, Any]] = []
    for plat_name in ("Shopee", "TikTok"):
        plat_total_gmv = platform_acc[plat_name].gmv if plat_name in platform_acc else 0.0
        p_rows = _build_brand_rows(
            brand_plat_acc.get(plat_name, {}),
            brand_plat_distinct_creators.get(plat_name, {}),
            plat_total_gmv,
            fixed_platform=plat_name,
        )
        if p_rows:
            classify_brand_quadrants(p_rows)
        brands_by_platform[plat_name] = p_rows

        # Split-row copy with GMV share relative to total combined GMV
        for pr in p_rows:
            sp = dict(pr)
            sp["gmv_share_pct"] = round(
                (sp["gmv"] / curr["gmv"] * 100.0) if curr["gmv"] > 0 else 0.0, 1
            )
            brands_split_raw.append(sp)

    brands_split_raw.sort(key=lambda x: x["gmv"], reverse=True)
    for idx, b in enumerate(brands_split_raw, start=1):
        b["rank"] = idx
    if brands_split_raw:
        classify_brand_quadrants(brands_split_raw)

    verdicts = build_executive_verdicts(kpi, platform_rows, brand_rows, dow_rows)

    return {
        "meta": {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "prior_start_date": prior_start.isoformat(),
            "prior_end_date": prior_end.isoformat(),
            "period_days": period_days,
            "portfolio_brands_count": len(chosen_brands),
            "active_brands_count": len([b for b in brand_rows if b["live_hours"] > 0 or b["gmv"] > 0]),
        },
        "kpi": kpi,
        "verdicts": verdicts,
        "daily_trend": daily_trend,
        "platform_split": platform_rows,
        "funnel": funnel_steps,
        "dow_pattern": dow_rows,
        "dow_verdict": dow_verdict,
        "dow_verdict_id": dow_verdict,
        "dow_verdict_en": dow_verdict_en,
        "quadrant": quadrant_meta,
        "brands": brand_rows,
        "brands_split": brands_split_raw,
        "brands_by_platform": brands_by_platform,
    }


def _empty_summary_payload(
    start_date: date,
    end_date: date,
    prior_start: date,
    prior_end: date,
    period_days: int,
) -> dict[str, Any]:
    empty_m = _MetricsAccumulator().to_metrics()
    return {
        "meta": {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "prior_start_date": prior_start.isoformat(),
            "prior_end_date": prior_end.isoformat(),
            "period_days": period_days,
            "portfolio_brands_count": 0,
            "active_brands_count": 0,
        },
        "kpi": {
            **empty_m,
            "total_gmv": 0.0,
            "prior_gmv": 0.0,
            "gmv_growth_pct": None,
            "shopee_share_pct": 0.0,
            "tiktok_share_pct": 0.0,
            "total_hours": 0.0,
            "prior_hours": 0.0,
            "hours_growth_pct": None,
            "avg_hours_per_day": 0.0,
            "active_creators": 0,
            "active_creator_days": 0,
            "avg_gmv_per_hour": 0.0,
            "prior_gmv_per_hour": 0.0,
            "gmv_per_hour_growth_pct": None,
            "efficiency_verdict": {"label": "No Data", "tone": "muted"},
            "total_views": 0,
            "total_viewers": 0,
            "prior_gpm": 0.0,
            "gpm_growth_pct": None,
            "weighted_ctr_pct": 0.0,
            "ctr_on_target": False,
            "weighted_ctor_pct": 0.0,
            "ctor_on_target": False,
        },
        "verdicts": [],
        "daily_trend": [],
        "platform_split": [],
        "funnel": [],
        "dow_pattern": [],
        "dow_verdict": "",
        "quadrant": {"median_hours": 0, "median_gmv_per_hour": 0, "counts": {}, "quadrant_notes": {}},
        "brands": [],
        "brands_split": [],
        "brands_by_platform": {"Shopee": [], "TikTok": []},
    }


def get_brand_breakdown_payload(
    user: User,
    start_date: date,
    end_date: date,
    selected_brands: Optional[list[str]] = None,
    selected_platforms: Optional[list[str]] = None,
    granularity: str = "monthly",
    platform_mode: str = "all_combined",
) -> dict[str, Any]:
    """
    Computes Brand Performance Leaderboard rows broken down by:
      - granularity: 'all' | 'monthly' | 'daily'
      - platform_mode: 'all_combined' | 'all_split' | 'Shopee' | 'TikTok'
    Strictly enforces UserBrand access via _resolve_raw_brands.
    """
    gran = (granularity or "all").strip().lower()
    if gran not in ("all", "monthly", "daily"):
        gran = "all"

    pmode = (platform_mode or "all_combined").strip()
    if pmode.lower() == "shopee":
        pmode = "Shopee"
    elif pmode.lower() == "tiktok":
        pmode = "TikTok"
    elif pmode not in ("all_combined", "all_split"):
        pmode = "all_combined"

    chosen_brands, raw_brands = _resolve_raw_brands(user, selected_brands)
    if not raw_brands:
        return {"granularity": gran, "platform_mode": pmode, "total_rows": 0, "rows": []}

    # Reconcile global platform filter with table platform_mode
    eff_platforms: Optional[list[str]] = list(selected_platforms) if selected_platforms else None
    if pmode in ("Shopee", "TikTok"):
        if eff_platforms:
            eff_platforms = [p for p in eff_platforms if p.lower() == pmode.lower()]
            if not eff_platforms:
                return {"granularity": gran, "platform_mode": pmode, "total_rows": 0, "rows": []}
        else:
            eff_platforms = [pmode]

    base_qs = LivestreamMartDailySummary.objects.filter(
        brand__in=raw_brands,
        date__gte=start_date,
        date__lte=end_date,
    )
    if eff_platforms:
        base_qs = base_qs.filter(platform__in=eff_platforms)

    rows = list(base_qs.values(*_summary_row_fields()))
    if not rows:
        return {"granularity": gran, "platform_mode": pmode, "total_rows": 0, "rows": []}

    def _period_key_and_label(d: date) -> tuple[str, str]:
        if gran == "monthly":
            return d.strftime("%Y-%m"), d.strftime("%b %Y")
        if gran == "daily":
            return d.isoformat(), d.strftime("%d %b %Y")
        return "all", f"{start_date.strftime('%d %b %Y')} – {end_date.strftime('%d %b %Y')}"

    # Distinct active creators per grouping bucket
    creator_qs = LivestreamMartCreatorDaily.objects.filter(
        brand__in=raw_brands,
        date__gte=start_date,
        date__lte=end_date,
    )
    if eff_platforms:
        creator_qs = creator_qs.filter(platform__in=eff_platforms)

    split_plat = pmode != "all_combined"
    bucket_creators: dict[tuple[str, ...], set[str]] = defaultdict(set)
    for cp in creator_qs.values("date", "brand", "platform", "creator_id", "live_hours", "gmv"):
        d = cp.get("date")
        cid = cp.get("creator_id")
        if not d or not cid:
            continue
        if float(cp.get("live_hours") or 0) > 0 or float(cp.get("gmv") or 0) > 0:
            pk, _ = _period_key_and_label(d)
            cb = standardize_brand_name(cp.get("brand"))
            pl = (cp.get("platform") or "").strip() or "Other"
            bkey = (pk, cb, pl) if split_plat else (pk, cb)
            bucket_creators[bkey].add(cid)

    bucket_acc: dict[tuple[str, ...], _MetricsAccumulator] = defaultdict(_MetricsAccumulator)
    bucket_platforms: dict[tuple[str, ...], set[str]] = defaultdict(set)
    period_labels: dict[str, str] = {}
    period_total_gmv: dict[str, float] = defaultdict(float)

    for r in rows:
        d = r.get("date")
        if not d:
            continue
        pk, plbl = _period_key_and_label(d)
        period_labels[pk] = plbl
        cb = standardize_brand_name(r.get("brand"))
        pl = (r.get("platform") or "").strip() or "Other"
        bkey = (pk, cb, pl) if split_plat else (pk, cb)

        bucket_acc[bkey].add(r)
        if float(r.get("live_hours") or 0) > 0 or float(r.get("gmv") or 0) > 0:
            bucket_platforms[bkey].add(pl)
        period_total_gmv[pk] += float(r.get("gmv") or 0)

    out_rows: list[dict[str, Any]] = []
    for bkey, acc in bucket_acc.items():
        if split_plat:
            pk, cb, pl = bkey
            plats = [pl]
        else:
            pk, cb = bkey
            plats = sorted(bucket_platforms.get(bkey, set()))
        bm = acc.to_metrics()
        p_tot = period_total_gmv.get(pk, 0.0)
        bm["period"] = pk
        bm["period_label"] = period_labels.get(pk, pk)
        bm["brand"] = cb
        bm["creators_count"] = len(bucket_creators.get(bkey, set()))
        bm["platforms"] = plats
        bm["platform_str"] = " / ".join(plats)
        bm["gmv_share_pct"] = round((bm["gmv"] / p_tot * 100.0) if p_tot > 0 else 0.0, 1)
        out_rows.append(bm)

    # Sort newest period first, then highest GMV; assign rank within each period
    out_rows.sort(key=lambda x: (x["period"], x["gmv"]), reverse=True)
    period_rank_counter: dict[str, int] = defaultdict(int)
    for row in out_rows:
        period_rank_counter[row["period"]] += 1
        row["rank"] = period_rank_counter[row["period"]]

    if out_rows:
        classify_brand_quadrants(out_rows)

    return {
        "granularity": gran,
        "platform_mode": pmode,
        "total_rows": len(out_rows),
        "rows": out_rows,
    }


def get_creator_breakdown_payload(
    user: User,
    start_date: date,
    end_date: date,
    selected_brands: Optional[list[str]] = None,
    selected_platforms: Optional[list[str]] = None,
    selected_creator_types: Optional[list[str]] = None,
    granularity: str = "all",
    platform_mode: str = "all_combined",
) -> dict[str, Any]:
    """
    Computes Account Performance rows broken down by:
      - granularity: 'all' | 'monthly' | 'daily'
      - platform_mode: 'all_combined' | 'all_split' | 'Shopee' | 'TikTok'
    Strictly enforces UserBrand access via _resolve_raw_brands.
    """
    gran = (granularity or "all").strip().lower()
    if gran not in ("all", "monthly", "daily"):
        gran = "all"

    pmode = (platform_mode or "all_combined").strip()
    if pmode.lower() == "shopee":
        pmode = "Shopee"
    elif pmode.lower() == "tiktok":
        pmode = "TikTok"
    elif pmode not in ("all_combined", "all_split"):
        pmode = "all_combined"

    chosen_brands, raw_brands = _resolve_raw_brands(user, selected_brands)
    period_days = max(1, (end_date - start_date).days + 1)
    if not raw_brands:
        return {"granularity": gran, "platform_mode": pmode, "total_rows": 0, "rows": []}

    eff_platforms: Optional[list[str]] = list(selected_platforms) if selected_platforms else None
    if pmode in ("Shopee", "TikTok"):
        if eff_platforms:
            eff_platforms = [p for p in eff_platforms if p.lower() == pmode.lower()]
            if not eff_platforms:
                return {"granularity": gran, "platform_mode": pmode, "total_rows": 0, "rows": []}
        else:
            eff_platforms = [pmode]

    qs = LivestreamMartCreatorDaily.objects.filter(
        brand__in=raw_brands,
        date__gte=start_date,
        date__lte=end_date,
    )
    if eff_platforms:
        qs = qs.filter(platform__in=eff_platforms)
    if selected_creator_types:
        qs = qs.filter(creator_type__in=selected_creator_types)

    rows = list(
        qs.values(
            "date",
            "brand",
            "platform",
            "creator_type",
            "creator_id",
            "creator_name",
            "live_duration_min",
            "live_hours",
            "gmv",
            "gross_orders",
            "net_orders",
            "items_sold",
            "buyers",
            "viewers",
            "views",
            "avg_viewing_duration_sec",
            "comments",
            "shares",
            "likes",
            "new_followers",
            "ctr",
            "ctor",
        )
    )
    if not rows:
        return {"granularity": gran, "platform_mode": pmode, "total_rows": 0, "rows": []}

    def _period_key_and_label(d: date) -> tuple[str, str]:
        if gran == "monthly":
            return d.strftime("%Y-%m"), d.strftime("%b %Y")
        if gran == "daily":
            return d.isoformat(), d.strftime("%d %b %Y")
        return "all", f"{start_date.strftime('%d %b %Y')} – {end_date.strftime('%d %b %Y')}"

    split_plat = pmode != "all_combined"
    bucket_acc: dict[tuple[str, ...], _MetricsAccumulator] = defaultdict(_MetricsAccumulator)
    bucket_meta: dict[tuple[str, ...], dict[str, Any]] = {}
    bucket_dates: dict[tuple[str, ...], set[date]] = defaultdict(set)
    bucket_platforms: dict[tuple[str, ...], set[str]] = defaultdict(set)
    bucket_primary_plat_gmv: dict[tuple[str, ...], tuple[float, str, str]] = {}
    period_labels: dict[str, str] = {}
    period_total_gmv: dict[str, float] = defaultdict(float)

    for r in rows:
        d = r.get("date")
        if not d:
            continue
        pk, plbl = _period_key_and_label(d)
        period_labels[pk] = plbl
        canon_brand = standardize_brand_name(r.get("brand"))
        plat = (r.get("platform") or "").strip() or "Other"
        cid = (r.get("creator_id") or r.get("creator_name") or "unknown").strip()
        cname = (r.get("creator_name") or cid).strip()
        ctype = (r.get("creator_type") or "official").strip().lower()

        if split_plat:
            bkey = (pk, cid, canon_brand, plat)
        else:
            bkey = (pk, cname.lower(), canon_brand, ctype)

        bucket_acc[bkey].add(r)
        hrs = float(r.get("live_hours") or 0)
        gmv = float(r.get("gmv") or 0)
        period_total_gmv[pk] += gmv
        if hrs > 0 or gmv > 0:
            bucket_dates[bkey].add(d)
            bucket_platforms[bkey].add(plat)

        prev_best = bucket_primary_plat_gmv.get(bkey)
        if prev_best is None or gmv >= prev_best[0]:
            bucket_primary_plat_gmv[bkey] = (gmv, cid, plat)

        if bkey not in bucket_meta:
            bucket_meta[bkey] = {
                "period": pk,
                "period_label": plbl,
                "creator_id": cid,
                "creator_name": cname,
                "brand": canon_brand,
                "platform": plat,
                "creator_type": ctype,
            }

    out_rows: list[dict[str, Any]] = []
    for bkey, acc in bucket_acc.items():
        cm = acc.to_metrics()
        meta = dict(bucket_meta[bkey])
        plats = sorted(bucket_platforms.get(bkey, set())) or [meta["platform"]]
        best_pair = bucket_primary_plat_gmv.get(bkey)
        if best_pair:
            meta["creator_id"] = best_pair[1]
            meta["platform"] = best_pair[2] if len(plats) == 1 else " / ".join(plats)
            meta["drawer_platform"] = best_pair[2]
        else:
            meta["drawer_platform"] = plats[0]
        meta["platforms"] = plats

        active_days = len(bucket_dates[bkey])
        p_tot = period_total_gmv.get(meta["period"], 0.0)
        cm.update(meta)
        cm["active_days"] = active_days
        cm["consistency_pct"] = round((active_days / period_days * 100.0), 1)
        cm["gmv_share_pct"] = round((cm["gmv"] / p_tot * 100.0) if p_tot > 0 else 0.0, 1)
        out_rows.append(cm)

    if out_rows:
        diag_days = 1 if gran == "daily" else (30 if gran == "monthly" else period_days)
        diagnose_creators(out_rows, diag_days)

    if gran == "all":
        out_rows.sort(key=lambda x: x["gmv"], reverse=True)
    else:
        out_rows.sort(key=lambda x: (x["period"], x["gmv"]), reverse=True)

    return {
        "granularity": gran,
        "platform_mode": pmode,
        "total_rows": len(out_rows),
        "rows": out_rows,
    }


def get_creators_payload(
    user: User,
    start_date: date,
    end_date: date,
    selected_brands: Optional[list[str]] = None,
    selected_platforms: Optional[list[str]] = None,
    selected_creator_types: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Computes complete payload for Tab 2 (Creator Detail — Account-Level Breakdown)."""
    chosen_brands, raw_brands = _resolve_raw_brands(user, selected_brands)
    period_days = max(1, (end_date - start_date).days + 1)

    if not raw_brands:
        return {
            "meta": {"start_date": start_date.isoformat(), "end_date": end_date.isoformat(), "period_days": period_days, "total_accounts": 0},
            "creator_type_mix": [],
            "creator_type_verdict": "",
            "medians": {},
            "diag_counts": {"all": 0},
            "pareto": {},
            "creators": [],
        }

    qs = LivestreamMartCreatorDaily.objects.filter(
        brand__in=raw_brands,
        date__gte=start_date,
        date__lte=end_date,
    )
    if selected_platforms:
        qs = qs.filter(platform__in=selected_platforms)
    if selected_creator_types:
        qs = qs.filter(creator_type__in=selected_creator_types)

    rows = list(
        qs.values(
            "date",
            "brand",
            "platform",
            "creator_type",
            "creator_id",
            "creator_name",
            "live_duration_min",
            "live_hours",
            "gmv",
            "gross_orders",
            "net_orders",
            "items_sold",
            "buyers",
            "viewers",
            "views",
            "avg_viewing_duration_sec",
            "comments",
            "shares",
            "likes",
            "new_followers",
            "ctr",
            "ctor",
        )
    )

    creator_acc: dict[tuple[str, str, str], _MetricsAccumulator] = defaultdict(_MetricsAccumulator)
    creator_meta: dict[tuple[str, str, str], dict[str, Any]] = {}
    creator_active_dates: dict[tuple[str, str, str], set[date]] = defaultdict(set)

    type_acc: dict[str, _MetricsAccumulator] = defaultdict(_MetricsAccumulator)
    type_creators: dict[str, set[str]] = defaultdict(set)
    type_plat_acc: dict[tuple[str, str], _MetricsAccumulator] = defaultdict(_MetricsAccumulator)

    total_gmv = 0.0

    for r in rows:
        canon_brand = standardize_brand_name(r.get("brand"))
        plat = (r.get("platform") or "").strip() or "Other"
        cid = (r.get("creator_id") or r.get("creator_name") or "unknown").strip()
        cname = (r.get("creator_name") or cid).strip()
        ctype = (r.get("creator_type") or "official").strip().lower()

        key = (cid, canon_brand, plat)
        creator_acc[key].add(r)
        if key not in creator_meta:
            creator_meta[key] = {
                "creator_id": cid,
                "creator_name": cname,
                "brand": canon_brand,
                "platform": plat,
                "creator_type": ctype,
            }

        hrs = float(r.get("live_hours") or 0)
        gmv = float(r.get("gmv") or 0)
        total_gmv += gmv

        if (hrs > 0 or gmv > 0) and r.get("date"):
            creator_active_dates[key].add(r["date"])
            type_creators[ctype].add(cid)

        type_acc[ctype].add(r)
        type_plat_acc[(ctype, plat)].add(r)

    # Build creator rows
    creator_rows: list[dict[str, Any]] = []
    for key, acc in creator_acc.items():
        cm = acc.to_metrics()
        meta = creator_meta[key]
        active_days = len(creator_active_dates[key])
        cm.update(meta)
        cm["active_days"] = active_days
        cm["consistency_pct"] = round((active_days / period_days * 100.0), 1)
        cm["gmv_share_pct"] = round((cm["gmv"] / total_gmv * 100.0) if total_gmv > 0 else 0.0, 1)
        creator_rows.append(cm)

    creator_rows.sort(key=lambda x: x["gmv"], reverse=True)
    diag_summary = diagnose_creators(creator_rows, period_days)

    # Creator type mix (gracefully handles single type e.g. 'official' only, or multi-type e.g. official vs affiliate)
    type_mix: list[dict[str, Any]] = []
    for ctype, acc in sorted(type_acc.items()):
        tm = acc.to_metrics()
        tm["creator_type"] = ctype
        tm["label"] = ctype.replace("_", " ").title()
        tm["active_creators"] = len(type_creators[ctype])
        tm["gmv_share_pct"] = round((tm["gmv"] / total_gmv * 100.0) if total_gmv > 0 else 0.0, 1)
        # Platform sub-split inside creator_type (ensures rich comparison even when only 1 creator_type exists)
        sub_plats = []
        for plat in ("Shopee", "TikTok"):
            if (ctype, plat) in type_plat_acc:
                pm = type_plat_acc[(ctype, plat)].to_metrics()
                pm["platform"] = plat
                pm["share_pct"] = round((pm["gmv"] / tm["gmv"] * 100.0) if tm["gmv"] > 0 else 0.0, 1)
                sub_plats.append(pm)
        tm["platform_breakdown"] = sub_plats
        type_mix.append(tm)

    type_mix.sort(key=lambda x: x["gmv"], reverse=True)

    if len(type_mix) > 1:
        top_t = type_mix[0]
        sec_t = type_mix[1]
        type_verdict = (
            f"{top_t['label']} mendominasi {top_t['gmv_share_pct']:.1f}% GMV ({fmt_rp(top_t['gmv_per_hour'])}/jam), "
            f"sementara {sec_t['label']} mencatat {fmt_rp(sec_t['gmv_per_hour'])}/jam (GPM {fmt_rp(sec_t['gpm'])})."
        )
        type_verdict_en = (
            f"{top_t['label']} leads with {top_t['gmv_share_pct']:.1f}% GMV ({fmt_rp(top_t['gmv_per_hour'])}/hr), "
            f"while {sec_t['label']} records {fmt_rp(sec_t['gmv_per_hour'])}/hr (GPM {fmt_rp(sec_t['gpm'])})."
        )
    elif len(type_mix) == 1:
        only_t = type_mix[0]
        type_verdict = (
            f"100% data periode ini berasal dari akun {only_t['label']} ({only_t['active_creators']} akun aktif • "
            f"{fmt_rp(only_t['gmv_per_hour'])}/jam). Panel ini otomatis membandingkan Official vs Affiliate saat data affiliate masuk."
        )
        type_verdict_en = (
            f"100% of this period's volume comes from {only_t['label']} accounts ({only_t['active_creators']} active accounts • "
            f"{fmt_rp(only_t['gmv_per_hour'])}/hr). This panel automatically compares Official vs Affiliate once affiliate data arrives."
        )
    else:
        type_verdict = "Belum ada data creator pada filter ini."
        type_verdict_en = "No creator data available for these filters."

    return {
        "meta": {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "period_days": period_days,
            "total_accounts": len(creator_rows),
            "portfolio_brands_count": len(chosen_brands),
        },
        "creator_type_mix": type_mix,
        "creator_type_verdict": type_verdict,
        "creator_type_verdict_id": type_verdict,
        "creator_type_verdict_en": type_verdict_en,
        "medians": diag_summary["medians"],
        "diag_counts": diag_summary["diag_counts"],
        "pareto": diag_summary["pareto"],
        "creators": creator_rows,
    }


def get_creator_deep_dive(
    user: User,
    creator_id: str,
    brand: str,
    platform: str,
    start_date: date,
    end_date: date,
) -> dict[str, Any]:
    """Computes daily history, consistency calendar, and personalized mitigation for one creator drawer."""
    canon_brand = standardize_brand_name(brand)
    chosen_brands, raw_brands = _resolve_raw_brands(user, [canon_brand] if canon_brand else None)
    period_days = max(1, (end_date - start_date).days + 1)

    if not raw_brands or not creator_id:
        return {"found": False}

    # Fetch creator rows
    qs = LivestreamMartCreatorDaily.objects.filter(
        brand__in=raw_brands,
        creator_id=creator_id,
        date__gte=start_date,
        date__lte=end_date,
    )
    if platform:
        qs = qs.filter(platform=platform)

    rows = list(
        qs.values(
            "date",
            "brand",
            "platform",
            "creator_type",
            "creator_id",
            "creator_name",
            "live_duration_min",
            "live_hours",
            "gmv",
            "gross_orders",
            "net_orders",
            "items_sold",
            "buyers",
            "viewers",
            "views",
            "avg_viewing_duration_sec",
            "comments",
            "shares",
            "likes",
            "new_followers",
            "ctr",
            "ctor",
        ).order_by("date")
    )

    if not rows:
        return {"found": False}

    # Also get portfolio creator diagnosis so drawer matches the table badge & mitigations
    portfolio_payload = get_creators_payload(
        user=user,
        start_date=start_date,
        end_date=end_date,
        selected_brands=None,
        selected_platforms=[platform] if platform else None,
    )
    matched_creator = next(
        (
            c
            for c in portfolio_payload.get("creators", [])
            if c["creator_id"] == creator_id
            and c["brand"] == canon_brand
            and (not platform or c["platform"] == platform)
        ),
        None,
    )

    total_acc = _MetricsAccumulator()
    daily_map: dict[date, _MetricsAccumulator] = defaultdict(_MetricsAccumulator)
    cname = rows[0].get("creator_name") or creator_id
    ctype = (rows[0].get("creator_type") or "official").strip().lower()
    plat = rows[0].get("platform") or platform

    for r in rows:
        total_acc.add(r)
        if r.get("date"):
            daily_map[r["date"]].add(r)

    summary = total_acc.to_metrics()
    daily_series: list[dict[str, Any]] = []
    active_days = 0
    cur_d = start_date
    while cur_d <= end_date:
        if cur_d in daily_map:
            dm = daily_map[cur_d].to_metrics()
            is_active = dm["live_hours"] > 0 or dm["gmv"] > 0
            if is_active:
                active_days += 1
        else:
            dm = _MetricsAccumulator().to_metrics()
            is_active = False
        daily_series.append(
            {
                "date": cur_d.isoformat(),
                "label": cur_d.strftime("%d %b"),
                "dow": DOW_LABELS[cur_d.weekday()],
                "active": is_active,
                "gmv": dm["gmv"],
                "live_hours": dm["live_hours"],
                "gmv_per_hour": dm["gmv_per_hour"],
                "gpm": dm["gpm"],
                "views": dm["views"],
                "avg_watch_sec": dm["avg_watch_sec"],
                "gross_orders": dm["gross_orders"],
                "net_orders": dm["net_orders"],
            }
        )
        cur_d += timedelta(days=1)

    return {
        "found": True,
        "creator": {
            "creator_id": creator_id,
            "creator_name": cname,
            "brand": canon_brand,
            "platform": plat,
            "creator_type": ctype,
            "active_days": active_days,
            "period_days": period_days,
            "consistency_pct": round((active_days / period_days * 100.0), 1),
            **summary,
            "diag_tag": matched_creator["diag_tag"] if matched_creator else "top_performer",
            "diag_label": matched_creator["diag_label"] if matched_creator else "Active",
            "diag_label_en": matched_creator.get("diag_label_en", matched_creator["diag_label"]) if matched_creator else "Active",
            "diag_label_id": matched_creator.get("diag_label_id", matched_creator["diag_label"]) if matched_creator else "Aktif",
            "diag_tone": matched_creator["diag_tone"] if matched_creator else "info",
            "diag_verdict": matched_creator["diag_verdict"] if matched_creator else "",
            "diag_verdict_id": matched_creator.get("diag_verdict_id", matched_creator["diag_verdict"]) if matched_creator else "",
            "diag_verdict_en": matched_creator.get("diag_verdict_en", matched_creator["diag_verdict"]) if matched_creator else "",
            "mitigations": matched_creator["mitigations"] if matched_creator else [],
            "mitigations_id": matched_creator.get("mitigations_id", matched_creator["mitigations"]) if matched_creator else [],
            "mitigations_en": matched_creator.get("mitigations_en", matched_creator["mitigations"]) if matched_creator else [],
        },
        "daily": daily_series,
    }
