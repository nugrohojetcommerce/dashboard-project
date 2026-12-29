from __future__ import annotations

import calendar
import operator
from collections import defaultdict
from datetime import date, datetime, timedelta
from functools import lru_cache, reduce
from typing import Any

from dateutil.relativedelta import relativedelta
from django.db.models import Max, Q, Sum
from django.utils import timezone

from dashboard.models import User, UserBrand
from .models import OrderMartSummary, CancelMartSummary


@lru_cache(maxsize=256)
def get_user_brands_cached(user_id: int) -> tuple[str, ...]:
    return tuple(
        UserBrand.objects.filter(user_id=user_id)
        .exclude(brand__name__iexact="Finetoday")
        .values_list("brand__name", flat=True)
    )

@lru_cache(maxsize=1)
def get_all_brand_variants() -> list[str]:
    return list(
        OrderMartSummary.objects.exclude(brand__isnull=True)
        .exclude(brand="")
        .values_list("brand", flat=True)
        .distinct()
    )


def get_user_brands(user: User) -> list[str]:
    if not user.is_authenticated:
        return []
    if user.is_superuser:
        return sorted(get_all_brand_variants())
    user_brands = get_user_brands_cached(user.id)
    if not user_brands:
        return []
    return sorted(
        [
            brand
            for brand in get_all_brand_variants()
            if any(
                brand.lower().startswith(user_brand.lower())
                for user_brand in user_brands
            )
        ]
    )


def get_brand_variants(user: User) -> list[str]:
    return get_user_brands(user)


def apply_brand_access_filter(queryset, user: User):
    """Filter queryset to only brands user has access to (prefix match or exact)."""
    if not user.is_authenticated:
        return queryset.none()
    if user.is_superuser:
        return queryset
    user_brands = get_user_brands(user)
    if not user_brands:
        return queryset.none()
    return queryset.filter(brand__in=user_brands)


def get_filter_options(user: User) -> dict[str, Any]:
    """Retrieve distinct dropdown options for filters and latest available date."""
    base_qs = apply_brand_access_filter(OrderMartSummary.objects.all(), user)

    # Cutoff defaults to yesterday (H-1) because today is still ongoing / incomplete
    completed_yesterday = timezone.localdate() - timedelta(days=1)
    max_d = base_qs.aggregate(max_d=Max("create_order_date_time_date"))["max_d"]
    if max_d:
        latest_date = min(max_d, completed_yesterday)
    else:
        latest_date = completed_yesterday

    brand_groups = sorted(
        list(
            base_qs.exclude(brand_group__isnull=True)
            .exclude(brand_group="")
            .values_list("brand_group", flat=True)
            .distinct()
        )
    )

    brands = get_user_brands(user)

    platforms = sorted(
        list(
            base_qs.exclude(platform__isnull=True)
            .exclude(platform="")
            .values_list("platform", flat=True)
            .distinct()
        )
    )

    min_date = date(2025, 1, 1)
    default_start_date = max(min_date, latest_date.replace(day=1))

    return {
        "min_date": min_date.isoformat(),
        "latest_date": latest_date.isoformat(),
        "default_start_date": default_start_date.isoformat(),
        "default_end_date": latest_date.isoformat(),
        "brand_groups": brand_groups,
        "brands": brands,
        "platforms": platforms,
    }


def _parse_iso_date(date_str: str | None) -> date | None:
    if not date_str:
        return None
    try:
        return datetime.strptime(str(date_str).strip(), "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


def resolve_summary_date_window(
    latest_date: date,
    start_date_str: str | None = None,
    end_date_str: str | None = None,
    as_of_date_str: str | None = None,
    preset: str | None = None,
) -> dict[str, Any]:
    """
    Resolve Sales Summary date window & comparison baseline.
    Supports both custom [start_date, end_date] + presets AND legacy as_of_date.
    Comparison logic mirrors Sales Analytics (<=31d or monthly preset -> M-1; >31d -> preceding P-ND).
    """
    preset_lower = (preset or "").strip().lower()
    s_parsed = _parse_iso_date(start_date_str)
    e_parsed = _parse_iso_date(end_date_str)
    as_of_parsed = _parse_iso_date(as_of_date_str)

    if s_parsed or e_parsed:
        end_d = e_parsed or latest_date
        start_d = s_parsed or end_d.replace(day=1)
    elif as_of_parsed:
        end_d = as_of_parsed
        start_d = end_d.replace(day=1)
    else:
        end_d = latest_date
        start_d = end_d.replace(day=1)

    if end_d < start_d:
        start_d, end_d = end_d, start_d

    num_days = (end_d - start_d).days + 1
    _, max_curr_day = calendar.monthrange(start_d.year, start_d.month)
    is_same_month = (start_d.year == end_d.year and start_d.month == end_d.month)
    is_full_month = (start_d.day == 1 and is_same_month and end_d.day == max_curr_day)
    is_month_start_same_m = (start_d.day == 1 and is_same_month)

    if preset_lower in ("mtd", "this_month"):
        is_mtd = True
    elif preset_lower in ("7d", "14d", "30d", "last_month", "prev_month", "custom"):
        is_mtd = False
    else:
        # Infer MTD when no explicit non-MTD preset: starts on 1st of same month and isn't a finished past full month
        is_mtd = bool(is_month_start_same_m and not (is_full_month and end_d < latest_date))

    # Comparison period: exact same rules as Sales Analytics
    if num_days <= 31 or preset_lower in ("mtd", "this_month", "last_month", "prev_month", "7d", "14d", "30d", "1d"):
        prev_start_d = start_d - relativedelta(months=1)
        prev_end_d = end_d - relativedelta(months=1)
        if is_full_month:
            prev_start_d = prev_start_d.replace(day=1)
            _, max_prev_day = calendar.monthrange(prev_start_d.year, prev_start_d.month)
            prev_end_d = prev_start_d.replace(day=max_prev_day)
        elif is_month_start_same_m:
            prev_start_d = prev_start_d.replace(day=1)
            _, max_prev_day = calendar.monthrange(prev_start_d.year, prev_start_d.month)
            prev_end_d = prev_start_d.replace(day=min(end_d.day, max_prev_day))
        comp_type = "M-1"
        if prev_start_d == prev_end_d:
            comp_label = f"M-1 ({prev_start_d.strftime('%d %b %Y')})"
        else:
            comp_label = f"M-1 ({prev_start_d.strftime('%d %b %Y')} – {prev_end_d.strftime('%d %b %Y')})"
    else:
        prev_end_d = start_d - timedelta(days=1)
        prev_start_d = start_d - timedelta(days=num_days)
        comp_type = f"P-{num_days}D"
        comp_label = f"Prev {num_days}D ({prev_start_d.strftime('%d %b %Y')} – {prev_end_d.strftime('%d %b %Y')})"

    prev_num_days = (prev_end_d - prev_start_d).days + 1
    prev_day = end_d - timedelta(days=1)
    prev_7d_start = end_d - timedelta(days=7)
    prev_7d_end = end_d - timedelta(days=1)
    prev_month_day = end_d - relativedelta(months=1)

    if is_mtd:
        period_label = f"MTD {start_d.strftime('%d %b')}–{end_d.strftime('%d %b %Y')}"
    elif start_d == end_d:
        period_label = end_d.strftime("%d %b %Y")
    elif start_d.year == end_d.year:
        period_label = f"{start_d.strftime('%d %b')}–{end_d.strftime('%d %b %Y')} ({num_days}d)"
    else:
        period_label = f"{start_d.strftime('%d %b %Y')}–{end_d.strftime('%d %b %Y')} ({num_days}d)"

    return {
        "start_d": start_d,
        "end_d": end_d,
        "prev_start_d": prev_start_d,
        "prev_end_d": prev_end_d,
        "prev_day": prev_day,
        "prev_7d_start": prev_7d_start,
        "prev_7d_end": prev_7d_end,
        "prev_month_day": prev_month_day,
        "is_mtd": is_mtd,
        "num_days": num_days,
        "prev_num_days": prev_num_days,
        "comp_type": comp_type,
        "comp_label": comp_label,
        "period_label": period_label,
        "date_meta": {
            "is_mtd": is_mtd,
            "mode": "mtd" if is_mtd else "period",
            "preset": preset_lower or ("mtd" if is_mtd else "custom"),
            "start_date": start_d.isoformat(),
            "end_date": end_d.isoformat(),
            "num_days": num_days,
            "prev_start_date": prev_start_d.isoformat(),
            "prev_end_date": prev_end_d.isoformat(),
            "prev_num_days": prev_num_days,
            "comp_type": comp_type,
            "comp_label": comp_label,
            "period_label": period_label,
            "today_date": end_d.isoformat(),
            "prev_day_date": prev_day.isoformat(),
            "prev_7d_start": prev_7d_start.isoformat(),
            "prev_7d_end": prev_7d_end.isoformat(),
            "prev_month_day": prev_month_day.isoformat(),
        },
    }


def calc_growth(curr: float | int | None, base: float | int | None) -> float | None:
    if curr is None or base is None or base == 0:
        return None
    return round(((curr - base) / base) * 100, 2)


def calc_derived_metrics(d: dict[str, float]) -> dict[str, float]:
    """Computes CVR, CR, ABS, AOV, ASP, Target Achievement from raw metrics dict."""
    nmv = d.get("total_nmv", 0.0)
    gmv = d.get("total_gmv", 0.0)
    target = d.get("target", 0.0)
    net_order = d.get("net_orders", 0.0)
    gross_order = d.get("gross_orders", 0.0)
    net_qty = d.get("net_quantity", 0.0)
    gross_qty = d.get("gross_quantity", 0.0)
    page_view = d.get("page_view", 0.0)
    visitors = d.get("visitors", 0.0)
    v_plat = d.get("total_platform_voucher", 0.0)
    v_seller = d.get("total_seller_voucher", 0.0)
    d_plat = d.get("platform_discount", 0.0)
    d_seller = d.get("seller_discount", 0.0)

    cvr = (net_order / visitors * 100) if visitors > 0 else 0.0
    cr = ((gross_order - net_order) / gross_order * 100) if gross_order > 0 else 0.0
    abs_val = (net_qty / net_order) if net_order > 0 else 0.0
    aov = (nmv / net_order) if net_order > 0 else 0.0
    asp = (nmv / net_qty) if net_qty > 0 else 0.0
    target_ach = (nmv / target * 100) if target > 0 else 0.0

    return {
        "target": target,
        "nmv": nmv,
        "gmv": gmv,
        "voucher_paid_by_platform": v_plat,
        "voucher_paid_by_seller": v_seller,
        "discount_from_platform": d_plat,
        "discount_from_seller": d_seller,
        "net_order": net_order,
        "gross_order": gross_order,
        "net_quantity": net_qty,
        "gross_quantity": gross_qty,
        "page_views": page_view,
        "visitors": visitors,
        "cvr": round(cvr, 2),
        "cr": round(cr, 2),
        "abs": round(abs_val, 2),
        "aov": round(aov, 0),
        "asp": round(asp, 0),
        "target_achievement": round(target_ach, 1),
    }


def get_cancel_summary_data(
    user: User,
    today: date,
    dimension: str = "brand",
    selected_brand_group: str | list[str] | None = None,
    selected_brand: str | list[str] | None = None,
    selected_platform: str | list[str] | None = None,
    gross_orders_mtd: float = 0,
    gross_gmv_mtd: float = 0,
    start_date: date | None = None,
    end_date: date | None = None,
    prev_start_date: date | None = None,
    prev_end_date: date | None = None,
) -> dict[str, Any]:
    """Calculates high-impact cancellation summary metrics & responsibility split for summary page."""
    curr_end = end_date or today
    curr_start = start_date or curr_end.replace(day=1)
    if prev_start_date and prev_end_date:
        prev_month_start = prev_start_date
        prev_month_end = prev_end_date
    else:
        prev_month_start = (curr_end - relativedelta(months=1)).replace(day=1)
        _, max_prev_day = calendar.monthrange(prev_month_start.year, prev_month_start.month)
        prev_month_end = prev_month_start.replace(day=min(curr_end.day, max_prev_day))

    base_qs = CancelMartSummary.objects.all()

    # User brand permissions
    if not user.is_superuser:
        user_brands = get_user_brands(user)
        if user_brands:
            base_qs = base_qs.filter(brand__in=user_brands)
        else:
            return {
                "kpis": {
                    "lost_gmv": 0, "lost_gmv_mom": None,
                    "lost_orders": 0, "lost_orders_mom": None,
                    "lost_qty": 0, "cancel_rate_orders": 0.0, "cancel_rate_gmv": 0.0,
                    "seller_lost_gmv": 0, "seller_lost_gmv_mom": None, "seller_lost_orders": 0,
                    "avoidable_loss_pct": 0.0, "buyer_lost_gmv": 0, "buyer_lost_orders": 0,
                    "logistics_lost_gmv": 0, "logistics_lost_orders": 0,
                    "system_lost_gmv": 0, "system_lost_orders": 0,
                },
                "responsibility_breakdown": [],
                "top_reasons": [],
                "recovery_simulation": {"seller_lost_gmv": 0, "recovery_30": 0, "recovery_50": 0},
            }

    # Filter dimension / brand / brand_group
    if dimension == "brand_group":
        if selected_brand_group and selected_brand_group != "All":
            if isinstance(selected_brand_group, (list, tuple, set)):
                bg_list = [str(bg).lower().strip() for bg in selected_brand_group if bg and str(bg).lower().strip() != "all"]
                if bg_list:
                    base_qs = base_qs.filter(brand_group__in=bg_list)
            elif "," in selected_brand_group:
                bg_list = [str(bg).lower().strip() for bg in selected_brand_group.split(",") if bg.strip() and str(bg).lower().strip() != "all"]
                if bg_list:
                    base_qs = base_qs.filter(brand_group__in=bg_list)
            else:
                base_qs = base_qs.filter(brand_group=str(selected_brand_group).lower().strip())
    else:
        if selected_brand and selected_brand != "All":
            if isinstance(selected_brand, (list, tuple, set)):
                b_list = [b for b in selected_brand if b and b != "All"]
                if b_list:
                    base_qs = base_qs.filter(brand__in=b_list)
            elif "," in selected_brand:
                b_list = [b.strip() for b in selected_brand.split(",") if b.strip() and b.strip() != "All"]
                if b_list:
                    base_qs = base_qs.filter(brand__in=b_list)
            else:
                base_qs = base_qs.filter(brand=selected_brand)

    # Filter platform
    if selected_platform and selected_platform != "All":
        if isinstance(selected_platform, (list, tuple, set)):
            p_list = [p for p in selected_platform if p and p != "All"]
            if p_list:
                base_qs = base_qs.filter(platform__in=p_list)
        elif "," in selected_platform:
            p_list = [p.strip() for p in selected_platform.split(",") if p.strip() and p.strip() != "All"]
            if p_list:
                base_qs = base_qs.filter(platform__in=p_list)
        else:
            base_qs = base_qs.filter(platform=selected_platform)

    curr_qs = base_qs.filter(date__range=(curr_start, curr_end))
    prev_qs = base_qs.filter(date__range=(prev_month_start, prev_month_end))

    curr_agg = curr_qs.aggregate(
        total_lost_gmv=Sum("gmv"),
        total_lost_orders=Sum("gross_order"),
        total_lost_qty=Sum("gross_quantity"),
        seller_lost_gmv=Sum("gmv", filter=Q(fault_category__icontains="Seller")),
        seller_lost_orders=Sum("gross_order", filter=Q(fault_category__icontains="Seller")),
        buyer_lost_gmv=Sum("gmv", filter=Q(fault_category__icontains="Buyer")),
        buyer_lost_orders=Sum("gross_order", filter=Q(fault_category__icontains="Buyer")),
        logistics_lost_gmv=Sum("gmv", filter=Q(fault_category__icontains="Logistics")),
        logistics_lost_orders=Sum("gross_order", filter=Q(fault_category__icontains="Logistics")),
        system_lost_gmv=Sum("gmv", filter=Q(fault_category__icontains="System")),
        system_lost_orders=Sum("gross_order", filter=Q(fault_category__icontains="System")),
    )

    prev_agg = prev_qs.aggregate(
        total_lost_gmv=Sum("gmv"),
        total_lost_orders=Sum("gross_order"),
        seller_lost_gmv=Sum("gmv", filter=Q(fault_category__icontains="Seller")),
    )

    lost_gmv = float(curr_agg["total_lost_gmv"] or 0)
    lost_orders = float(curr_agg["total_lost_orders"] or 0)
    lost_qty = float(curr_agg["total_lost_qty"] or 0)

    seller_lost_gmv = float(curr_agg["seller_lost_gmv"] or 0)
    seller_lost_orders = float(curr_agg["seller_lost_orders"] or 0)
    buyer_lost_gmv = float(curr_agg["buyer_lost_gmv"] or 0)
    buyer_lost_orders = float(curr_agg["buyer_lost_orders"] or 0)
    logistics_lost_gmv = float(curr_agg["logistics_lost_gmv"] or 0)
    logistics_lost_orders = float(curr_agg["logistics_lost_orders"] or 0)
    system_lost_gmv = float(curr_agg["system_lost_gmv"] or 0)
    system_lost_orders = float(curr_agg["system_lost_orders"] or 0)

    prev_lost_gmv = float(prev_agg["total_lost_gmv"] or 0)
    prev_lost_orders = float(prev_agg["total_lost_orders"] or 0)
    prev_seller_lost_gmv = float(prev_agg["seller_lost_gmv"] or 0)

    cancel_rate_orders = round(lost_orders / gross_orders_mtd * 100, 2) if gross_orders_mtd > 0 else 0.0
    cancel_rate_gmv = round(lost_gmv / gross_gmv_mtd * 100, 2) if gross_gmv_mtd > 0 else 0.0

    cat_rows = (
        curr_qs.values("fault_category")
        .annotate(lost_gmv=Sum("gmv"), lost_orders=Sum("gross_order"))
        .order_by("-lost_gmv")
    )
    responsibility_breakdown = []
    for c in cat_rows:
        c_gmv = float(c["lost_gmv"] or 0)
        c_ord = float(c["lost_orders"] or 0)
        c_name = c["fault_category"] or "Unknown"
        share = round(c_gmv / lost_gmv * 100, 1) if lost_gmv > 0 else 0.0
        responsibility_breakdown.append({
            "category": c_name,
            "lost_gmv": c_gmv,
            "lost_orders": c_ord,
            "share_pct": share,
        })

    reason_rows = (
        curr_qs.values("std_reason", "fault_category")
        .annotate(lost_gmv=Sum("gmv"), lost_orders=Sum("gross_order"), lost_qty=Sum("gross_quantity"))
        .order_by("-lost_gmv")[:5]
    )
    top_reasons = []
    for r in reason_rows:
        r_gmv = float(r["lost_gmv"] or 0)
        r_ord = float(r["lost_orders"] or 0)
        r_qty = float(r["lost_qty"] or 0)
        share = round(r_gmv / lost_gmv * 100, 1) if lost_gmv > 0 else 0.0
        top_reasons.append({
            "std_reason": r["std_reason"] or "Others / Unmapped",
            "fault_category": r["fault_category"] or "Unknown",
            "lost_gmv": r_gmv,
            "lost_orders": r_ord,
            "lost_qty": r_qty,
            "share_pct": share,
        })

    return {
        "kpis": {
            "lost_gmv": lost_gmv,
            "prev_lost_gmv": prev_lost_gmv,
            "lost_gmv_mom": calc_growth(lost_gmv, prev_lost_gmv),
            "lost_orders": lost_orders,
            "prev_lost_orders": prev_lost_orders,
            "lost_orders_mom": calc_growth(lost_orders, prev_lost_orders),
            "lost_qty": lost_qty,
            "cancel_rate_orders": cancel_rate_orders,
            "cancel_rate_gmv": cancel_rate_gmv,
            "seller_lost_gmv": seller_lost_gmv,
            "prev_seller_lost_gmv": prev_seller_lost_gmv,
            "seller_lost_gmv_mom": calc_growth(seller_lost_gmv, prev_seller_lost_gmv),
            "seller_lost_orders": seller_lost_orders,
            "avoidable_loss_pct": round(seller_lost_gmv / lost_gmv * 100, 1) if lost_gmv > 0 else 0.0,
            "buyer_lost_gmv": buyer_lost_gmv,
            "buyer_lost_orders": buyer_lost_orders,
            "logistics_lost_gmv": logistics_lost_gmv,
            "logistics_lost_orders": logistics_lost_orders,
            "system_lost_gmv": system_lost_gmv,
            "system_lost_orders": system_lost_orders,
        },
        "responsibility_breakdown": responsibility_breakdown,
        "top_reasons": top_reasons,
        "recovery_simulation": {
            "seller_lost_gmv": seller_lost_gmv,
            "recovery_30": round(seller_lost_gmv * 0.3),
            "recovery_50": round(seller_lost_gmv * 0.5),
        },
    }


def get_summary_performance_data(
    user: User,
    as_of_date_str: str | None = None,
    selected_brand_group: str | list[str] | None = None,
    selected_brand: str | list[str] | None = None,
    selected_platform: str | list[str] | None = None,
    dimension: str = "brand",
    start_date_str: str | None = None,
    end_date_str: str | None = None,
    preset: str | None = None,
) -> dict[str, Any]:
    """Core calculation engine for Brand Performance v2 Summary matrix (MTD + Custom Period adaptive)."""
    if dimension not in ("brand", "brand_group"):
        dimension = "brand"
    is_bg = (dimension == "brand_group")

    base_qs = apply_brand_access_filter(OrderMartSummary.objects.all(), user)

    # 1. Determine latest completed date (defaults to H-1)
    completed_yesterday = timezone.localdate() - timedelta(days=1)
    latest_d = base_qs.aggregate(max_d=Max("create_order_date_time_date"))["max_d"]
    latest_available = min(latest_d, completed_yesterday) if latest_d else completed_yesterday

    win = resolve_summary_date_window(
        latest_date=latest_available,
        start_date_str=start_date_str,
        end_date_str=end_date_str,
        as_of_date_str=as_of_date_str,
        preset=preset,
    )
    start_d: date = win["start_d"]
    today: date = win["end_d"]
    prev_start_d: date = win["prev_start_d"]
    prev_end_d: date = win["prev_end_d"]
    prev_day: date = win["prev_day"]
    prev_7d_start: date = win["prev_7d_start"]
    prev_7d_end: date = win["prev_7d_end"]
    prev_month_day: date = win["prev_month_day"]
    is_mtd: bool = win["is_mtd"]
    num_days: int = win["num_days"]
    prev_num_days: int = win["prev_num_days"]
    date_meta: dict[str, Any] = win["date_meta"]

    # 2. Apply entity/platform filters once
    dim_qs = base_qs
    if selected_brand_group and selected_brand_group != "All":
        if isinstance(selected_brand_group, (list, tuple, set)):
            bg_list = [str(bg).lower().strip() for bg in selected_brand_group if bg and str(bg).lower().strip() != "all"]
            if bg_list:
                dim_qs = dim_qs.filter(brand_group__in=bg_list)
        elif "," in selected_brand_group:
            bg_list = [str(bg).lower().strip() for bg in selected_brand_group.split(",") if bg.strip() and str(bg).lower().strip() != "all"]
            if bg_list:
                dim_qs = dim_qs.filter(brand_group__in=bg_list)
        else:
            dim_qs = dim_qs.filter(brand_group=str(selected_brand_group).lower().strip())

    if not is_bg and selected_brand:
        if isinstance(selected_brand, (list, tuple, set)):
            b_list = [b for b in selected_brand if b and b != "All"]
            if b_list:
                dim_qs = dim_qs.filter(brand__in=b_list)
        elif selected_brand != "All":
            if "," in selected_brand:
                b_list = [b.strip() for b in selected_brand.split(",") if b.strip() and b.strip() != "All"]
                if b_list:
                    dim_qs = dim_qs.filter(brand__in=b_list)
            else:
                dim_qs = dim_qs.filter(brand=selected_brand)

    if selected_platform:
        if isinstance(selected_platform, (list, tuple, set)):
            p_list = [p for p in selected_platform if p and p != "All"]
            if p_list:
                dim_qs = dim_qs.filter(platform__in=p_list)
        elif selected_platform != "All":
            if "," in selected_platform:
                p_list = [p.strip() for p in selected_platform.split(",") if p.strip() and p.strip() != "All"]
                if p_list:
                    dim_qs = dim_qs.filter(platform__in=p_list)
            else:
                dim_qs = dim_qs.filter(platform=selected_platform)

    metric_cols = [
        "target",
        "total_nmv",
        "total_gmv",
        "net_orders",
        "gross_orders",
        "net_quantity",
        "gross_quantity",
        "platform_discount",
        "seller_discount",
        "total_seller_voucher",
        "total_platform_voucher",
        "page_view",
        "visitors",
    ]
    agg_exprs = {m: Sum(m) for m in metric_cols}
    group_fields = ("brand_group", "platform") if is_bg else ("brand_group", "brand", "platform")

    # Data structures for aggregation
    row_grouped = defaultdict(
        lambda: {
            "today": defaultdict(float),
            "prev_day": defaultdict(float),
            "prev_7d": defaultdict(float),
            "prev_month_day": defaultdict(float),
            "mtd": defaultdict(float),
            "prev_mtd": defaultdict(float),
        }
    )
    all_brand_grouped = defaultdict(
        lambda: {
            "today": defaultdict(float),
            "prev_day": defaultdict(float),
            "prev_7d": defaultdict(float),
            "prev_month_day": defaultdict(float),
            "mtd": defaultdict(float),
            "prev_mtd": defaultdict(float),
        }
    )
    brand_perf_map = defaultdict(
        lambda: {
            "today": defaultdict(float),
            "prev_day": defaultdict(float),
            "prev_7d": defaultdict(float),
            "prev_month_day": defaultdict(float),
            "mtd": defaultdict(float),
            "prev_mtd": defaultdict(float),
            "brand_group": "Other",
        }
    )
    global_kpi = {
        "today": defaultdict(float),
        "prev_day": defaultdict(float),
        "prev_7d": defaultdict(float),
        "mtd": defaultdict(float),
        "prev_mtd": defaultdict(float),
    }

    def _ingest_bucket(bucket_name: str, qs_slice, divisor: float = 1.0, track_global: bool = True):
        for r in qs_slice.values(*group_fields).annotate(**agg_exprs):
            b_group = r.get("brand_group") or "Other"
            plat = r.get("platform") or "Other"
            if is_bg:
                row_key = (b_group, plat)
                all_key = b_group
                entity_name = b_group
            else:
                brand_name = r.get("brand")
                row_key = (b_group, brand_name, plat)
                all_key = (b_group, brand_name)
                entity_name = brand_name

            brand_perf_map[entity_name]["brand_group"] = b_group
            for m in metric_cols:
                val = float(r.get(m) or 0.0) / divisor
                row_grouped[row_key][bucket_name][m] += val
                all_brand_grouped[all_key][bucket_name][m] += val
                brand_perf_map[entity_name][bucket_name][m] += val
                if track_global:
                    global_kpi[bucket_name][m] += val

    # 3. DB-side grouped aggregations (fast even for 1-2 year ranges!)
    _ingest_bucket("mtd", dim_qs.filter(create_order_date_time_date__range=(start_d, today)))
    _ingest_bucket("prev_mtd", dim_qs.filter(create_order_date_time_date__range=(prev_start_d, prev_end_d)))

    if is_mtd:
        _ingest_bucket("today", dim_qs.filter(create_order_date_time_date=today))
        _ingest_bucket("prev_day", dim_qs.filter(create_order_date_time_date=prev_day))
        _ingest_bucket("prev_7d", dim_qs.filter(create_order_date_time_date__range=(prev_7d_start, prev_7d_end)), divisor=7.0)
        _ingest_bucket("prev_month_day", dim_qs.filter(create_order_date_time_date=prev_month_day), track_global=False)

    # Daily trend aggregations (curr range vs prev range)
    trend_cols = ["total_nmv", "total_gmv", "net_orders", "visitors", "target", "page_view"]
    trend_exprs = {m: Sum(m) for m in trend_cols}
    curr_daily_map: dict[date, dict[str, float]] = {}
    for r in (
        dim_qs.filter(create_order_date_time_date__range=(start_d, today))
        .values("create_order_date_time_date")
        .annotate(**trend_exprs)
    ):
        curr_daily_map[r["create_order_date_time_date"]] = {m: float(r.get(m) or 0.0) for m in trend_cols}

    prev_daily_map: dict[date, dict[str, float]] = {}
    for r in (
        dim_qs.filter(create_order_date_time_date__range=(prev_start_d, prev_end_d))
        .values("create_order_date_time_date")
        .annotate(**trend_exprs)
    ):
        prev_daily_map[r["create_order_date_time_date"]] = {m: float(r.get(m) or 0.0) for m in trend_cols}

    # 4. Target Calculation directly from OrderMartSummary (aggregated selected-period target)
    total_target_nmv = float(global_kpi["mtd"].get("target") or 0.0)

    # If no target data in database, fallback to 1.15x previous period (or 0 if no prev data)
    if total_target_nmv == 0:
        prev_nmv_val = float(global_kpi["prev_mtd"]["total_nmv"] or 0.0)
        total_target_nmv = float(int(prev_nmv_val * 1.15)) if prev_nmv_val > 0 else 0.0

    # 5. Executive Cards
    actual_nmv = global_kpi["mtd"]["total_nmv"]
    prev_mtd_nmv = global_kpi["prev_mtd"]["total_nmv"]
    current_day_num = today.day
    days_in_month = calendar.monthrange(today.year, today.month)[1]

    achievement_pct = (actual_nmv / total_target_nmv * 100) if total_target_nmv > 0 else 0.0
    runrate_nmv = (actual_nmv / current_day_num * days_in_month) if current_day_num > 0 else actual_nmv
    full_month_target = (total_target_nmv / current_day_num * days_in_month) if current_day_num > 0 else total_target_nmv
    mtd_growth_pct = calc_growth(actual_nmv, prev_mtd_nmv)

    avg_daily_nmv = (actual_nmv / num_days) if num_days > 0 else 0.0
    prev_avg_daily_nmv = (prev_mtd_nmv / prev_num_days) if prev_num_days > 0 else 0.0
    avg_daily_nmv_growth = calc_growth(avg_daily_nmv, prev_avg_daily_nmv)

    cards = {
        "target_nmv": total_target_nmv,
        "full_month_target": round(full_month_target, 0),
        "actual_nmv": actual_nmv,
        "prev_nmv": prev_mtd_nmv,
        "achievement_pct": round(achievement_pct, 1),
        "runrate_nmv": round(runrate_nmv, 0),
        "mtd_growth_pct": mtd_growth_pct,
        "avg_daily_nmv": round(avg_daily_nmv, 0),
        "prev_avg_daily_nmv": round(prev_avg_daily_nmv, 0),
        "avg_daily_nmv_growth": avg_daily_nmv_growth,
        "num_days": num_days,
    }

    # 6. Top & Bottom Performers (Today GMV in MTD mode; Selected Period GMV in Period mode)
    brand_ranks = []
    for b_name, p_data in brand_perf_map.items():
        if is_mtd:
            c_gmv = p_data["today"]["total_gmv"]
            c_nmv = p_data["today"]["total_nmv"]
            p_gmv = p_data["prev_day"]["total_gmv"]
        else:
            c_gmv = p_data["mtd"]["total_gmv"]
            c_nmv = p_data["mtd"]["total_nmv"]
            p_gmv = p_data["prev_mtd"]["total_gmv"]
        growth = calc_growth(c_gmv, p_gmv)
        brand_ranks.append({
            "brand": b_name,
            "today_gmv": c_gmv,
            "today_nmv": c_nmv,
            "prev_gmv": p_gmv,
            "growth": growth,
        })

    brand_ranks_sorted = sorted(brand_ranks, key=lambda x: x["today_gmv"], reverse=True)

    if brand_ranks_sorted:
        top_perf = brand_ranks_sorted[0]
        bottom_perf = brand_ranks_sorted[-1]
    else:
        top_perf = {"brand": "-", "today_gmv": 0, "today_nmv": 0, "prev_gmv": 0, "growth": 0}
        bottom_perf = {"brand": "-", "today_gmv": 0, "today_nmv": 0, "prev_gmv": 0, "growth": 0}

    top_performers = {
        "top": top_perf,
        "bottom": bottom_perf,
    }

    # 7. Anomaly / Issues Detection
    anomalies = []
    # a. Behind Target (< 80% achievement)
    low_target_items = []
    for b_name, p_data in brand_perf_map.items():
        b_actual = p_data["mtd"]["total_nmv"]
        b_target = p_data["mtd"]["target"]
        b_group = p_data.get("brand_group", "Other")
        if b_target > 0:
            b_ach = round((b_actual / b_target * 100), 1)
            if b_ach < 80.0:
                low_target_items.append({
                    "brand": b_name,
                    "brand_group": b_group,
                    "actual_nmv": round(b_actual, 0),
                    "target_nmv": round(b_target, 0),
                    "achievement_pct": b_ach,
                    "gap": round(max(b_target - b_actual, 0), 0),
                })
        else:
            b_prev = p_data["prev_mtd"]["total_nmv"]
            b_growth = calc_growth(b_actual, b_prev)
            if b_growth is not None and b_growth < -20.0:
                low_target_items.append({
                    "brand": b_name,
                    "brand_group": b_group,
                    "actual_nmv": round(b_actual, 0),
                    "target_nmv": round(b_prev, 0),
                    "achievement_pct": round(max(100.0 + b_growth, 0), 1),
                    "gap": round(max(b_prev - b_actual, 0), 0),
                })

    low_target_items.sort(key=lambda x: x["achievement_pct"])
    low_target_brands = [x["brand"] for x in low_target_items]

    anomalies.append({
        "id": "behind_target",
        "issue": "Behind MTD Target" if is_mtd else "Behind Period Target",
        "affected_brands": ", ".join(low_target_brands[:6]) if low_target_brands else "None",
        "total_brands": len(low_target_items),
        "threshold": "< 80.0% ach",
        "severity": "Critical",
        "items": low_target_items,
    })

    # b. CVR Drop (vs Yesterday in MTD mode; vs Previous Period in Period mode)
    cvr_drop_items = []
    for b_name, p_data in brand_perf_map.items():
        c_bucket = p_data["today"] if is_mtd else p_data["mtd"]
        p_bucket = p_data["prev_day"] if is_mtd else p_data["prev_mtd"]
        t_net = c_bucket["net_orders"]
        t_vis = c_bucket["visitors"]
        p_net = p_bucket["net_orders"]
        p_vis = p_bucket["visitors"]
        b_group = p_data.get("brand_group", "Other")
        cvr_t = (t_net / t_vis * 100) if t_vis > 0 else 0.0
        cvr_p = (p_net / p_vis * 100) if p_vis > 0 else 0.0
        delta = round(cvr_t - cvr_p, 2)
        if delta <= -0.50 and p_vis > 0:
            cvr_drop_items.append({
                "brand": b_name,
                "brand_group": b_group,
                "today_cvr": round(cvr_t, 2),
                "prev_cvr": round(cvr_p, 2),
                "delta_cvr": delta,
                "today_visitors": int(t_vis),
                "today_orders": int(t_net),
            })

    cvr_drop_items.sort(key=lambda x: x["delta_cvr"])
    cvr_drop_brands = [x["brand"] for x in cvr_drop_items]

    anomalies.append({
        "id": "cvr_drop",
        "issue": "CVR Drop vs Yesterday" if is_mtd else f"CVR Drop vs {win['comp_type']}",
        "affected_brands": ", ".join(cvr_drop_brands[:6]) if cvr_drop_brands else "None",
        "total_brands": len(cvr_drop_items),
        "threshold": "Δ ≤ -0.50%",
        "severity": "Warning",
        "items": cvr_drop_items,
    })

    # c. High Cancellation / Return Rate (CR >= 20%)
    high_cr_items = []
    for b_name, p_data in brand_perf_map.items():
        c_bucket = p_data["today"] if is_mtd else p_data["mtd"]
        t_net = c_bucket["net_orders"]
        t_gross = c_bucket["gross_orders"]
        b_group = p_data.get("brand_group", "Other")
        if t_gross >= 10:
            cr = round(((t_gross - t_net) / t_gross * 100), 1)
            if cr >= 20.0:
                high_cr_items.append({
                    "brand": b_name,
                    "brand_group": b_group,
                    "cr_pct": cr,
                    "gross_orders": int(t_gross),
                    "net_orders": int(t_net),
                    "cancelled_orders": int(t_gross - t_net),
                })

    high_cr_items.sort(key=lambda x: x["cr_pct"], reverse=True)
    high_cr_brands = [x["brand"] for x in high_cr_items]

    anomalies.append({
        "id": "high_cr",
        "issue": "High Cancellation / Return Rate",
        "affected_brands": ", ".join(high_cr_brands[:6]) if high_cr_brands else "None",
        "total_brands": len(high_cr_items),
        "threshold": "≥ 20.0%",
        "severity": "Critical",
        "items": high_cr_items,
    })

    # 8. Today / Period KPI Overview Table
    t_der = calc_derived_metrics(global_kpi["today"])
    p_der = calc_derived_metrics(global_kpi["prev_day"])
    p7_der = calc_derived_metrics(global_kpi["prev_7d"])
    m_der = calc_derived_metrics(global_kpi["mtd"])
    pm_der = calc_derived_metrics(global_kpi["prev_mtd"])

    def diff_pt(curr, base):
        return round(curr - base, 2) if base is not None else None

    p7_daily_avg = p7_der

    today_pulse_hub = {
        "today": t_der,
        "prev_day": p_der,
        "prev_7d_avg": p7_daily_avg,
        "mtd": m_der,
        "prev_mtd": pm_der,
        "growth": {
            # vs D-1 (yesterday)
            "nmv_d1": calc_growth(t_der["nmv"], p_der["nmv"]),
            "gmv_d1": calc_growth(t_der["gmv"], p_der["gmv"]),
            "orders_d1": calc_growth(t_der["net_order"], p_der["net_order"]),
            "qty_d1": calc_growth(t_der["net_quantity"], p_der["net_quantity"]),
            "aov_d1": calc_growth(t_der["aov"], p_der["aov"]),
            "asp_d1": calc_growth(t_der["asp"], p_der["asp"]),
            "cvr_d1": diff_pt(t_der["cvr"], p_der["cvr"]),
            "cr_d1": diff_pt(t_der["cr"], p_der["cr"]),
            "visitors_d1": calc_growth(t_der["visitors"], p_der["visitors"]),
            "page_views_d1": calc_growth(t_der["page_views"], p_der["page_views"]),
            "plat_vouch_d1": calc_growth(t_der["voucher_paid_by_platform"], p_der["voucher_paid_by_platform"]),
            "seller_vouch_d1": calc_growth(t_der["voucher_paid_by_seller"], p_der["voucher_paid_by_seller"]),
            "plat_disc_d1": calc_growth(t_der["discount_from_platform"], p_der["discount_from_platform"]),
            "seller_disc_d1": calc_growth(t_der["discount_from_seller"], p_der["discount_from_seller"]),

            # vs 7D average
            "nmv_7d": calc_growth(t_der["nmv"], p7_daily_avg["nmv"]),
            "gmv_7d": calc_growth(t_der["gmv"], p7_daily_avg["gmv"]),
            "orders_7d": calc_growth(t_der["net_order"], p7_daily_avg["net_order"]),
            "qty_7d": calc_growth(t_der["net_quantity"], p7_daily_avg["net_quantity"]),
            "visitors_7d": calc_growth(t_der["visitors"], p7_daily_avg["visitors"]),
            "cvr_7d": diff_pt(t_der["cvr"], p7_daily_avg["cvr"]),
            "aov_7d": calc_growth(t_der["aov"], p7_daily_avg["aov"]),
            "asp_7d": calc_growth(t_der["asp"], p7_daily_avg["asp"]),
            "plat_vouch_7d": calc_growth(t_der["voucher_paid_by_platform"], p7_daily_avg["voucher_paid_by_platform"]),
            "seller_vouch_7d": calc_growth(t_der["voucher_paid_by_seller"], p7_daily_avg["voucher_paid_by_seller"]),
            "plat_disc_7d": calc_growth(t_der["discount_from_platform"], p7_daily_avg["discount_from_platform"]),
            "seller_disc_7d": calc_growth(t_der["discount_from_seller"], p7_daily_avg["discount_from_seller"]),

            # vs Comparison Period (MTD vs M-1 OR Custom Period vs M-1 / Prev ND)
            "nmv_mtd": calc_growth(m_der["nmv"], pm_der["nmv"]),
            "gmv_mtd": calc_growth(m_der["gmv"], pm_der["gmv"]),
            "orders_mtd": calc_growth(m_der["net_order"], pm_der["net_order"]),
            "qty_mtd": calc_growth(m_der["net_quantity"], pm_der["net_quantity"]),
            "visitors_mtd": calc_growth(m_der["visitors"], pm_der["visitors"]),
            "page_views_mtd": calc_growth(m_der["page_views"], pm_der["page_views"]),
            "cvr_mtd": diff_pt(m_der["cvr"], pm_der["cvr"]),
            "cr_mtd": diff_pt(m_der["cr"], pm_der["cr"]),
            "aov_mtd": calc_growth(m_der["aov"], pm_der["aov"]),
            "asp_mtd": calc_growth(m_der["asp"], pm_der["asp"]),
            "plat_vouch_mtd": calc_growth(m_der["voucher_paid_by_platform"], pm_der["voucher_paid_by_platform"]),
            "seller_vouch_mtd": calc_growth(m_der["voucher_paid_by_seller"], pm_der["voucher_paid_by_seller"]),
            "plat_disc_mtd": calc_growth(m_der["discount_from_platform"], pm_der["discount_from_platform"]),
            "seller_disc_mtd": calc_growth(m_der["discount_from_seller"], pm_der["discount_from_seller"]),
        }
    }

    today_kpi_overview = [
        {
            "kpi": "Target (IDR)",
            "today": t_der["target"],
            "vs_yesterday_pct": calc_growth(t_der["target"], p_der["target"]),
            "vs_7d_avg_pct": calc_growth(t_der["target"], p7_der["target"]),
            "mtd": m_der["target"],
            "vs_last_mtd_pct": calc_growth(m_der["target"], pm_der["target"]),
            "is_curr": True,
        },
        {
            "kpi": "Target Ach.",
            "today": t_der["target_achievement"],
            "vs_yesterday_pct": diff_pt(t_der["target_achievement"], p_der["target_achievement"]),
            "vs_7d_avg_pct": diff_pt(t_der["target_achievement"], p7_der["target_achievement"]),
            "mtd": m_der["target_achievement"],
            "vs_last_mtd_pct": diff_pt(m_der["target_achievement"], pm_der["target_achievement"]),
            "is_curr": False,
            "is_pct": True,
        },
        {
            "kpi": "GMV (IDR)",
            "today": t_der["gmv"],
            "vs_yesterday_pct": calc_growth(t_der["gmv"], p_der["gmv"]),
            "vs_7d_avg_pct": calc_growth(t_der["gmv"], p7_der["gmv"]),
            "mtd": m_der["gmv"],
            "vs_last_mtd_pct": calc_growth(m_der["gmv"], pm_der["gmv"]),
            "is_curr": True,
        },
        {
            "kpi": "NMV (IDR)",
            "today": t_der["nmv"],
            "vs_yesterday_pct": calc_growth(t_der["nmv"], p_der["nmv"]),
            "vs_7d_avg_pct": calc_growth(t_der["nmv"], p7_der["nmv"]),
            "mtd": m_der["nmv"],
            "vs_last_mtd_pct": calc_growth(m_der["nmv"], pm_der["nmv"]),
            "is_curr": True,
        },
        {
            "kpi": "Orders",
            "today": t_der["net_order"],
            "vs_yesterday_pct": calc_growth(t_der["net_order"], p_der["net_order"]),
            "vs_7d_avg_pct": calc_growth(t_der["net_order"], p7_der["net_order"]),
            "mtd": m_der["net_order"],
            "vs_last_mtd_pct": calc_growth(m_der["net_order"], pm_der["net_order"]),
            "is_curr": False,
        },
        {
            "kpi": "Visitors",
            "today": t_der["visitors"],
            "vs_yesterday_pct": calc_growth(t_der["visitors"], p_der["visitors"]),
            "vs_7d_avg_pct": calc_growth(t_der["visitors"], p7_der["visitors"]),
            "mtd": m_der["visitors"],
            "vs_last_mtd_pct": calc_growth(m_der["visitors"], pm_der["visitors"]),
            "is_curr": False,
        },
        {
            "kpi": "Conversion Rate",
            "today": t_der["cvr"],
            "vs_yesterday_pct": diff_pt(t_der["cvr"], p_der["cvr"]),
            "vs_7d_avg_pct": diff_pt(t_der["cvr"], p7_der["cvr"]),
            "mtd": m_der["cvr"],
            "vs_last_mtd_pct": diff_pt(m_der["cvr"], pm_der["cvr"]),
            "is_curr": False,
            "is_pct": True,
        },
        {
            "kpi": "AOV (IDR)",
            "today": t_der["aov"],
            "vs_yesterday_pct": calc_growth(t_der["aov"], p_der["aov"]),
            "vs_7d_avg_pct": calc_growth(t_der["aov"], p7_der["aov"]),
            "mtd": m_der["aov"],
            "vs_last_mtd_pct": calc_growth(m_der["aov"], pm_der["aov"]),
            "is_curr": True,
        },
        {
            "kpi": "NMV / GMV",
            "today": round((t_der["nmv"] / t_der["gmv"] * 100), 2) if t_der["gmv"] > 0 else 0,
            "vs_yesterday_pct": diff_pt(
                (t_der["nmv"] / t_der["gmv"] * 100) if t_der["gmv"] > 0 else 0,
                (p_der["nmv"] / p_der["gmv"] * 100) if p_der["gmv"] > 0 else 0
            ),
            "vs_7d_avg_pct": diff_pt(
                (t_der["nmv"] / t_der["gmv"] * 100) if t_der["gmv"] > 0 else 0,
                (p7_der["nmv"] / p7_der["gmv"] * 100) if p7_der["gmv"] > 0 else 0
            ),
            "mtd": round((m_der["nmv"] / m_der["gmv"] * 100), 2) if m_der["gmv"] > 0 else 0,
            "vs_last_mtd_pct": diff_pt(
                (m_der["nmv"] / m_der["gmv"] * 100) if m_der["gmv"] > 0 else 0,
                (pm_der["nmv"] / pm_der["gmv"] * 100) if pm_der["gmv"] > 0 else 0
            ),
            "is_curr": False,
            "is_pct": True,
        },
    ]

    # 9. Chart Data
    # a. NMV Share by Brand (and Brand Group)
    brand_nmv_map = defaultdict(float)
    bg_nmv_map = defaultdict(float)
    # b. Platform Contribution
    plat_nmv_map = defaultdict(float)

    if is_bg:
        for (b_group, plat), periods in row_grouped.items():
            bg_nmv_map[b_group] += periods["mtd"]["total_nmv"]
            plat_nmv_map[plat] += periods["mtd"]["total_nmv"]
        brand_nmv_map = bg_nmv_map
    else:
        for (b_group, b_name, plat), periods in row_grouped.items():
            brand_nmv_map[b_name] += periods["mtd"]["total_nmv"]
            bg_nmv_map[b_group] += periods["mtd"]["total_nmv"]
            plat_nmv_map[plat] += periods["mtd"]["total_nmv"]

    # c. Daily Trend Line Chart (aligned by index across selected range vs comparison range)
    daily_trend_list = []
    cross_year = (start_d.year != today.year)
    for idx in range(num_days):
        cd = start_d + timedelta(days=idx)
        pd = (prev_start_d + timedelta(days=idx)) if idx < prev_num_days else None
        if is_mtd:
            day_str = f"Day {cd.day}"
        elif cross_year:
            day_str = cd.strftime("%d %b '%y")
        else:
            day_str = cd.strftime("%d %b")
        m_vals = curr_daily_map.get(cd, {})
        pm_vals = prev_daily_map.get(pd, {}) if pd else {}
        daily_trend_list.append({
            "day": day_str,
            "curr_date": cd.isoformat(),
            "prev_date": pd.isoformat() if pd else None,
            "mtd": {
                "nmv": m_vals.get("total_nmv", 0.0),
                "target": m_vals.get("target", 0.0),
                "gmv": m_vals.get("total_gmv", 0.0),
                "net_order": m_vals.get("net_orders", 0.0),
                "visitors": m_vals.get("visitors", 0.0),
                "pageviews": m_vals.get("page_view", 0.0),
            },
            "prev_mtd": {
                "nmv": pm_vals.get("total_nmv", 0.0),
                "target": pm_vals.get("target", 0.0),
                "gmv": pm_vals.get("total_gmv", 0.0),
                "net_order": pm_vals.get("net_orders", 0.0),
                "visitors": pm_vals.get("visitors", 0.0),
                "pageviews": pm_vals.get("page_view", 0.0),
            },
        })

    def get_delta(m_name: str, curr: float | int | None, base: float | int | None):
        if m_name in ("cvr", "cr", "target_achievement"):
            return diff_pt(curr, base)
        return calc_growth(curr, base)

    # 10. Complete Columnar Table (Pivot Rows grouped by Platform)
    def build_metric_row(b_group: str, b_name: str, periods: dict) -> dict[str, Any]:
        t_calc = calc_derived_metrics(periods["today"])
        pd_calc = calc_derived_metrics(periods["prev_day"])
        p7_calc = calc_derived_metrics(periods["prev_7d"])
        pm_calc = calc_derived_metrics(periods["prev_month_day"])
        m_calc = calc_derived_metrics(periods["mtd"])
        pmd_calc = calc_derived_metrics(periods["prev_mtd"])
        return {
            "brand_group": b_group,
            "brand": b_name,
            "metrics": {
                metric_name: {
                    "today": t_calc[metric_name],
                    "prev_day": pd_calc[metric_name],
                    "prev_7d_avg": p7_calc[metric_name],
                    "prev_month_day": pm_calc[metric_name],
                    "vs_prev_day": get_delta(metric_name, t_calc[metric_name], pd_calc[metric_name]),
                    "vs_7d_avg": get_delta(metric_name, t_calc[metric_name], p7_calc[metric_name]),
                    "vs_prev_month_day": get_delta(metric_name, t_calc[metric_name], pm_calc[metric_name]),
                    "mtd": m_calc[metric_name],
                    "prev_mtd": pmd_calc[metric_name],
                    "vs_prev_mtd": get_delta(metric_name, m_calc[metric_name], pmd_calc[metric_name]),
                }
                for metric_name in [
                    "target", "target_achievement", "nmv", "gmv", "voucher_paid_by_platform", "voucher_paid_by_seller",
                    "discount_from_platform", "discount_from_seller", "net_order",
                    "gross_order", "net_quantity", "gross_quantity", "page_views",
                    "visitors", "cvr", "cr", "abs", "aov", "asp"
                ]
            }
        }

    if is_bg:
        all_rows = [
            build_metric_row(bg, bg, periods)
            for bg, periods in sorted(all_brand_grouped.items(), key=lambda x: str(x[0]))
        ]
        unique_platforms = sorted(list({key[1] for key in row_grouped.keys()}))
        pivot_by_platform: dict[str, list[dict[str, Any]]] = {
            "All": all_rows,
        }
        for p in unique_platforms:
            p_rows = [
                build_metric_row(bg, bg, periods)
                for (bg, plat), periods in sorted(row_grouped.items(), key=lambda x: str(x[0][0]))
                if plat == p
            ]
            pivot_by_platform[p] = p_rows
    else:
        all_rows = [
            build_metric_row(bg, b_name, periods)
            for (bg, b_name), periods in sorted(all_brand_grouped.items(), key=lambda x: (x[0][0], x[0][1]))
        ]
        unique_platforms = sorted(list({key[2] for key in row_grouped.keys()}))
        pivot_by_platform: dict[str, list[dict[str, Any]]] = {
            "All": all_rows,
        }
        for p in unique_platforms:
            p_rows = [
                build_metric_row(bg, b_name, periods)
                for (bg, b_name, plat), periods in sorted(row_grouped.items(), key=lambda x: (x[0][0], x[0][1]))
                if plat == p
            ]
            pivot_by_platform[p] = p_rows

    # 11. Leaderboard Table
    leaderboard_rows = []
    sorted_brands = sorted(
        brand_perf_map.items(),
        key=lambda item: item[1]["mtd"]["total_nmv"],
        reverse=True
    )

    for rank_idx, (b_name, periods) in enumerate(sorted_brands, start=1):
        b_group = periods["brand_group"]
        t_calc = calc_derived_metrics(periods["today"])
        pd_calc = calc_derived_metrics(periods["prev_day"])
        p7_calc = calc_derived_metrics(periods["prev_7d"])
        pm_calc = calc_derived_metrics(periods["prev_month_day"])
        m_calc = calc_derived_metrics(periods["mtd"])
        pmd_calc = calc_derived_metrics(periods["prev_mtd"])

        leaderboard_rows.append({
            "rank": rank_idx,
            "brand": b_name,
            "brand_group": b_group,
            "metrics": {
                metric_name: {
                    "today": t_calc[metric_name],
                    "prev_day": pd_calc[metric_name],
                    "prev_7d_avg": p7_calc[metric_name],
                    "prev_month_day": pm_calc[metric_name],
                    "vs_prev_day": get_delta(metric_name, t_calc[metric_name], pd_calc[metric_name]),
                    "vs_7d_avg": get_delta(metric_name, t_calc[metric_name], p7_calc[metric_name]),
                    "vs_prev_month_day": get_delta(metric_name, t_calc[metric_name], pm_calc[metric_name]),
                    "mtd": m_calc[metric_name],
                    "prev_mtd": pmd_calc[metric_name],
                    "vs_prev_mtd": get_delta(metric_name, m_calc[metric_name], pmd_calc[metric_name]),
                }
                for metric_name in ["target", "target_achievement", "nmv", "gmv", "net_order", "visitors", "cvr"]
            }
        })

    cancel_summary = get_cancel_summary_data(
        user=user,
        today=today,
        dimension=dimension,
        selected_brand_group=selected_brand_group,
        selected_brand=selected_brand,
        selected_platform=selected_platform,
        gross_orders_mtd=m_der["gross_order"],
        gross_gmv_mtd=m_der["gmv"],
        start_date=start_d,
        end_date=today,
        prev_start_date=prev_start_d,
        prev_end_date=prev_end_d,
    )

    return {
        "as_of_date": today.isoformat(),
        "start_date": start_d.isoformat(),
        "end_date": today.isoformat(),
        "is_mtd": is_mtd,
        "date_meta": date_meta,
        "dimension": dimension,
        "cards": cards,
        "top_performers": top_performers,
        "anomalies": anomalies,
        "today_kpi_overview": today_kpi_overview,
        "today_pulse_hub": today_pulse_hub,
        "charts": {
            "brand_share": dict(sorted(brand_nmv_map.items(), key=lambda x: x[1], reverse=True)),
            "brand_group_share": dict(sorted(bg_nmv_map.items(), key=lambda x: x[1], reverse=True)),
            "platform_share": dict(sorted(plat_nmv_map.items(), key=lambda x: x[1], reverse=True)),
            "comparison": {
                "gmv": m_der["gmv"],
                "nmv": m_der["nmv"],
            },
            "daily_trend": daily_trend_list,
        },
        "pivot_table": all_rows,
        "pivot_by_platform": pivot_by_platform,
        "platforms_in_data": (
            unique_platforms
            if len(unique_platforms) == 1
            else (["All"] + unique_platforms if unique_platforms else ["All"])
        ),
        "leaderboard": leaderboard_rows,
        "cancellation_summary": cancel_summary,
    }
