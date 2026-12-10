"""
Authorized Cross-Page & Historical Function-Calling Tools for Jetcommerce BI AI Assistant.

Every tool strictly executes through each module's existing Django service / ORM
authorization layer (`user` + `UserBrand`), NEVER accepting raw SQL or bypassing
brand-level access controls.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any
from urllib.parse import urlencode

from django.test import RequestFactory
from django.utils import timezone


APP_SITEMAP_CONTEXT = (
    "JETCOMMERCE BI DASHBOARD SITEMAP (ALL 9 PAGES YOU CAN ACCESS VIA TOOLS):\n"
    "1. Sales Dashboard — Summary (`fetch_sales_summary`): Daily & MTD NMV/GMV pacing, Today's Commercial Pulse (vs Yesterday & 7D avg), "
    "Anomaly Watch (behind target, CVR drop, high CR), Cancellation MTD, Platform Mix, and Brand Leaderboard for ANY historical `as_of_date`.\n"
    "2. Sales Dashboard — Analytics (`fetch_sales_analytics`): Periodic Sales Analytics for ANY historical date range (`start_date`..`end_date`) "
    "vs M-1/P-ND, including Unit Economics (AOV, ASP, ABS, Visitors, CVR, CR), Platform Target Pacing, SKU Pareto & Promo-Burn SKUs, and Cancellation Forensics.\n"
    "3. Double Date / Payday Leaderboard (`fetch_double_date_campaign`): Campaign War-Room standings, podium winners, hourly velocity & peak hours, "
    "platform breakdown, MoM/YoY campaign uplift, and list of available historical campaign dates (e.g. 11.11, 10.10, Payday).\n"
    "4. Periodic Reports / Order Mart (`fetch_periodic_order_mart`): Consolidated periodic NMV/GMV/Orders/AOV/ASP, daily NMV/GMV trend, "
    "seller vs platform discounts, and Brand×Platform pivot vs M-1 & YoY for ANY date range.\n"
    "5. Livestream Performance (`fetch_livestream_performance`): Shopee Live & TikTok Live GMV, Live Hours, GMV/Hour, GPM, Viewer→Buyer Funnel, "
    "Day-of-Week efficiency patterns, Brand Quadrants, and Top Hosts/Creators for ANY date range.\n"
    "6. Short Video Summary & Analytics (`fetch_short_video_performance`): TikTok & Shopee Short Video GMV, Views, Video Orders, GPM, CTR, CTOR, "
    "Engagement Rate, 30-day trend, Funnel, Platform specifics, Brand breakdown, and Top Creators/Videos.\n"
    "7. Product Mapping (`fetch_catalog_and_targets` with module='product_mapping'): Master SKU-to-Category mapping completeness %, "
    "mapped vs unmapped SKU backlog, category distribution, and unmapped SKU samples.\n"
    "8. Target Management (`fetch_catalog_and_targets` with module='target_management'): Monthly & daily sales target allocations by Brand, "
    "Platform, Store, and Store PIC, plus zero/missing target gaps for ANY month (`YYYY-MM`).\n"
    "9. Multi-Period & Cross-Channel Aggregator (`analyze_cross_channel_periods`): Aggregates & compares Total Sales (NMV/GMV) vs Livestream GMV "
    "vs Short Video GMV across ANY custom periods (e.g. Q1 vs Q2, H1 vs H2, monthly trends), returning exact Top & Bottom performing brands "
    "and exact `(Livestream + Short Video) %` revenue contribution per period and per brand!"
)


TOOL_LABELS: dict[str, str] = {
    "analyze_cross_channel_periods": "Cross-Channel Multi-Period Analysis",
    "fetch_sales_summary": "Sales Summary",
    "fetch_sales_analytics": "Sales Analytics",
    "fetch_double_date_campaign": "Double Date Campaign",
    "fetch_periodic_order_mart": "Periodic Reports",
    "fetch_livestream_performance": "Livestream",
    "fetch_short_video_performance": "Short Video",
    "fetch_catalog_and_targets": "Data Management",
}


AI_TOOL_DECLARATIONS: list[dict[str, Any]] = [
    {
        "functionDeclarations": [
            {
                "name": "analyze_cross_channel_periods",
                "description": (
                    "POWERFUL MULTI-PERIOD & CROSS-CHANNEL AGGREGATOR. ALWAYS CALL THIS TOOL when the user asks to:\n"
                    "- Aggregate or compare multiple periods (e.g. Q1 vs Q2, quarterly, H1 vs H2, multi-month).\n"
                    "- Find Top & Bottom performing brands across custom/historical periods.\n"
                    "- Compare Total Channel Sales (NMV/GMV) against Livestream GMV and Short Video GMV, or calculate "
                    "what % of total revenue comes from Livestream + Short Video (overall and per brand)!\n"
                    "Returns exact Python-computed totals, Top 5 & Bottom 5 brands, Live GMV, Video GMV, and Live+Video % share per period."
                ),
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "periods": {
                            "type": "ARRAY",
                            "description": "1 to 6 periods to aggregate & compare (e.g. [{'label': 'Q1 2026', 'start_date': '2026-01-01', 'end_date': '2026-03-31'}, {'label': 'Q2 2026', 'start_date': '2026-04-01', 'end_date': '2026-06-30'}]).",
                            "items": {
                                "type": "OBJECT",
                                "properties": {
                                    "label": {"type": "STRING", "description": "Short period label, e.g. 'Q1 2026' or 'Nov 2026'"},
                                    "start_date": {"type": "STRING", "description": "YYYY-MM-DD"},
                                    "end_date": {"type": "STRING", "description": "YYYY-MM-DD"},
                                },
                                "required": ["label", "start_date", "end_date"],
                            },
                        },
                        "brands": {
                            "type": "ARRAY",
                            "items": {"type": "STRING"},
                            "description": "Optional brand filter (omit for all authorized brands).",
                        },
                        "platforms": {
                            "type": "ARRAY",
                            "items": {"type": "STRING"},
                            "description": "Optional platform filter (omit for all platforms).",
                        },
                    },
                    "required": ["periods"],
                },
            },
            {
                "name": "fetch_sales_summary",
                "description": (
                    "Fetch Sales Dashboard Executive Summary (MTD pacing, Today's Commercial Pulse, Anomalies, "
                    "Cancellation MTD, Platform Mix, Brand Leaderboard) for any specific historical `as_of_date`, "
                    "brand(s), or platform(s). Use this when the user is on another page and asks about Sales/MTD/Anomalies, "
                    "or asks about a historical date/brand not shown in the active snapshot."
                ),
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "as_of_date": {
                            "type": "STRING",
                            "description": "Optional YYYY-MM-DD cutoff date (defaults to latest completed day / yesterday).",
                        },
                        "brands": {
                            "type": "ARRAY",
                            "items": {"type": "STRING"},
                            "description": "Optional list of brand names to filter (omit for all authorized brands).",
                        },
                        "platforms": {
                            "type": "ARRAY",
                            "items": {"type": "STRING"},
                            "description": "Optional list of platforms (e.g. ['Shopee', 'TikTok']).",
                        },
                    },
                },
            },
            {
                "name": "fetch_sales_analytics",
                "description": (
                    "Fetch Sales Dashboard Periodic Analytics for ANY historical date range (e.g. last month, last 30 days, "
                    "Q3, specific week) including M-1/P-ND growth, Unit Economics (AOV/ASP/CVR/CR), Platform Target Pacing, "
                    "SKU Pareto & Promo-Burn SKUs, and Cancellation Forensics."
                ),
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "start_date": {
                            "type": "STRING",
                            "description": "Start date in YYYY-MM-DD format.",
                        },
                        "end_date": {
                            "type": "STRING",
                            "description": "End date in YYYY-MM-DD format.",
                        },
                        "brands": {
                            "type": "ARRAY",
                            "items": {"type": "STRING"},
                            "description": "Optional brand filter (omit for all authorized brands).",
                        },
                        "platforms": {
                            "type": "ARRAY",
                            "items": {"type": "STRING"},
                            "description": "Optional marketplace platform filter.",
                        },
                    },
                    "required": ["start_date", "end_date"],
                },
            },
            {
                "name": "fetch_double_date_campaign",
                "description": (
                    "Fetch Double Date / Payday Campaign War-Room data (campaign GMV/NMV vs target, podium, brand standings, "
                    "peak hourly velocity, platform share, MoM/YoY uplift) AND available historical campaign dates."
                ),
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "campaign_date": {
                            "type": "STRING",
                            "description": "Optional campaign date YYYY-MM-DD (e.g. '2026-11-11' or '2026-11-25'). Omit to get the latest campaign + full list of available campaign dates.",
                        },
                        "brands": {
                            "type": "ARRAY",
                            "items": {"type": "STRING"},
                            "description": "Optional brand filter.",
                        },
                        "platforms": {
                            "type": "ARRAY",
                            "items": {"type": "STRING"},
                            "description": "Optional platform filter.",
                        },
                    },
                },
            },
            {
                "name": "fetch_periodic_order_mart",
                "description": (
                    "ALWAYS CALL THIS TOOL whenever the user asks about historical Sales NMV/GMV/Orders/AOV/ASP/Discounts "
                    "for ANY past month, past week, or custom date range not in the active snapshot (e.g. 'bulan lalu', "
                    "'November 2026', 'Oktober', 'kuartal lalu', '1-15 Nov'). Returns consolidated Total NMV, GMV, Net Orders, "
                    "AOV, ASP, Seller vs Platform discounts, daily trend, and Brand×Platform pivot vs M-1 & YoY."
                ),
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "start_date": {
                            "type": "STRING",
                            "description": "Start date YYYY-MM-DD.",
                        },
                        "end_date": {
                            "type": "STRING",
                            "description": "End date YYYY-MM-DD.",
                        },
                        "brands": {
                            "type": "ARRAY",
                            "items": {"type": "STRING"},
                            "description": "Optional brand filter.",
                        },
                        "platforms": {
                            "type": "ARRAY",
                            "items": {"type": "STRING"},
                            "description": "Optional platform filter.",
                        },
                    },
                    "required": ["start_date", "end_date"],
                },
            },
            {
                "name": "fetch_livestream_performance",
                "description": (
                    "Fetch Livestream Performance (Shopee Live & TikTok Live): Live GMV, Live Hours, GMV/Hour, GPM, "
                    "Viewer-to-Buyer Funnel, Day-of-Week efficiency pattern, Brand Quadrants, and Top Creators/Hosts "
                    "for current MTD or ANY historical date range."
                ),
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "start_date": {
                            "type": "STRING",
                            "description": "Optional start date YYYY-MM-DD (defaults to current MTD start).",
                        },
                        "end_date": {
                            "type": "STRING",
                            "description": "Optional end date YYYY-MM-DD (defaults to latest completed day).",
                        },
                        "brands": {
                            "type": "ARRAY",
                            "items": {"type": "STRING"},
                            "description": "Optional brand filter.",
                        },
                        "platforms": {
                            "type": "ARRAY",
                            "items": {"type": "STRING"},
                            "description": "Optional platform filter (e.g. ['Shopee'], ['TikTok']).",
                        },
                    },
                },
            },
            {
                "name": "fetch_short_video_performance",
                "description": (
                    "Fetch Short Video Commerce Performance (TikTok & Shopee Video): Video GMV, Views, Orders, GPM, "
                    "CTR, CTOR, Engagement Rate, Funnel, Platform split, Brand breakdown, 30-day trend, and Top Creators/Videos."
                ),
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "mode": {
                            "type": "STRING",
                            "enum": ["summary", "analytics"],
                            "description": "'summary' for MTD/WTD/Day/YTD overview + 30d trend; 'analytics' for custom historical date range + funnel + top creators.",
                        },
                        "as_of_date": {
                            "type": "STRING",
                            "description": "Optional YYYY-MM-DD date when mode='summary'.",
                        },
                        "start_date": {
                            "type": "STRING",
                            "description": "Optional start date YYYY-MM-DD when mode='analytics'.",
                        },
                        "end_date": {
                            "type": "STRING",
                            "description": "Optional end date YYYY-MM-DD when mode='analytics'.",
                        },
                        "brands": {
                            "type": "ARRAY",
                            "items": {"type": "STRING"},
                            "description": "Optional brand filter.",
                        },
                        "platforms": {
                            "type": "ARRAY",
                            "items": {"type": "STRING"},
                            "description": "Optional platform filter (e.g. ['TikTok'], ['Shopee']).",
                        },
                    },
                },
            },
            {
                "name": "fetch_catalog_and_targets",
                "description": (
                    "Fetch Data Management insights: either 'product_mapping' (SKU mapping completeness %, mapped vs unmapped backlog, "
                    "category taxonomy) OR 'target_management' (monthly/daily sales targets by brand, platform, store PIC, and missing/zero target gaps)."
                ),
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "module": {
                            "type": "STRING",
                            "enum": ["product_mapping", "target_management"],
                            "description": "Which Data Management module to query.",
                        },
                        "brand_group": {
                            "type": "STRING",
                            "description": "Optional brand group filter (for product_mapping).",
                        },
                        "month": {
                            "type": "STRING",
                            "description": "Optional YYYY-MM month filter (for target_management, e.g. '2026-12' or '2026-11').",
                        },
                        "brand": {
                            "type": "STRING",
                            "description": "Optional single brand name filter (for target_management).",
                        },
                        "platform": {
                            "type": "STRING",
                            "description": "Optional single platform filter (for target_management).",
                        },
                    },
                    "required": ["module"],
                },
            },
        ]
    }
]


def _clean_str_list(val: Any) -> list[str]:
    if not val:
        return []
    if isinstance(val, str):
        return [x.strip() for x in val.split(",") if x.strip()]
    if isinstance(val, list):
        return [str(x).strip() for x in val if str(x).strip()]
    return []


def _match_brands(requested: list[str], authorized: list[str]) -> list[str]:
    """Case-insensitive / fuzzy-space brand matching strictly within user's authorized brands."""
    if not requested or not authorized:
        return []
    norm = lambda s: "".join(ch for ch in s.lower() if ch.isalnum())
    auth_by_norm = {norm(b): b for b in authorized}
    matched: list[str] = []
    for req in requested:
        rn = norm(req)
        if rn in auth_by_norm:
            matched.append(auth_by_norm[rn])
        else:
            for an, orig in auth_by_norm.items():
                if rn and (an.startswith(rn) or rn in an):
                    matched.append(orig)
                    break
    return list(dict.fromkeys(matched))


def _valid_iso_date(val: Any) -> str | None:
    if not val:
        return None
    s = str(val).strip()[:10]
    try:
        date.fromisoformat(s)
        return s
    except ValueError:
        return None


def _default_mtd_dates() -> tuple[str, str]:
    yest = timezone.localdate() - timedelta(days=1)
    return yest.replace(day=1).isoformat(), yest.isoformat()


def execute_ai_tool(name: str, args: dict[str, Any], user: Any) -> tuple[dict[str, Any], str]:
    """
    Executes a whitelisted cross-page/historical BI tool strictly scoped to `user`.
    Returns `(result_dict, human_label_for_ui)`.
    """
    from .ai_insights import (
        build_double_date_snapshot,
        build_livestream_snapshot,
        build_order_mart_snapshot,
        build_product_mapping_snapshot,
        build_sales_analytics_snapshot,
        build_sales_summary_snapshot,
        build_short_video_analytics_snapshot,
        build_short_video_summary_snapshot,
        build_target_management_snapshot,
    )

    args = args if isinstance(args, dict) else {}
    label = TOOL_LABELS.get(name, name)

    try:
        if name == "analyze_cross_channel_periods":
            from django.db.models import FloatField, Sum
            from django.db.models.functions import Coalesce
            from brand_performance_v2.models import OrderMartSummary
            from brand_performance_v2.services import apply_brand_access_filter, get_filter_options
            from double_date.services import standardize_brand_name
            from livestream.models import LivestreamMartDailySummary
            from livestream.services import _resolve_raw_brands as _ls_resolve_brands
            from short_video_performance.models import VideoDailyPerformance
            from short_video_performance.services.common import resolve_target_brands as _sv_resolve_brands
            from .ai_insights import _fmt_rp

            raw_periods = args.get("periods") or []
            clean_periods: list[dict[str, str]] = []
            for idx, p in enumerate(raw_periods[:6]):
                if not isinstance(p, dict):
                    continue
                sd = _valid_iso_date(p.get("start_date"))
                ed = _valid_iso_date(p.get("end_date"))
                if not sd or not ed:
                    continue
                if ed < sd:
                    sd, ed = ed, sd
                clean_periods.append({
                    "label": str(p.get("label") or f"P{idx + 1}")[:24],
                    "start_date": sd,
                    "end_date": ed,
                })
            if not clean_periods:
                def_s, def_e = _default_mtd_dates()
                clean_periods = [{"label": "MTD", "start_date": def_s, "end_date": def_e}]

            req_brands = _clean_str_list(args.get("brands"))
            req_platforms = _clean_str_list(args.get("platforms"))

            sales_opts = get_filter_options(user)
            sales_brands = _match_brands(req_brands, sales_opts.get("brands", [])) if req_brands else None
            _, ls_raw_brands = _ls_resolve_brands(user, req_brands or None)
            sv_brands = _sv_resolve_brands(user, dimension="brand", selected_brands=req_brands or None)

            def _agg_period(sd_iso: str, ed_iso: str) -> dict[str, Any]:
                sd_obj = date.fromisoformat(sd_iso)
                ed_obj = date.fromisoformat(ed_iso)

                # 1. All-Channel Sales (OrderMartSummary)
                s_qs = apply_brand_access_filter(
                    OrderMartSummary.objects.filter(create_order_date_time_date__range=[sd_obj, ed_obj]),
                    user,
                )
                if sales_brands:
                    s_qs = s_qs.filter(brand__in=sales_brands)
                if req_platforms:
                    s_qs = s_qs.filter(platform__in=req_platforms)

                brand_map: dict[str, dict[str, float]] = {}

                def _slot(raw_b: str) -> dict[str, float]:
                    canon = standardize_brand_name(raw_b or "Unknown")
                    return brand_map.setdefault(canon, {
                        "sales_nmv": 0.0,
                        "sales_gmv": 0.0,
                        "live_gmv": 0.0,
                        "video_gmv": 0.0,
                    })

                for row in s_qs.values("brand").annotate(
                    nmv=Coalesce(Sum("total_nmv"), 0.0, output_field=FloatField()),
                    gmv=Coalesce(Sum("total_gmv"), 0.0, output_field=FloatField()),
                ):
                    if not row["brand"]:
                        continue
                    sl = _slot(row["brand"])
                    sl["sales_nmv"] += float(row["nmv"] or 0.0)
                    sl["sales_gmv"] += float(row["gmv"] or 0.0)

                # 2. Livestream (LivestreamMartDailySummary)
                if ls_raw_brands:
                    ls_qs = LivestreamMartDailySummary.objects.filter(
                        date__range=[sd_obj, ed_obj],
                        brand__in=ls_raw_brands,
                    )
                    if req_platforms:
                        ls_qs = ls_qs.filter(platform__in=req_platforms)
                    for row in ls_qs.values("brand").annotate(
                        gmv=Coalesce(Sum("gmv"), 0.0, output_field=FloatField()),
                    ):
                        if not row["brand"]:
                            continue
                        sl = _slot(row["brand"])
                        sl["live_gmv"] += float(row["gmv"] or 0.0)

                # 3. Short Video (VideoDailyPerformance)
                if sv_brands:
                    sv_qs = VideoDailyPerformance.objects.filter(
                        report_date__range=[sd_obj, ed_obj],
                        brand__in=sv_brands,
                    )
                    if req_platforms:
                        sv_qs = sv_qs.filter(platform__in=req_platforms)
                    for row in sv_qs.values("brand").annotate(
                        gmv=Coalesce(Sum("video_gmv"), 0.0, output_field=FloatField()),
                    ):
                        if not row["brand"]:
                            continue
                        sl = _slot(row["brand"])
                        sl["video_gmv"] += float(row["gmv"] or 0.0)

                tot_nmv = sum(v["sales_nmv"] for v in brand_map.values())
                tot_gmv = sum(v["sales_gmv"] for v in brand_map.values())
                tot_live = sum(v["live_gmv"] for v in brand_map.values())
                tot_vid = sum(v["video_gmv"] for v in brand_map.values())
                tot_lv = tot_live + tot_vid
                denom_gmv = tot_gmv if tot_gmv > 0 else (tot_nmv if tot_nmv > 0 else 1.0)

                def _pack(b_name: str, v: dict[str, float]) -> dict[str, Any]:
                    lv = v["live_gmv"] + v["video_gmv"]
                    b_gmv = v["sales_gmv"]
                    b_nmv = v["sales_nmv"]
                    return {
                        "brand": b_name,
                        "sales_nmv_rp": round(b_nmv),
                        "sales_nmv": _fmt_rp(b_nmv),
                        "sales_gmv_rp": round(b_gmv),
                        "sales_gmv": _fmt_rp(b_gmv),
                        "livestream_gmv_rp": round(v["live_gmv"]),
                        "livestream_gmv": _fmt_rp(v["live_gmv"]),
                        "short_video_gmv_rp": round(v["video_gmv"]),
                        "short_video_gmv": _fmt_rp(v["video_gmv"]),
                        "live_plus_video_gmv_rp": round(lv),
                        "live_plus_video_gmv": _fmt_rp(lv),
                        "live_plus_video_share_of_gmv_pct": round(lv / b_gmv * 100, 2) if b_gmv > 0 else 0.0,
                        "live_plus_video_share_of_nmv_pct": round(lv / b_nmv * 100, 2) if b_nmv > 0 else 0.0,
                    }

                active_rows = [(b, v) for b, v in brand_map.items() if v["sales_nmv"] > 0 or v["sales_gmv"] > 0]
                active_rows.sort(key=lambda kv: kv[1]["sales_nmv"], reverse=True)
                top5 = [_pack(b, v) for b, v in active_rows[:5]]
                bot5 = [_pack(b, v) for b, v in active_rows[-5:]] if len(active_rows) > 5 else []

                return {
                    "totals": {
                        "active_brands_count": len(active_rows),
                        "sales_nmv_rp": round(tot_nmv),
                        "sales_nmv": _fmt_rp(tot_nmv),
                        "sales_gmv_rp": round(tot_gmv),
                        "sales_gmv": _fmt_rp(tot_gmv),
                        "livestream_gmv_rp": round(tot_live),
                        "livestream_gmv": _fmt_rp(tot_live),
                        "short_video_gmv_rp": round(tot_vid),
                        "short_video_gmv": _fmt_rp(tot_vid),
                        "live_plus_video_gmv_rp": round(tot_lv),
                        "live_plus_video_gmv": _fmt_rp(tot_lv),
                        "livestream_share_of_gmv_pct": round(tot_live / denom_gmv * 100, 2) if tot_gmv > 0 else 0.0,
                        "short_video_share_of_gmv_pct": round(tot_vid / denom_gmv * 100, 2) if tot_gmv > 0 else 0.0,
                        "live_plus_video_share_of_gmv_pct": round(tot_lv / denom_gmv * 100, 2) if tot_gmv > 0 else 0.0,
                        "live_plus_video_share_of_nmv_pct": round(tot_lv / tot_nmv * 100, 2) if tot_nmv > 0 else 0.0,
                    },
                    "top_5_brands": top5,
                    "bottom_5_brands": bot5,
                    "_raw_brand_map": brand_map,
                }

            period_results = []
            combined_map: dict[str, dict[str, float]] = {}
            for p in clean_periods:
                agg = _agg_period(p["start_date"], p["end_date"])
                raw_bm = agg.pop("_raw_brand_map")
                for b_name, vals in raw_bm.items():
                    c_slot = combined_map.setdefault(b_name, {"sales_nmv": 0.0, "sales_gmv": 0.0, "live_gmv": 0.0, "video_gmv": 0.0})
                    for k in c_slot:
                        c_slot[k] += vals[k]
                period_results.append({
                    "label": p["label"],
                    "start_date": p["start_date"],
                    "end_date": p["end_date"],
                    **agg,
                })

            comb_nmv = sum(v["sales_nmv"] for v in combined_map.values())
            comb_gmv = sum(v["sales_gmv"] for v in combined_map.values())
            comb_live = sum(v["live_gmv"] for v in combined_map.values())
            comb_vid = sum(v["video_gmv"] for v in combined_map.values())
            comb_lv = comb_live + comb_vid

            comb_active = [(b, v) for b, v in combined_map.items() if v["sales_nmv"] > 0 or v["sales_gmv"] > 0]
            comb_active.sort(key=lambda kv: kv[1]["sales_nmv"], reverse=True)

            def _pack_comb(b_name: str, v: dict[str, float]) -> dict[str, Any]:
                lv = v["live_gmv"] + v["video_gmv"]
                return {
                    "brand": b_name,
                    "sales_nmv_rp": round(v["sales_nmv"]),
                    "sales_nmv": _fmt_rp(v["sales_nmv"]),
                    "sales_gmv_rp": round(v["sales_gmv"]),
                    "sales_gmv": _fmt_rp(v["sales_gmv"]),
                    "live_plus_video_gmv_rp": round(lv),
                    "live_plus_video_gmv": _fmt_rp(lv),
                    "live_plus_video_share_of_gmv_pct": round(lv / v["sales_gmv"] * 100, 2) if v["sales_gmv"] > 0 else 0.0,
                }

            labels_str = " vs ".join(p["label"] for p in clean_periods)
            return {
                "analysis": "Cross-Channel Multi-Period Performance (All-Channel Sales vs Livestream vs Short Video)",
                "metric_note": "Livestream & Short Video metrics are GMV-based; share % is calculated cleanly against Total Sales GMV (and NMV for reference).",
                "periods": period_results,
                "combined_all_periods": {
                    "sales_nmv_rp": round(comb_nmv),
                    "sales_nmv": _fmt_rp(comb_nmv),
                    "sales_gmv_rp": round(comb_gmv),
                    "sales_gmv": _fmt_rp(comb_gmv),
                    "livestream_gmv_rp": round(comb_live),
                    "livestream_gmv": _fmt_rp(comb_live),
                    "short_video_gmv_rp": round(comb_vid),
                    "short_video_gmv": _fmt_rp(comb_vid),
                    "live_plus_video_gmv_rp": round(comb_lv),
                    "live_plus_video_gmv": _fmt_rp(comb_lv),
                    "live_plus_video_share_of_gmv_pct": round(comb_lv / comb_gmv * 100, 2) if comb_gmv > 0 else 0.0,
                    "top_5_brands": [_pack_comb(b, v) for b, v in comb_active[:5]],
                    "bottom_5_brands": [_pack_comb(b, v) for b, v in comb_active[-5:]] if len(comb_active) > 5 else [],
                },
            }, f"Cross-Channel ({labels_str})"

        if name == "fetch_sales_summary":
            from brand_performance_v2.services import get_filter_options, get_summary_performance_data

            opts = get_filter_options(user)
            req_brands = _clean_str_list(args.get("brands"))
            brands = _match_brands(req_brands, opts.get("brands", [])) if req_brands else None
            if req_brands and not brands:
                return {"error": f"Brand {req_brands} tidak ditemukan atau bukan dalam akses UserBrand Anda.", "authorized_brands": opts.get("brands", [])}, label
            platforms = _clean_str_list(args.get("platforms")) or None
            as_of = _valid_iso_date(args.get("as_of_date"))

            data = get_summary_performance_data(
                user=user,
                as_of_date_str=as_of,
                selected_brand=brands,
                selected_platform=platforms,
                dimension="brand",
            )
            snap = build_sales_summary_snapshot(
                data,
                {"as_of_date": data.get("as_of_date"), "brands": brands or ["All"], "platforms": platforms or ["All"]},
            )
            tag = f"Sales Summary ({data.get('as_of_date')})" if as_of else "Sales Summary"
            return snap, tag

        if name == "fetch_sales_analytics":
            from brand_performance_v2.analytics_services import get_analytics_filter_options, get_analytics_performance_data

            opts = get_analytics_filter_options(user)
            def_s, def_e = _default_mtd_dates()
            s_date = _valid_iso_date(args.get("start_date")) or opts.get("default_start_date") or def_s
            e_date = _valid_iso_date(args.get("end_date")) or opts.get("default_end_date") or def_e
            if e_date < s_date:
                s_date, e_date = e_date, s_date

            req_brands = _clean_str_list(args.get("brands"))
            brands = _match_brands(req_brands, opts.get("brands", [])) if req_brands else None
            if req_brands and not brands:
                return {"error": f"Brand {req_brands} tidak ditemukan dalam akses Anda.", "authorized_brands": opts.get("brands", [])}, label
            platforms = _clean_str_list(args.get("platforms")) or None

            data = get_analytics_performance_data(
                user=user,
                start_date_str=s_date,
                end_date_str=e_date,
                dimension="brand",
                selected_brands=brands,
                selected_platforms=platforms,
            )
            snap = build_sales_analytics_snapshot(
                data,
                {"start_date": s_date, "end_date": e_date, "brands": brands or ["All"], "platforms": platforms or ["All"]},
            )
            return snap, f"Sales Analytics ({s_date} → {e_date})"

        if name == "fetch_double_date_campaign":
            from double_date.services import (
                get_available_campaign_dates,
                get_campaign_war_room_data,
                get_user_brands,
                standardize_brand_name,
            )

            avail_dates = get_available_campaign_dates(user)
            c_date = _valid_iso_date(args.get("campaign_date")) or (avail_dates[0]["date"] if avail_dates else "")
            auth_brands = get_user_brands(user)
            req_brands = _clean_str_list(args.get("brands"))
            brands = _match_brands(req_brands, auth_brands) if req_brands else None
            if req_brands and not brands:
                brands = [standardize_brand_name(b) for b in req_brands]
            platforms = _clean_str_list(args.get("platforms")) or None

            data = get_campaign_war_room_data(
                date_str=c_date,
                selected_platforms=platforms,
                selected_brands=brands,
                user=user,
            )
            snap = build_double_date_snapshot(
                data,
                {"campaign_date": data.get("date") or c_date, "brands": brands or ["All"], "platforms": platforms or ["All"]},
            )
            snap["available_campaign_dates"] = [
                {"date": d.get("date"), "label": d.get("label"), "tag": d.get("tag")}
                for d in avail_dates[:15]
            ]
            return snap, f"Double Date ({data.get('date') or c_date})"

        if name == "fetch_periodic_order_mart":
            import json as _json
            from order_mart.views import daily_sales_api, get_brand_variants

            def_s, def_e = _default_mtd_dates()
            s_date = _valid_iso_date(args.get("start_date")) or def_s
            e_date = _valid_iso_date(args.get("end_date")) or def_e
            if e_date < s_date:
                s_date, e_date = e_date, s_date

            auth_brands = get_brand_variants(user)
            req_brands = _clean_str_list(args.get("brands"))
            brands = _match_brands(req_brands, auth_brands) if req_brands else []
            platforms = _clean_str_list(args.get("platforms"))

            rf = RequestFactory()
            params: list[tuple[str, str]] = [("start_date", s_date), ("end_date", e_date)]
            for b in brands:
                params.append(("brand", b))
            for p in platforms:
                params.append(("platform", p))
            req = rf.get("/order_mart/daily_sales_api", data=params)
            req.user = user
            resp = daily_sales_api(req)
            data = _json.loads(resp.content.decode("utf-8"))
            snap = build_order_mart_snapshot(
                data,
                {"start_date": s_date, "end_date": e_date, "brands": brands or ["All"], "platforms": platforms or ["All"]},
            )
            return snap, f"Periodic Reports ({s_date} → {e_date})"

        if name == "fetch_livestream_performance":
            from livestream.services import (
                get_creators_payload,
                get_filter_metadata,
                get_summary_payload,
                parse_date_range,
            )

            meta = get_filter_metadata(user)
            start_d, end_d = parse_date_range(
                _valid_iso_date(args.get("start_date")),
                _valid_iso_date(args.get("end_date")),
                meta,
            )
            req_brands = _clean_str_list(args.get("brands"))
            brands = _match_brands(req_brands, meta.get("brands", [])) if req_brands else None
            if req_brands and not brands:
                return {"error": f"Brand {req_brands} tidak memiliki data livestream atau tidak dalam akses Anda.", "available_livestream_brands": meta.get("brands", [])}, label
            platforms = _clean_str_list(args.get("platforms")) or None

            sum_data = get_summary_payload(
                user=user,
                start_date=start_d,
                end_date=end_d,
                selected_brands=brands,
                selected_platforms=platforms,
            )
            cre_data = get_creators_payload(
                user=user,
                start_date=start_d,
                end_date=end_d,
                selected_brands=brands,
                selected_platforms=platforms,
            )
            snap = build_livestream_snapshot(
                sum_data,
                cre_data,
                {"start_date": start_d.isoformat(), "end_date": end_d.isoformat(), "brands": brands or ["All"], "platforms": platforms or ["All"]},
            )
            return snap, f"Livestream ({start_d.isoformat()} → {end_d.isoformat()})"

        if name == "fetch_short_video_performance":
            from short_video_performance.services import (
                get_analytics_performance_data,
                get_creator_video_drilldown,
                get_filter_options,
                get_summary_performance_data,
            )

            opts = get_filter_options(user)
            mode = str(args.get("mode") or ("analytics" if (args.get("start_date") or args.get("end_date")) else "summary")).lower()
            req_brands = _clean_str_list(args.get("brands"))
            brands = _match_brands(req_brands, opts.get("brands", [])) if req_brands else None
            if req_brands and not brands:
                return {"error": f"Brand {req_brands} tidak ditemukan di Short Video atau bukan dalam akses Anda.", "available_short_video_brands": opts.get("brands", [])}, label
            platforms = _clean_str_list(args.get("platforms")) or None

            if mode == "analytics":
                s_date = _valid_iso_date(args.get("start_date")) or opts.get("default_start_date")
                e_date = _valid_iso_date(args.get("end_date")) or opts.get("default_end_date")
                if s_date and e_date and e_date < s_date:
                    s_date, e_date = e_date, s_date
                data = get_analytics_performance_data(
                    user=user,
                    start_date_str=s_date,
                    end_date_str=e_date,
                    dimension="brand",
                    selected_brands=brands,
                    selected_platforms=platforms,
                )
                cre = get_creator_video_drilldown(
                    user=user,
                    start_date_str=s_date,
                    end_date_str=e_date,
                    dimension="brand",
                    selected_brands=brands,
                    tab="creators",
                    page=1,
                    page_size=10,
                )
                snap = build_short_video_analytics_snapshot(
                    data,
                    cre,
                    {"start_date": s_date, "end_date": e_date, "brands": brands or ["All"], "platforms": platforms or ["All"]},
                )
                return snap, f"Short Video ({s_date} → {e_date})"

            as_of = _valid_iso_date(args.get("as_of_date"))
            data = get_summary_performance_data(
                user=user,
                as_of_date_str=as_of,
                dimension="brand",
                selected_brands=brands,
                selected_platforms=platforms,
            )
            snap = build_short_video_summary_snapshot(
                data,
                {"as_of_date": (data.get("meta") or {}).get("as_of_date") or as_of or "", "brands": brands or ["All"], "platforms": platforms or ["All"]},
            )
            return snap, "Short Video Summary"

        if name == "fetch_catalog_and_targets":
            import json as _json
            module = str(args.get("module") or "target_management").lower()

            if module == "product_mapping":
                from data_management.services import get_catalog_and_mappings

                bg = str(args.get("brand_group") or "").lower().strip()
                data = get_catalog_and_mappings(
                    brand_group=bg,
                    user=user,
                    status_filter="all",
                    category_filter="ALL",
                    search_query="",
                    page=1,
                    page_size=200,
                )
                snap = build_product_mapping_snapshot(data, {"brand_group": data.get("brand_group") or bg or "All"})
                return snap, "Product Mapping"

            from data_management.views import api_target_data

            rf = RequestFactory()
            req = rf.get("/data_management/api/targets/")
            req.user = user
            resp = api_target_data(req)
            payload_all = _json.loads(resp.content.decode("utf-8"))
            records = payload_all.get("records") or []

            month_f = str(args.get("month") or "").strip()
            brand_f = str(args.get("brand") or "").strip()
            plat_f = str(args.get("platform") or "").strip()

            filtered = []
            for r in records:
                if month_f and r.get("year_month") != month_f:
                    continue
                if brand_f and brand_f.lower() not in str(r.get("brand") or "").lower():
                    continue
                if plat_f and plat_f.lower() not in str(r.get("platform") or "").lower():
                    continue
                filtered.append(r)

            snap = build_target_management_snapshot(
                filtered,
                {
                    "month": month_f or "All",
                    "brand": brand_f or "All",
                    "platform": plat_f or "All",
                    "available_months": payload_all.get("available_months", []),
                },
            )
            tag = f"Target Management ({month_f})" if month_f else "Target Management"
            return snap, tag

        return {"error": f"Unknown tool: {name}"}, label
    except Exception as e:
        return {"error": f"Gagal mengambil data {label}: {str(e)[:180]}"}, label


PAGE_ACTION_ROUTES: dict[str, dict[str, str]] = {
    "sales_summary": {"path": "/brand_performance_v2/", "icon": "bi-bar-chart-line", "name": "Sales Summary"},
    "sales_analytics": {"path": "/brand_performance_v2/analytics/", "icon": "bi-graph-up-arrow", "name": "Sales Analytics"},
    "double_date": {"path": "/double_date/", "icon": "bi-trophy", "name": "Double Date"},
    "order_mart": {"path": "/order_mart/", "icon": "bi-file-earmark-spreadsheet", "name": "Periodic Reports"},
    "livestream": {"path": "/livestream/", "icon": "bi-broadcast", "name": "Livestream"},
    "short_video_summary": {"path": "/short_video_performance/", "icon": "bi-play-btn", "name": "Short Video"},
    "short_video_analytics": {"path": "/short_video_performance/analytics/", "icon": "bi-film", "name": "Short Video Analytics"},
    "product_mapping": {"path": "/data_management/product_mapping/", "icon": "bi-diagram-3", "name": "Product Mapping"},
    "target_management": {"path": "/data_management/target_management/", "icon": "bi-bullseye", "name": "Target Management"},
}


def resolve_quick_actions(
    raw_actions: Any,
    current_scope: str,
) -> list[dict[str, Any]]:
    """
    Validates LLM-suggested `quick_actions` and builds safe, URL-encoded deep links
    pointing to any of the 9 dashboard pages with exact contextual filters pre-applied.
    """
    if not isinstance(raw_actions, list):
        return []

    resolved: list[dict[str, Any]] = []
    seen_urls: set[str] = set()

    for item in raw_actions[:4]:
        if not isinstance(item, dict):
            continue
        page = str(item.get("page") or "").strip().lower()
        route = PAGE_ACTION_ROUTES.get(page)
        if not route:
            continue

        label = str(item.get("label") or route["name"]).strip()[:56]
        brand = str(item.get("brand") or "").strip()
        platform = str(item.get("platform") or "").strip()
        brand_group = str(item.get("brand_group") or "").strip()
        status = str(item.get("status") or "").strip().lower()
        start_d = _valid_iso_date(item.get("start_date"))
        end_d = _valid_iso_date(item.get("end_date"))
        single_d = _valid_iso_date(item.get("date"))
        month = str(item.get("month") or "").strip()[:7]
        if month and not (len(month) == 7 and month[4] == "-" and month[:4].isdigit() and month[5:7].isdigit()):
            month = ""

        params: list[tuple[str, str]] = []
        if page in ("sales_summary", "short_video_summary"):
            as_of = single_d or end_d
            if as_of:
                params.append(("as_of_date", as_of))
            if brand:
                params.append(("brand", brand))
            if platform:
                params.append(("platform", platform))
        elif page in ("sales_analytics", "order_mart", "livestream", "short_video_analytics"):
            if start_d:
                params.append(("start_date", start_d))
            if end_d:
                params.append(("end_date", end_d))
            if brand:
                params.append(("brand", brand))
            if platform:
                params.append(("platform", platform))
        elif page == "double_date":
            d_val = single_d or end_d or start_d
            if d_val:
                params.append(("date", d_val))
            if brand:
                params.append(("brand", brand))
            if platform:
                params.append(("platform", platform))
        elif page == "product_mapping":
            if brand_group:
                params.append(("brand_group", brand_group.lower()))
            if status in ("all", "mapped", "unmapped"):
                params.append(("status", status))
        elif page == "target_management":
            if month:
                params.append(("month", month))
            elif start_d:
                params.append(("month", start_d[:7]))
            if brand:
                params.append(("brand", brand))
            if platform:
                params.append(("platform", platform))

        qs = urlencode(params)
        url = f"{route['path']}?{qs}" if qs else route["path"]
        if url in seen_urls:
            continue
        seen_urls.add(url)

        is_same_page = (page == current_scope)
        in_page_brand = brand if (is_same_page and brand and not start_d and not end_d and not single_d and not platform and not month) else ""

        resolved.append({
            "label": label,
            "page": page,
            "page_name": route["name"],
            "icon": route["icon"],
            "url": url,
            "is_same_page": is_same_page,
            "in_page_brand": in_page_brand,
        })

    return resolved
