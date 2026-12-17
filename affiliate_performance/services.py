from __future__ import annotations

import time
from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Any, Optional

from django.db import connection
from django.db.models import Max, Min
from django.utils import timezone

from dashboard.models import User, UserBrand
from double_date.services import standardize_brand_name
from .insight_engine import (
    REFUND_ALERT_PCT,
    NEW_BUYER_STRONG_PCT,
    ROI_HEALTHY,
    build_executive_verdicts,
    build_pareto_verdict,
    classify_brand_quadrants,
    classify_roi_verdict,
    diagnose_single_creator,
)
from .models import AffiliateCreatorDailyPerformance


_BRANDS_CACHE: dict[str, Any] = {"ts": 0.0, "brands": []}
_CACHE_TTL_SEC = 600

DOW_LABELS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

FOLLOWER_TIERS = [
    ("nano", "Nano (<10K)", "Nano (<10K)", 0, 9_999),
    ("micro", "Micro (10K–100K)", "Micro (10K–100K)", 10_000, 99_999),
    ("mid", "Mid (100K–500K)", "Mid (100K–500K)", 100_000, 499_999),
    ("macro", "Macro (500K–1M)", "Macro (500K–1M)", 500_000, 999_999),
    ("mega", "Mega (>1M)", "Mega (>1M)", 1_000_000, None),
]


def _get_all_affiliate_brands() -> list[str]:
    now = time.monotonic()
    if _BRANDS_CACHE["brands"] and (now - _BRANDS_CACHE["ts"]) < _CACHE_TTL_SEC:
        return _BRANDS_CACHE["brands"]

    brands = list(
        AffiliateCreatorDailyPerformance.objects.exclude(brand__isnull=True)
        .exclude(brand="")
        .order_by("brand")
        .values_list("brand", flat=True)
        .distinct()
    )
    _BRANDS_CACHE["brands"] = brands
    _BRANDS_CACHE["ts"] = now
    return brands


def get_user_affiliate_brands(user: User) -> list[str]:
    """Strictly resolves authorized affiliate DB brands using UserBrand."""
    if not user.is_authenticated:
        return []
    all_brands = _get_all_affiliate_brands()
    if user.is_superuser:
        return all_brands

    user_brands = list(
        UserBrand.objects.filter(user_id=user.id).values_list("brand__name", flat=True)
    )
    if not user_brands:
        return []

    return sorted(
        [
            b
            for b in all_brands
            if any(
                b.lower() == ub.lower()
                or b.lower().startswith(ub.lower())
                or ub.lower() in b.lower()
                or standardize_brand_name(ub).lower() == standardize_brand_name(b).lower()
                for ub in user_brands
            )
        ]
    )


def resolve_authorized_brands(
    user: User,
    selected_brands: Optional[list[str]] = None,
) -> list[str]:
    authorized = get_user_affiliate_brands(user)
    if not authorized:
        return []
    if not selected_brands:
        return authorized
    auth_map = {b.lower(): b for b in authorized}
    chosen: list[str] = []
    for raw in selected_brands:
        key = (raw or "").strip().lower()
        if key in auth_map and auth_map[key] not in chosen:
            chosen.append(auth_map[key])
    return chosen


def get_filter_metadata(user: User) -> dict[str, Any]:
    completed_yesterday = timezone.localdate() - timedelta(days=1)
    brands = get_user_affiliate_brands(user)
    if not brands:
        return {
            "brands": [],
            "platforms": ["Shopee", "TikTok"],
            "min_date": (completed_yesterday - timedelta(days=30)).isoformat(),
            "max_date": completed_yesterday.isoformat(),
            "default_start": completed_yesterday.replace(day=1).isoformat(),
            "default_end": completed_yesterday.isoformat(),
        }

    bounds = AffiliateCreatorDailyPerformance.objects.filter(brand__in=brands).aggregate(
        min_d=Min("report_date"), max_d=Max("report_date")
    )
    raw_max = bounds["max_d"]
    max_d = min(raw_max, completed_yesterday) if raw_max else completed_yesterday
    min_d = bounds["min_d"] or (max_d - timedelta(days=30))
    # Default to current month-to-date of latest available data (ensure at least 14 days if early in month)
    mtd_start = max_d.replace(day=1)
    if (max_d - mtd_start).days < 6:
        default_start = max(min_d, max_d - timedelta(days=29))
    else:
        default_start = max(min_d, mtd_start)

    platforms = list(
        AffiliateCreatorDailyPerformance.objects.filter(brand__in=brands)
        .exclude(platform__isnull=True)
        .exclude(platform="")
        .values_list("platform", flat=True)
        .distinct()
        .order_by("platform")
    )

    return {
        "brands": brands,
        "platforms": platforms or ["Shopee", "TikTok"],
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


def _pct_growth(curr: float, prev: float) -> Optional[float]:
    if prev is None or prev <= 0:
        return None
    return round(((curr - prev) / prev) * 100.0, 1)


def _tiktok_url(creator_key: str) -> str:
    handle = (creator_key or "").strip().lstrip("@")
    return f"https://www.tiktok.com/@{handle}" if handle else ""


class _AffiliateAcc:
    """Weighted accumulator for daily/brand/platform affiliate rows."""

    __slots__ = (
        "gmv",
        "commissions",
        "flat_fee",
        "orders",
        "items_sold",
        "total_buyers",
        # TikTok specifics
        "tt_gmv",
        "live_gmv",
        "video_gmv",
        "other_gmv",
        "livestreams",
        "videos",
        "products_sold",
        "product_showcase",
        "product_impressions",
        "est_impr_clicks",
        "ctr_impr_weight",
        "target_collab_gmv",
        "target_collab_commissions",
        "open_collab_gmv",
        "open_collab_commissions",
        "refunded_gmv",
        "items_refunded",
        # Shopee specifics
        "sh_gmv",
        "sh_orders",
        "sh_buyers",
        "clicks",
        "new_buyers",
        # Daily avg universe (fallback when distinct isn't queried per bucket)
        "daily_selling_sum",
        "daily_universe_sum",
        "days_seen",
    )

    def __init__(self) -> None:
        self.gmv = 0.0
        self.commissions = 0.0
        self.flat_fee = 0.0
        self.orders = 0
        self.items_sold = 0
        self.total_buyers = 0
        self.tt_gmv = 0.0
        self.live_gmv = 0.0
        self.video_gmv = 0.0
        self.other_gmv = 0.0
        self.livestreams = 0
        self.videos = 0
        self.products_sold = 0
        self.product_showcase = 0
        self.product_impressions = 0
        self.est_impr_clicks = 0.0
        self.ctr_impr_weight = 0.0
        self.target_collab_gmv = 0.0
        self.target_collab_commissions = 0.0
        self.open_collab_gmv = 0.0
        self.open_collab_commissions = 0.0
        self.refunded_gmv = 0.0
        self.items_refunded = 0
        self.sh_gmv = 0.0
        self.sh_orders = 0
        self.sh_buyers = 0
        self.clicks = 0
        self.new_buyers = 0
        self.daily_selling_sum = 0
        self.daily_universe_sum = 0
        self.days_seen = 0

    def add(self, r: dict[str, Any]) -> None:
        plat = (r.get("platform") or "").strip()
        gmv = float(r.get("affiliate_gmv") or 0.0)
        comm = float(r.get("affiliate_commissions") or 0.0)
        fee = float(r.get("est_flat_fee") or 0.0)
        orders = int(r.get("affiliate_orders") or 0)
        items = int(r.get("items_sold") or 0)
        buyers = int(r.get("total_buyers") or 0)

        self.gmv += gmv
        self.commissions += comm
        self.flat_fee += fee
        self.orders += orders
        self.items_sold += items
        self.total_buyers += buyers
        self.daily_selling_sum += int(r.get("affiliate_with_sale") or 0)
        self.daily_universe_sum += int(r.get("affiliate_universe") or 0)
        self.days_seen += 1

        if plat == "TikTok":
            self.tt_gmv += gmv
            self.live_gmv += float(r.get("affiliate_live_gmv") or 0.0)
            self.video_gmv += float(r.get("affiliate_video_gmv") or 0.0)
            self.other_gmv += float(r.get("affiliate_other_gmv") or 0.0)
            self.livestreams += int(r.get("affiliate_livestreams") or 0)
            self.videos += int(r.get("affiliate_videos") or 0)
            self.products_sold += int(r.get("affiliate_products_sold") or 0)
            self.product_showcase += int(r.get("affiliate_product_showcase") or 0)
            impr = int(r.get("product_impressions") or 0)
            self.product_impressions += impr
            ctr_val = r.get("ctr")
            if ctr_val is not None and impr > 0:
                self.est_impr_clicks += impr * float(ctr_val)
                self.ctr_impr_weight += impr
            self.target_collab_gmv += float(r.get("target_collab_gmv") or 0.0)
            self.target_collab_commissions += float(r.get("target_collab_commissions") or 0.0)
            self.open_collab_gmv += float(r.get("open_collab_gmv") or 0.0)
            self.open_collab_commissions += float(r.get("open_collab_commissions") or 0.0)
            self.refunded_gmv += float(r.get("refunded_gmv") or 0.0)
            self.items_refunded += int(r.get("items_refunded") or 0)
        elif plat == "Shopee":
            self.sh_gmv += gmv
            self.sh_orders += orders
            self.sh_buyers += buyers
            self.clicks += int(r.get("clicks") or 0)
            self.new_buyers += int(r.get("new_buyers") or 0)

    def to_metrics(self) -> dict[str, Any]:
        total_cost = self.commissions + self.flat_fee
        cps_pct = (self.commissions / self.gmv * 100.0) if self.gmv > 0 else 0.0
        roi = (self.gmv / total_cost) if total_cost > 0 else 0.0
        aov = (self.gmv / self.orders) if self.orders > 0 else 0.0
        upt = (self.items_sold / self.orders) if self.orders > 0 else 0.0
        orders_per_buyer = (self.orders / self.total_buyers) if self.total_buyers > 0 else 0.0
        ctr_pct = (self.est_impr_clicks / self.ctr_impr_weight * 100.0) if self.ctr_impr_weight > 0 else 0.0
        refund_rate_pct = (self.refunded_gmv / self.tt_gmv * 100.0) if self.tt_gmv > 0 else 0.0
        net_gmv = max(0.0, self.gmv - self.refunded_gmv)
        new_buyer_rate_pct = (self.new_buyers / self.sh_buyers * 100.0) if self.sh_buyers > 0 else 0.0
        click_cvr_pct = (self.sh_orders / self.clicks * 100.0) if self.clicks > 0 else 0.0
        rpc = (self.sh_gmv / self.clicks) if self.clicks > 0 else 0.0

        return {
            "gmv": round(self.gmv, 2),
            "net_gmv": round(net_gmv, 2),
            "commissions": round(self.commissions, 2),
            "flat_fee": round(self.flat_fee, 2),
            "cps_pct": round(cps_pct, 2),
            "roi": round(roi, 2),
            "orders": self.orders,
            "items_sold": self.items_sold,
            "total_buyers": self.total_buyers,
            "aov": round(aov, 2),
            "upt": round(upt, 2),
            "orders_per_buyer": round(orders_per_buyer, 2),
            # TikTok specifics
            "tt_gmv": round(self.tt_gmv, 2),
            "live_gmv": round(self.live_gmv, 2),
            "video_gmv": round(self.video_gmv, 2),
            "other_gmv": round(self.other_gmv, 2),
            "livestreams": self.livestreams,
            "videos": self.videos,
            "products_sold": self.products_sold,
            "product_showcase": self.product_showcase,
            "product_impressions": self.product_impressions,
            "ctr_pct": round(ctr_pct, 2),
            "target_collab_gmv": round(self.target_collab_gmv, 2),
            "target_collab_commissions": round(self.target_collab_commissions, 2),
            "open_collab_gmv": round(self.open_collab_gmv, 2),
            "open_collab_commissions": round(self.open_collab_commissions, 2),
            "refunded_gmv": round(self.refunded_gmv, 2),
            "items_refunded": self.items_refunded,
            "refund_rate_pct": round(refund_rate_pct, 2),
            # Shopee specifics
            "sh_gmv": round(self.sh_gmv, 2),
            "clicks": self.clicks,
            "new_buyers": self.new_buyers,
            "returning_buyers": max(0, self.sh_buyers - self.new_buyers),
            "new_buyer_rate_pct": round(new_buyer_rate_pct, 2),
            "click_to_order_cvr_pct": round(click_cvr_pct, 2),
            "revenue_per_click": round(rpc, 2),
            "avg_daily_selling": round(self.daily_selling_sum / self.days_seen, 1) if self.days_seen > 0 else 0.0,
        }


def _fetch_distinct_creator_counts(
    brands: list[str],
    start_date: date,
    end_date: date,
    selected_platforms: Optional[list[str]] = None,
) -> dict[str, Any]:
    """
    Uses covering index `idx_affiliate_creator_detail_performance_range_universe`
    to compute exact distinct universe & selling affiliates across a date range
    (avoids double-counting daily creator counts).
    """
    if not brands:
        return {
            "total_selling": 0,
            "total_universe": 0,
            "by_platform": {},
            "by_brand": {},
            "by_brand_platform": {},
        }

    plat_clause = ""
    params: list[Any] = [brands, start_date, end_date]
    if selected_platforms:
        plat_clause = "AND platform = ANY(%s)"
        params.append(selected_platforms)

    with connection.cursor() as cur:
        # 1. Per platform distinct selling + universe
        cur.execute(
            f"""
            SELECT
                platform,
                COUNT(DISTINCT creator_key) AS universe,
                COUNT(DISTINCT CASE WHEN affiliate_gmv > 0 THEN creator_key END) AS selling
            FROM affiliate_creator_detail_performance
            WHERE brand = ANY(%s)
              AND report_date BETWEEN %s AND %s
              {plat_clause}
            GROUP BY platform
            """,
            params,
        )
        by_platform: dict[str, dict[str, int]] = {}
        total_selling = 0
        total_universe = 0
        for plat, univ, sell in cur.fetchall():
            u = int(univ or 0)
            s = int(sell or 0)
            by_platform[plat] = {"universe": u, "selling": s}
            total_selling += s
            total_universe += u

        # 2. Per brand & platform distinct selling (fast: hits partial selling_gmv index!)
        cur.execute(
            f"""
            SELECT
                brand,
                platform,
                COUNT(DISTINCT creator_key) AS selling
            FROM affiliate_creator_detail_performance
            WHERE brand = ANY(%s)
              AND report_date BETWEEN %s AND %s
              AND affiliate_gmv > 0
              {plat_clause}
            GROUP BY brand, platform
            """,
            params,
        )
        by_brand: dict[str, int] = defaultdict(int)
        by_brand_platform: dict[tuple[str, str], int] = {}
        for br, pl, sell in cur.fetchall():
            s = int(sell or 0)
            by_brand[br] += s
            by_brand_platform[(br, pl)] = s

    return {
        "total_selling": total_selling,
        "total_universe": total_universe,
        "by_platform": by_platform,
        "by_brand": dict(by_brand),
        "by_brand_platform": by_brand_platform,
    }


def _daily_fields() -> tuple[str, ...]:
    return (
        "report_date",
        "brand",
        "platform",
        "affiliate_universe",
        "affiliate_with_sale",
        "affiliate_gmv",
        "affiliate_commissions",
        "affiliate_orders",
        "items_sold",
        "total_buyers",
        "affiliate_live_gmv",
        "affiliate_video_gmv",
        "affiliate_other_gmv",
        "affiliate_livestreams",
        "affiliate_videos",
        "affiliate_products_sold",
        "affiliate_product_showcase",
        "est_flat_fee",
        "product_impressions",
        "ctr",
        "target_collab_gmv",
        "target_collab_commissions",
        "open_collab_gmv",
        "open_collab_commissions",
        "refunded_gmv",
        "items_refunded",
        "clicks",
        "new_buyers",
    )


def get_summary_payload(
    user: User,
    start_date: date,
    end_date: date,
    selected_brands: Optional[list[str]] = None,
    selected_platforms: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Computes complete payload for Tab 1 (Summary — Executive, Channel Mechanics & Brand Allocation)."""
    brands = resolve_authorized_brands(user, selected_brands)
    period_days = max(1, (end_date - start_date).days + 1)
    prior_end = start_date - timedelta(days=1)
    prior_start = prior_end - timedelta(days=period_days - 1)

    if not brands:
        return _empty_summary_payload(start_date, end_date, prior_start, prior_end, period_days)

    qs = AffiliateCreatorDailyPerformance.objects.filter(
        brand__in=brands,
        report_date__gte=start_date,
        report_date__lte=end_date,
    )
    prior_qs = AffiliateCreatorDailyPerformance.objects.filter(
        brand__in=brands,
        report_date__gte=prior_start,
        report_date__lte=prior_end,
    )
    if selected_platforms:
        qs = qs.filter(platform__in=selected_platforms)
        prior_qs = prior_qs.filter(platform__in=selected_platforms)

    rows = list(qs.values(*_daily_fields()))
    prior_rows = list(prior_qs.values(*_daily_fields()))

    distinct_counts = _fetch_distinct_creator_counts(brands, start_date, end_date, selected_platforms)
    prior_distinct = _fetch_distinct_creator_counts(brands, prior_start, prior_end, selected_platforms)

    total_acc = _AffiliateAcc()
    plat_acc: dict[str, _AffiliateAcc] = defaultdict(_AffiliateAcc)
    brand_acc: dict[str, _AffiliateAcc] = defaultdict(_AffiliateAcc)
    brand_plat_acc: dict[str, dict[str, _AffiliateAcc]] = defaultdict(lambda: defaultdict(_AffiliateAcc))
    brand_platforms: dict[str, set[str]] = defaultdict(set)
    daily_acc: dict[date, _AffiliateAcc] = defaultdict(_AffiliateAcc)
    daily_plat_gmv: dict[date, dict[str, float]] = defaultdict(lambda: {"Shopee": 0.0, "TikTok": 0.0})

    for r in rows:
        d = r["report_date"]
        br = r["brand"]
        pl = (r.get("platform") or "").strip() or "Other"
        total_acc.add(r)
        plat_acc[pl].add(r)
        brand_acc[br].add(r)
        brand_plat_acc[pl][br].add(r)
        if float(r.get("affiliate_gmv") or 0) > 0:
            brand_platforms[br].add(pl)
        if d:
            daily_acc[d].add(r)
            if pl in ("Shopee", "TikTok"):
                daily_plat_gmv[d][pl] += float(r.get("affiliate_gmv") or 0.0)

    prior_acc = _AffiliateAcc()
    for r in prior_rows:
        prior_acc.add(r)

    curr = total_acc.to_metrics()
    prev = prior_acc.to_metrics()

    # Platform split
    platform_split: list[dict[str, Any]] = []
    for plat_name in ("TikTok", "Shopee"):
        if plat_name in plat_acc or (not selected_platforms or plat_name in selected_platforms):
            pm = plat_acc[plat_name].to_metrics() if plat_name in plat_acc else _AffiliateAcc().to_metrics()
            dc = distinct_counts["by_platform"].get(plat_name, {"universe": 0, "selling": 0})
            pm["platform"] = plat_name
            pm["gmv_share_pct"] = round((pm["gmv"] / curr["gmv"] * 100.0) if curr["gmv"] > 0 else 0.0, 1)
            pm["comm_share_pct"] = round((pm["commissions"] / curr["commissions"] * 100.0) if curr["commissions"] > 0 else 0.0, 1)
            pm["selling_affiliates"] = dc["selling"]
            pm["affiliate_universe"] = dc["universe"]
            pm["active_rate_pct"] = round((dc["selling"] / dc["universe"] * 100.0) if dc["universe"] > 0 else 0.0, 2)
            pm["gmv_per_affiliate"] = round((pm["gmv"] / dc["selling"]) if dc["selling"] > 0 else 0.0, 2)
            platform_split.append(pm)

    shopee_p = next((p for p in platform_split if p["platform"] == "Shopee"), None)
    tiktok_p = next((p for p in platform_split if p["platform"] == "TikTok"), None)
    shopee_share = shopee_p["gmv_share_pct"] if shopee_p else 0.0
    tiktok_share = tiktok_p["gmv_share_pct"] if tiktok_p else 0.0

    # TikTok Mechanics Card data
    tt_m = plat_acc["TikTok"].to_metrics() if "TikTok" in plat_acc else _AffiliateAcc().to_metrics()
    tt_dc = distinct_counts["by_platform"].get("TikTok", {"universe": 0, "selling": 0})
    tt_fmt_total = tt_m["live_gmv"] + tt_m["video_gmv"] + tt_m["other_gmv"]
    tt_collab_total = tt_m["open_collab_gmv"] + tt_m["target_collab_gmv"]
    tiktok_mechanics = {
        "has_data": tt_m["gmv"] > 0 or tt_m["product_impressions"] > 0,
        "gmv": tt_m["gmv"],
        "net_gmv": tt_m["net_gmv"],
        "commissions": tt_m["commissions"],
        "cps_pct": tt_m["cps_pct"],
        "roi": tt_m["roi"],
        "selling_affiliates": tt_dc["selling"],
        "affiliate_universe": tt_dc["universe"],
        "active_rate_pct": round((tt_dc["selling"] / tt_dc["universe"] * 100.0) if tt_dc["universe"] > 0 else 0.0, 2),
        # Format split
        "live_gmv": tt_m["live_gmv"],
        "video_gmv": tt_m["video_gmv"],
        "other_gmv": tt_m["other_gmv"],
        "live_share_pct": round((tt_m["live_gmv"] / tt_fmt_total * 100.0) if tt_fmt_total > 0 else 0.0, 1),
        "video_share_pct": round((tt_m["video_gmv"] / tt_fmt_total * 100.0) if tt_fmt_total > 0 else 0.0, 1),
        "other_share_pct": round((tt_m["other_gmv"] / tt_fmt_total * 100.0) if tt_fmt_total > 0 else 0.0, 1),
        "livestreams": tt_m["livestreams"],
        "videos": tt_m["videos"],
        "gmv_per_live": round((tt_m["live_gmv"] / tt_m["livestreams"]) if tt_m["livestreams"] > 0 else 0.0, 2),
        "gmv_per_video": round((tt_m["video_gmv"] / tt_m["videos"]) if tt_m["videos"] > 0 else 0.0, 2),
        # Collab split
        "open_gmv": tt_m["open_collab_gmv"],
        "open_commissions": tt_m["open_collab_commissions"],
        "open_share_pct": round((tt_m["open_collab_gmv"] / tt_collab_total * 100.0) if tt_collab_total > 0 else 0.0, 1),
        "open_cps_pct": round((tt_m["open_collab_commissions"] / tt_m["open_collab_gmv"] * 100.0) if tt_m["open_collab_gmv"] > 0 else 0.0, 2),
        "open_roi": round((tt_m["open_collab_gmv"] / tt_m["open_collab_commissions"]) if tt_m["open_collab_commissions"] > 0 else 0.0, 2),
        "target_gmv": tt_m["target_collab_gmv"],
        "target_commissions": tt_m["target_collab_commissions"],
        "target_share_pct": round((tt_m["target_collab_gmv"] / tt_collab_total * 100.0) if tt_collab_total > 0 else 0.0, 1),
        "target_cps_pct": round((tt_m["target_collab_commissions"] / tt_m["target_collab_gmv"] * 100.0) if tt_m["target_collab_gmv"] > 0 else 0.0, 2),
        "target_roi": round((tt_m["target_collab_gmv"] / tt_m["target_collab_commissions"]) if tt_m["target_collab_commissions"] > 0 else 0.0, 2),
        # Traffic & refund
        "product_impressions": tt_m["product_impressions"],
        "ctr_pct": tt_m["ctr_pct"],
        "products_sold": tt_m["products_sold"],
        "product_showcase": tt_m["product_showcase"],
        "refunded_gmv": tt_m["refunded_gmv"],
        "items_refunded": tt_m["items_refunded"],
        "refund_rate_pct": tt_m["refund_rate_pct"],
    }

    # Shopee Mechanics Card data
    sh_m = plat_acc["Shopee"].to_metrics() if "Shopee" in plat_acc else _AffiliateAcc().to_metrics()
    sh_dc = distinct_counts["by_platform"].get("Shopee", {"universe": 0, "selling": 0})
    shopee_mechanics = {
        "has_data": sh_m["gmv"] > 0 or sh_m["clicks"] > 0,
        "gmv": sh_m["gmv"],
        "commissions": sh_m["commissions"],
        "cps_pct": sh_m["cps_pct"],
        "roi": sh_m["roi"],
        "orders": sh_m["orders"],
        "items_sold": sh_m["items_sold"],
        "total_buyers": sh_m["total_buyers"],
        "aov": sh_m["aov"],
        "upt": sh_m["upt"],
        "orders_per_buyer": sh_m["orders_per_buyer"],
        "selling_affiliates": sh_dc["selling"],
        "clicks": sh_m["clicks"],
        "new_buyers": sh_m["new_buyers"],
        "returning_buyers": sh_m["returning_buyers"],
        "new_buyer_rate_pct": sh_m["new_buyer_rate_pct"],
        "click_to_order_cvr_pct": sh_m["click_to_order_cvr_pct"],
        "revenue_per_click": sh_m["revenue_per_click"],
    }

    total_selling = distinct_counts["total_selling"]
    prior_selling = prior_distinct["total_selling"]
    gmv_per_aff = round((curr["gmv"] / total_selling) if total_selling > 0 else 0.0, 2)
    prior_gmv_per_aff = round((prev["gmv"] / prior_selling) if prior_selling > 0 else 0.0, 2)

    kpi = {
        "total_gmv": curr["gmv"],
        "net_gmv": curr["net_gmv"],
        "prior_gmv": prev["gmv"],
        "gmv_growth_pct": _pct_growth(curr["gmv"], prev["gmv"]),
        "shopee_share_pct": shopee_share,
        "tiktok_share_pct": tiktok_share,
        "commissions": curr["commissions"],
        "prior_commissions": prev["commissions"],
        "commissions_growth_pct": _pct_growth(curr["commissions"], prev["commissions"]),
        "cps_pct": curr["cps_pct"],
        "prior_cps_pct": prev["cps_pct"],
        "roi": curr["roi"],
        "prior_roi": prev["roi"],
        "roi_growth_pct": _pct_growth(curr["roi"], prev["roi"]),
        "roi_verdict": classify_roi_verdict(curr["roi"]),
        "orders": curr["orders"],
        "prior_orders": prev["orders"],
        "orders_growth_pct": _pct_growth(curr["orders"], prev["orders"]),
        "items_sold": curr["items_sold"],
        "total_buyers": curr["total_buyers"],
        "aov": curr["aov"],
        "upt": curr["upt"],
        "selling_affiliates": total_selling,
        "prior_selling_affiliates": prior_selling,
        "selling_growth_pct": _pct_growth(total_selling, prior_selling),
        "gmv_per_affiliate": gmv_per_aff,
        "prior_gmv_per_affiliate": prior_gmv_per_aff,
        "tiktok_selling": tt_dc["selling"],
        "tiktok_universe": tt_dc["universe"],
        "shopee_selling": sh_dc["selling"],
        "refunded_gmv": tt_m["refunded_gmv"],
        "refund_rate_pct": tt_m["refund_rate_pct"],
        "new_buyers": sh_m["new_buyers"],
        "new_buyer_rate_pct": sh_m["new_buyer_rate_pct"],
    }

    # Continuous daily trend
    daily_trend: list[dict[str, Any]] = []
    cur_d = start_date
    while cur_d <= end_date:
        dm = daily_acc[cur_d].to_metrics() if cur_d in daily_acc else _AffiliateAcc().to_metrics()
        daily_trend.append(
            {
                "date": cur_d.isoformat(),
                "label": cur_d.strftime("%d %b"),
                "shopee_gmv": round(daily_plat_gmv[cur_d]["Shopee"], 2),
                "tiktok_gmv": round(daily_plat_gmv[cur_d]["TikTok"], 2),
                "total_gmv": dm["gmv"],
                "commissions": dm["commissions"],
                "roi": dm["roi"],
                "cps_pct": dm["cps_pct"],
                "orders": dm["orders"],
                "selling_affiliates": int(daily_acc[cur_d].daily_selling_sum) if cur_d in daily_acc else 0,
            }
        )
        cur_d += timedelta(days=1)

    # Brand rows + quadrant classification
    brand_rows: list[dict[str, Any]] = []
    for br, acc in brand_acc.items():
        bm = acc.to_metrics()
        sell_cnt = distinct_counts["by_brand"].get(br, 0)
        bm["brand"] = br
        bm["platforms"] = sorted(brand_platforms.get(br, set()))
        bm["selling_affiliates"] = sell_cnt
        bm["gmv_per_affiliate"] = round((bm["gmv"] / sell_cnt) if sell_cnt > 0 else 0.0, 2)
        bm["gmv_share_pct"] = round((bm["gmv"] / curr["gmv"] * 100.0) if curr["gmv"] > 0 else 0.0, 1)
        brand_rows.append(bm)

    brand_rows.sort(key=lambda x: x["gmv"], reverse=True)
    for idx, b in enumerate(brand_rows, start=1):
        b["rank"] = idx
    quadrant_meta = classify_brand_quadrants(brand_rows)

    verdicts = build_executive_verdicts(kpi, platform_split, tiktok_mechanics, shopee_mechanics, brand_rows)

    return {
        "meta": {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "prior_start_date": prior_start.isoformat(),
            "prior_end_date": prior_end.isoformat(),
            "period_days": period_days,
            "portfolio_brands_count": len(brands),
            "active_brands_count": len([b for b in brand_rows if b["gmv"] > 0]),
        },
        "kpi": kpi,
        "verdicts": verdicts,
        "daily_trend": daily_trend,
        "platform_split": platform_split,
        "tiktok_mechanics": tiktok_mechanics,
        "shopee_mechanics": shopee_mechanics,
        "quadrant": quadrant_meta,
        "brands": brand_rows,
    }


def _empty_summary_payload(
    start_date: date,
    end_date: date,
    prior_start: date,
    prior_end: date,
    period_days: int,
) -> dict[str, Any]:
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
            "total_gmv": 0.0,
            "net_gmv": 0.0,
            "prior_gmv": 0.0,
            "gmv_growth_pct": None,
            "shopee_share_pct": 0.0,
            "tiktok_share_pct": 0.0,
            "commissions": 0.0,
            "prior_commissions": 0.0,
            "commissions_growth_pct": None,
            "cps_pct": 0.0,
            "prior_cps_pct": 0.0,
            "roi": 0.0,
            "prior_roi": 0.0,
            "roi_growth_pct": None,
            "roi_verdict": classify_roi_verdict(0.0),
            "orders": 0,
            "prior_orders": 0,
            "orders_growth_pct": None,
            "items_sold": 0,
            "total_buyers": 0,
            "aov": 0.0,
            "upt": 0.0,
            "selling_affiliates": 0,
            "prior_selling_affiliates": 0,
            "selling_growth_pct": None,
            "gmv_per_affiliate": 0.0,
            "prior_gmv_per_affiliate": 0.0,
            "tiktok_selling": 0,
            "tiktok_universe": 0,
            "shopee_selling": 0,
            "refunded_gmv": 0.0,
            "refund_rate_pct": 0.0,
            "new_buyers": 0,
            "new_buyer_rate_pct": 0.0,
        },
        "verdicts": [],
        "daily_trend": [],
        "platform_split": [],
        "tiktok_mechanics": {"has_data": False},
        "shopee_mechanics": {"has_data": False},
        "quadrant": {"median_gmv": 0.0, "median_roi": 0.0, "counts": {}, "quadrant_notes": {}},
        "brands": [],
    }


def get_brand_breakdown_payload(
    user: User,
    start_date: date,
    end_date: date,
    selected_brands: Optional[list[str]] = None,
    selected_platforms: Optional[list[str]] = None,
    granularity: str = "all",
    platform_mode: str = "all_combined",
) -> dict[str, Any]:
    """Brand leaderboard breakdown by All/Monthly/Daily x Combined/Split/Shopee/TikTok."""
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

    brands = resolve_authorized_brands(user, selected_brands)
    if not brands:
        return {"granularity": gran, "platform_mode": pmode, "total_rows": 0, "rows": []}

    eff_platforms: Optional[list[str]] = list(selected_platforms) if selected_platforms else None
    if pmode in ("Shopee", "TikTok"):
        if eff_platforms:
            eff_platforms = [p for p in eff_platforms if p.lower() == pmode.lower()]
            if not eff_platforms:
                return {"granularity": gran, "platform_mode": pmode, "total_rows": 0, "rows": []}
        else:
            eff_platforms = [pmode]

    qs = AffiliateCreatorDailyPerformance.objects.filter(
        brand__in=brands,
        report_date__gte=start_date,
        report_date__lte=end_date,
    )
    if eff_platforms:
        qs = qs.filter(platform__in=eff_platforms)

    rows = list(qs.values(*_daily_fields()))
    if not rows:
        return {"granularity": gran, "platform_mode": pmode, "total_rows": 0, "rows": []}

    def _period_key_and_label(d: date) -> tuple[str, str]:
        if gran == "monthly":
            return d.strftime("%Y-%m"), d.strftime("%b %Y")
        if gran == "daily":
            return d.isoformat(), d.strftime("%d %b %Y")
        return "all", f"{start_date.strftime('%d %b %Y')} – {end_date.strftime('%d %b %Y')}"

    split_plat = pmode != "all_combined"
    distinct_counts = (
        _fetch_distinct_creator_counts(brands, start_date, end_date, eff_platforms)
        if gran == "all"
        else None
    )

    bucket_acc: dict[tuple[str, ...], _AffiliateAcc] = defaultdict(_AffiliateAcc)
    bucket_platforms: dict[tuple[str, ...], set[str]] = defaultdict(set)
    period_labels: dict[str, str] = {}
    period_total_gmv: dict[str, float] = defaultdict(float)

    for r in rows:
        d = r.get("report_date")
        if not d:
            continue
        pk, plbl = _period_key_and_label(d)
        period_labels[pk] = plbl
        br = r["brand"]
        pl = (r.get("platform") or "").strip() or "Other"
        bkey = (pk, br, pl) if split_plat else (pk, br)
        bucket_acc[bkey].add(r)
        if float(r.get("affiliate_gmv") or 0) > 0:
            bucket_platforms[bkey].add(pl)
        period_total_gmv[pk] += float(r.get("affiliate_gmv") or 0.0)

    out_rows: list[dict[str, Any]] = []
    for bkey, acc in bucket_acc.items():
        if split_plat:
            pk, br, pl = bkey
            plats = [pl]
            if gran == "all" and distinct_counts:
                sell_cnt = distinct_counts["by_brand_platform"].get((br, pl), 0)
            elif gran == "daily":
                sell_cnt = int(acc.daily_selling_sum)
            else:
                sell_cnt = int(round(acc.avg_daily_selling))
        else:
            pk, br = bkey
            plats = sorted(bucket_platforms.get(bkey, set()))
            if gran == "all" and distinct_counts:
                sell_cnt = distinct_counts["by_brand"].get(br, 0)
            elif gran == "daily":
                sell_cnt = int(acc.daily_selling_sum)
            else:
                sell_cnt = int(round(acc.avg_daily_selling))

        bm = acc.to_metrics()
        p_tot = period_total_gmv.get(pk, 0.0)
        bm["period"] = pk
        bm["period_label"] = period_labels.get(pk, pk)
        bm["brand"] = br
        bm["platforms"] = plats
        bm["platform_str"] = " / ".join(plats)
        bm["selling_affiliates"] = sell_cnt
        bm["gmv_per_affiliate"] = round((bm["gmv"] / sell_cnt) if sell_cnt > 0 else 0.0, 2)
        bm["gmv_share_pct"] = round((bm["gmv"] / p_tot * 100.0) if p_tot > 0 else 0.0, 1)
        out_rows.append(bm)

    out_rows.sort(key=lambda x: (x["period"], x["gmv"]), reverse=True)
    period_rank: dict[str, int] = defaultdict(int)
    for row in out_rows:
        period_rank[row["period"]] += 1
        row["rank"] = period_rank[row["period"]]
    if out_rows:
        classify_brand_quadrants(out_rows)

    return {
        "granularity": gran,
        "platform_mode": pmode,
        "total_rows": len(out_rows),
        "rows": out_rows,
    }


def get_creator_overview_payload(
    user: User,
    start_date: date,
    end_date: date,
    selected_brands: Optional[list[str]] = None,
    selected_platforms: Optional[list[str]] = None,
) -> dict[str, Any]:
    """
    Tab 2 Top-of-Page Analytics (DB-aggregated over `affiliate_creator_detail_performance`):
    - Portfolio health (universe, selling, consistent >=3d, cross-brand creators)
    - Pareto concentration risk (Top 3 / 10 / 20 GMV share)
    - TikTok Follower Tier Matrix (Nano / Micro / Mid / Macro / Mega)
    - Top 10 Selling Affiliates chart
    - Actionable Segment Counts (Power, Rising Gem, High Refund, New-Buyer Hunter, Cross-Brand, Zero-Sales High Reach)
    """
    brands = resolve_authorized_brands(user, selected_brands)
    period_days = max(1, (end_date - start_date).days + 1)

    if not brands:
        return {
            "meta": {"start_date": start_date.isoformat(), "end_date": end_date.isoformat(), "period_days": period_days},
            "portfolio": {},
            "pareto": build_pareto_verdict(0, 0, 0, 0),
            "follower_tiers": [],
            "top10": [],
            "segments": {},
        }

    plat_clause = ""
    base_params: list[Any] = [brands, start_date, end_date]
    if selected_platforms:
        plat_clause = "AND platform = ANY(%s)"
        base_params.append(selected_platforms)

    with connection.cursor() as cur:
        # 1. Selling creator rollup via partial index `selling_gmv` (fast!)
        # Note: For TikTok, affiliate_id & affiliate_name are NULL, so creator_key is the unified creator ID.
        cur.execute(
            f"""
            WITH creator_agg AS (
                SELECT
                    platform,
                    creator_key,
                    COALESCE(NULLIF(TRIM(MAX(affiliate_name)), ''), creator_key) AS display_name,
                    MAX(affiliate_id) AS affiliate_id,
                    COUNT(DISTINCT report_date) AS active_days,
                    COUNT(DISTINCT brand) AS brand_count,
                    MIN(brand) AS primary_brand,
                    COALESCE(MAX(affiliate_followers), 0) AS followers,
                    SUM(affiliate_gmv) AS gmv,
                    SUM(affiliate_commissions) AS commissions,
                    SUM(affiliate_orders) AS orders,
                    SUM(items_sold) AS items_sold,
                    SUM(total_buyers) AS buyers,
                    SUM(COALESCE(refunded_gmv, 0)) AS refunded_gmv,
                    SUM(COALESCE(new_buyers, 0)) AS new_buyers,
                    SUM(COALESCE(open_collab_gmv, 0)) AS open_gmv,
                    SUM(COALESCE(target_collab_gmv, 0)) AS target_gmv
                FROM affiliate_creator_detail_performance
                WHERE brand = ANY(%s)
                  AND report_date BETWEEN %s AND %s
                  AND affiliate_gmv > 0
                  {plat_clause}
                GROUP BY platform, creator_key
            ),
            ranked AS (
                SELECT
                    *,
                    ROW_NUMBER() OVER (ORDER BY gmv DESC) AS rn,
                    CASE WHEN commissions > 0 THEN gmv / commissions ELSE 0 END AS roi,
                    CASE WHEN gmv > 0 THEN (refunded_gmv / gmv) * 100.0 ELSE 0 END AS refund_pct,
                    CASE WHEN buyers > 0 THEN (new_buyers::numeric / buyers) * 100.0 ELSE 0 END AS new_buyer_pct
                FROM creator_agg
            ),
            stats AS (
                SELECT
                    COUNT(*) AS selling_count,
                    COALESCE(SUM(gmv), 0) AS total_gmv,
                    COALESCE(SUM(commissions), 0) AS total_comm,
                    COUNT(*) FILTER (WHERE active_days >= 3) AS consistent_count,
                    COUNT(*) FILTER (WHERE brand_count >= 2) AS cross_brand_count,
                    COALESCE(SUM(gmv) FILTER (WHERE rn <= 3), 0) AS top3_gmv,
                    COALESCE(SUM(gmv) FILTER (WHERE rn <= 10), 0) AS top10_gmv,
                    COALESCE(SUM(gmv) FILTER (WHERE rn <= 20), 0) AS top20_gmv,
                    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY gmv) AS med_gmv,
                    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY roi) AS med_roi
                FROM ranked
            )
            SELECT
                s.selling_count,
                s.total_gmv,
                s.total_comm,
                s.consistent_count,
                s.cross_brand_count,
                s.top3_gmv,
                s.top10_gmv,
                s.top20_gmv,
                s.med_gmv,
                s.med_roi,
                COUNT(*) FILTER (WHERE r.gmv >= s.med_gmv AND r.roi >= {ROI_HEALTHY}) AS seg_power,
                COUNT(*) FILTER (
                    WHERE r.gmv < s.med_gmv
                      AND r.roi >= GREATEST(s.med_roi, {ROI_HEALTHY})
                      AND (r.active_days <= GREATEST(2, %s) OR (r.platform = 'TikTok' AND r.open_gmv > r.target_gmv))
                ) AS seg_rising,
                COUNT(*) FILTER (WHERE r.platform = 'TikTok' AND r.orders >= 5 AND r.refund_pct >= {REFUND_ALERT_PCT}) AS seg_refund,
                COUNT(*) FILTER (WHERE r.platform = 'Shopee' AND r.orders >= 3 AND r.new_buyer_pct >= {NEW_BUYER_STRONG_PCT}) AS seg_new_buyer,
                COUNT(*) FILTER (WHERE r.gmv >= s.med_gmv AND r.roi > 0 AND r.roi < {ROI_HEALTHY}) AS seg_low_roi
            FROM ranked r
            CROSS JOIN stats s
            GROUP BY
                s.selling_count, s.total_gmv, s.total_comm, s.consistent_count, s.cross_brand_count,
                s.top3_gmv, s.top10_gmv, s.top20_gmv, s.med_gmv, s.med_roi
            """,
            base_params + [int(period_days * 0.4)],
        )
        stat_row = cur.fetchone()

        if not stat_row:
            selling_count = 0
            total_gmv = total_comm = top3_gmv = top10_gmv = top20_gmv = med_gmv = med_roi = 0.0
            consistent_count = cross_brand_count = 0
            seg_power = seg_rising = seg_refund = seg_new_buyer = seg_low_roi = 0
        else:
            (
                selling_count,
                total_gmv,
                total_comm,
                consistent_count,
                cross_brand_count,
                top3_gmv,
                top10_gmv,
                top20_gmv,
                med_gmv,
                med_roi,
                seg_power,
                seg_rising,
                seg_refund,
                seg_new_buyer,
                seg_low_roi,
            ) = [
                int(stat_row[0] or 0),
                float(stat_row[1] or 0),
                float(stat_row[2] or 0),
                int(stat_row[3] or 0),
                int(stat_row[4] or 0),
                float(stat_row[5] or 0),
                float(stat_row[6] or 0),
                float(stat_row[7] or 0),
                float(stat_row[8] or 0),
                float(stat_row[9] or 0),
                int(stat_row[10] or 0),
                int(stat_row[11] or 0),
                int(stat_row[12] or 0),
                int(stat_row[13] or 0),
                int(stat_row[14] or 0),
            ]

        # 2. Top 10 Selling Creators (fast via partial index)
        cur.execute(
            f"""
            SELECT
                platform,
                creator_key,
                COALESCE(NULLIF(TRIM(MAX(affiliate_name)), ''), creator_key) AS display_name,
                COUNT(DISTINCT report_date) AS active_days,
                COUNT(DISTINCT brand) AS brand_count,
                MIN(brand) AS primary_brand,
                COALESCE(MAX(affiliate_followers), 0) AS followers,
                SUM(affiliate_gmv) AS gmv,
                SUM(affiliate_commissions) AS commissions,
                SUM(affiliate_orders) AS orders
            FROM affiliate_creator_detail_performance
            WHERE brand = ANY(%s)
              AND report_date BETWEEN %s AND %s
              AND affiliate_gmv > 0
              {plat_clause}
            GROUP BY platform, creator_key
            ORDER BY gmv DESC
            LIMIT 10
            """,
            base_params,
        )
        top10 = []
        for row in cur.fetchall():
            pl, ckey, dname, adays, bcnt, pbrand, foll, gmv, comm, orders = row
            gmv_f = float(gmv or 0)
            comm_f = float(comm or 0)
            top10.append(
                {
                    "platform": pl,
                    "creator_key": ckey,
                    "display_name": dname or ckey,
                    "active_days": int(adays or 0),
                    "brand_count": int(bcnt or 0),
                    "primary_brand": pbrand or "",
                    "followers": int(foll or 0),
                    "gmv": round(gmv_f, 2),
                    "commissions": round(comm_f, 2),
                    "cps_pct": round((comm_f / gmv_f * 100.0) if gmv_f > 0 else 0.0, 2),
                    "roi": round((gmv_f / comm_f) if comm_f > 0 else 0.0, 2),
                    "orders": int(orders or 0),
                    "gmv_share_pct": round((gmv_f / total_gmv * 100.0) if total_gmv > 0 else 0.0, 1),
                }
            )

        # 3. TikTok Follower Tier Matrix (selling TikTok creators)
        follower_tiers: list[dict[str, Any]] = []
        include_tiktok = (not selected_platforms) or ("TikTok" in selected_platforms)
        if include_tiktok:
            cur.execute(
                """
                WITH tt_creators AS (
                    SELECT
                        creator_key,
                        COALESCE(MAX(affiliate_followers), 0) AS followers,
                        SUM(affiliate_gmv) AS gmv,
                        SUM(affiliate_commissions) AS commissions,
                        SUM(affiliate_orders) AS orders,
                        SUM(COALESCE(affiliate_live_gmv, 0)) AS live_gmv,
                        SUM(COALESCE(affiliate_video_gmv, 0)) AS video_gmv,
                        SUM(COALESCE(affiliate_other_gmv, 0)) AS other_gmv
                    FROM affiliate_creator_detail_performance
                    WHERE brand = ANY(%s)
                      AND report_date BETWEEN %s AND %s
                      AND platform = 'TikTok'
                      AND affiliate_gmv > 0
                    GROUP BY creator_key
                )
                SELECT
                    CASE
                        WHEN followers < 10000 THEN 'nano'
                        WHEN followers < 100000 THEN 'micro'
                        WHEN followers < 500000 THEN 'mid'
                        WHEN followers < 1000000 THEN 'macro'
                        ELSE 'mega'
                    END AS tier,
                    COUNT(*) AS creators,
                    SUM(gmv) AS gmv,
                    SUM(commissions) AS commissions,
                    SUM(orders) AS orders,
                    SUM(live_gmv) AS live_gmv,
                    SUM(video_gmv) AS video_gmv,
                    SUM(other_gmv) AS other_gmv
                FROM tt_creators
                GROUP BY 1
                """,
                [brands, start_date, end_date],
            )
            tier_map = {r[0]: r for r in cur.fetchall()}
            tt_tier_total_gmv = sum(float(r[2] or 0) for r in tier_map.values())
            for tkey, label_en, label_id, _, _ in FOLLOWER_TIERS:
                r = tier_map.get(tkey)
                if r:
                    cnt = int(r[1] or 0)
                    tgmv = float(r[2] or 0)
                    tcomm = float(r[3] or 0)
                    tord = int(r[4] or 0)
                    tlive, tvid, toth = float(r[5] or 0), float(r[6] or 0), float(r[7] or 0)
                    dom = "Video" if tvid >= tlive and tvid >= toth else ("Live" if tlive >= toth else "Showcase")
                    follower_tiers.append(
                        {
                            "tier": tkey,
                            "label_en": label_en,
                            "label_id": label_id,
                            "creators": cnt,
                            "gmv": round(tgmv, 2),
                            "gmv_share_pct": round((tgmv / tt_tier_total_gmv * 100.0) if tt_tier_total_gmv > 0 else 0.0, 1),
                            "avg_gmv_per_creator": round((tgmv / cnt) if cnt > 0 else 0.0, 2),
                            "commissions": round(tcomm, 2),
                            "cps_pct": round((tcomm / tgmv * 100.0) if tgmv > 0 else 0.0, 2),
                            "roi": round((tgmv / tcomm) if tcomm > 0 else 0.0, 2),
                            "orders": tord,
                            "dominant_format": dom,
                        }
                    )
                else:
                    follower_tiers.append(
                        {
                            "tier": tkey,
                            "label_en": label_en,
                            "label_id": label_id,
                            "creators": 0,
                            "gmv": 0.0,
                            "gmv_share_pct": 0.0,
                            "avg_gmv_per_creator": 0.0,
                            "commissions": 0.0,
                            "cps_pct": 0.0,
                            "roi": 0.0,
                            "orders": 0,
                            "dominant_format": "—",
                        }
                    )

        # 4. Total universe count (uses covering index range_universe)
        cur.execute(
            f"""
            SELECT COUNT(DISTINCT (platform, creator_key))
            FROM affiliate_creator_detail_performance
            WHERE brand = ANY(%s)
              AND report_date BETWEEN %s AND %s
              {plat_clause}
            """,
            base_params,
        )
        total_universe = int((cur.fetchone() or [0])[0] or 0)

    top3_share = round((top3_gmv / total_gmv * 100.0) if total_gmv > 0 else 0.0, 1)
    top10_share = round((top10_gmv / total_gmv * 100.0) if total_gmv > 0 else 0.0, 1)
    top20_share = round((top20_gmv / total_gmv * 100.0) if total_gmv > 0 else 0.0, 1)
    pareto_v = build_pareto_verdict(top3_share, top10_share, top20_share, selling_count)

    return {
        "meta": {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "period_days": period_days,
            "has_tiktok": include_tiktok,
        },
        "portfolio": {
            "total_universe": total_universe,
            "selling_creators": selling_count,
            "active_rate_pct": round((selling_count / total_universe * 100.0) if total_universe > 0 else 0.0, 2),
            "consistent_creators": consistent_count,
            "consistent_share_pct": round((consistent_count / selling_count * 100.0) if selling_count > 0 else 0.0, 1),
            "cross_brand_creators": cross_brand_count,
            "total_gmv": round(total_gmv, 2),
            "avg_gmv_per_seller": round((total_gmv / selling_count) if selling_count > 0 else 0.0, 2),
            "blended_roi": round((total_gmv / total_comm) if total_comm > 0 else 0.0, 2),
            "median_gmv": round(med_gmv, 2),
            "median_roi": round(med_roi, 2),
        },
        "pareto": {
            "top3_share_pct": top3_share,
            "top10_share_pct": top10_share,
            "top20_share_pct": top20_share,
            "long_tail_share_pct": round(max(0.0, 100.0 - top20_share), 1),
            "top3_names": [c["display_name"] for c in top10[:3]],
            **pareto_v,
        },
        "follower_tiers": follower_tiers,
        "top10": top10,
        "segments": {
            "all_selling": selling_count,
            "power_affiliate": seg_power,
            "rising_gem": seg_rising,
            "high_refund": seg_refund,
            "new_buyer_hunter": seg_new_buyer,
            "cross_brand": cross_brand_count,
            "low_roi": seg_low_roi,
        },
    }


CREATOR_SORT_SQL = {
    "gmv": "gmv DESC, orders DESC",
    "roi": "roi DESC, gmv DESC",
    "orders": "orders DESC, gmv DESC",
    "commissions": "commissions DESC, gmv DESC",
    "cps_pct": "cps_pct DESC, gmv DESC",
    "followers": "followers DESC, gmv DESC",
    "active_days": "active_days DESC, gmv DESC",
    "refund_rate_pct": "refund_pct DESC, gmv DESC",
    "new_buyers": "new_buyers DESC, gmv DESC",
    "impressions": "impressions DESC, followers DESC",
}


def get_creator_list_payload(
    user: User,
    start_date: date,
    end_date: date,
    selected_brands: Optional[list[str]] = None,
    selected_platforms: Optional[list[str]] = None,
    segment: str = "all_selling",
    tier: str = "all",
    collab: str = "all",
    fmt: str = "all",
    search: str = "",
    sort_by: str = "gmv",
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    """
    DB-paginated Creator Leaderboard on `affiliate_creator_detail_performance`.
    Defaults to `affiliate_gmv > 0` (hits partial index `selling_gmv`), and cleanly supports
    `zero_sales_reach` segment (TikTok creators with high impressions & GMV = 0).
    """
    brands = resolve_authorized_brands(user, selected_brands)
    period_days = max(1, (end_date - start_date).days + 1)
    page = max(1, int(page or 1))
    page_size = min(100, max(10, int(page_size or 20)))
    offset = (page - 1) * page_size
    seg = (segment or "all_selling").strip().lower()
    tier_norm = (tier or "all").strip().lower()
    collab_norm = (collab or "all").strip().lower()
    fmt_norm = (fmt or "all").strip().lower()
    search_clean = (search or "").strip()

    if not brands:
        return {
            "pagination": {"page": page, "page_size": page_size, "total_items": 0, "total_pages": 0},
            "items": [],
        }

    is_zero_reach = seg == "zero_sales_reach"

    where_parts = ["brand = ANY(%s)", "report_date BETWEEN %s AND %s"]
    params: list[Any] = [brands, start_date, end_date]

    if is_zero_reach:
        where_parts.append("platform = 'TikTok'")
        where_parts.append("product_impressions > 0")
    else:
        where_parts.append("affiliate_gmv > 0")
        if selected_platforms:
            where_parts.append("platform = ANY(%s)")
            params.append(selected_platforms)

    if search_clean:
        where_parts.append("(creator_key ILIKE %s OR COALESCE(affiliate_name, '') ILIKE %s OR COALESCE(affiliate_id, '') ILIKE %s)")
        like_pat = f"%{search_clean}%"
        params.extend([like_pat, like_pat, like_pat])

    where_sql = " AND ".join(where_parts)

    # Post-aggregation filters (HAVING / outer WHERE)
    outer_filters: list[str] = []
    outer_params: list[Any] = []

    if is_zero_reach:
        outer_filters.append("gmv = 0 AND impressions >= 100")
    elif seg == "power_affiliate":
        outer_filters.append(f"gmv >= s.med_gmv AND roi >= {ROI_HEALTHY}")
    elif seg == "rising_gem":
        outer_filters.append(
            f"gmv < s.med_gmv AND roi >= GREATEST(s.med_roi, {ROI_HEALTHY}) "
            f"AND (active_days <= GREATEST(2, %s) OR (platform = 'TikTok' AND open_gmv > target_gmv))"
        )
        outer_params.append(int(period_days * 0.4))
    elif seg == "high_refund":
        outer_filters.append(f"platform = 'TikTok' AND orders >= 5 AND refund_pct >= {REFUND_ALERT_PCT}")
    elif seg == "new_buyer_hunter":
        outer_filters.append(f"platform = 'Shopee' AND orders >= 3 AND new_buyer_pct >= {NEW_BUYER_STRONG_PCT}")
    elif seg == "cross_brand":
        outer_filters.append("brand_count >= 2")
    elif seg == "low_roi":
        outer_filters.append(f"gmv >= s.med_gmv AND roi > 0 AND roi < {ROI_HEALTHY}")

    # Follower tier filter (TikTok)
    if tier_norm == "nano":
        outer_filters.append("platform = 'TikTok' AND followers < 10000")
    elif tier_norm == "micro":
        outer_filters.append("platform = 'TikTok' AND followers >= 10000 AND followers < 100000")
    elif tier_norm == "mid":
        outer_filters.append("platform = 'TikTok' AND followers >= 100000 AND followers < 500000")
    elif tier_norm == "macro":
        outer_filters.append("platform = 'TikTok' AND followers >= 500000 AND followers < 1000000")
    elif tier_norm == "mega":
        outer_filters.append("platform = 'TikTok' AND followers >= 1000000")

    # Collab filter (TikTok)
    if collab_norm == "target":
        outer_filters.append("platform = 'TikTok' AND target_gmv > 0")
    elif collab_norm == "open":
        outer_filters.append("platform = 'TikTok' AND open_gmv > 0")

    # Content format filter (TikTok)
    if fmt_norm == "live":
        outer_filters.append("platform = 'TikTok' AND live_gmv >= video_gmv AND live_gmv >= other_gmv AND live_gmv > 0")
    elif fmt_norm == "video":
        outer_filters.append("platform = 'TikTok' AND video_gmv >= live_gmv AND video_gmv >= other_gmv AND video_gmv > 0")
    elif fmt_norm == "other":
        outer_filters.append("platform = 'TikTok' AND other_gmv > live_gmv AND other_gmv > video_gmv AND other_gmv > 0")

    outer_where_sql = ("WHERE " + " AND ".join(outer_filters)) if outer_filters else ""
    order_sql = CREATOR_SORT_SQL.get(
        "impressions" if is_zero_reach and sort_by == "gmv" else sort_by,
        "gmv DESC, orders DESC",
    )

    sql = f"""
        WITH base AS (
            SELECT
                platform,
                creator_key,
                COALESCE(NULLIF(TRIM(MAX(affiliate_name)), ''), creator_key) AS display_name,
                MAX(affiliate_id) AS affiliate_id,
                COUNT(DISTINCT report_date) AS active_days,
                COUNT(DISTINCT brand) AS brand_count,
                STRING_AGG(DISTINCT brand, ', ' ORDER BY brand) AS brands_csv,
                COALESCE(MAX(affiliate_followers), 0) AS followers,
                SUM(affiliate_gmv) AS gmv,
                SUM(affiliate_commissions) AS commissions,
                SUM(affiliate_orders) AS orders,
                SUM(items_sold) AS items_sold,
                SUM(total_buyers) AS buyers,
                SUM(COALESCE(affiliate_live_gmv, 0)) AS live_gmv,
                SUM(COALESCE(affiliate_video_gmv, 0)) AS video_gmv,
                SUM(COALESCE(affiliate_other_gmv, 0)) AS other_gmv,
                SUM(COALESCE(affiliate_livestreams, 0)) AS livestreams,
                SUM(COALESCE(affiliate_videos, 0)) AS videos,
                SUM(COALESCE(product_impressions, 0)) AS impressions,
                SUM(COALESCE(product_impressions, 0) * COALESCE(ctr, 0)) AS est_impr_clicks,
                SUM(COALESCE(open_collab_gmv, 0)) AS open_gmv,
                SUM(COALESCE(target_collab_gmv, 0)) AS target_gmv,
                SUM(COALESCE(refunded_gmv, 0)) AS refunded_gmv,
                SUM(COALESCE(clicks, 0)) AS clicks,
                SUM(COALESCE(new_buyers, 0)) AS new_buyers
            FROM affiliate_creator_detail_performance
            WHERE {where_sql}
            GROUP BY platform, creator_key
        ),
        enriched AS (
            SELECT
                *,
                CASE WHEN commissions > 0 THEN gmv / commissions ELSE 0 END AS roi,
                CASE WHEN gmv > 0 THEN (commissions / gmv) * 100.0 ELSE 0 END AS cps_pct,
                CASE WHEN gmv > 0 THEN (refunded_gmv / gmv) * 100.0 ELSE 0 END AS refund_pct,
                CASE WHEN buyers > 0 THEN (new_buyers::numeric / buyers) * 100.0 ELSE 0 END AS new_buyer_pct
            FROM base
        ),
        s AS (
            SELECT
                COALESCE(SUM(gmv), 0) AS slice_total_gmv,
                COALESCE(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY gmv), 0) AS med_gmv,
                COALESCE(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY roi), 0) AS med_roi
            FROM enriched
        ),
        filtered AS (
            SELECT e.*, s.slice_total_gmv, s.med_gmv, s.med_roi
            FROM enriched e
            CROSS JOIN s
            {outer_where_sql}
        )
        SELECT
            COUNT(*) OVER() AS total_filtered,
            platform, creator_key, display_name, affiliate_id,
            active_days, brand_count, brands_csv, followers,
            gmv, commissions, orders, items_sold, buyers,
            live_gmv, video_gmv, other_gmv, livestreams, videos,
            impressions, est_impr_clicks, open_gmv, target_gmv,
            refunded_gmv, clicks, new_buyers,
            roi, cps_pct, refund_pct, new_buyer_pct,
            slice_total_gmv, med_gmv, med_roi
        FROM filtered
        ORDER BY {order_sql}
        LIMIT %s OFFSET %s
    """

    with connection.cursor() as cur:
        cur.execute(sql, params + outer_params + [page_size, offset])
        fetched = cur.fetchall()

    total_items = int(fetched[0][0]) if fetched else 0
    total_pages = (total_items + page_size - 1) // page_size if total_items > 0 else 0

    items: list[dict[str, Any]] = []
    for idx, r in enumerate(fetched, start=offset + 1):
        (
            _,
            pl,
            ckey,
            dname,
            aid,
            adays,
            bcnt,
            bcsv,
            foll,
            gmv,
            comm,
            orders,
            items_sold,
            buyers,
            live_gmv,
            video_gmv,
            other_gmv,
            lives,
            vids,
            impr,
            est_ic,
            open_gmv,
            target_gmv,
            ref_gmv,
            clicks,
            new_b,
            roi,
            cps_pct,
            ref_pct,
            new_b_pct,
            slice_tot_gmv,
            med_gmv,
            med_roi,
        ) = r

        gmv_f = float(gmv or 0)
        comm_f = float(comm or 0)
        ord_i = int(orders or 0)
        impr_i = int(impr or 0)
        live_f, vid_f, oth_f = float(live_gmv or 0), float(video_gmv or 0), float(other_gmv or 0)
        fmt_tot = live_f + vid_f + oth_f
        open_f, targ_f = float(open_gmv or 0), float(target_gmv or 0)
        col_tot = open_f + targ_f
        foll_i = int(foll or 0)

        tier_label = "—"
        if pl == "TikTok":
            if foll_i < 10_000:
                tier_label = "Nano"
            elif foll_i < 100_000:
                tier_label = "Micro"
            elif foll_i < 500_000:
                tier_label = "Mid"
            elif foll_i < 1_000_000:
                tier_label = "Macro"
            else:
                tier_label = "Mega"

        item: dict[str, Any] = {
            "rank": idx,
            "platform": pl,
            "creator_key": ckey,
            "display_name": dname or ckey,
            "affiliate_id": aid or ckey,
            "profile_url": _tiktok_url(ckey) if pl == "TikTok" else "",
            "active_days": int(adays or 0),
            "consistency_pct": round((int(adays or 0) / period_days * 100.0), 1),
            "brand_count": int(bcnt or 0),
            "brands_csv": bcsv or "",
            "followers": foll_i,
            "follower_tier": tier_label,
            "gmv": round(gmv_f, 2),
            "gmv_share_pct": round((gmv_f / float(slice_tot_gmv) * 100.0) if float(slice_tot_gmv or 0) > 0 else 0.0, 2),
            "commissions": round(comm_f, 2),
            "cps_pct": round(float(cps_pct or 0), 2),
            "roi": round(float(roi or 0), 2),
            "orders": ord_i,
            "items_sold": int(items_sold or 0),
            "buyers": int(buyers or 0),
            "aov": round((gmv_f / ord_i) if ord_i > 0 else 0.0, 2),
            "live_gmv": round(live_f, 2),
            "video_gmv": round(vid_f, 2),
            "other_gmv": round(oth_f, 2),
            "live_share_pct": round((live_f / fmt_tot * 100.0) if fmt_tot > 0 else 0.0, 1),
            "video_share_pct": round((vid_f / fmt_tot * 100.0) if fmt_tot > 0 else 0.0, 1),
            "other_share_pct": round((oth_f / fmt_tot * 100.0) if fmt_tot > 0 else 0.0, 1),
            "livestreams": int(lives or 0),
            "videos": int(vids or 0),
            "product_impressions": impr_i,
            "ctr_pct": round((float(est_ic or 0) / impr_i * 100.0) if impr_i > 0 else 0.0, 2),
            "open_collab_gmv": round(open_f, 2),
            "target_collab_gmv": round(targ_f, 2),
            "open_share_pct": round((open_f / col_tot * 100.0) if col_tot > 0 else 0.0, 1),
            "target_share_pct": round((targ_f / col_tot * 100.0) if col_tot > 0 else 0.0, 1),
            "refunded_gmv": round(float(ref_gmv or 0), 2),
            "refund_rate_pct": round(float(ref_pct or 0), 1),
            "clicks": int(clicks or 0),
            "new_buyers": int(new_b or 0),
            "new_buyer_rate_pct": round(float(new_b_pct or 0), 1),
        }
        diag = diagnose_single_creator(item, float(med_gmv or 0), float(med_roi or 0), period_days)
        item.update(diag)
        items.append(item)

    return {
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total_items": total_items,
            "total_pages": total_pages,
        },
        "items": items,
    }


def get_creator_deep_dive(
    user: User,
    creator_key: str,
    platform: str,
    start_date: date,
    end_date: date,
    selected_brands: Optional[list[str]] = None,
) -> dict[str, Any]:
    """
    Fast Creator Deep-Dive Drawer powered by `idx_affiliate_creator_detail_performance_creator (platform, creator_key)`.
    Returns daily GMV/orders series, per-brand breakdown, channel specifics, and bilingual 3-point playbook.
    """
    brands = resolve_authorized_brands(user, selected_brands)
    period_days = max(1, (end_date - start_date).days + 1)
    ckey = (creator_key or "").strip()
    plat = (platform or "").strip()

    if not brands or not ckey or not plat:
        return {"found": False}

    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT
                report_date,
                brand,
                affiliate_id,
                affiliate_name,
                affiliate_gmv,
                affiliate_commissions,
                affiliate_orders,
                items_sold,
                total_buyers,
                COALESCE(affiliate_live_gmv, 0),
                COALESCE(affiliate_video_gmv, 0),
                COALESCE(affiliate_other_gmv, 0),
                COALESCE(affiliate_livestreams, 0),
                COALESCE(affiliate_videos, 0),
                COALESCE(product_impressions, 0),
                COALESCE(ctr, 0),
                COALESCE(open_collab_gmv, 0),
                COALESCE(open_collab_commissions, 0),
                COALESCE(target_collab_gmv, 0),
                COALESCE(target_collab_commissions, 0),
                COALESCE(refunded_gmv, 0),
                COALESCE(items_refunded, 0),
                COALESCE(affiliate_followers, 0),
                COALESCE(clicks, 0),
                COALESCE(new_buyers, 0)
            FROM affiliate_creator_detail_performance
            WHERE platform = %s
              AND creator_key = %s
              AND brand = ANY(%s)
              AND report_date BETWEEN %s AND %s
            ORDER BY report_date ASC
            """,
            [plat, ckey, brands, start_date, end_date],
        )
        rows = cur.fetchall()

    if not rows:
        return {"found": False}

    display_name = ckey
    aff_id = ckey
    followers = 0
    active_dates: set[date] = set()

    tot = {
        "gmv": 0.0,
        "commissions": 0.0,
        "orders": 0,
        "items_sold": 0,
        "buyers": 0,
        "live_gmv": 0.0,
        "video_gmv": 0.0,
        "other_gmv": 0.0,
        "livestreams": 0,
        "videos": 0,
        "impressions": 0,
        "est_ic": 0.0,
        "open_gmv": 0.0,
        "open_comm": 0.0,
        "target_gmv": 0.0,
        "target_comm": 0.0,
        "refunded_gmv": 0.0,
        "items_refunded": 0,
        "clicks": 0,
        "new_buyers": 0,
    }
    daily_map: dict[date, dict[str, float]] = defaultdict(lambda: {"gmv": 0.0, "orders": 0, "commissions": 0.0})
    brand_map: dict[str, dict[str, float]] = defaultdict(lambda: {"gmv": 0.0, "commissions": 0.0, "orders": 0, "active_days": set()})

    for r in rows:
        (
            d, br, aid, aname, gmv, comm, orders, items, buyers,
            lgmv, vgmv, ogmv, lives, vids, impr, ctr,
            ocgmv, occomm, tcgmv, tccomm, ref_gmv, ref_items, foll, clicks, new_b
        ) = r
        if aname and str(aname).strip():
            display_name = str(aname).strip()
        if aid and str(aid).strip():
            aff_id = str(aid).strip()
        followers = max(followers, int(foll or 0))

        gmv_f = float(gmv or 0)
        comm_f = float(comm or 0)
        ord_i = int(orders or 0)

        tot["gmv"] += gmv_f
        tot["commissions"] += comm_f
        tot["orders"] += ord_i
        tot["items_sold"] += int(items or 0)
        tot["buyers"] += int(buyers or 0)
        tot["live_gmv"] += float(lgmv or 0)
        tot["video_gmv"] += float(vgmv or 0)
        tot["other_gmv"] += float(ogmv or 0)
        tot["livestreams"] += int(lives or 0)
        tot["videos"] += int(vids or 0)
        impr_i = int(impr or 0)
        tot["impressions"] += impr_i
        tot["est_ic"] += impr_i * float(ctr or 0)
        tot["open_gmv"] += float(ocgmv or 0)
        tot["open_comm"] += float(occomm or 0)
        tot["target_gmv"] += float(tcgmv or 0)
        tot["target_comm"] += float(tccomm or 0)
        tot["refunded_gmv"] += float(ref_gmv or 0)
        tot["items_refunded"] += int(ref_items or 0)
        tot["clicks"] += int(clicks or 0)
        tot["new_buyers"] += int(new_b or 0)

        if gmv_f > 0 and d:
            active_dates.add(d)
            brand_map[br]["active_days"].add(d)

        if d:
            daily_map[d]["gmv"] += gmv_f
            daily_map[d]["orders"] += ord_i
            daily_map[d]["commissions"] += comm_f

        brand_map[br]["gmv"] += gmv_f
        brand_map[br]["commissions"] += comm_f
        brand_map[br]["orders"] += ord_i

    cps_pct = (tot["commissions"] / tot["gmv"] * 100.0) if tot["gmv"] > 0 else 0.0
    roi = (tot["gmv"] / tot["commissions"]) if tot["commissions"] > 0 else 0.0
    aov = (tot["gmv"] / tot["orders"]) if tot["orders"] > 0 else 0.0
    refund_pct = (tot["refunded_gmv"] / tot["gmv"] * 100.0) if tot["gmv"] > 0 else 0.0
    new_b_pct = (tot["new_buyers"] / tot["buyers"] * 100.0) if tot["buyers"] > 0 else 0.0
    ctr_pct = (tot["est_ic"] / tot["impressions"] * 100.0) if tot["impressions"] > 0 else 0.0
    click_cvr_pct = (tot["orders"] / tot["clicks"] * 100.0) if tot["clicks"] > 0 else 0.0

    fmt_tot = tot["live_gmv"] + tot["video_gmv"] + tot["other_gmv"]
    col_tot = tot["open_gmv"] + tot["target_gmv"]

    # Build continuous daily series
    daily_series: list[dict[str, Any]] = []
    cur_d = start_date
    while cur_d <= end_date:
        dm = daily_map.get(cur_d, {"gmv": 0.0, "orders": 0, "commissions": 0.0})
        daily_series.append(
            {
                "date": cur_d.isoformat(),
                "label": cur_d.strftime("%d %b"),
                "dow": DOW_LABELS[cur_d.weekday()],
                "active": dm["gmv"] > 0,
                "gmv": round(dm["gmv"], 2),
                "orders": int(dm["orders"]),
                "commissions": round(dm["commissions"], 2),
            }
        )
        cur_d += timedelta(days=1)

    brand_breakdown: list[dict[str, Any]] = []
    for br, bv in brand_map.items():
        bg = bv["gmv"]
        bc = bv["commissions"]
        brand_breakdown.append(
            {
                "brand": br,
                "gmv": round(bg, 2),
                "gmv_share_pct": round((bg / tot["gmv"] * 100.0) if tot["gmv"] > 0 else 0.0, 1),
                "commissions": round(bc, 2),
                "cps_pct": round((bc / bg * 100.0) if bg > 0 else 0.0, 2),
                "roi": round((bg / bc) if bc > 0 else 0.0, 2),
                "orders": int(bv["orders"]),
                "active_days": len(bv["active_days"]),
            }
        )
    brand_breakdown.sort(key=lambda x: x["gmv"], reverse=True)

    creator_summary = {
        "platform": plat,
        "creator_key": ckey,
        "display_name": display_name,
        "affiliate_id": aff_id,
        "profile_url": _tiktok_url(ckey) if plat == "TikTok" else "",
        "followers": followers,
        "active_days": len(active_dates),
        "period_days": period_days,
        "consistency_pct": round((len(active_dates) / period_days * 100.0), 1),
        "brand_count": len([b for b in brand_breakdown if b["gmv"] > 0]) or len(brand_breakdown),
        "gmv": round(tot["gmv"], 2),
        "commissions": round(tot["commissions"], 2),
        "cps_pct": round(cps_pct, 2),
        "roi": round(roi, 2),
        "orders": tot["orders"],
        "items_sold": tot["items_sold"],
        "buyers": tot["buyers"],
        "aov": round(aov, 2),
        "live_gmv": round(tot["live_gmv"], 2),
        "video_gmv": round(tot["video_gmv"], 2),
        "other_gmv": round(tot["other_gmv"], 2),
        "live_share_pct": round((tot["live_gmv"] / fmt_tot * 100.0) if fmt_tot > 0 else 0.0, 1),
        "video_share_pct": round((tot["video_gmv"] / fmt_tot * 100.0) if fmt_tot > 0 else 0.0, 1),
        "other_share_pct": round((tot["other_gmv"] / fmt_tot * 100.0) if fmt_tot > 0 else 0.0, 1),
        "livestreams": tot["livestreams"],
        "videos": tot["videos"],
        "product_impressions": tot["impressions"],
        "ctr_pct": round(ctr_pct, 2),
        "open_collab_gmv": round(tot["open_gmv"], 2),
        "target_collab_gmv": round(tot["target_gmv"], 2),
        "open_share_pct": round((tot["open_gmv"] / col_tot * 100.0) if col_tot > 0 else 0.0, 1),
        "target_share_pct": round((tot["target_gmv"] / col_tot * 100.0) if col_tot > 0 else 0.0, 1),
        "open_roi": round((tot["open_gmv"] / tot["open_comm"]) if tot["open_comm"] > 0 else 0.0, 2),
        "target_roi": round((tot["target_gmv"] / tot["target_comm"]) if tot["target_comm"] > 0 else 0.0, 2),
        "refunded_gmv": round(tot["refunded_gmv"], 2),
        "items_refunded": tot["items_refunded"],
        "refund_rate_pct": round(refund_pct, 1),
        "clicks": tot["clicks"],
        "new_buyers": tot["new_buyers"],
        "new_buyer_rate_pct": round(new_b_pct, 1),
        "click_to_order_cvr_pct": round(click_cvr_pct, 2),
    }

    # Diagnose against sensible portfolio baseline
    diag = diagnose_single_creator(creator_summary, 5_000_000.0, ROI_HEALTHY, period_days)
    creator_summary.update(diag)

    return {
        "found": True,
        "creator": creator_summary,
        "daily": daily_series,
        "brands": brand_breakdown,
    }
