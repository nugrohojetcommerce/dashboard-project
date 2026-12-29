from __future__ import annotations

import calendar
import statistics
from collections import defaultdict
from datetime import date
from typing import Any

from dateutil.relativedelta import relativedelta
from django.db.models import Case, CharField, Max, Q, Sum, Value, When
from django.db.models.functions import TruncMonth

from dashboard.models import User
from .analytics_services import (
    get_analytics_comparison_dates,
    get_analytics_filter_options,
    parse_date,
)
from .models import GeoMartSkuDaily, GeoMartSummary
from .payment_delivery_services import (
    JAVA_PROVINCES,
    PROVINCE_SHORT_LABEL,
    PROVINCE_TO_GEOJSON,
    _fmt_rp,
)
from .services import apply_brand_access_filter, calc_growth, get_filter_options, resolve_summary_date_window


# Official 4-digit BPS/Permendagri district codes for Greater Jakarta (Jabodetabek)
JABODETABEK_CODES: set[str] = {
    "3101", "3171", "3172", "3173", "3174", "3175",  # DKI Jakarta
    "3201", "3271",                                   # Kab. & Kota Bogor
    "3276",                                           # Kota Depok
    "3603", "3671", "3674",                           # Kab. Tangerang, Kota Tangerang, Kota Tangsel
    "3216", "3275",                                   # Kab. & Kota Bekasi
}

TOTAL_INDONESIA_DISTRICTS = 514


def _classify_tier(district_code: str, province: str) -> str:
    if district_code in JABODETABEK_CODES:
        return "Jabodetabek"
    if province in JAVA_PROVINCES:
        return "Java (Non-Jabo)"
    return "Ex-Java"


def _apply_geo_filters(
    qs,
    user: User,
    selected_brand_group: list[str] | None,
    selected_brand: list[str] | None,
    selected_platform: list[str] | None,
    dimension: str,
):
    qs = apply_brand_access_filter(qs, user)
    if dimension == "brand_group":
        if selected_brand_group and "All" not in selected_brand_group:
            qs = qs.filter(brand_group__in=selected_brand_group)
    else:
        if selected_brand and "All" not in selected_brand:
            qs = qs.filter(brand__in=selected_brand)
    if selected_platform and "All" not in selected_platform:
        qs = qs.filter(platform__in=selected_platform)
    return qs


def _calc_geo_row_metrics(row: dict[str, Any]) -> dict[str, float]:
    nmv = float(row.get("nmv") or 0.0)
    gmv = float(row.get("gmv") or 0.0)
    no = int(row.get("net_orders") or 0)
    go = int(row.get("gross_orders") or 0)
    nq = float(row.get("net_quantity") or 0.0)
    buyers = int(row.get("unique_buyers") or 0)
    pd = float(row.get("platform_discount") or 0.0)
    sd = float(row.get("seller_discount") or 0.0)
    pv = float(row.get("platform_voucher") or 0.0)
    sv = float(row.get("seller_voucher") or 0.0)

    plat_rebate = pd + pv
    seller_rebate = sd + sv
    rebate_total = plat_rebate + seller_rebate

    aov = (nmv / no) if no > 0 else 0.0
    cancel_rate_pct = ((gmv - nmv) / gmv * 100.0) if gmv > 0 else 0.0
    if cancel_rate_pct < 0:
        cancel_rate_pct = 0.0
    order_cancel_pct = ((go - no) / go * 100.0) if go > 0 else 0.0
    if order_cancel_pct < 0:
        order_cancel_pct = 0.0
    rebate_pct = (rebate_total / nmv * 100.0) if nmv > 0 else 0.0
    plat_rebate_pct = (plat_rebate / nmv * 100.0) if nmv > 0 else 0.0
    seller_rebate_pct = (seller_rebate / nmv * 100.0) if nmv > 0 else 0.0
    orders_per_buyer = (no / buyers) if buyers > 0 else 0.0

    return {
        "nmv": round(nmv, 2),
        "gmv": round(gmv, 2),
        "net_orders": no,
        "gross_orders": go,
        "net_quantity": round(nq, 2),
        "unique_buyers": buyers,
        "aov": round(aov, 2),
        "cancel_rate_pct": round(cancel_rate_pct, 2),
        "order_cancel_pct": round(order_cancel_pct, 2),
        "rebate_total": round(rebate_total, 2),
        "rebate_pct": round(rebate_pct, 2),
        "plat_rebate_pct": round(plat_rebate_pct, 2),
        "seller_rebate_pct": round(seller_rebate_pct, 2),
        "orders_per_buyer": round(orders_per_buyer, 2),
    }


def _agg_districts(qs):
    return list(
        qs.exclude(district_code__isnull=True)
        .exclude(district_code="")
        .values("district_code", "district_clean", "province")
        .annotate(
            nmv=Sum("total_nmv"),
            gmv=Sum("total_gmv"),
            net_orders=Sum("net_orders"),
            gross_orders=Sum("gross_orders"),
            net_quantity=Sum("net_quantity"),
            unique_buyers=Sum("unique_buyers"),
            platform_discount=Sum("platform_discount"),
            seller_discount=Sum("seller_discount"),
            platform_voucher=Sum("total_platform_voucher"),
            seller_voucher=Sum("total_seller_voucher"),
        )
    )


def _merge_district_rows(raw_rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Collapse rows by district_code (safeguards if a district spans minor province name diffs)."""
    merged: dict[str, dict[str, Any]] = {}
    for r in raw_rows:
        code = (r.get("district_code") or "").strip()
        if not code:
            continue
        if code not in merged:
            merged[code] = {
                "district_code": code,
                "district_clean": (r.get("district_clean") or code).strip(),
                "province": (r.get("province") or "Other").strip(),
                "nmv": 0.0,
                "gmv": 0.0,
                "net_orders": 0,
                "gross_orders": 0,
                "net_quantity": 0.0,
                "unique_buyers": 0,
                "platform_discount": 0.0,
                "seller_discount": 0.0,
                "platform_voucher": 0.0,
                "seller_voucher": 0.0,
            }
        slot = merged[code]
        slot["nmv"] += float(r.get("nmv") or 0.0)
        slot["gmv"] += float(r.get("gmv") or 0.0)
        slot["net_orders"] += int(r.get("net_orders") or 0)
        slot["gross_orders"] += int(r.get("gross_orders") or 0)
        slot["net_quantity"] += float(r.get("net_quantity") or 0.0)
        slot["unique_buyers"] += int(r.get("unique_buyers") or 0)
        slot["platform_discount"] += float(r.get("platform_discount") or 0.0)
        slot["seller_discount"] += float(r.get("seller_discount") or 0.0)
        slot["platform_voucher"] += float(r.get("platform_voucher") or 0.0)
        slot["seller_voucher"] += float(r.get("seller_voucher") or 0.0)
    return merged


def _build_tier_split(districts: list[dict[str, Any]], total_nmv: float) -> list[dict[str, Any]]:
    buckets: dict[str, dict[str, float]] = {
        "Jabodetabek": defaultdict(float),
        "Java (Non-Jabo)": defaultdict(float),
        "Ex-Java": defaultdict(float),
    }
    for d in districts:
        b = buckets[d["tier"]]
        b["nmv"] += d["nmv"]
        b["prev_nmv"] += d["prev_nmv"]
        b["gmv"] += d["gmv"]
        b["net_orders"] += d["net_orders"]
        b["unique_buyers"] += d["unique_buyers"]
        b["rebate_total"] += d["rebate_total"]
        b["count"] += 1 if d["nmv"] > 0 else 0

    out = []
    for tier_name in ("Jabodetabek", "Java (Non-Jabo)", "Ex-Java"):
        b = buckets[tier_name]
        nmv = b["nmv"]
        gmv = b["gmv"]
        prev_nmv = b["prev_nmv"]
        no = int(b["net_orders"])
        ub = int(b["unique_buyers"])
        cancel_pct = max(0.0, (gmv - nmv) / gmv * 100.0) if gmv > 0 else 0.0
        rebate_pct = (b["rebate_total"] / nmv * 100.0) if nmv > 0 else 0.0
        out.append(
            {
                "tier": tier_name,
                "districts": int(b["count"]),
                "nmv": round(nmv, 2),
                "prev_nmv": round(prev_nmv, 2),
                "share_pct": round((nmv / total_nmv * 100.0) if total_nmv > 0 else 0.0, 1),
                "nmv_growth": round(calc_growth(nmv, prev_nmv), 1) if prev_nmv > 0 else None,
                "net_orders": no,
                "cancel_rate_pct": round(cancel_pct, 1),
                "rebate_pct": round(rebate_pct, 1),
                "orders_per_buyer": round((no / ub) if ub > 0 else 0.0, 2),
            }
        )
    return out


# =============================================================================
# 1. SALES SUMMARY — LIGHTWEIGHT MTD DISTRICT PULSE STRIP
# =============================================================================
def get_summary_geo_pulse_data(
    user: User,
    as_of_date_str: str | None = None,
    selected_brand_group: list[str] | None = None,
    selected_brand: list[str] | None = None,
    selected_platform: list[str] | None = None,
    dimension: str = "brand",
    start_date_str: str | None = None,
    end_date_str: str | None = None,
    preset: str | None = None,
) -> dict[str, Any]:
    opts = get_filter_options(user)
    fallback_dt = parse_date(opts.get("latest_date"), date.today())

    base_qs = _apply_geo_filters(
        GeoMartSummary.objects.all(),
        user,
        selected_brand_group,
        selected_brand,
        selected_platform,
        dimension,
    )

    # Clamp default latest date to latest available date in geo_mart_summary if ahead
    latest_geo = base_qs.aggregate(mx=Max("date")).get("mx")
    if not latest_geo:
        return {"has_data": False}
    effective_latest = min(fallback_dt, latest_geo)

    win = resolve_summary_date_window(
        latest_date=effective_latest,
        start_date_str=start_date_str,
        end_date_str=end_date_str,
        as_of_date_str=as_of_date_str,
        preset=preset,
    )
    mtd_start = win["start_d"]
    target_date = win["end_d"]
    if target_date > latest_geo and not start_date_str:
        win = resolve_summary_date_window(
            latest_date=latest_geo,
            as_of_date_str=latest_geo.isoformat(),
            preset=preset,
        )
        mtd_start = win["start_d"]
        target_date = win["end_d"]

    prev_m1_start = win["prev_start_d"]
    prev_m1_end = win["prev_end_d"]

    curr_map = _merge_district_rows(_agg_districts(base_qs.filter(date__gte=mtd_start, date__lte=target_date)))
    if not curr_map:
        return {"has_data": False}
    prev_map = _merge_district_rows(_agg_districts(base_qs.filter(date__gte=prev_m1_start, date__lte=prev_m1_end)))

    total_nmv = sum(v["nmv"] for v in curr_map.values())
    total_prev_nmv = sum(v["nmv"] for v in prev_map.values())
    total_gmv = sum(v["gmv"] for v in curr_map.values())
    total_rebate = sum(
        v["platform_discount"] + v["seller_discount"] + v["platform_voucher"] + v["seller_voucher"]
        for v in curr_map.values()
    )

    districts: list[dict[str, Any]] = []
    for code, row in curr_map.items():
        m = _calc_geo_row_metrics(row)
        p_row = prev_map.get(code)
        prev_nmv = float(p_row["nmv"]) if p_row else 0.0
        nmv_growth = round(calc_growth(m["nmv"], prev_nmv), 1) if prev_nmv > 0 else None
        prov = row["province"]
        districts.append(
            {
                "code": code,
                "name": row["district_clean"],
                "province": prov,
                "province_short": PROVINCE_SHORT_LABEL.get(prov, prov),
                "tier": _classify_tier(code, prov),
                "share_pct": round((m["nmv"] / total_nmv * 100.0) if total_nmv > 0 else 0.0, 2),
                "prev_nmv": round(prev_nmv, 2),
                "nmv_growth": nmv_growth,
                "nmv_delta": round(m["nmv"] - prev_nmv, 2),
                **m,
            }
        )

    districts.sort(key=lambda x: x["nmv"], reverse=True)
    active_count = sum(1 for d in districts if d["nmv"] > 0)
    top10_share = round(sum(d["share_pct"] for d in districts[:10]), 1)
    tier_split = _build_tier_split(districts, total_nmv)

    # Minimum NMV floor so rising / risk highlights represent meaningful commercial scale
    min_scale = max(total_nmv * 0.003, 5_000_000.0)
    scaled = [d for d in districts if d["nmv"] >= min_scale and d["prev_nmv"] >= min_scale * 0.4]

    rising = sorted(
        [d for d in scaled if d["nmv_growth"] is not None and d["nmv_growth"] > 0],
        key=lambda x: (x["nmv_growth"], x["nmv_delta"]),
        reverse=True,
    )[:5]

    major_pool = [d for d in districts if d["nmv"] >= min_scale] or districts[:15]
    risk_list = sorted(
        major_pool,
        key=lambda x: (x["cancel_rate_pct"], x["nmv"]),
        reverse=True,
    )[:5]

    fastest = rising[0] if rising else (districts[0] if districts else None)
    highest_risk = risk_list[0] if risk_list else None
    ex_java_tier = next((t for t in tier_split if t["tier"] == "Ex-Java"), None)
    jabo_tier = next((t for t in tier_split if t["tier"] == "Jabodetabek"), None)

    return {
        "has_data": True,
        "is_mtd": win["is_mtd"],
        "start_date": mtd_start.isoformat(),
        "end_date": target_date.isoformat(),
        "prev_start_date": prev_m1_start.isoformat(),
        "prev_end_date": prev_m1_end.isoformat(),
        "num_days": win["num_days"],
        "prev_num_days": win["prev_num_days"],
        "comp_type": win["comp_type"],
        "period_label": win["period_label"],
        "comp_label": f"vs {prev_m1_start.strftime('%d %b')}–{prev_m1_end.strftime('%d %b')}" + (f" ({win['comp_type']})" if win["comp_type"] != "M-1" else ""),
        "kpis": {
            "total_nmv": round(total_nmv, 2),
            "nmv_growth": round(calc_growth(total_nmv, total_prev_nmv), 1) if total_prev_nmv > 0 else None,
            "active_districts": active_count,
            "total_districts": TOTAL_INDONESIA_DISTRICTS,
            "coverage_pct": round(active_count / TOTAL_INDONESIA_DISTRICTS * 100.0, 1),
            "top10_share_pct": top10_share,
            "jabodetabek_share_pct": jabo_tier["share_pct"] if jabo_tier else 0.0,
            "ex_java_share_pct": ex_java_tier["share_pct"] if ex_java_tier else 0.0,
            "ex_java_growth": ex_java_tier["nmv_growth"] if ex_java_tier else None,
            "avg_cancel_rate_pct": round(max(0.0, (total_gmv - total_nmv) / total_gmv * 100.0) if total_gmv > 0 else 0.0, 1),
            "avg_rebate_pct": round((total_rebate / total_nmv * 100.0) if total_nmv > 0 else 0.0, 1),
            "fastest_rising": {
                "code": fastest["code"],
                "name": fastest["name"],
                "province": fastest["province_short"],
                "nmv": fastest["nmv"],
                "nmv_growth": fastest["nmv_growth"],
                "tier": fastest["tier"],
            }
            if fastest
            else None,
            "highest_risk": {
                "code": highest_risk["code"],
                "name": highest_risk["name"],
                "province": highest_risk["province_short"],
                "nmv": highest_risk["nmv"],
                "cancel_rate_pct": highest_risk["cancel_rate_pct"],
                "rebate_pct": highest_risk["rebate_pct"],
            }
            if highest_risk
            else None,
        },
        "tier_split": tier_split,
        "top_rising": rising,
        "top_risk": risk_list,
    }


# =============================================================================
# 2. SALES ANALYTICS — GEO & DISTRICT INTELLIGENCE OVERVIEW
# =============================================================================
def get_analytics_geo_overview_data(
    user: User,
    start_date_str: str | None = None,
    end_date_str: str | None = None,
    selected_brand_group: list[str] | None = None,
    selected_brand: list[str] | None = None,
    selected_platform: list[str] | None = None,
    dimension: str = "brand",
) -> dict[str, Any]:
    filter_opts = get_analytics_filter_options(user)
    default_start = parse_date(filter_opts.get("default_start_date"), date.today().replace(day=1))
    default_end = parse_date(filter_opts.get("default_end_date"), date.today())
    start_dt = parse_date(start_date_str, default_start)
    end_dt = parse_date(end_date_str, default_end)
    if start_dt > end_dt:
        start_dt, end_dt = end_dt, start_dt

    comp_start, comp_end, comp_type, _comp_lbl = get_analytics_comparison_dates(start_dt, end_dt)

    base_qs = _apply_geo_filters(
        GeoMartSummary.objects.all(),
        user,
        selected_brand_group,
        selected_brand,
        selected_platform,
        dimension,
    )

    curr_map = _merge_district_rows(_agg_districts(base_qs.filter(date__gte=start_dt, date__lte=end_dt)))
    if not curr_map:
        return {"has_data": False}
    prev_map = _merge_district_rows(_agg_districts(base_qs.filter(date__gte=comp_start, date__lte=comp_end)))

    total_nmv = sum(v["nmv"] for v in curr_map.values())
    total_prev_nmv = sum(v["nmv"] for v in prev_map.values())
    total_gmv = sum(v["gmv"] for v in curr_map.values())
    total_no = sum(v["net_orders"] for v in curr_map.values())
    total_ub = sum(v["unique_buyers"] for v in curr_map.values())
    total_rebate = sum(
        v["platform_discount"] + v["seller_discount"] + v["platform_voucher"] + v["seller_voucher"]
        for v in curr_map.values()
    )

    districts: list[dict[str, Any]] = []
    for code, row in curr_map.items():
        m = _calc_geo_row_metrics(row)
        p_row = prev_map.get(code)
        prev_nmv = float(p_row["nmv"]) if p_row else 0.0
        prev_gmv = float(p_row["gmv"]) if p_row else 0.0
        prev_cancel = max(0.0, (prev_gmv - prev_nmv) / prev_gmv * 100.0) if prev_gmv > 0 else 0.0
        nmv_growth = round(calc_growth(m["nmv"], prev_nmv), 1) if prev_nmv > 0 else None
        prov = row["province"]
        districts.append(
            {
                "code": code,
                "name": row["district_clean"],
                "province": prov,
                "province_short": PROVINCE_SHORT_LABEL.get(prov, prov),
                "geo_prov": PROVINCE_TO_GEOJSON.get(prov, prov),
                "tier": _classify_tier(code, prov),
                "share_pct": round((m["nmv"] / total_nmv * 100.0) if total_nmv > 0 else 0.0, 2),
                "prev_nmv": round(prev_nmv, 2),
                "nmv_growth": nmv_growth,
                "cancel_pp": round(m["cancel_rate_pct"] - prev_cancel, 1) if prev_gmv > 0 else None,
                **m,
            }
        )

    districts.sort(key=lambda x: x["nmv"], reverse=True)

    # Efficiency Matrix 4-Quadrant Classification (using meaningful districts for medians)
    meaningful = [d for d in districts if d["nmv"] > 0 and d["net_orders"] >= 5] or districts
    nmv_vals = [d["nmv"] for d in meaningful]
    cancel_vals = [d["cancel_rate_pct"] for d in meaningful]
    rebate_vals = [d["rebate_pct"] for d in meaningful]

    # Use P75 NMV as scale split (top ~25% districts = Major / Scale, bottom 75% = Mid/Emerging)
    sorted_nmv = sorted(nmv_vals)
    p75_idx = min(len(sorted_nmv) - 1, int(len(sorted_nmv) * 0.75)) if sorted_nmv else 0
    scale_cut = sorted_nmv[p75_idx] if sorted_nmv else 0.0
    med_cancel = statistics.median(cancel_vals) if cancel_vals else 15.0
    med_rebate = statistics.median(rebate_vals) if rebate_vals else 40.0

    quad_agg = {
        "cash_cow": {"count": 0, "nmv": 0.0},
        "bleeding_giant": {"count": 0, "nmv": 0.0},
        "hidden_gem": {"count": 0, "nmv": 0.0},
        "drag": {"count": 0, "nmv": 0.0},
    }
    for d in districts:
        hi_scale = d["nmv"] >= scale_cut and d["nmv"] > 0
        hi_risk = d["cancel_rate_pct"] > med_cancel
        if hi_scale and not hi_risk:
            q = "cash_cow"
        elif hi_scale and hi_risk:
            q = "bleeding_giant"
        elif not hi_scale and not hi_risk:
            q = "hidden_gem"
        else:
            q = "drag"
        d["quadrant"] = q
        quad_agg[q]["count"] += 1
        quad_agg[q]["nmv"] += d["nmv"]

    quadrant_summary = {
        k: {
            "count": v["count"],
            "nmv": round(v["nmv"], 2),
            "share_pct": round((v["nmv"] / total_nmv * 100.0) if total_nmv > 0 else 0.0, 1),
        }
        for k, v in quad_agg.items()
    }

    # Aggregate 34 Provinces for Province View toggle & dropdown
    prov_buckets: dict[str, dict[str, Any]] = {}
    for d in districts:
        p = d["province"]
        if p not in prov_buckets:
            prov_buckets[p] = {
                "province": p,
                "province_short": d["province_short"],
                "geo_name": d["geo_prov"],
                "districts": 0,
                "nmv": 0.0,
                "prev_nmv": 0.0,
                "gmv": 0.0,
                "net_orders": 0,
                "gross_orders": 0,
                "unique_buyers": 0,
                "rebate_total": 0.0,
            }
        pb = prov_buckets[p]
        pb["districts"] += 1
        pb["nmv"] += d["nmv"]
        pb["prev_nmv"] += d["prev_nmv"]
        pb["gmv"] += d["gmv"]
        pb["net_orders"] += d["net_orders"]
        pb["gross_orders"] += d["gross_orders"]
        pb["unique_buyers"] += d["unique_buyers"]
        pb["rebate_total"] += d["rebate_total"]

    provinces = []
    for p, pb in prov_buckets.items():
        nmv = pb["nmv"]
        gmv = pb["gmv"]
        no = pb["net_orders"]
        ub = pb["unique_buyers"]
        provinces.append(
            {
                "province": p,
                "name": pb["province_short"],
                "geo_name": pb["geo_name"],
                "districts": pb["districts"],
                "nmv": round(nmv, 2),
                "prev_nmv": round(pb["prev_nmv"], 2),
                "share_pct": round((nmv / total_nmv * 100.0) if total_nmv > 0 else 0.0, 2),
                "nmv_growth": round(calc_growth(nmv, pb["prev_nmv"]), 1) if pb["prev_nmv"] > 0 else None,
                "net_orders": no,
                "unique_buyers": ub,
                "aov": round((nmv / no) if no > 0 else 0.0, 2),
                "cancel_rate_pct": round(max(0.0, (gmv - nmv) / gmv * 100.0) if gmv > 0 else 0.0, 1),
                "rebate_pct": round((pb["rebate_total"] / nmv * 100.0) if nmv > 0 else 0.0, 1),
                "orders_per_buyer": round((no / ub) if ub > 0 else 0.0, 2),
            }
        )
    provinces.sort(key=lambda x: x["nmv"], reverse=True)

    tier_split = _build_tier_split(districts, total_nmv)

    # Channel Dominance per District/Province + Tier x Platform Matrix + Channel Gap Detector (1 single fast query!)
    curr_geo_qs = (
        base_qs.filter(date__gte=start_dt, date__lte=end_dt)
        .exclude(district_code__isnull=True)
        .exclude(district_code="")
    )
    plat_dist_rows = list(
        curr_geo_qs.values("district_code", "platform")
        .annotate(nmv=Sum("total_nmv"))
    )
    dist_plat_map: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    nat_plat_totals: dict[str, float] = defaultdict(float)
    for pr in plat_dist_rows:
        code = (pr.get("district_code") or "").strip()
        plat = (pr.get("platform") or "Other").strip()
        v = float(pr.get("nmv") or 0.0)
        if code and v > 0:
            dist_plat_map[code][plat] += v
            nat_plat_totals[plat] += v

    nat_plat_sum = sum(nat_plat_totals.values()) or 1.0
    nat_plat_shares = {p: (v / nat_plat_sum) for p, v in nat_plat_totals.items()}
    active_platforms = [p for p, _ in sorted(nat_plat_totals.items(), key=lambda kv: kv[1], reverse=True)]

    prov_plat_map: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    tier_plat_map: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))

    for d in districts:
        pmap = dist_plat_map.get(d["code"], {})
        if pmap:
            top_p, top_v = max(pmap.items(), key=lambda kv: kv[1])
            d["top_platform"] = top_p
            d["top_platform_share_pct"] = round((top_v / d["nmv"] * 100.0) if d["nmv"] > 0 else 0.0, 1)
            for p, pv in pmap.items():
                prov_plat_map[d["province"]][p] += pv
                tier_plat_map[d["tier"]][p] += pv
        else:
            d["top_platform"] = "Other"
            d["top_platform_share_pct"] = 0.0

    for pb in provinces:
        pmap = prov_plat_map.get(pb["province"], {})
        if pmap:
            top_p, top_v = max(pmap.items(), key=lambda kv: kv[1])
            pb["top_platform"] = top_p
            pb["top_platform_share_pct"] = round((top_v / pb["nmv"] * 100.0) if pb["nmv"] > 0 else 0.0, 1)
        else:
            pb["top_platform"] = "Other"
            pb["top_platform_share_pct"] = 0.0

    tier_platform_matrix = []
    for tname in ("Jabodetabek", "Java (Non-Jabo)", "Ex-Java"):
        pmap = tier_plat_map.get(tname, {})
        t_tot = sum(pmap.values()) or 1.0
        tier_platform_matrix.append(
            {
                "tier": tname,
                "total_nmv": round(sum(pmap.values()), 2),
                "platforms": [
                    {
                        "platform": p,
                        "nmv": round(pmap.get(p, 0.0), 2),
                        "share_pct": round(pmap.get(p, 0.0) / t_tot * 100.0, 1),
                    }
                    for p in active_platforms
                ],
            }
        )

    # Channel Gap Detector: Top 30 major cities where a significant platform (>=10% national share) lags by >=8pp
    channel_gaps = []
    major_plats = [p for p, sh in nat_plat_shares.items() if sh >= 0.10]
    for d in districts[:30]:
        city_nmv = d["nmv"]
        if city_nmv <= 0:
            continue
        pmap = dist_plat_map.get(d["code"], {})
        for p in major_plats:
            nat_sh = nat_plat_shares[p]
            city_p_nmv = pmap.get(p, 0.0)
            city_sh = city_p_nmv / city_nmv
            gap_pp = (nat_sh - city_sh) * 100.0
            if gap_pp >= 8.0:
                upside = max(0.0, city_nmv * nat_sh - city_p_nmv)
                channel_gaps.append(
                    {
                        "code": d["code"],
                        "name": d["name"],
                        "province": d["province_short"],
                        "tier": d["tier"],
                        "city_nmv": round(city_nmv, 2),
                        "platform": p,
                        "top_platform": d["top_platform"],
                        "city_plat_nmv": round(city_p_nmv, 2),
                        "city_plat_share_pct": round(city_sh * 100.0, 1),
                        "nat_plat_share_pct": round(nat_sh * 100.0, 1),
                        "gap_pp": round(gap_pp, 1),
                        "est_upside_nmv": round(upside, 2),
                    }
                )
    channel_gaps.sort(key=lambda x: x["est_upside_nmv"], reverse=True)
    channel_gaps = channel_gaps[:12]

    # Regional Expansion Trend Over Time (Daily if <= 45 days, else Monthly)
    span_days = (end_dt - start_dt).days + 1
    tier_expr = Case(
        When(district_code__in=JABODETABEK_CODES, then=Value("Jabodetabek")),
        When(province__in=JAVA_PROVINCES, then=Value("Java (Non-Jabo)")),
        default=Value("Ex-Java"),
        output_field=CharField(),
    )
    if span_days <= 45:
        trend_raw = list(
            curr_geo_qs.annotate(tier_grp=tier_expr)
            .values("date", "tier_grp")
            .annotate(nmv=Sum("total_nmv"))
            .order_by("date")
        )
        trend_granularity = "daily"
    else:
        trend_raw = list(
            curr_geo_qs.annotate(tier_grp=tier_expr, bucket=TruncMonth("date"))
            .values("bucket", "tier_grp")
            .annotate(nmv=Sum("total_nmv"))
            .order_by("bucket")
        )
        trend_granularity = "monthly"

    trend_buckets: dict[date, dict[str, float]] = {}
    for tr in trend_raw:
        dt_key = tr.get("date") if trend_granularity == "daily" else tr.get("bucket")
        if not dt_key:
            continue
        if dt_key not in trend_buckets:
            trend_buckets[dt_key] = {"Jabodetabek": 0.0, "Java (Non-Jabo)": 0.0, "Ex-Java": 0.0}
        trend_buckets[dt_key][tr["tier_grp"]] += float(tr.get("nmv") or 0.0)

    tier_trend = []
    for dt_key in sorted(trend_buckets.keys()):
        b = trend_buckets[dt_key]
        tot_b = b["Jabodetabek"] + b["Java (Non-Jabo)"] + b["Ex-Java"]
        lbl = dt_key.strftime("%d %b") if trend_granularity == "daily" else dt_key.strftime("%b %Y")
        tier_trend.append(
            {
                "label": lbl,
                "jabo_nmv": round(b["Jabodetabek"], 2),
                "java_nmv": round(b["Java (Non-Jabo)"], 2),
                "ex_nmv": round(b["Ex-Java"], 2),
                "jabo_share": round((b["Jabodetabek"] / tot_b * 100.0) if tot_b > 0 else 0.0, 1),
                "java_share": round((b["Java (Non-Jabo)"] / tot_b * 100.0) if tot_b > 0 else 0.0, 1),
                "ex_share": round((b["Ex-Java"] / tot_b * 100.0) if tot_b > 0 else 0.0, 1),
            }
        )

    # Top 40 Hero SKUs in period (for SKU White-Space Finder dropdown)
    sku_qs = _apply_geo_filters(
        GeoMartSkuDaily.objects.filter(date__gte=start_dt, date__lte=end_dt)
        .exclude(sku_code__isnull=True)
        .exclude(sku_code=""),
        user,
        selected_brand_group,
        selected_brand,
        selected_platform,
        dimension,
    )
    top_sku_rows = list(
        sku_qs.values("sku_code", "product_name")
        .annotate(
            nmv=Sum("total_nmv"),
            net_orders=Sum("net_orders"),
            net_quantity=Sum("net_quantity"),
            total_rsp=Sum("total_rsp"),
            total_selling_price=Sum("total_selling_price"),
        )
        .order_by("-nmv")[:40]
    )
    top_skus = []
    for s in top_sku_rows:
        snmv = float(s.get("nmv") or 0.0)
        rsp = float(s.get("total_rsp") or 0.0)
        sp = float(s.get("total_selling_price") or 0.0)
        top_skus.append(
            {
                "sku_code": s["sku_code"],
                "product_name": (s.get("product_name") or s["sku_code"]).strip(),
                "nmv": round(snmv, 2),
                "share_pct": round((snmv / total_nmv * 100.0) if total_nmv > 0 else 0.0, 2),
                "net_orders": int(s.get("net_orders") or 0),
                "net_quantity": round(float(s.get("net_quantity") or 0.0), 0),
                "price_realization_pct": round((sp / rsp * 100.0) if rsp > 0 else 0.0, 1),
            }
        )

    # Executive Verdicts (3 Signal Orange Designer Cards)
    top10_share = round(sum(d["share_pct"] for d in districts[:10]), 1)
    jabo = next((t for t in tier_split if t["tier"] == "Jabodetabek"), None)
    ex_java = next((t for t in tier_split if t["tier"] == "Ex-Java"), None)
    avg_cancel = round(max(0.0, (total_gmv - total_nmv) / total_gmv * 100.0) if total_gmv > 0 else 0.0, 1)
    avg_rebate = round((total_rebate / total_nmv * 100.0) if total_nmv > 0 else 0.0, 1)

    bleeding = [d for d in districts if d["quadrant"] == "bleeding_giant"]
    bleeding.sort(key=lambda x: (x["cancel_rate_pct"] * x["nmv"]), reverse=True)
    top_bleed = bleeding[0] if bleeding else (districts[0] if districts else None)

    gems = [
        d
        for d in districts
        if d["quadrant"] in ("hidden_gem", "cash_cow")
        and d["tier"] != "Jabodetabek"
        and d["nmv"] >= max(total_nmv * 0.002, 5_000_000.0)
        and d["nmv_growth"] is not None
        and d["nmv_growth"] > 0
    ]
    gems.sort(key=lambda x: (x["nmv_growth"], x["nmv"]), reverse=True)
    top_gem = gems[0] if gems else (districts[1] if len(districts) > 1 else None)

    verdicts = []
    # Card 1: Concentration & Expansion Lever
    ex_share = ex_java["share_pct"] if ex_java else 0.0
    ex_grow = ex_java["nmv_growth"] if ex_java else None
    jabo_share = jabo["share_pct"] if jabo else 0.0
    ex_reb = ex_java["rebate_pct"] if ex_java else avg_rebate
    jabo_reb = jabo["rebate_pct"] if jabo else avg_rebate
    reb_diff = round(jabo_reb - ex_reb, 1)
    verdicts.append(
        {
            "badge": "Geographic Concentration",
            "tone": "orange",
            "value": f"{top10_share:.1f}%",
            "subtitle": f"Top 10 Districts Share · {len(districts)} / {TOTAL_INDONESIA_DISTRICTS} Active",
            "desc": (
                f"Jabodetabek menyumbang {jabo_share:.1f}% NMV vs Ex-Java {ex_share:.1f}%"
                + (f" ({ex_grow:+.1f}% vs {comp_type})" if ex_grow is not None else "")
                + (
                    f". Rebate Ex-Java lebih hemat {abs(reb_diff):.1f}pp — peluang skala ads & subsidi ongkir luar Jawa."
                    if reb_diff > 1.5
                    else f". Rebate Ex-Java {abs(reb_diff):.1f}pp lebih tinggi dari Jabodetabek — optimalkan bundling & min-spend AOV."
                )
            ),
            "cta_label": "Filter Ex-Java",
            "cta_action": "tier:Ex-Java",
        }
    )

    # Card 2: District Cancel & Margin Bleed Alert
    if top_bleed:
        gap_pp = round(top_bleed["cancel_rate_pct"] - avg_cancel, 1)
        verdicts.append(
            {
                "badge": "Cancel & Margin Bleed",
                "tone": "alert" if top_bleed["cancel_rate_pct"] >= avg_cancel + 4 else "warm",
                "value": f"{top_bleed['cancel_rate_pct']:.1f}%",
                "subtitle": f"{top_bleed['name']} · {_fmt_rp(top_bleed['nmv'])} NMV",
                "desc": (
                    f"Cancel rate +{gap_pp:.1f}pp di atas rata-rata ({avg_cancel:.1f}%) dengan rebate {top_bleed['rebate_pct']:.1f}% NMV. "
                    f"Audit SLA kurir lokal, pembatasan COD pada SKU high-cancel, dan evaluasi promo overlap di area ini."
                ),
                "cta_label": f"Inspect {top_bleed['name']}",
                "cta_action": f"district:{top_bleed['code']}",
            }
        )

    # Card 3: Expansion Hotspot (Ex-Jabodetabek Rising Gem)
    if top_gem:
        grow_txt = f"{top_gem['nmv_growth']:+.1f}%" if top_gem["nmv_growth"] is not None else _fmt_rp(top_gem["nmv"])
        verdicts.append(
            {
                "badge": "Expansion Hotspot",
                "tone": "charcoal",
                "value": grow_txt,
                "subtitle": f"{top_gem['name']} ({top_gem['province_short']})",
                "desc": (
                    f"Tumbuh kuat di luar Jabodetabek ({_fmt_rp(top_gem['nmv'])} NMV, cancel {top_gem['cancel_rate_pct']:.1f}%, "
                    f"rebate {top_gem['rebate_pct']:.1f}%). Perkuat alokasi stok hero SKU & geo-targeted ads untuk akselerasi penetrasi."
                ),
                "cta_label": f"Explore SKUs",
                "cta_action": f"district:{top_gem['code']}",
            }
        )

    return {
        "has_data": True,
        "period_label": f"{start_dt.strftime('%d %b %Y')} – {end_dt.strftime('%d %b %Y')}",
        "comp_type": comp_type,
        "comp_label": f"{comp_start.strftime('%d %b %Y')} – {comp_end.strftime('%d %b %Y')}",
        "kpi_strip": {
            "active_districts": len(districts),
            "total_districts": TOTAL_INDONESIA_DISTRICTS,
            "coverage_pct": round(len(districts) / TOTAL_INDONESIA_DISTRICTS * 100.0, 1),
            "total_nmv": round(total_nmv, 2),
            "nmv_growth": round(calc_growth(total_nmv, total_prev_nmv), 1) if total_prev_nmv > 0 else None,
            "top10_share_pct": top10_share,
            "avg_cancel_rate_pct": avg_cancel,
            "avg_rebate_pct": avg_rebate,
            "orders_per_buyer": round((total_no / total_ub) if total_ub > 0 else 0.0, 2),
            "total_unique_buyers": total_ub,
        },
        "verdicts": verdicts,
        "tier_split": tier_split,
        "tier_trend": tier_trend,
        "trend_granularity": trend_granularity,
        "active_platforms": active_platforms,
        "tier_platform_matrix": tier_platform_matrix,
        "channel_gaps": channel_gaps,
        "quadrant_thresholds": {
            "scale_cut_nmv": round(scale_cut, 2),
            "median_cancel_pct": round(med_cancel, 1),
            "median_rebate_pct": round(med_rebate, 1),
        },
        "quadrant_summary": quadrant_summary,
        "districts": districts,
        "provinces": provinces,
        "top_skus": top_skus,
    }


# =============================================================================
# 3. SALES ANALYTICS — ON-DEMAND DISTRICT & SKU WHITE-SPACE DEEP-DIVE
# =============================================================================
def get_analytics_geo_sku_detail(
    user: User,
    start_date_str: str | None = None,
    end_date_str: str | None = None,
    selected_brand_group: list[str] | None = None,
    selected_brand: list[str] | None = None,
    selected_platform: list[str] | None = None,
    dimension: str = "brand",
    mode: str = "district",
    district_code: str | None = None,
    sku_code: str | None = None,
    search_q: str | None = None,
    district_codes: list[str] | None = None,
) -> dict[str, Any]:
    filter_opts = get_analytics_filter_options(user)
    default_start = parse_date(filter_opts.get("default_start_date"), date.today().replace(day=1))
    default_end = parse_date(filter_opts.get("default_end_date"), date.today())
    start_dt = parse_date(start_date_str, default_start)
    end_dt = parse_date(end_date_str, default_end)
    if start_dt > end_dt:
        start_dt, end_dt = end_dt, start_dt

    sum_qs = _apply_geo_filters(
        GeoMartSummary.objects.filter(date__gte=start_dt, date__lte=end_dt),
        user,
        selected_brand_group,
        selected_brand,
        selected_platform,
        dimension,
    )
    sku_qs = _apply_geo_filters(
        GeoMartSkuDaily.objects.filter(date__gte=start_dt, date__lte=end_dt)
        .exclude(sku_code__isnull=True)
        .exclude(sku_code=""),
        user,
        selected_brand_group,
        selected_brand,
        selected_platform,
        dimension,
    )

    if mode == "compare":
        codes = [c.strip() for c in (district_codes or []) if c and c.strip()][:3]
        if not codes:
            return {"has_data": False, "mode": "compare"}

        comp_start, comp_end, comp_type, _comp_lbl = get_analytics_comparison_dates(start_dt, end_dt)
        prev_sum_qs = _apply_geo_filters(
            GeoMartSummary.objects.filter(date__gte=comp_start, date__lte=comp_end, district_code__in=codes),
            user, selected_brand_group, selected_brand, selected_platform, dimension,
        )
        prev_by_c = {
            r["district_code"]: float(r.get("nmv") or 0.0)
            for r in prev_sum_qs.values("district_code").annotate(nmv=Sum("total_nmv"))
        }

        curr_by_c_plat = list(
            sum_qs.filter(district_code__in=codes)
            .values("district_code", "district_clean", "province", "platform")
            .annotate(
                nmv=Sum("total_nmv"),
                gmv=Sum("total_gmv"),
                net_orders=Sum("net_orders"),
                gross_orders=Sum("gross_orders"),
                net_quantity=Sum("net_quantity"),
                unique_buyers=Sum("unique_buyers"),
                platform_discount=Sum("platform_discount"),
                seller_discount=Sum("seller_discount"),
                platform_voucher=Sum("total_platform_voucher"),
                seller_voucher=Sum("total_seller_voucher"),
            )
        )
        # Aggregate per city + keep platform split
        city_acc: dict[str, dict[str, Any]] = {}
        city_plats: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
        for r in curr_by_c_plat:
            c = r["district_code"]
            if c not in city_acc:
                city_acc[c] = {
                    "code": c,
                    "name": (r.get("district_clean") or c).strip(),
                    "province": (r.get("province") or "Other").strip(),
                    "nmv": 0.0, "gmv": 0.0, "net_orders": 0, "gross_orders": 0,
                    "net_quantity": 0.0, "unique_buyers": 0,
                    "platform_discount": 0.0, "seller_discount": 0.0,
                    "platform_voucher": 0.0, "seller_voucher": 0.0,
                }
            slot = city_acc[c]
            for k in ("nmv", "gmv", "net_quantity", "platform_discount", "seller_discount", "platform_voucher", "seller_voucher"):
                slot[k] += float(r.get(k) or 0.0)
            for k in ("net_orders", "gross_orders", "unique_buyers"):
                slot[k] += int(r.get(k) or 0)
            city_plats[c][(r.get("platform") or "Other").strip()] += float(r.get("nmv") or 0.0)

        # Top 5 SKUs per compared city (1 query filtered to district_code__in=codes)
        sku_by_city: dict[str, list[dict[str, Any]]] = defaultdict(list)
        sku_counts: dict[str, int] = defaultdict(int)
        for c in codes:
            rows_s = list(
                sku_qs.filter(district_code=c)
                .values("sku_code", "product_name")
                .annotate(
                    nmv=Sum("total_nmv"),
                    net_orders=Sum("net_orders"),
                    total_rsp=Sum("total_rsp"),
                    total_selling_price=Sum("total_selling_price"),
                )
                .order_by("-nmv")[:5]
            )
            c_tot = city_acc.get(c, {}).get("nmv", 0.0) or 1.0
            for s in rows_s:
                snmv = float(s.get("nmv") or 0.0)
                rsp = float(s.get("total_rsp") or 0.0)
                sp = float(s.get("total_selling_price") or 0.0)
                sku_counts[s["sku_code"]] += 1
                sku_by_city[c].append(
                    {
                        "sku_code": s["sku_code"],
                        "product_name": (s.get("product_name") or s["sku_code"]).strip(),
                        "nmv": round(snmv, 2),
                        "share_pct": round(snmv / c_tot * 100.0, 1),
                        "net_orders": int(s.get("net_orders") or 0),
                        "price_realization_pct": round((sp / rsp * 100.0) if rsp > 0 else 0.0, 1),
                    }
                )

        shared_skus = {k for k, cnt in sku_counts.items() if cnt >= 2}
        cities_out = []
        for c in codes:
            if c not in city_acc:
                continue
            slot = city_acc[c]
            m = _calc_geo_row_metrics(slot)
            p_nmv = prev_by_c.get(c, 0.0)
            c_tot = m["nmv"] or 1.0
            plats = [
                {"platform": p, "nmv": round(v, 2), "share_pct": round(v / c_tot * 100.0, 1)}
                for p, v in sorted(city_plats[c].items(), key=lambda kv: kv[1], reverse=True)
            ]
            skus = [{**s, "is_shared": s["sku_code"] in shared_skus} for s in sku_by_city.get(c, [])]
            prov = slot["province"]
            cities_out.append(
                {
                    "code": c,
                    "name": slot["name"],
                    "province": PROVINCE_SHORT_LABEL.get(prov, prov),
                    "tier": _classify_tier(c, prov),
                    "nmv_growth": round(calc_growth(m["nmv"], p_nmv), 1) if p_nmv > 0 else None,
                    "platforms": plats,
                    "top_skus": skus,
                    **m,
                }
            )

        return {
            "has_data": bool(cities_out),
            "mode": "compare",
            "comp_type": comp_type,
            "cities": cities_out,
        }

    if mode == "sku_search":
        q = (search_q or "").strip()
        qs_s = sku_qs
        if q:
            qs_s = qs_s.filter(Q(sku_code__icontains=q) | Q(product_name__icontains=q))
        rows = list(
            qs_s.values("sku_code", "product_name")
            .annotate(nmv=Sum("total_nmv"), net_orders=Sum("net_orders"))
            .order_by("-nmv")[:40]
        )
        return {
            "has_data": True,
            "mode": "sku_search",
            "skus": [
                {
                    "sku_code": r["sku_code"],
                    "product_name": (r.get("product_name") or r["sku_code"]).strip(),
                    "nmv": round(float(r.get("nmv") or 0.0), 2),
                    "net_orders": int(r.get("net_orders") or 0),
                }
                for r in rows
            ],
        }

    if mode == "sku_geo_map":
        if not sku_code:
            return {"has_data": False, "mode": "sku_geo_map"}

        comp_start, comp_end, comp_type, _comp_lbl = get_analytics_comparison_dates(start_dt, end_dt)

        # Single combined scan over (comp_start..end_dt) for this sku_code -> 3x faster than separate curr/prev/meta scans!
        combined_sku_qs = _apply_geo_filters(
            GeoMartSkuDaily.objects.filter(
                date__gte=min(comp_start, start_dt),
                date__lte=max(comp_end, end_dt),
                sku_code=sku_code,
            )
            .exclude(district_code__isnull=True)
            .exclude(district_code=""),
            user,
            selected_brand_group,
            selected_brand,
            selected_platform,
            dimension,
        )
        curr_f = Q(date__gte=start_dt, date__lte=end_dt)
        prev_f = Q(date__gte=comp_start, date__lte=comp_end)

        combined_raw = list(
            combined_sku_qs.values("district_code", "district_clean", "province", "platform")
            .annotate(
                nmv=Sum("total_nmv", filter=curr_f),
                prev_nmv=Sum("total_nmv", filter=prev_f),
                gmv=Sum("total_gmv", filter=curr_f),
                net_orders=Sum("net_orders", filter=curr_f),
                gross_orders=Sum("gross_orders", filter=curr_f),
                net_quantity=Sum("net_quantity", filter=curr_f),
                total_rsp=Sum("total_rsp", filter=curr_f),
                total_selling_price=Sum("total_selling_price", filter=curr_f),
                platform_discount=Sum("platform_discount", filter=curr_f),
                seller_discount=Sum("seller_discount", filter=curr_f),
                product_name=Max("product_name"),
                brand=Max("brand"),
            )
        )
        curr_raw = [r for r in combined_raw if float(r.get("nmv") or 0) > 0 or int(r.get("net_orders") or 0) > 0]
        if not curr_raw:
            return {"has_data": False, "mode": "sku_geo_map"}

        product_name = (curr_raw[0].get("product_name") or sku_code).strip()
        sku_brand = (curr_raw[0].get("brand") or "").strip()

        prev_by_dist: dict[str, float] = defaultdict(float)
        for pr in combined_raw:
            pnmv = float(pr.get("prev_nmv") or 0.0)
            if pnmv > 0:
                prev_by_dist[pr["district_code"]] += pnmv

        # 3) Brand-level district totals in current period (for Penetration Index & White-Space Upside)
        brand_city_map = _merge_district_rows(_agg_districts(sum_qs))
        brand_total_nmv = sum(v["nmv"] for v in brand_city_map.values())
        brand_active_districts = sum(1 for v in brand_city_map.values() if v["nmv"] > 0)

        # Roll up curr_raw by district_code + keep platform breakdown per district + overall platform totals
        dist_acc: dict[str, dict[str, Any]] = {}
        plat_nat: dict[str, float] = defaultdict(float)
        for r in curr_raw:
            code = (r.get("district_code") or "").strip()
            if not code:
                continue
            plat = (r.get("platform") or "Other").strip()
            nmv = float(r.get("nmv") or 0.0)
            gmv = float(r.get("gmv") or 0.0)
            no = int(r.get("net_orders") or 0)
            go = int(r.get("gross_orders") or 0)
            nq = float(r.get("net_quantity") or 0.0)
            rsp = float(r.get("total_rsp") or 0.0)
            sp = float(r.get("total_selling_price") or 0.0)
            pd = float(r.get("platform_discount") or 0.0)
            sd = float(r.get("seller_discount") or 0.0)
            plat_nat[plat] += nmv

            if code not in dist_acc:
                dist_acc[code] = {
                    "code": code,
                    "name": (r.get("district_clean") or code).strip(),
                    "province": (r.get("province") or "Other").strip(),
                    "nmv": 0.0,
                    "gmv": 0.0,
                    "net_orders": 0,
                    "gross_orders": 0,
                    "net_quantity": 0.0,
                    "total_rsp": 0.0,
                    "total_selling_price": 0.0,
                    "platform_discount": 0.0,
                    "seller_discount": 0.0,
                    "plat_map": defaultdict(float),
                }
            slot = dist_acc[code]
            slot["nmv"] += nmv
            slot["gmv"] += gmv
            slot["net_orders"] += no
            slot["gross_orders"] += go
            slot["net_quantity"] += nq
            slot["total_rsp"] += rsp
            slot["total_selling_price"] += sp
            slot["platform_discount"] += pd
            slot["seller_discount"] += sd
            slot["plat_map"][plat] += nmv

        sku_tot_nmv = sum(v["nmv"] for v in dist_acc.values())
        sku_tot_prev_nmv = sum(prev_by_dist.values())
        sku_tot_gmv = sum(v["gmv"] for v in dist_acc.values())
        sku_tot_no = sum(v["net_orders"] for v in dist_acc.values())
        sku_tot_nq = sum(v["net_quantity"] for v in dist_acc.values())
        sku_tot_rsp = sum(v["total_rsp"] for v in dist_acc.values())
        sku_tot_sp = sum(v["total_selling_price"] for v in dist_acc.values())
        sku_tot_pd = sum(v["platform_discount"] for v in dist_acc.values())
        sku_tot_sd = sum(v["seller_discount"] for v in dist_acc.values())
        nat_sku_share = (sku_tot_nmv / brand_total_nmv) if brand_total_nmv > 0 else 0.0

        districts_out: list[dict[str, Any]] = []
        tier_acc: dict[str, dict[str, float]] = {
            "Jabodetabek": defaultdict(float),
            "Java (Non-Jabo)": defaultdict(float),
            "Ex-Java": defaultdict(float),
        }
        prov_acc: dict[str, dict[str, Any]] = {}

        for code, slot in dist_acc.items():
            nmv = slot["nmv"]
            gmv = slot["gmv"]
            no = slot["net_orders"]
            nq = slot["net_quantity"]
            rsp = slot["total_rsp"]
            sp = slot["total_selling_price"]
            pd = slot["platform_discount"]
            sd = slot["seller_discount"]
            prev_nmv = prev_by_dist.get(code, 0.0)
            prov = slot["province"]
            tier = _classify_tier(code, prov)

            brand_city_nmv = float(brand_city_map.get(code, {}).get("nmv") or 0.0)
            city_sku_share = (nmv / brand_city_nmv) if brand_city_nmv > 0 else 0.0
            pen_idx = (city_sku_share / nat_sku_share) if nat_sku_share > 0 else 1.0
            expected_nmv = brand_city_nmv * nat_sku_share
            upside = max(0.0, expected_nmv - nmv) if brand_city_nmv > 0 else 0.0

            cancel_pct = max(0.0, (gmv - nmv) / gmv * 100.0) if gmv > 0 else 0.0
            rsp_real = (sp / rsp * 100.0) if rsp > 0 else 0.0
            sd_pct = (sd / nmv * 100.0) if nmv > 0 else 0.0
            pd_pct = (pd / nmv * 100.0) if nmv > 0 else 0.0

            plats = [
                {
                    "platform": p,
                    "nmv": round(p_nmv, 2),
                    "share_pct": round((p_nmv / nmv * 100.0) if nmv > 0 else 0.0, 1),
                }
                for p, p_nmv in sorted(slot["plat_map"].items(), key=lambda kv: kv[1], reverse=True)
            ]

            districts_out.append(
                {
                    "code": code,
                    "name": slot["name"],
                    "province": prov,
                    "province_short": PROVINCE_SHORT_LABEL.get(prov, prov),
                    "geo_prov": PROVINCE_TO_GEOJSON.get(prov, prov),
                    "tier": tier,
                    "nmv": round(nmv, 2),
                    "prev_nmv": round(prev_nmv, 2),
                    "nmv_growth": round(calc_growth(nmv, prev_nmv), 1) if prev_nmv > 0 else None,
                    "share_pct": round((nmv / sku_tot_nmv * 100.0) if sku_tot_nmv > 0 else 0.0, 2),
                    "brand_city_nmv": round(brand_city_nmv, 2),
                    "city_sku_share_pct": round(city_sku_share * 100.0, 2),
                    "penetration_index": round(pen_idx, 2),
                    "est_whitespace_nmv": round(upside, 2),
                    "gmv": round(gmv, 2),
                    "net_orders": no,
                    "net_quantity": round(nq, 0),
                    "aov": round((nmv / no) if no > 0 else 0.0, 2),
                    "cancel_rate_pct": round(cancel_pct, 1),
                    "price_realization_pct": round(rsp_real, 1),
                    "seller_disc_pct": round(sd_pct, 1),
                    "plat_disc_pct": round(pd_pct, 1),
                    "platforms": plats,
                }
            )

            tb = tier_acc[tier]
            tb["nmv"] += nmv
            tb["prev_nmv"] += prev_nmv
            tb["gmv"] += gmv
            tb["rsp"] += rsp
            tb["sp"] += sp
            tb["count"] += 1 if nmv > 0 else 0

            if prov not in prov_acc:
                prov_acc[prov] = {
                    "province": prov,
                    "name": PROVINCE_SHORT_LABEL.get(prov, prov),
                    "geo_name": PROVINCE_TO_GEOJSON.get(prov, prov),
                    "districts": 0,
                    "nmv": 0.0,
                    "prev_nmv": 0.0,
                    "gmv": 0.0,
                    "net_orders": 0,
                    "net_quantity": 0.0,
                    "rsp": 0.0,
                    "sp": 0.0,
                    "brand_nmv": 0.0,
                }
            pb = prov_acc[prov]
            pb["districts"] += 1
            pb["nmv"] += nmv
            pb["prev_nmv"] += prev_nmv
            pb["gmv"] += gmv
            pb["net_orders"] += no
            pb["net_quantity"] += nq
            pb["rsp"] += rsp
            pb["sp"] += sp
            pb["brand_nmv"] += brand_city_nmv

        districts_out.sort(key=lambda x: x["nmv"], reverse=True)
        active_districts = sum(1 for d in districts_out if d["nmv"] > 0)
        top10_share = round(sum(d["share_pct"] for d in districts_out[:10]), 1)

        tier_split = []
        for tname in ("Jabodetabek", "Java (Non-Jabo)", "Ex-Java"):
            tb = tier_acc[tname]
            nmv = tb["nmv"]
            gmv = tb["gmv"]
            pnmv = tb["prev_nmv"]
            tier_split.append(
                {
                    "tier": tname,
                    "districts": int(tb["count"]),
                    "nmv": round(nmv, 2),
                    "share_pct": round((nmv / sku_tot_nmv * 100.0) if sku_tot_nmv > 0 else 0.0, 1),
                    "nmv_growth": round(calc_growth(nmv, pnmv), 1) if pnmv > 0 else None,
                    "cancel_rate_pct": round(max(0.0, (gmv - nmv) / gmv * 100.0) if gmv > 0 else 0.0, 1),
                    "price_realization_pct": round((tb["sp"] / tb["rsp"] * 100.0) if tb["rsp"] > 0 else 0.0, 1),
                }
            )

        provinces_out = []
        for prov, pb in prov_acc.items():
            nmv = pb["nmv"]
            gmv = pb["gmv"]
            bnmv = pb["brand_nmv"]
            pshare = (nmv / bnmv) if bnmv > 0 else 0.0
            provinces_out.append(
                {
                    "province": prov,
                    "name": pb["name"],
                    "geo_name": pb["geo_name"],
                    "districts": pb["districts"],
                    "nmv": round(nmv, 2),
                    "share_pct": round((nmv / sku_tot_nmv * 100.0) if sku_tot_nmv > 0 else 0.0, 2),
                    "nmv_growth": round(calc_growth(nmv, pb["prev_nmv"]), 1) if pb["prev_nmv"] > 0 else None,
                    "net_orders": pb["net_orders"],
                    "cancel_rate_pct": round(max(0.0, (gmv - nmv) / gmv * 100.0) if gmv > 0 else 0.0, 1),
                    "price_realization_pct": round((pb["sp"] / pb["rsp"] * 100.0) if pb["rsp"] > 0 else 0.0, 1),
                    "penetration_index": round((pshare / nat_sku_share) if nat_sku_share > 0 else 1.0, 2),
                }
            )
        provinces_out.sort(key=lambda x: x["nmv"], reverse=True)

        # Build White-Space cities across Top 40 Brand Cities (including cities with 0 SKU sales!)
        top_brand_cities = sorted(brand_city_map.values(), key=lambda x: x["nmv"], reverse=True)[:40]
        dist_by_code = {d["code"]: d for d in districts_out}
        whitespace_cities = []
        for bc in top_brand_cities:
            code = bc["district_code"]
            b_nmv = float(bc["nmv"] or 0.0)
            if b_nmv <= 0:
                continue
            d_hit = dist_by_code.get(code)
            s_nmv = d_hit["nmv"] if d_hit else 0.0
            c_share = s_nmv / b_nmv
            pen = (c_share / nat_sku_share) if nat_sku_share > 0 else 0.0
            upside = max(0.0, b_nmv * nat_sku_share - s_nmv)
            if pen < 0.85 and upside > 0:
                prov = bc["province"]
                whitespace_cities.append(
                    {
                        "code": code,
                        "name": bc["district_clean"],
                        "province": PROVINCE_SHORT_LABEL.get(prov, prov),
                        "tier": _classify_tier(code, prov),
                        "brand_city_nmv": round(b_nmv, 2),
                        "sku_city_nmv": round(s_nmv, 2),
                        "penetration_index": round(pen, 2),
                        "est_whitespace_nmv": round(upside, 2),
                        "zero_sales": s_nmv <= 0,
                    }
                )
        whitespace_cities.sort(key=lambda x: x["est_whitespace_nmv"], reverse=True)
        whitespace_cities = whitespace_cities[:12]

        # Strongholds: top meaningful cities where SKU over-indexes
        min_sh = max(sku_tot_nmv * 0.005, 500_000.0)
        sh_pool = [d for d in districts_out if d["nmv"] >= min_sh] or districts_out[:12]
        stronghold_cities = sorted(sh_pool, key=lambda x: (x["penetration_index"], x["nmv"]), reverse=True)[:10]

        national_platforms = [
            {
                "platform": p,
                "nmv": round(v, 2),
                "share_pct": round((v / sku_tot_nmv * 100.0) if sku_tot_nmv > 0 else 0.0, 1),
            }
            for p, v in sorted(plat_nat.items(), key=lambda kv: kv[1], reverse=True)
        ]

        return {
            "has_data": True,
            "mode": "sku_geo_map",
            "comp_type": comp_type,
            "period_label": f"{start_dt.strftime('%d %b %Y')} – {end_dt.strftime('%d %b %Y')}",
            "sku": {
                "sku_code": sku_code,
                "product_name": product_name,
                "brand": sku_brand,
                "nmv": round(sku_tot_nmv, 2),
                "prev_nmv": round(sku_tot_prev_nmv, 2),
                "nmv_growth": round(calc_growth(sku_tot_nmv, sku_tot_prev_nmv), 1) if sku_tot_prev_nmv > 0 else None,
                "brand_share_pct": round(nat_sku_share * 100.0, 2),
                "active_districts": active_districts,
                "brand_active_districts": brand_active_districts,
                "total_districts": TOTAL_INDONESIA_DISTRICTS,
                "coverage_vs_brand_pct": round((active_districts / brand_active_districts * 100.0) if brand_active_districts > 0 else 0.0, 1),
                "top10_share_pct": top10_share,
                "net_orders": sku_tot_no,
                "net_quantity": round(sku_tot_nq, 0),
                "aov": round((sku_tot_nmv / sku_tot_no) if sku_tot_no > 0 else 0.0, 2),
                "cancel_rate_pct": round(max(0.0, (sku_tot_gmv - sku_tot_nmv) / sku_tot_gmv * 100.0) if sku_tot_gmv > 0 else 0.0, 1),
                "price_realization_pct": round((sku_tot_sp / sku_tot_rsp * 100.0) if sku_tot_rsp > 0 else 0.0, 1),
                "seller_disc_pct": round((sku_tot_sd / sku_tot_nmv * 100.0) if sku_tot_nmv > 0 else 0.0, 1),
                "plat_disc_pct": round((sku_tot_pd / sku_tot_nmv * 100.0) if sku_tot_nmv > 0 else 0.0, 1),
                "total_whitespace_upside": round(sum(w["est_whitespace_nmv"] for w in whitespace_cities), 2),
                "platforms": national_platforms,
            },
            "tier_split": tier_split,
            "districts": districts_out,
            "provinces": provinces_out,
            "whitespace_cities": whitespace_cities,
            "stronghold_cities": stronghold_cities,
        }

    if mode == "sku_whitespace":
        if not sku_code:
            return {"has_data": False, "mode": "sku_whitespace"}

        # Total brand NMV across all mapped districts + top 30 cities by brand NMV
        nat_tot = float(sum_qs.aggregate(v=Sum("total_nmv")).get("v") or 0.0)
        sku_nat_row = sku_qs.filter(sku_code=sku_code).aggregate(
            nmv=Sum("total_nmv"),
            net_orders=Sum("net_orders"),
            net_quantity=Sum("net_quantity"),
            total_rsp=Sum("total_rsp"),
            total_selling_price=Sum("total_selling_price"),
        )
        sku_nat_nmv = float(sku_nat_row.get("nmv") or 0.0)
        if sku_nat_nmv <= 0 or nat_tot <= 0:
            return {"has_data": False, "mode": "sku_whitespace"}

        sku_name_row = (
            sku_qs.filter(sku_code=sku_code)
            .values("product_name")
            .first()
        )
        product_name = (sku_name_row.get("product_name") if sku_name_row else sku_code) or sku_code
        nat_sku_share = sku_nat_nmv / nat_tot  # 0..1

        # Top 35 major districts by overall brand NMV
        city_totals = _merge_district_rows(_agg_districts(sum_qs))
        top_cities = sorted(city_totals.values(), key=lambda x: x["nmv"], reverse=True)[:35]
        top_codes = [c["district_code"] for c in top_cities]

        # This SKU's sales in those top 35 cities
        sku_city_rows = list(
            sku_qs.filter(sku_code=sku_code, district_code__in=top_codes)
            .values("district_code")
            .annotate(
                nmv=Sum("total_nmv"),
                net_orders=Sum("net_orders"),
                net_quantity=Sum("net_quantity"),
                total_rsp=Sum("total_rsp"),
                total_selling_price=Sum("total_selling_price"),
            )
        )
        sku_by_city = {r["district_code"]: r for r in sku_city_rows}

        rows = []
        for c in top_cities:
            code = c["district_code"]
            brand_city_nmv = float(c["nmv"] or 0.0)
            if brand_city_nmv <= 0:
                continue
            sc = sku_by_city.get(code)
            sku_city_nmv = float(sc.get("nmv") or 0.0) if sc else 0.0
            sku_orders = int(sc.get("net_orders") or 0) if sc else 0
            rsp = float(sc.get("total_rsp") or 0.0) if sc else 0.0
            sp = float(sc.get("total_selling_price") or 0.0) if sc else 0.0
            city_sku_share = sku_city_nmv / brand_city_nmv
            pen_idx = (city_sku_share / nat_sku_share) if nat_sku_share > 0 else 0.0
            expected_nmv = brand_city_nmv * nat_sku_share
            upside = max(0.0, expected_nmv - sku_city_nmv)
            prov = c["province"]
            rows.append(
                {
                    "code": code,
                    "name": c["district_clean"],
                    "province": PROVINCE_SHORT_LABEL.get(prov, prov),
                    "tier": _classify_tier(code, prov),
                    "brand_city_nmv": round(brand_city_nmv, 2),
                    "sku_city_nmv": round(sku_city_nmv, 2),
                    "sku_orders": sku_orders,
                    "city_sku_share_pct": round(city_sku_share * 100.0, 2),
                    "penetration_index": round(pen_idx, 2),
                    "est_whitespace_nmv": round(upside, 2),
                    "price_realization_pct": round((sp / rsp * 100.0) if rsp > 0 else 0.0, 1),
                }
            )

        whitespace = sorted(
            [r for r in rows if r["penetration_index"] < 0.85 and r["est_whitespace_nmv"] > 0],
            key=lambda x: x["est_whitespace_nmv"],
            reverse=True,
        )[:12]
        strongholds = sorted(
            [r for r in rows if r["sku_city_nmv"] > 0],
            key=lambda x: (x["penetration_index"], x["sku_city_nmv"]),
            reverse=True,
        )[:8]

        tot_rsp = float(sku_nat_row.get("total_rsp") or 0.0)
        tot_sp = float(sku_nat_row.get("total_selling_price") or 0.0)

        return {
            "has_data": True,
            "mode": "sku_whitespace",
            "sku": {
                "sku_code": sku_code,
                "product_name": product_name,
                "national_nmv": round(sku_nat_nmv, 2),
                "national_share_pct": round(nat_sku_share * 100.0, 2),
                "national_orders": int(sku_nat_row.get("net_orders") or 0),
                "price_realization_pct": round((tot_sp / tot_rsp * 100.0) if tot_rsp > 0 else 0.0, 1),
                "total_whitespace_upside": round(sum(r["est_whitespace_nmv"] for r in whitespace), 2),
            },
            "whitespace_cities": whitespace,
            "stronghold_cities": strongholds,
        }

    # Default mode == "district": Inspector + Local Hero SKUs for a specific district_code
    if not district_code:
        return {"has_data": False, "mode": "district"}

    d_rows = list(
        sum_qs.filter(district_code=district_code)
        .values("platform")
        .annotate(
            nmv=Sum("total_nmv"),
            gmv=Sum("total_gmv"),
            net_orders=Sum("net_orders"),
            gross_orders=Sum("gross_orders"),
            net_quantity=Sum("net_quantity"),
            unique_buyers=Sum("unique_buyers"),
            platform_discount=Sum("platform_discount"),
            seller_discount=Sum("seller_discount"),
            platform_voucher=Sum("total_platform_voucher"),
            seller_voucher=Sum("total_seller_voucher"),
        )
        .order_by("-nmv")
    )
    if not d_rows:
        return {"has_data": False, "mode": "district"}

    city_tot_nmv = sum(float(r.get("nmv") or 0.0) for r in d_rows)
    platforms = []
    for r in d_rows:
        m = _calc_geo_row_metrics(r)
        platforms.append(
            {
                "platform": r.get("platform") or "Other",
                "share_pct": round((m["nmv"] / city_tot_nmv * 100.0) if city_tot_nmv > 0 else 0.0, 1),
                **m,
            }
        )

    # Top 15 SKUs in this district
    city_skus = list(
        sku_qs.filter(district_code=district_code)
        .values("sku_code", "product_name")
        .annotate(
            nmv=Sum("total_nmv"),
            gmv=Sum("total_gmv"),
            net_orders=Sum("net_orders"),
            net_quantity=Sum("net_quantity"),
            total_rsp=Sum("total_rsp"),
            total_selling_price=Sum("total_selling_price"),
            platform_discount=Sum("platform_discount"),
            seller_discount=Sum("seller_discount"),
        )
        .order_by("-nmv")[:15]
    )

    # Compute national share for ONLY these 15 SKUs (ultra fast!) to derive Local Affinity Index
    top15_codes = [s["sku_code"] for s in city_skus]
    nat_tot_nmv = float(sum_qs.aggregate(v=Sum("total_nmv")).get("v") or 0.0)
    nat_sku_map: dict[str, float] = {}
    if top15_codes and nat_tot_nmv > 0:
        for r in (
            sku_qs.filter(sku_code__in=top15_codes)
            .values("sku_code")
            .annotate(nmv=Sum("total_nmv"))
        ):
            nat_sku_map[r["sku_code"]] = float(r.get("nmv") or 0.0)

    sku_out = []
    for s in city_skus:
        snmv = float(s.get("nmv") or 0.0)
        sgmv = float(s.get("gmv") or 0.0)
        rsp = float(s.get("total_rsp") or 0.0)
        sp = float(s.get("total_selling_price") or 0.0)
        sd = float(s.get("seller_discount") or 0.0)
        city_share = (snmv / city_tot_nmv * 100.0) if city_tot_nmv > 0 else 0.0
        nat_nmv = nat_sku_map.get(s["sku_code"], 0.0)
        nat_share = (nat_nmv / nat_tot_nmv * 100.0) if nat_tot_nmv > 0 else 0.0
        affinity = (city_share / nat_share) if nat_share > 0.01 else 1.0
        sku_out.append(
            {
                "sku_code": s["sku_code"],
                "product_name": (s.get("product_name") or s["sku_code"]).strip(),
                "nmv": round(snmv, 2),
                "city_share_pct": round(city_share, 2),
                "national_share_pct": round(nat_share, 2),
                "local_affinity": round(affinity, 2),
                "net_orders": int(s.get("net_orders") or 0),
                "net_quantity": round(float(s.get("net_quantity") or 0.0), 0),
                "cancel_rate_pct": round(max(0.0, (sgmv - snmv) / sgmv * 100.0) if sgmv > 0 else 0.0, 1),
                "price_realization_pct": round((sp / rsp * 100.0) if rsp > 0 else 0.0, 1),
                "seller_disc_pct": round((sd / snmv * 100.0) if snmv > 0 else 0.0, 1),
            }
        )

    meta = (
        sum_qs.filter(district_code=district_code)
        .values("district_clean", "province")
        .first()
    ) or {}
    prov = meta.get("province") or "Other"

    # Daily / Monthly mini trend for this district inside the Inspector
    span_d = (end_dt - start_dt).days + 1
    d_qs = sum_qs.filter(district_code=district_code)
    if span_d <= 45:
        d_tr_raw = list(
            d_qs.values("date")
            .annotate(nmv=Sum("total_nmv"), gmv=Sum("total_gmv"), net_orders=Sum("net_orders"))
            .order_by("date")
        )
        d_trend = [
            {
                "label": r["date"].strftime("%d %b"),
                "nmv": round(float(r.get("nmv") or 0.0), 2),
                "cancel_rate_pct": round(
                    max(0.0, (float(r.get("gmv") or 0.0) - float(r.get("nmv") or 0.0)) / float(r.get("gmv") or 1.0) * 100.0)
                    if float(r.get("gmv") or 0.0) > 0 else 0.0,
                    1,
                ),
                "net_orders": int(r.get("net_orders") or 0),
            }
            for r in d_tr_raw
        ]
    else:
        d_tr_raw = list(
            d_qs.annotate(bucket=TruncMonth("date"))
            .values("bucket")
            .annotate(nmv=Sum("total_nmv"), gmv=Sum("total_gmv"), net_orders=Sum("net_orders"))
            .order_by("bucket")
        )
        d_trend = [
            {
                "label": r["bucket"].strftime("%b %Y"),
                "nmv": round(float(r.get("nmv") or 0.0), 2),
                "cancel_rate_pct": round(
                    max(0.0, (float(r.get("gmv") or 0.0) - float(r.get("nmv") or 0.0)) / float(r.get("gmv") or 1.0) * 100.0)
                    if float(r.get("gmv") or 0.0) > 0 else 0.0,
                    1,
                ),
                "net_orders": int(r.get("net_orders") or 0),
            }
            for r in d_tr_raw
        ]

    return {
        "has_data": True,
        "mode": "district",
        "district": {
            "code": district_code,
            "name": meta.get("district_clean") or district_code,
            "province": PROVINCE_SHORT_LABEL.get(prov, prov),
            "tier": _classify_tier(district_code, prov),
            "nmv": round(city_tot_nmv, 2),
        },
        "platforms": platforms,
        "daily_trend": d_trend,
        "top_skus": sku_out,
    }
