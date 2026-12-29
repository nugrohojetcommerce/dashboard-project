from __future__ import annotations

import calendar
from collections import defaultdict
from datetime import date, timedelta
from typing import Any

from dateutil.relativedelta import relativedelta
from django.db.models import Sum
from django.db.models.functions import TruncMonth

from dashboard.models import User
from .analytics_services import (
    get_analytics_comparison_dates,
    get_analytics_filter_options,
    parse_date,
)
from .models import PaymentDeliveryMart
from .services import apply_brand_access_filter, calc_growth, get_filter_options, resolve_summary_date_window


# Exact 1-to-1 mapping from DB `province` -> GeoJSON `properties.name` in indonesia-province.geojson
PROVINCE_TO_GEOJSON: dict[str, str] = {
    "Aceh": "Aceh",
    "Bali": "Bali",
    "Bangka Belitung Islands": "Bangka-Belitung",
    "Banten": "Banten",
    "Bengkulu": "Bengkulu",
    "Central Java": "Jawa Tengah",
    "Central Kalimantan": "Kalimantan Tengah",
    "Central Sulawesi": "Sulawesi Tengah",
    "East Java": "Jawa Timur",
    "East Kalimantan": "Kalimantan Timur",
    "East Nusa Tenggara": "Nusa Tenggara Timur",
    "Gorontalo": "Gorontalo",
    "Jambi": "Jambi",
    "Lampung": "Lampung",
    "Maluku": "Maluku",
    "North Kalimantan": "Kalimantan Utara",
    "North Maluku": "Maluku Utara",
    "North Sulawesi": "Sulawesi Utara",
    "North Sumatra": "Sumatera Utara",
    "Papua": "Papua",
    "Riau": "Riau",
    "Riau Islands": "Kepulauan Riau",
    "South Kalimantan": "Kalimantan Selatan",
    "South Sulawesi": "Sulawesi Selatan",
    "South Sumatra": "Sumatera Selatan",
    "Southeast Sulawesi": "Sulawesi Tenggara",
    "Special Capital Region of Jakarta": "Jakarta Raya",
    "Special Region of Yogyakarta": "Yogyakarta",
    "West Java": "Jawa Barat",
    "West Kalimantan": "Kalimantan Barat",
    "West Nusa Tenggara": "Nusa Tenggara Barat",
    "West Papua": "Irian Jaya Barat",
    "West Sulawesi": "Sulawesi Barat",
    "West Sumatra": "Sumatera Barat",
}

PROVINCE_SHORT_LABEL: dict[str, str] = {
    "Special Capital Region of Jakarta": "DKI Jakarta",
    "Special Region of Yogyakarta": "DI Yogyakarta",
    "Bangka Belitung Islands": "Bangka Belitung",
}

JAVA_PROVINCES = {
    "Special Capital Region of Jakarta",
    "West Java",
    "Banten",
    "Central Java",
    "Special Region of Yogyakarta",
    "East Java",
}

JABODETABEK_PROVINCES = {
    "Special Capital Region of Jakarta",
    "West Java",
    "Banten",
}

PROVINCE_TO_REGION: dict[str, str] = {
    "Special Capital Region of Jakarta": "Jakarta & West Java",
    "West Java": "Jakarta & West Java",
    "Banten": "Jakarta & West Java",
    "Central Java": "Central & East Java",
    "Special Region of Yogyakarta": "Central & East Java",
    "East Java": "Central & East Java",
    "Aceh": "Sumatra",
    "North Sumatra": "Sumatra",
    "West Sumatra": "Sumatra",
    "Riau": "Sumatra",
    "Riau Islands": "Sumatra",
    "Jambi": "Sumatra",
    "South Sumatra": "Sumatra",
    "Bangka Belitung Islands": "Sumatra",
    "Bengkulu": "Sumatra",
    "Lampung": "Sumatra",
    "West Kalimantan": "Kalimantan",
    "Central Kalimantan": "Kalimantan",
    "South Kalimantan": "Kalimantan",
    "East Kalimantan": "Kalimantan",
    "North Kalimantan": "Kalimantan",
    "North Sulawesi": "Sulawesi",
    "Gorontalo": "Sulawesi",
    "Central Sulawesi": "Sulawesi",
    "West Sulawesi": "Sulawesi",
    "South Sulawesi": "Sulawesi",
    "Southeast Sulawesi": "Sulawesi",
    "Bali": "Bali & Nusa Tenggara",
    "West Nusa Tenggara": "Bali & Nusa Tenggara",
    "East Nusa Tenggara": "Bali & Nusa Tenggara",
    "Maluku": "Maluku & Papua",
    "North Maluku": "Maluku & Papua",
    "West Papua": "Maluku & Papua",
    "Papua": "Maluku & Papua",
}

FAST_DELIVERY_CATS = {"Instant", "Same Day"}


def _fmt_rp(val: float) -> str:
    abs_v = abs(val or 0.0)
    if abs_v >= 1_000_000_000:
        return f"Rp {val / 1_000_000_000:.2f}B"
    if abs_v >= 1_000_000:
        return f"Rp {val / 1_000_000:.1f}M"
    if abs_v >= 1_000:
        return f"Rp {val / 1_000:.0f}K"
    return f"Rp {val:,.0f}"


def _calc_metrics(row: dict[str, Any]) -> dict[str, float]:
    nmv = float(row.get("nmv") or 0.0)
    gmv = float(row.get("gmv") or 0.0)
    no = int(row.get("net_orders") or 0)
    go = int(row.get("gross_orders") or 0)
    nq = float(row.get("net_quantity") or 0.0)
    gq = float(row.get("gross_quantity") or 0.0)

    aov = (nmv / no) if no > 0 else 0.0
    abs_val = (nq / no) if no > 0 else 0.0
    cancel_orders = max(0, go - no)
    cancel_rate_pct = (cancel_orders / go * 100.0) if go > 0 else 0.0
    gmv_leakage = max(0.0, gmv - nmv)

    return {
        "nmv": round(nmv, 2),
        "gmv": round(gmv, 2),
        "net_orders": no,
        "gross_orders": go,
        "cancel_orders": cancel_orders,
        "net_quantity": round(nq, 1),
        "gross_quantity": round(gq, 1),
        "aov": round(aov),
        "abs": round(abs_val, 2),
        "cancel_rate_pct": round(cancel_rate_pct, 2),
        "gmv_leakage": round(gmv_leakage, 2),
    }


def _agg_fields() -> dict[str, Any]:
    return {
        "nmv": Sum("nmv"),
        "gmv": Sum("gmv"),
        "net_orders": Sum("net_orders"),
        "gross_orders": Sum("gross_orders"),
        "net_quantity": Sum("net_quantity"),
        "gross_quantity": Sum("gross_quantity"),
    }


def _apply_dimension_filters(
    qs,
    user: User,
    dimension: str,
    selected_brand_group: str | list[str] | None,
    selected_brands: list[str] | None,
    selected_platforms: list[str] | None,
    default_single_brand: bool = False,
):
    qs = apply_brand_access_filter(qs, user)
    if dimension == "brand_group":
        if selected_brand_group:
            if isinstance(selected_brand_group, (list, tuple, set)):
                clean_bgs = [str(bg).lower().strip() for bg in selected_brand_group if bg and str(bg).lower().strip() != "all"]
            elif "," in str(selected_brand_group):
                clean_bgs = [str(bg).lower().strip() for bg in str(selected_brand_group).split(",") if bg.strip() and str(bg).lower().strip() != "all"]
            elif str(selected_brand_group).lower().strip() != "all":
                clean_bgs = [str(selected_brand_group).lower().strip()]
            else:
                clean_bgs = []
            if clean_bgs:
                qs = qs.filter(brand_group__in=clean_bgs)
    else:
        if default_single_brand and not selected_brands:
            opts = get_analytics_filter_options(user)
            avail = opts.get("brands") or []
            if avail:
                selected_brands = ["Senka"] if "Senka" in avail else [avail[0]]
        if selected_brands:
            clean_b = [b for b in selected_brands if b and b.lower() != "all"]
            if clean_b:
                qs = qs.filter(brand__in=clean_b)

    if selected_platforms:
        # Handle case differences safely ('TikTok' vs 'Tiktok')
        expanded: list[str] = []
        for p in selected_platforms:
            if not p or p.lower() == "all":
                continue
            expanded.append(p)
            if p.lower() == "tiktok":
                expanded.extend(["Tiktok", "TikTok"])
            elif p.lower() == "shopee":
                expanded.append("Shopee")
            elif p.lower() == "tokopedia":
                expanded.append("Tokopedia")
            elif p.lower() == "lazada":
                expanded.append("Lazada")
        clean_p = list(dict.fromkeys(expanded))
        if clean_p:
            qs = qs.filter(platform__in=clean_p)
    return qs


def _normalize_platform_name(raw: str | None) -> str:
    s = (raw or "").strip()
    if s.lower() == "tiktok":
        return "TikTok"
    return s or "Other"


def get_summary_payment_delivery_data(
    user: User,
    as_of_date_str: str | None = None,
    selected_brand_group: list[str] | str | None = None,
    selected_brand: list[str] | str | None = None,
    selected_platform: list[str] | str | None = None,
    dimension: str = "brand",
    start_date_str: str | None = None,
    end_date_str: str | None = None,
    preset: str | None = None,
) -> dict[str, Any]:
    """
    Lightweight Payment, Delivery & Regional pulse for Sales Summary (`summary.html`):
    - Supports both MTD and Custom Date Range (<=31d -> M-1; >31d -> preceding P-ND)
    - Payment Mix Snapshot (Top payment types, COD %, Paylater %, highest-cancel payment)
    - Delivery Mix Snapshot (Regular, Kargo, Fast Delivery Instant+Same Day %, Hemat)
    - Regional Footprint (Java vs Ex-Java NMV & Cancel Rate, Top 5 Provinces)
    """
    if dimension not in ("brand", "brand_group"):
        dimension = "brand"

    opts = get_filter_options(user)
    default_as_of = date.fromisoformat(opts.get("latest_date") or (date.today() - timedelta(days=1)).isoformat())
    win = resolve_summary_date_window(
        latest_date=default_as_of,
        start_date_str=start_date_str,
        end_date_str=end_date_str,
        as_of_date_str=as_of_date_str,
        preset=preset,
    )
    mtd_start = win["start_d"]
    as_of = win["end_d"]
    prev_m_start = win["prev_start_d"]
    prev_m_end = win["prev_end_d"]

    brands_list = [selected_brand] if isinstance(selected_brand, str) else selected_brand
    plats_list = [selected_platform] if isinstance(selected_platform, str) else selected_platform

    base_qs = _apply_dimension_filters(
        PaymentDeliveryMart.objects.all(),
        user=user,
        dimension=dimension,
        selected_brand_group=selected_brand_group,
        selected_brands=brands_list,
        selected_platforms=plats_list,
        default_single_brand=False,
    )

    mtd_qs = base_qs.filter(date__range=(mtd_start, as_of))
    mom_qs = base_qs.filter(date__range=(prev_m_start, prev_m_end))

    # 1. Payment Mix (MTD vs MoM)
    pay_curr_raw = list(mtd_qs.values("payment_type").annotate(**_agg_fields()))
    pay_prev_map = {
        (r["payment_type"] or "Others"): _calc_metrics(r)
        for r in mom_qs.values("payment_type").annotate(**_agg_fields())
    }
    total_mtd_nmv = sum(float(r.get("nmv") or 0) for r in pay_curr_raw)
    total_mtd_orders = sum(int(r.get("net_orders") or 0) for r in pay_curr_raw)

    payment_mix: list[dict[str, Any]] = []
    for r in pay_curr_raw:
        ptype = (r["payment_type"] or "Others").strip()
        m = _calc_metrics(r)
        pm = pay_prev_map.get(ptype, _calc_metrics({}))
        m["payment_type"] = ptype
        m["prev_nmv"] = pm["nmv"]
        m["nmv_share_pct"] = round((m["nmv"] / total_mtd_nmv * 100.0) if total_mtd_nmv > 0 else 0.0, 1)
        m["order_share_pct"] = round((m["net_orders"] / total_mtd_orders * 100.0) if total_mtd_orders > 0 else 0.0, 1)
        m["mom_nmv_growth"] = calc_growth(m["nmv"], pm["nmv"])
        payment_mix.append(m)
    payment_mix.sort(key=lambda x: x["nmv"], reverse=True)

    cod_share = next((x["nmv_share_pct"] for x in payment_mix if x["payment_type"] == "COD"), 0.0)
    cod_order_share = next((x["order_share_pct"] for x in payment_mix if x["payment_type"] == "COD"), 0.0)
    paylater_row = next((x for x in payment_mix if x["payment_type"] == "Paylater"), None)
    risky_payments = [x for x in payment_mix if x["gross_orders"] >= 50]
    highest_cancel_pay = max(risky_payments, key=lambda x: x["cancel_rate_pct"]) if risky_payments else None

    # 2. Delivery Mix (MTD vs MoM)
    del_curr_raw = list(mtd_qs.values("delivery_category").annotate(**_agg_fields()))
    del_prev_map = {
        (r["delivery_category"] or "Others"): _calc_metrics(r)
        for r in mom_qs.values("delivery_category").annotate(**_agg_fields())
    }
    delivery_mix: list[dict[str, Any]] = []
    for r in del_curr_raw:
        dcat = (r["delivery_category"] or "Others").strip()
        m = _calc_metrics(r)
        pm = del_prev_map.get(dcat, _calc_metrics({}))
        m["delivery_category"] = dcat
        m["prev_nmv"] = pm["nmv"]
        m["nmv_share_pct"] = round((m["nmv"] / total_mtd_nmv * 100.0) if total_mtd_nmv > 0 else 0.0, 1)
        m["mom_nmv_growth"] = calc_growth(m["nmv"], pm["nmv"])
        delivery_mix.append(m)
    delivery_mix.sort(key=lambda x: x["nmv"], reverse=True)

    fast_nmv = sum(x["nmv"] for x in delivery_mix if x["delivery_category"] in FAST_DELIVERY_CATS)
    fast_share = round((fast_nmv / total_mtd_nmv * 100.0) if total_mtd_nmv > 0 else 0.0, 1)
    kargo_share = next((x["nmv_share_pct"] for x in delivery_mix if x["delivery_category"] == "Kargo"), 0.0)

    # 3. Regional Footprint (Java vs Ex-Java + Top 5 Provinces)
    prov_raw = list(mtd_qs.values("province").annotate(**_agg_fields()))
    java_nmv = ex_java_nmv = 0.0
    java_go = java_no = ex_go = ex_no = 0
    provs: list[dict[str, Any]] = []
    for r in prov_raw:
        pname = (r["province"] or "Other").strip()
        m = _calc_metrics(r)
        is_java = pname in JAVA_PROVINCES
        if pname != "Other":
            if is_java:
                java_nmv += m["nmv"]
                java_go += m["gross_orders"]
                java_no += m["net_orders"]
            else:
                ex_java_nmv += m["nmv"]
                ex_go += m["gross_orders"]
                ex_no += m["net_orders"]
        m["province"] = pname
        m["short_name"] = PROVINCE_SHORT_LABEL.get(pname, pname)
        m["is_java"] = is_java
        m["nmv_share_pct"] = round((m["nmv"] / total_mtd_nmv * 100.0) if total_mtd_nmv > 0 else 0.0, 1)
        provs.append(m)

    provs.sort(key=lambda x: x["nmv"], reverse=True)
    known_geo_nmv = java_nmv + ex_java_nmv
    java_share = round((java_nmv / known_geo_nmv * 100.0) if known_geo_nmv > 0 else 0.0, 1)
    ex_java_share = round((ex_java_nmv / known_geo_nmv * 100.0) if known_geo_nmv > 0 else 0.0, 1)
    java_cr = round(((java_go - java_no) / java_go * 100.0) if java_go > 0 else 0.0, 1)
    ex_java_cr = round(((ex_go - ex_no) / ex_go * 100.0) if ex_go > 0 else 0.0, 1)

    return {
        "status": "ok",
        "meta": {
            "mtd_start": mtd_start.isoformat(),
            "mtd_end": as_of.isoformat(),
            "mom_start": prev_m_start.isoformat(),
            "mom_end": prev_m_end.isoformat(),
            "is_mtd": win["is_mtd"],
            "num_days": win["num_days"],
            "prev_num_days": win["prev_num_days"],
            "comp_type": win["comp_type"],
            "comp_label": win["comp_label"],
            "period_label": win["period_label"],
            "total_nmv": round(total_mtd_nmv, 2),
        },
        "payment": {
            "mix": payment_mix,
            "cod_nmv_share_pct": cod_share,
            "cod_order_share_pct": cod_order_share,
            "paylater_nmv_share_pct": paylater_row["nmv_share_pct"] if paylater_row else 0.0,
            "paylater_aov": paylater_row["aov"] if paylater_row else 0,
            "highest_cancel": {
                "payment_type": highest_cancel_pay["payment_type"],
                "cancel_rate_pct": highest_cancel_pay["cancel_rate_pct"],
            }
            if highest_cancel_pay
            else None,
        },
        "delivery": {
            "mix": delivery_mix,
            "fast_delivery_share_pct": fast_share,
            "kargo_share_pct": kargo_share,
        },
        "regional": {
            "java_share_pct": java_share,
            "ex_java_share_pct": ex_java_share,
            "java_nmv": round(java_nmv, 2),
            "ex_java_nmv": round(ex_java_nmv, 2),
            "java_cancel_pct": java_cr,
            "ex_java_cancel_pct": ex_java_cr,
            "top_provinces": [p for p in provs if p["province"] != "Other"][:5],
        },
    }


def _build_pd_verdicts(
    kpis: dict[str, Any],
    payment_rows: list[dict[str, Any]],
    delivery_rows: list[dict[str, Any]],
    provinces: list[dict[str, Any]],
    regions: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Generates 4 bilingual Signal Orange .jc-gcard Executive Verdict & Mitigation cards."""
    if (kpis.get("total_nmv") or 0) <= 0:
        return []

    cards: list[dict[str, Any]] = []

    # 1. Payment Risk & Leakage
    sig_pay = [p for p in payment_rows if p["gross_orders"] >= 50 and p["payment_type"] != "Others"]
    if sig_pay:
        worst_p = max(sig_pay, key=lambda x: x["cancel_rate_pct"])
        best_p = min(sig_pay, key=lambda x: x["cancel_rate_pct"])
        cards.append(
            {
                "category_en": "Payment Leakage Alert",
                "category_id": "Risiko Pembayaran",
                "card_tone": "alert" if worst_p["cancel_rate_pct"] >= 22.0 else "warm",
                "highlight": f"{worst_p['cancel_rate_pct']:.1f}% CR",
                "subtitle_en": f"{worst_p['payment_type']} highest cancel vs {best_p['payment_type']} ({best_p['cancel_rate_pct']:.1f}%)",
                "subtitle_id": f"{worst_p['payment_type']} cancel tertinggi vs {best_p['payment_type']} ({best_p['cancel_rate_pct']:.1f}%)",
                "verdict_en": (
                    f"{worst_p['payment_type']} lost {worst_p['cancel_orders']:,} orders ({_fmt_rp(worst_p['gmv_leakage'])} GMV→NMV gap) "
                    f"out of {worst_p['gross_orders']:,} gross orders."
                ),
                "verdict_id": (
                    f"{worst_p['payment_type']} kehilangan {worst_p['cancel_orders']:,} order (selisih GMV→NMV {_fmt_rp(worst_p['gmv_leakage'])}) "
                    f"dari {worst_p['gross_orders']:,} gross orders."
                ),
                "mitigation_en": (
                    f"Trigger faster unpaid-order auto-reminders for {worst_p['payment_type']} buyers and incentivize "
                    f"prepaid conversion via {best_p['payment_type']} / instant checkout promos."
                ),
                "mitigation_id": (
                    f"Aktifkan auto-reminder bayar lebih cepat untuk pembeli {worst_p['payment_type']} dan dorong konversi "
                    f"ke {best_p['payment_type']} lewat promo checkout instan."
                ),
                "cta_scroll": "#pdPaymentSection",
                "cta_label_en": "Audit Payment Mix",
                "cta_label_id": "Audit Pembayaran",
            }
        )

    # 2. High-Value Basket Lever (Paylater / Card AOV — healthy cancel & meaningful share)
    named_pay = [
        p for p in payment_rows
        if p["net_orders"] >= 30 and p["payment_type"] != "Others" and p["nmv_share_pct"] >= 1.0 and p["cancel_rate_pct"] < 25.0
    ] or [p for p in payment_rows if p["net_orders"] >= 30 and p["payment_type"] != "Others"]
    if named_pay:
        top_aov_p = max(named_pay, key=lambda x: x["aov"])
        avg_aov = kpis.get("overall_aov") or 1
        lift_pct = ((top_aov_p["aov"] - avg_aov) / avg_aov * 100.0) if avg_aov > 0 else 0.0
        cards.append(
            {
                "category_en": "Basket Size Lever",
                "category_id": "Pengungkit AOV",
                "card_tone": "default",
                "highlight": _fmt_rp(top_aov_p["aov"]),
                "subtitle_en": f"{top_aov_p['payment_type']} AOV ({lift_pct:+.0f}% vs avg)",
                "subtitle_id": f"AOV {top_aov_p['payment_type']} ({lift_pct:+.0f}% vs rata-rata)",
                "verdict_en": (
                    f"{top_aov_p['payment_type']} generates {top_aov_p['nmv_share_pct']:.1f}% of NMV ({_fmt_rp(top_aov_p['nmv'])}) "
                    f"with {top_aov_p['abs']:.2f} items/order vs portfolio AOV {_fmt_rp(avg_aov)}."
                ),
                "verdict_id": (
                    f"{top_aov_p['payment_type']} menyumbang {top_aov_p['nmv_share_pct']:.1f}% NMV ({_fmt_rp(top_aov_p['nmv'])}) "
                    f"dengan {top_aov_p['abs']:.2f} item/order vs rata-rata AOV {_fmt_rp(avg_aov)}."
                ),
                "mitigation_en": (
                    f"Bundle high-ticket SKUs with 0% installment / {top_aov_p['payment_type']} vouchers during Double Date & Payday to lift AOV."
                ),
                "mitigation_id": (
                    f"Paketkan SKU bernilai tinggi dengan promo cicilan 0% / voucher {top_aov_p['payment_type']} saat Double Date & Payday."
                ),
                "cta_scroll": "#pdPaymentSection",
                "cta_label_en": "View AOV vs CR",
                "cta_label_id": "Lihat AOV vs CR",
            }
        )

    # 3. Logistics SLA & Fulfillment
    sig_del = [d for d in delivery_rows if d["gross_orders"] >= 30 and d["delivery_category"] != "Others"]
    if sig_del:
        top_del = max(sig_del, key=lambda x: x["nmv"])
        best_del = min(sig_del, key=lambda x: x["cancel_rate_pct"])
        worst_del = max(sig_del, key=lambda x: x["cancel_rate_pct"])
        cards.append(
            {
                "category_en": "Logistics SLA Signal",
                "category_id": "Sinyal SLA Logistik",
                "card_tone": "deep",
                "highlight": f"{kpis['fast_delivery_share_pct']:.1f}% Fast",
                "subtitle_en": f"Instant & Same Day · {best_del['delivery_category']} lowest CR ({best_del['cancel_rate_pct']:.1f}%)",
                "subtitle_id": f"Instant & Same Day · {best_del['delivery_category']} CR terendah ({best_del['cancel_rate_pct']:.1f}%)",
                "verdict_en": (
                    f"{top_del['delivery_category']} drives {top_del['nmv_share_pct']:.1f}% of NMV (Kargo: {kpis['kargo_share_pct']:.1f}%). "
                    f"{worst_del['delivery_category']} shows highest cancel rate at {worst_del['cancel_rate_pct']:.1f}%."
                ),
                "verdict_id": (
                    f"{top_del['delivery_category']} menguasai {top_del['nmv_share_pct']:.1f}% NMV (Kargo: {kpis['kargo_share_pct']:.1f}%). "
                    f"{worst_del['delivery_category']} mencatat cancel tertinggi di {worst_del['cancel_rate_pct']:.1f}%."
                ),
                "mitigation_en": (
                    "Prioritize Instant/Same Day visibility in Jabodetabek & tier-1 cities and audit courier SLA on high-cancel delivery tiers."
                ),
                "mitigation_id": (
                    "Maksimalkan visibilitas pengiriman Instant/Same Day di Jabodetabek & kota besar serta audit SLA kurir di kategori cancel tinggi."
                ),
                "cta_scroll": "#pdDeliverySection",
                "cta_label_en": "Inspect Logistics",
                "cta_label_id": "Bedah Logistik",
            }
        )

    # 4. Regional Expansion / Warehouse Signal (Java vs Ex-Java)
    java_cr = kpis.get("java_cancel_pct", 0.0)
    ex_cr = kpis.get("ex_java_cancel_pct", 0.0)
    ex_share = kpis.get("ex_java_share_pct", 0.0)
    ex_provs = [p for p in provinces if not p["is_java"] and p["province"] != "Other"]
    top_ex = ex_provs[0] if ex_provs else None
    gap = ex_cr - java_cr
    cards.append(
        {
            "category_en": "Regional Footprint",
            "category_id": "Sebaran Regional",
            "card_tone": "warm" if gap >= 3.0 else "default",
            "highlight": f"{ex_share:.1f}% Ex-Java",
            "subtitle_en": (
                f"Ex-Java CR {ex_cr:.1f}% ({gap:+.1f}pp vs Java {java_cr:.1f}%)"
                if top_ex
                else f"Java holds {kpis.get('java_share_pct', 0):.1f}% of NMV"
            ),
            "subtitle_id": (
                f"CR Luar Jawa {ex_cr:.1f}% ({gap:+.1f}pp vs Jawa {java_cr:.1f}%)"
                if top_ex
                else f"Jawa menyumbang {kpis.get('java_share_pct', 0):.1f}% NMV"
            ),
            "verdict_en": (
                f"Top Ex-Java market is {top_ex['short_name']} ({_fmt_rp(top_ex['nmv'])} • CR {top_ex['cancel_rate_pct']:.1f}%). "
                f"Outer-island cancellation is {abs(gap):.1f}pp {'higher' if gap >= 0 else 'lower'} than Java."
                if top_ex
                else "Sales are concentrated primarily in Java provinces."
            ),
            "verdict_id": (
                f"Pasar Luar Jawa terbesar adalah {top_ex['short_name']} ({_fmt_rp(top_ex['nmv'])} • CR {top_ex['cancel_rate_pct']:.1f}%). "
                f"Cancel rate Luar Jawa {abs(gap):.1f}pp {'lebih tinggi' if gap >= 0 else 'lebih rendah'} dibanding Jawa."
                if top_ex
                else "Penjualan terkonsentrasi di pulau Jawa."
            ),
            "mitigation_en": (
                "Evaluate regional 3PL / marketplace fulfillment warehousing (Sumatra/Sulawesi) & targeted shipping subsidies to cut outer-island cancel leakage."
                if gap >= 2.0
                else "Maintain outer-island shipping vouchers and Kargo rate competitiveness to expand Ex-Java share."
            ),
            "mitigation_id": (
                "Evaluasi gudang 3PL / fulfillment marketplace regional (Sumatera/Sulawesi) & subsidi ongkir terarah untuk menekan cancel Luar Jawa."
                if gap >= 2.0
                else "Pertahankan voucher ongkir Luar Jawa & daya saing tarif Kargo untuk memperbesar porsi Ex-Java."
            ),
            "cta_scroll": "#pdMapSection",
            "cta_label_en": "Explore Indonesia Map",
            "cta_label_id": "Buka Peta Indonesia",
        }
    )

    return cards[:4]


def get_analytics_payment_delivery_data(
    user: User,
    start_date_str: str | None = None,
    end_date_str: str | None = None,
    preset: str | None = None,
    dimension: str = "brand",
    selected_brand_group: str | list[str] | None = None,
    selected_brands: list[str] | None = None,
    selected_platforms: list[str] | None = None,
    exclude_others: bool = False,
    export_all: bool = False,
) -> dict[str, Any]:
    """
    Comprehensive lazy-loaded Payment, Logistics & Regional deep-dive for Sales Analytics.
    Powers:
      - Hairline KPI strip + 4 .jc-gcard Executive Verdict cards
      - Payment Economics (Mix, Growth, AOV vs Cancel Rate, Platform x Payment)
      - Delivery Category Forensics & Time Trend
      - Indonesia Province Choropleth Map + Island Region Rollup + Province Leaderboard
      - Cross-Dimensional Payment x Delivery Risk Heatmap
      - On-demand full Excel export (`export_all=True`)
    """
    if dimension not in ("brand", "brand_group"):
        dimension = "brand"

    filter_opts = get_analytics_filter_options(user)
    def_start = date.fromisoformat(filter_opts["default_start_date"])
    def_end = date.fromisoformat(filter_opts["default_end_date"])
    start_d = parse_date(start_date_str, def_start)
    end_d = parse_date(end_date_str, def_end)
    if start_d > end_d:
        start_d, end_d = end_d, start_d

    prev_start_d, prev_end_d, comp_type, comp_label = get_analytics_comparison_dates(start_d, end_d, preset=preset)
    num_days = (end_d - start_d).days + 1

    base_qs = _apply_dimension_filters(
        PaymentDeliveryMart.objects.all(),
        user=user,
        dimension=dimension,
        selected_brand_group=selected_brand_group,
        selected_brands=selected_brands,
        selected_platforms=selected_platforms,
        default_single_brand=True,
    )

    curr_qs = base_qs.filter(date__range=(start_d, end_d))
    prev_qs = base_qs.filter(date__range=(prev_start_d, prev_end_d))

    if exclude_others:
        curr_qs = curr_qs.exclude(payment_type="Others").exclude(delivery_category="Others")
        prev_qs = prev_qs.exclude(payment_type="Others").exclude(delivery_category="Others")

    if export_all:
        export_rows = []
        raw_exp = (
            curr_qs.values(
                "platform", "province", "district_code", "district_clean",
                "payment_type", "delivery_category",
            )
            .annotate(**_agg_fields())
            .order_by("-nmv")
        )
        for r in raw_exp.iterator(chunk_size=2000):
            m = _calc_metrics(r)
            pname = (r["province"] or "Other").strip()
            dcode = (r.get("district_code") or "").strip()
            dclean = (r.get("district_clean") or "Unknown").strip()
            export_rows.append(
                {
                    "platform": _normalize_platform_name(r["platform"]),
                    "region": PROVINCE_TO_REGION.get(pname, "Other"),
                    "province": PROVINCE_SHORT_LABEL.get(pname, pname),
                    "district_code": dcode,
                    "district_clean": dclean,
                    "payment_type": (r["payment_type"] or "Others").strip(),
                    "delivery_category": (r["delivery_category"] or "Others").strip(),
                    **m,
                }
            )
        return {
            "status": "ok",
            "start_date": start_d.isoformat(),
            "end_date": end_d.isoformat(),
            "total_rows": len(export_rows),
            "rows": export_rows,
        }

    # 1. Payment Breakdown (Current vs Comparison)
    pay_curr_raw = list(curr_qs.values("payment_type").annotate(**_agg_fields()))
    pay_prev_map = {
        (r["payment_type"] or "Others").strip(): _calc_metrics(r)
        for r in prev_qs.values("payment_type").annotate(**_agg_fields())
    }

    tot_curr = _calc_metrics(
        {
            "nmv": sum(float(r.get("nmv") or 0) for r in pay_curr_raw),
            "gmv": sum(float(r.get("gmv") or 0) for r in pay_curr_raw),
            "net_orders": sum(int(r.get("net_orders") or 0) for r in pay_curr_raw),
            "gross_orders": sum(int(r.get("gross_orders") or 0) for r in pay_curr_raw),
            "net_quantity": sum(float(r.get("net_quantity") or 0) for r in pay_curr_raw),
            "gross_quantity": sum(float(r.get("gross_quantity") or 0) for r in pay_curr_raw),
        }
    )
    total_nmv = tot_curr["nmv"]
    total_net_ord = tot_curr["net_orders"]

    payment_breakdown: list[dict[str, Any]] = []
    for r in pay_curr_raw:
        ptype = (r["payment_type"] or "Others").strip()
        m = _calc_metrics(r)
        pm = pay_prev_map.get(ptype, _calc_metrics({}))
        m["payment_type"] = ptype
        m["nmv_share_pct"] = round((m["nmv"] / total_nmv * 100.0) if total_nmv > 0 else 0.0, 1)
        m["order_share_pct"] = round((m["net_orders"] / total_net_ord * 100.0) if total_net_ord > 0 else 0.0, 1)
        m["prev_nmv"] = pm["nmv"]
        m["nmv_growth_pct"] = calc_growth(m["nmv"], pm["nmv"])
        m["prev_cancel_rate_pct"] = pm["cancel_rate_pct"]
        payment_breakdown.append(m)
    payment_breakdown.sort(key=lambda x: x["nmv"], reverse=True)

    # 2. Platform x Payment Matrix
    pp_raw = list(curr_qs.values("platform", "payment_type").annotate(**_agg_fields()))
    plat_totals: dict[str, float] = defaultdict(float)
    plat_pay_map: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for r in pp_raw:
        pl = _normalize_platform_name(r["platform"])
        pt = (r["payment_type"] or "Others").strip()
        m = _calc_metrics(r)
        plat_totals[pl] += m["nmv"]
        if pt in plat_pay_map[pl]:
            # Merge Tiktok/TikTok casing if both existed
            prev_e = plat_pay_map[pl][pt]
            merged = {
                "nmv": prev_e["nmv"] + m["nmv"],
                "gmv": prev_e["gmv"] + m["gmv"],
                "net_orders": prev_e["net_orders"] + m["net_orders"],
                "gross_orders": prev_e["gross_orders"] + m["gross_orders"],
                "net_quantity": prev_e["net_quantity"] + m["net_quantity"],
                "gross_quantity": prev_e["gross_quantity"] + m["gross_quantity"],
            }
            plat_pay_map[pl][pt] = _calc_metrics(merged)
        else:
            plat_pay_map[pl][pt] = m

    platform_payment: list[dict[str, Any]] = []
    for pl, p_tot in sorted(plat_totals.items(), key=lambda x: x[1], reverse=True):
        items = []
        for pt, m in sorted(plat_pay_map[pl].items(), key=lambda x: x[1]["nmv"], reverse=True):
            items.append(
                {
                    "payment_type": pt,
                    "nmv": m["nmv"],
                    "share_pct": round((m["nmv"] / p_tot * 100.0) if p_tot > 0 else 0.0, 1),
                    "cancel_rate_pct": m["cancel_rate_pct"],
                    "aov": m["aov"],
                }
            )
        platform_payment.append({"platform": pl, "total_nmv": round(p_tot, 2), "payments": items})

    # 3. Delivery Breakdown (Current vs Comparison)
    del_curr_raw = list(curr_qs.values("delivery_category").annotate(**_agg_fields()))
    del_prev_map = {
        (r["delivery_category"] or "Others").strip(): _calc_metrics(r)
        for r in prev_qs.values("delivery_category").annotate(**_agg_fields())
    }
    delivery_breakdown: list[dict[str, Any]] = []
    for r in del_curr_raw:
        dcat = (r["delivery_category"] or "Others").strip()
        m = _calc_metrics(r)
        pm = del_prev_map.get(dcat, _calc_metrics({}))
        m["delivery_category"] = dcat
        m["nmv_share_pct"] = round((m["nmv"] / total_nmv * 100.0) if total_nmv > 0 else 0.0, 1)
        m["order_share_pct"] = round((m["net_orders"] / total_net_ord * 100.0) if total_net_ord > 0 else 0.0, 1)
        m["nmv_growth_pct"] = calc_growth(m["nmv"], pm["nmv"])
        delivery_breakdown.append(m)
    delivery_breakdown.sort(key=lambda x: x["nmv"], reverse=True)

    # 4. Delivery Time Trend (daily <= 45d, monthly > 45d)
    granularity = "daily" if num_days <= 45 else "monthly"
    trend_buckets: dict[str, dict[str, float]] = defaultdict(lambda: {"Regular": 0.0, "Kargo": 0.0, "Regular Hemat": 0.0, "Fast": 0.0, "Other": 0.0})
    trend_labels: dict[str, str] = {}

    if granularity == "daily":
        tr_rows = curr_qs.values("date", "delivery_category").annotate(nmv=Sum("nmv")).order_by("date")
        for r in tr_rows:
            d = r["date"]
            if not d:
                continue
            k = d.isoformat()
            trend_labels[k] = d.strftime("%d %b")
            cat = (r["delivery_category"] or "Others").strip()
            val = float(r.get("nmv") or 0)
            if cat == "Regular":
                trend_buckets[k]["Regular"] += val
            elif cat == "Kargo":
                trend_buckets[k]["Kargo"] += val
            elif cat == "Regular Hemat":
                trend_buckets[k]["Regular Hemat"] += val
            elif cat in FAST_DELIVERY_CATS:
                trend_buckets[k]["Fast"] += val
            else:
                trend_buckets[k]["Other"] += val
    else:
        tr_rows = (
            curr_qs.annotate(bucket=TruncMonth("date"))
            .values("bucket", "delivery_category")
            .annotate(nmv=Sum("nmv"))
            .order_by("bucket")
        )
        for r in tr_rows:
            b = r["bucket"]
            if not b:
                continue
            k = b.strftime("%Y-%m")
            trend_labels[k] = b.strftime("%b %Y")
            cat = (r["delivery_category"] or "Others").strip()
            val = float(r.get("nmv") or 0)
            if cat == "Regular":
                trend_buckets[k]["Regular"] += val
            elif cat == "Kargo":
                trend_buckets[k]["Kargo"] += val
            elif cat == "Regular Hemat":
                trend_buckets[k]["Regular Hemat"] += val
            elif cat in FAST_DELIVERY_CATS:
                trend_buckets[k]["Fast"] += val
            else:
                trend_buckets[k]["Other"] += val

    delivery_trend = [
        {
            "key": k,
            "label": trend_labels[k],
            "Regular": round(trend_buckets[k]["Regular"], 2),
            "Kargo": round(trend_buckets[k]["Kargo"], 2),
            "Regular Hemat": round(trend_buckets[k]["Regular Hemat"], 2),
            "Fast": round(trend_buckets[k]["Fast"], 2),
            "Other": round(trend_buckets[k]["Other"], 2),
        }
        for k in sorted(trend_labels.keys())
    ]

    # 5. Unified Province (34) + District (514) Breakdown via 3 lean scans (instead of 4+4)
    def _empty_acc() -> dict[str, float]:
        return {"nmv": 0.0, "gmv": 0.0, "net_orders": 0, "gross_orders": 0, "net_quantity": 0.0, "gross_quantity": 0.0}

    # Scan A: District x Province x Payment (feeds district totals, province totals, COD share, COD cancel %, top payment)
    geo_pay_raw = list(
        curr_qs.values("district_code", "district_clean", "province", "payment_type").annotate(**_agg_fields())
    )
    prov_acc: dict[str, dict[str, float]] = defaultdict(_empty_acc)
    prov_cod_nmv: dict[str, float] = defaultdict(float)
    prov_cod_go: dict[str, int] = defaultdict(int)
    prov_cod_no: dict[str, int] = defaultdict(int)
    prov_pay_nmv: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))

    dist_acc: dict[str, dict[str, float]] = defaultdict(_empty_acc)
    dist_name_map: dict[str, str] = {}
    dist_prov_nmv: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    dist_cod_nmv: dict[str, float] = defaultdict(float)
    dist_cod_go: dict[str, int] = defaultdict(int)
    dist_cod_no: dict[str, int] = defaultdict(int)
    dist_pay_nmv: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))

    for r in geo_pay_raw:
        pn = (r["province"] or "Other").strip()
        dc_code = (r.get("district_code") or "").strip()
        dc_name = (r.get("district_clean") or "Unknown").strip()
        pt = (r["payment_type"] or "Others").strip()
        nmv = float(r.get("nmv") or 0)
        gmv = float(r.get("gmv") or 0)
        no = int(r.get("net_orders") or 0)
        go = int(r.get("gross_orders") or 0)
        nq = float(r.get("net_quantity") or 0)
        gq = float(r.get("gross_quantity") or 0)

        pa = prov_acc[pn]
        pa["nmv"] += nmv
        pa["gmv"] += gmv
        pa["net_orders"] += no
        pa["gross_orders"] += go
        pa["net_quantity"] += nq
        pa["gross_quantity"] += gq
        prov_pay_nmv[pn][pt] += nmv
        if pt == "COD":
            prov_cod_nmv[pn] += nmv
            prov_cod_go[pn] += go
            prov_cod_no[pn] += no

        if dc_code:
            da = dist_acc[dc_code]
            da["nmv"] += nmv
            da["gmv"] += gmv
            da["net_orders"] += no
            da["gross_orders"] += go
            da["net_quantity"] += nq
            da["gross_quantity"] += gq
            if dc_code not in dist_name_map or (dist_name_map[dc_code] == "Unknown" and dc_name != "Unknown"):
                dist_name_map[dc_code] = dc_name
            dist_prov_nmv[dc_code][pn] += nmv if nmv > 0 else float(go)
            dist_pay_nmv[dc_code][pt] += nmv
            if pt == "COD":
                dist_cod_nmv[dc_code] += nmv
                dist_cod_go[dc_code] += go
                dist_cod_no[dc_code] += no

    # Scan B: District x Province x Delivery (feeds fast delivery share & top delivery for both provinces & districts)
    geo_del_raw = list(
        curr_qs.values("district_code", "province", "delivery_category").annotate(nmv=Sum("nmv"))
    )
    prov_fast_nmv: dict[str, float] = defaultdict(float)
    prov_del_nmv: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    dist_fast_nmv: dict[str, float] = defaultdict(float)
    dist_del_nmv: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))

    for r in geo_del_raw:
        pn = (r["province"] or "Other").strip()
        dc_code = (r.get("district_code") or "").strip()
        dcat = (r["delivery_category"] or "Others").strip()
        v = float(r.get("nmv") or 0)
        prov_del_nmv[pn][dcat] += v
        if dcat in FAST_DELIVERY_CATS:
            prov_fast_nmv[pn] += v
        if dc_code:
            dist_del_nmv[dc_code][dcat] += v
            if dcat in FAST_DELIVERY_CATS:
                dist_fast_nmv[dc_code] += v

    # Scan C: Previous period NMV for both provinces & districts
    geo_prev_raw = list(prev_qs.values("district_code", "province").annotate(nmv=Sum("nmv")))
    prov_prev_nmv: dict[str, float] = defaultdict(float)
    dist_prev_nmv: dict[str, float] = defaultdict(float)
    for r in geo_prev_raw:
        pn = (r["province"] or "Other").strip()
        dc_code = (r.get("district_code") or "").strip()
        v = float(r.get("nmv") or 0)
        prov_prev_nmv[pn] += v
        if dc_code:
            dist_prev_nmv[dc_code] += v

    provinces: list[dict[str, Any]] = []
    region_acc: dict[str, dict[str, float]] = defaultdict(_empty_acc)
    java_nmv = ex_java_nmv = 0.0
    java_go = java_no = ex_go = ex_no = 0

    for pname, raw_p in prov_acc.items():
        m = _calc_metrics(raw_p)
        p_prev = prov_prev_nmv.get(pname, 0.0)
        is_java = pname in JAVA_PROVINCES
        reg = PROVINCE_TO_REGION.get(pname, "Other")

        if pname != "Other":
            if is_java:
                java_nmv += m["nmv"]
                java_go += m["gross_orders"]
                java_no += m["net_orders"]
            else:
                ex_java_nmv += m["nmv"]
                ex_go += m["gross_orders"]
                ex_no += m["net_orders"]

        for fld in ("nmv", "gmv", "net_orders", "gross_orders", "net_quantity", "gross_quantity"):
            region_acc[reg][fld] += m[fld]

        best_pay = max(prov_pay_nmv[pname].items(), key=lambda x: x[1])[0] if prov_pay_nmv.get(pname) else "—"
        best_del = max(prov_del_nmv[pname].items(), key=lambda x: x[1])[0] if prov_del_nmv.get(pname) else "—"
        c_go = prov_cod_go.get(pname, 0)
        c_no = prov_cod_no.get(pname, 0)
        cod_cr = round(((c_go - c_no) / c_go * 100.0) if c_go > 0 else 0.0, 1)

        provinces.append(
            {
                "province": pname,
                "short_name": PROVINCE_SHORT_LABEL.get(pname, pname),
                "geo_name": PROVINCE_TO_GEOJSON.get(pname, ""),
                "region": reg,
                "is_java": is_java,
                "nmv_share_pct": round((m["nmv"] / total_nmv * 100.0) if total_nmv > 0 else 0.0, 2),
                "nmv_growth_pct": calc_growth(m["nmv"], p_prev),
                "cod_share_pct": round((prov_cod_nmv[pname] / m["nmv"] * 100.0) if m["nmv"] > 0 else 0.0, 1),
                "cod_cancel_pct": cod_cr,
                "fast_delivery_share_pct": round((prov_fast_nmv[pname] / m["nmv"] * 100.0) if m["nmv"] > 0 else 0.0, 1),
                "top_payment": best_pay,
                "top_delivery": best_del,
                **m,
            }
        )
    provinces.sort(key=lambda x: x["nmv"], reverse=True)

    districts: list[dict[str, Any]] = []
    for dc_code, raw_d in dist_acc.items():
        m = _calc_metrics(raw_d)
        # Pick primary non-"Other" province for this district if available
        p_counts = dist_prov_nmv.get(dc_code, {})
        non_other = {k: v for k, v in p_counts.items() if k and k != "Other"}
        if non_other:
            pname = max(non_other.items(), key=lambda x: x[1])[0]
        elif p_counts:
            pname = max(p_counts.items(), key=lambda x: x[1])[0]
        else:
            pname = "Other"

        d_prev = dist_prev_nmv.get(dc_code, 0.0)
        best_pay = max(dist_pay_nmv[dc_code].items(), key=lambda x: x[1])[0] if dist_pay_nmv.get(dc_code) else "—"
        best_del = max(dist_del_nmv[dc_code].items(), key=lambda x: x[1])[0] if dist_del_nmv.get(dc_code) else "—"
        c_go = dist_cod_go.get(dc_code, 0)
        c_no = dist_cod_no.get(dc_code, 0)
        cod_cr = round(((c_go - c_no) / c_go * 100.0) if c_go > 0 else 0.0, 1)

        districts.append(
            {
                "code": dc_code,
                "name": dist_name_map.get(dc_code, dc_code),
                "province": pname,
                "short_province": PROVINCE_SHORT_LABEL.get(pname, pname),
                "geo_prov": PROVINCE_TO_GEOJSON.get(pname, ""),
                "region": PROVINCE_TO_REGION.get(pname, "Other"),
                "is_java": pname in JAVA_PROVINCES,
                "nmv_share_pct": round((m["nmv"] / total_nmv * 100.0) if total_nmv > 0 else 0.0, 2),
                "nmv_growth_pct": calc_growth(m["nmv"], d_prev),
                "cod_share_pct": round((dist_cod_nmv[dc_code] / m["nmv"] * 100.0) if m["nmv"] > 0 else 0.0, 1),
                "cod_cancel_pct": cod_cr,
                "fast_delivery_share_pct": round((dist_fast_nmv[dc_code] / m["nmv"] * 100.0) if m["nmv"] > 0 else 0.0, 1),
                "top_payment": best_pay,
                "top_delivery": best_del,
                **m,
            }
        )
    districts.sort(key=lambda x: x["nmv"], reverse=True)

    regions: list[dict[str, Any]] = []
    for reg_name, raw_r in region_acc.items():
        rm = _calc_metrics(raw_r)
        rm["region"] = reg_name
        rm["nmv_share_pct"] = round((rm["nmv"] / total_nmv * 100.0) if total_nmv > 0 else 0.0, 1)
        regions.append(rm)
    regions.sort(key=lambda x: x["nmv"], reverse=True)

    # 6. Cross-Dimensional Payment x Delivery Matrix
    pd_raw = list(curr_qs.values("payment_type", "delivery_category").annotate(**_agg_fields()))
    pd_matrix: list[dict[str, Any]] = []
    for r in pd_raw:
        pt = (r["payment_type"] or "Others").strip()
        dc = (r["delivery_category"] or "Others").strip()
        m = _calc_metrics(r)
        m["payment_type"] = pt
        m["delivery_category"] = dc
        m["nmv_share_pct"] = round((m["nmv"] / total_nmv * 100.0) if total_nmv > 0 else 0.0, 2)
        pd_matrix.append(m)

    # Headline KPIs
    cod_row = next((x for x in payment_breakdown if x["payment_type"] == "COD"), None)
    pl_row = next((x for x in payment_breakdown if x["payment_type"] == "Paylater"), None)
    fast_nmv = sum(x["nmv"] for x in delivery_breakdown if x["delivery_category"] in FAST_DELIVERY_CATS)
    kargo_row = next((x for x in delivery_breakdown if x["delivery_category"] == "Kargo"), None)

    known_geo = java_nmv + ex_java_nmv
    java_share = round((java_nmv / known_geo * 100.0) if known_geo > 0 else 0.0, 1)
    ex_java_share = round((ex_java_nmv / known_geo * 100.0) if known_geo > 0 else 0.0, 1)
    java_cr = round(((java_go - java_no) / java_go * 100.0) if java_go > 0 else 0.0, 1)
    ex_java_cr = round(((ex_go - ex_no) / ex_go * 100.0) if ex_go > 0 else 0.0, 1)

    sig_pays = [x for x in payment_breakdown if x["gross_orders"] >= 30 and x["payment_type"] != "Others"]
    risk_pay = max(sig_pays, key=lambda x: x["cancel_rate_pct"]) if sig_pays else None

    kpis = {
        "total_nmv": tot_curr["nmv"],
        "total_gmv": tot_curr["gmv"],
        "net_orders": tot_curr["net_orders"],
        "gross_orders": tot_curr["gross_orders"],
        "overall_aov": tot_curr["aov"],
        "overall_abs": tot_curr["abs"],
        "overall_cancel_pct": tot_curr["cancel_rate_pct"],
        "cod_nmv_share_pct": cod_row["nmv_share_pct"] if cod_row else 0.0,
        "cod_order_share_pct": cod_row["order_share_pct"] if cod_row else 0.0,
        "cod_cancel_pct": cod_row["cancel_rate_pct"] if cod_row else 0.0,
        "paylater_nmv_share_pct": pl_row["nmv_share_pct"] if pl_row else 0.0,
        "paylater_aov": pl_row["aov"] if pl_row else 0,
        "fast_delivery_share_pct": round((fast_nmv / total_nmv * 100.0) if total_nmv > 0 else 0.0, 1),
        "kargo_share_pct": kargo_row["nmv_share_pct"] if kargo_row else 0.0,
        "java_share_pct": java_share,
        "ex_java_share_pct": ex_java_share,
        "java_cancel_pct": java_cr,
        "ex_java_cancel_pct": ex_java_cr,
        "highest_risk_payment": risk_pay["payment_type"] if risk_pay else "—",
        "highest_risk_payment_cr": risk_pay["cancel_rate_pct"] if risk_pay else 0.0,
        "active_provinces": len([p for p in provinces if p["province"] != "Other" and p["nmv"] > 0]),
        "active_districts": len([d for d in districts if d["nmv"] > 0]),
    }

    verdicts = _build_pd_verdicts(kpis, payment_breakdown, delivery_breakdown, provinces, regions)

    return {
        "status": "ok",
        "meta": {
            "start_date": start_d.isoformat(),
            "end_date": end_d.isoformat(),
            "prev_start_date": prev_start_d.isoformat(),
            "prev_end_date": prev_end_d.isoformat(),
            "comp_type": comp_type,
            "comp_label": comp_label,
            "granularity": granularity,
            "exclude_others": exclude_others,
        },
        "kpis": kpis,
        "verdicts": verdicts,
        "payment_breakdown": payment_breakdown,
        "platform_payment": platform_payment,
        "delivery_breakdown": delivery_breakdown,
        "delivery_trend": delivery_trend,
        "provinces": provinces,
        "districts": districts,
        "regions": regions,
        "payment_delivery_matrix": pd_matrix,
    }
