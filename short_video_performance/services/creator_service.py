from __future__ import annotations

from datetime import date
from typing import Any

from django.db.models import Count, Max, Q, Sum

from dashboard.models import User
from ..models import TikTokVideoCreatorPerformance
from .common import (
    build_tiktok_creator_url,
    build_tiktok_video_url,
    get_filter_options,
    parse_date,
    resolve_target_brands,
    validate_dimension,
)

CREATOR_SORT_MAP = {
    "video_gmv": "-total_gmv",
    "views": "-total_views",
    "video_sku_orders": "-total_orders",
    "video_items_sold": "-total_items",
    "new_followers": "-total_followers",
    "video_count": "-video_count",
    "likes": "-total_likes",
}

VIDEO_SORT_MAP = {
    "video_gmv": "-total_gmv",
    "views": "-total_views",
    "video_sku_orders": "-total_orders",
    "video_items_sold": "-total_items",
    "likes": "-total_likes",
    "new_followers": "-total_followers",
}


def _calc_row_rates(row: dict[str, Any]) -> dict[str, Any]:
    views = float(row.get("total_views") or 0)
    gmv = float(row.get("total_gmv") or 0)
    orders = int(row.get("total_orders") or 0)
    items = int(row.get("total_items") or 0)
    likes = int(row.get("total_likes") or 0)
    comments = int(row.get("total_comments") or 0)
    shares = int(row.get("total_shares") or 0)
    followers = int(row.get("total_followers") or 0)
    impressions = float(row.get("total_impressions") or 0)
    clicks = float(row.get("total_clicks") or 0)
    v2l = int(row.get("total_v2l") or 0)
    w_finish = float(row.get("total_weighted_finish") or 0)

    engagements = likes + comments + shares
    gpm = (gmv / views * 1000.0) if views > 0 else 0.0
    ctr = (clicks / impressions * 100.0) if impressions > 0 else ((clicks / views * 100.0) if views > 0 else 0.0)
    ctor = (orders / clicks * 100.0) if clicks > 0 else 0.0
    finish_rate = (w_finish / views * 100.0) if views > 0 else 0.0
    engagement_rate = (engagements / views * 100.0) if views > 0 else 0.0

    return {
        "video_gmv": round(gmv, 2),
        "views": int(views),
        "video_sku_orders": orders,
        "video_items_sold": items,
        "likes": likes,
        "comments": comments,
        "shares": shares,
        "engagements": engagements,
        "new_followers": followers,
        "product_impressions": int(impressions),
        "product_clicks": int(clicks),
        "v_to_l_clicks": v2l,
        "gpm": round(gpm, 2),
        "ctr": round(ctr, 2),
        "ctor": round(ctor, 2),
        "finish_rate": round(finish_rate, 2),
        "engagement_rate": round(engagement_rate, 2),
    }


def get_creator_video_drilldown(
    user: User,
    start_date_str: str | None = None,
    end_date_str: str | None = None,
    dimension: str = "brand",
    selected_brand_groups: list[str] | None = None,
    selected_brands: list[str] | None = None,
    selected_channels: list[str] | None = None,
    tab: str = "creators",
    search: str = "",
    sort_by: str = "video_gmv",
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    """
    Index-backed DB-level aggregation on `tiktok_video_creator_performance` (~1.5M rows).
    Always filters by `(brand__in, report_date__range)` to hit `idx_tvcp_brand_date`,
    and paginates at the database level.
    """
    dim = validate_dimension(dimension)
    opts = get_filter_options(user)
    default_start = date.fromisoformat(opts["default_start_date"])
    default_end = date.fromisoformat(opts["default_end_date"])

    start_d = parse_date(start_date_str, default_start)
    end_d = parse_date(end_date_str, default_end)
    if end_d < start_d:
        start_d, end_d = end_d, start_d

    page = max(1, int(page or 1))
    page_size = min(100, max(5, int(page_size or 20)))
    offset = (page - 1) * page_size
    tab_norm = "videos" if (tab or "").strip().lower() == "videos" else "creators"

    target_brands = resolve_target_brands(
        user=user,
        dimension=dim,
        selected_brand_groups=selected_brand_groups,
        selected_brands=selected_brands,
    )
    if not target_brands:
        return {
            "status": "ok",
            "tab": tab_norm,
            "summary": {"unique_creators": 0, "unique_videos": 0, "total_gmv": 0, "total_views": 0},
            "pagination": {"page": page, "page_size": page_size, "total_items": 0, "total_pages": 0},
            "items": [],
        }

    qs = TikTokVideoCreatorPerformance.objects.filter(
        brand__in=target_brands,
        report_date__range=(start_d, end_d),
    )
    if selected_channels:
        qs = qs.filter(channel_type__in=selected_channels)

    search_clean = (search or "").strip()
    if search_clean:
        qs = qs.filter(
            Q(creator_name__icontains=search_clean)
            | Q(creator_id__icontains=search_clean)
            | Q(video_info__icontains=search_clean)
            | Q(products__icontains=search_clean)
            | Q(video_id__icontains=search_clean)
        )

    # Lightweight header summary for the filtered TikTok slice
    summary_agg = qs.aggregate(
        unique_creators=Count("creator_id", distinct=True),
        unique_videos=Count("video_id", distinct=True),
        total_gmv=Sum("video_gmv"),
        total_views=Sum("views"),
    )
    summary = {
        "unique_creators": int(summary_agg["unique_creators"] or 0),
        "unique_videos": int(summary_agg["unique_videos"] or 0),
        "total_gmv": round(float(summary_agg["total_gmv"] or 0), 2),
        "total_views": int(summary_agg["total_views"] or 0),
    }

    agg_annotations = {
        "total_gmv": Sum("video_gmv"),
        "total_views": Sum("views"),
        "total_orders": Sum("video_sku_orders"),
        "total_items": Sum("video_items_sold"),
        "total_likes": Sum("likes"),
        "total_comments": Sum("comments"),
        "total_shares": Sum("shares"),
        "total_followers": Sum("new_followers"),
        "total_impressions": Sum("product_impressions"),
        "total_clicks": Sum("product_clicks"),
        "total_v2l": Sum("v_to_l_clicks"),
        "total_weighted_finish": Sum("weighted_finish_views"),
    }

    if tab_norm == "creators":
        order_col = CREATOR_SORT_MAP.get(sort_by, "-total_gmv")
        total_items = summary["unique_creators"]
        grouped = (
            qs.values("creator_id")
            .annotate(
                creator_name=Max("creator_name"),
                video_count=Count("video_id", distinct=True),
                brand_count=Count("brand", distinct=True),
                primary_brand=Max("brand"),
                **agg_annotations,
            )
            .order_by(order_col, "-total_views")[offset : offset + page_size]
        )

        items = []
        for idx, row in enumerate(grouped, start=offset + 1):
            cname = (row.get("creator_name") or "").strip()
            cid = str(row["creator_id"])
            items.append(
                {
                    "rank": idx,
                    "creator_id": cid,
                    "creator_name": cname or cid,
                    "has_handle": bool(cname),
                    "creator_url": build_tiktok_creator_url(cname),
                    "video_count": int(row["video_count"] or 0),
                    "primary_brand": row.get("primary_brand") or "",
                    "brand_count": int(row.get("brand_count") or 0),
                    **_calc_row_rates(row),
                }
            )
    else:
        order_col = VIDEO_SORT_MAP.get(sort_by, "-total_gmv")
        total_items = summary["unique_videos"]
        grouped = (
            qs.values("video_id")
            .annotate(
                creator_id=Max("creator_id"),
                creator_name=Max("creator_name"),
                brand=Max("brand"),
                video_info=Max("video_info"),
                products=Max("products"),
                diagnosis=Max("diagnosis"),
                time_created=Max("time_created"),
                **agg_annotations,
            )
            .order_by(order_col, "-total_views")[offset : offset + page_size]
        )

        items = []
        for idx, row in enumerate(grouped, start=offset + 1):
            cname = (row.get("creator_name") or "").strip()
            vid = str(row["video_id"])
            created_dt = row.get("time_created")
            items.append(
                {
                    "rank": idx,
                    "video_id": vid,
                    "creator_id": str(row.get("creator_id") or ""),
                    "creator_name": cname or str(row.get("creator_id") or "Unknown"),
                    "has_handle": bool(cname),
                    "creator_url": build_tiktok_creator_url(cname),
                    "video_url": build_tiktok_video_url(cname, vid),
                    "brand": row.get("brand") or "",
                    "video_info": (row.get("video_info") or "").strip(),
                    "products": (row.get("products") or "").strip(),
                    "diagnosis": (row.get("diagnosis") or "").strip(),
                    "time_created": created_dt.strftime("%Y-%m-%d") if created_dt else "",
                    **_calc_row_rates(row),
                }
            )

    total_pages = (total_items + page_size - 1) // page_size if total_items > 0 else 0

    return {
        "status": "ok",
        "tab": tab_norm,
        "summary": summary,
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total_items": total_items,
            "total_pages": total_pages,
        },
        "items": items,
    }
