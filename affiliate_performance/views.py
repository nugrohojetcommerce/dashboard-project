from __future__ import annotations

import json
from decimal import Decimal
from typing import Any

from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache

from .services import (
    get_brand_breakdown_payload,
    get_creator_deep_dive,
    get_creator_list_payload,
    get_creator_overview_payload,
    get_filter_metadata,
    get_summary_payload,
    parse_date_range,
)


class DecimalEncoder(json.JSONEncoder):
    def default(self, obj: Any) -> Any:
        if isinstance(obj, Decimal):
            return float(obj)
        return super().default(obj)


def _parse_multi_param(request: HttpRequest, name: str) -> list[str]:
    raw_vals = request.GET.getlist(name)
    out: list[str] = []
    for item in raw_vals:
        for part in item.split(","):
            val = part.strip()
            if val and val.lower() != "all" and val not in out:
                out.append(val)
    return out


@never_cache
@login_required
def index_view(request: HttpRequest) -> HttpResponse:
    """Renders the Affiliate Performance Dashboard (2-tab Summary & Creator Level)."""
    user = request.user
    meta = get_filter_metadata(user)

    start_d, end_d = parse_date_range(
        request.GET.get("start_date"),
        request.GET.get("end_date"),
        meta,
    )
    selected_brands = _parse_multi_param(request, "brand")
    selected_platforms = _parse_multi_param(request, "platform")
    active_tab = request.GET.get("tab", "summary").strip().lower()
    if active_tab not in ("summary", "creators"):
        active_tab = "summary"

    initial_summary = get_summary_payload(
        user=user,
        start_date=start_d,
        end_date=end_d,
        selected_brands=selected_brands or None,
        selected_platforms=selected_platforms or None,
    )

    context: dict[str, Any] = {
        "filter_meta": meta,
        "filter_meta_json": json.dumps(meta, cls=DecimalEncoder),
        "selected_start": start_d.isoformat(),
        "selected_end": end_d.isoformat(),
        "selected_brands": selected_brands,
        "selected_brands_json": json.dumps(selected_brands),
        "selected_platforms": selected_platforms,
        "selected_platforms_json": json.dumps(selected_platforms),
        "active_tab": active_tab,
        "initial_summary_json": json.dumps(initial_summary, cls=DecimalEncoder),
    }
    return render(request, "affiliate_performance/index.html", context)


@never_cache
@login_required
def api_summary_data(request: HttpRequest) -> JsonResponse:
    user = request.user
    meta = get_filter_metadata(user)
    start_d, end_d = parse_date_range(request.GET.get("start_date"), request.GET.get("end_date"), meta)
    selected_brands = _parse_multi_param(request, "brand")
    selected_platforms = _parse_multi_param(request, "platform")

    payload = get_summary_payload(
        user=user,
        start_date=start_d,
        end_date=end_d,
        selected_brands=selected_brands or None,
        selected_platforms=selected_platforms or None,
    )
    return JsonResponse(payload, encoder=DecimalEncoder, safe=False)


@never_cache
@login_required
def api_brand_breakdown(request: HttpRequest) -> JsonResponse:
    user = request.user
    meta = get_filter_metadata(user)
    start_d, end_d = parse_date_range(request.GET.get("start_date"), request.GET.get("end_date"), meta)
    selected_brands = _parse_multi_param(request, "brand")
    selected_platforms = _parse_multi_param(request, "platform")
    granularity = request.GET.get("granularity", "all").strip().lower()
    platform_mode = request.GET.get("platform_mode", "all_combined").strip()

    payload = get_brand_breakdown_payload(
        user=user,
        start_date=start_d,
        end_date=end_d,
        selected_brands=selected_brands or None,
        selected_platforms=selected_platforms or None,
        granularity=granularity,
        platform_mode=platform_mode,
    )
    return JsonResponse(payload, encoder=DecimalEncoder, safe=False)


@never_cache
@login_required
def api_creator_overview(request: HttpRequest) -> JsonResponse:
    user = request.user
    meta = get_filter_metadata(user)
    start_d, end_d = parse_date_range(request.GET.get("start_date"), request.GET.get("end_date"), meta)
    selected_brands = _parse_multi_param(request, "brand")
    selected_platforms = _parse_multi_param(request, "platform")

    payload = get_creator_overview_payload(
        user=user,
        start_date=start_d,
        end_date=end_d,
        selected_brands=selected_brands or None,
        selected_platforms=selected_platforms or None,
    )
    return JsonResponse(payload, encoder=DecimalEncoder, safe=False)


@never_cache
@login_required
def api_creator_list(request: HttpRequest) -> JsonResponse:
    user = request.user
    meta = get_filter_metadata(user)
    start_d, end_d = parse_date_range(request.GET.get("start_date"), request.GET.get("end_date"), meta)
    selected_brands = _parse_multi_param(request, "brand")
    selected_platforms = _parse_multi_param(request, "platform")

    segment = request.GET.get("segment", "all_selling").strip()
    tier = request.GET.get("tier", "all").strip()
    collab = request.GET.get("collab", "all").strip()
    fmt = request.GET.get("fmt", "all").strip()
    search = request.GET.get("search", "").strip()
    sort_by = request.GET.get("sort_by", "gmv").strip()
    try:
        page = int(request.GET.get("page", "1"))
    except ValueError:
        page = 1
    try:
        page_size = int(request.GET.get("page_size", "20"))
    except ValueError:
        page_size = 20

    payload = get_creator_list_payload(
        user=user,
        start_date=start_d,
        end_date=end_d,
        selected_brands=selected_brands or None,
        selected_platforms=selected_platforms or None,
        segment=segment,
        tier=tier,
        collab=collab,
        fmt=fmt,
        search=search,
        sort_by=sort_by,
        page=page,
        page_size=page_size,
    )
    return JsonResponse(payload, encoder=DecimalEncoder, safe=False)


@never_cache
@login_required
def api_creator_detail(request: HttpRequest) -> JsonResponse:
    user = request.user
    meta = get_filter_metadata(user)
    start_d, end_d = parse_date_range(request.GET.get("start_date"), request.GET.get("end_date"), meta)
    selected_brands = _parse_multi_param(request, "brand")
    creator_key = request.GET.get("creator_key", "").strip()
    platform = request.GET.get("platform", "").strip()

    payload = get_creator_deep_dive(
        user=user,
        creator_key=creator_key,
        platform=platform,
        start_date=start_d,
        end_date=end_d,
        selected_brands=selected_brands or None,
    )
    return JsonResponse(payload, encoder=DecimalEncoder, safe=False)
