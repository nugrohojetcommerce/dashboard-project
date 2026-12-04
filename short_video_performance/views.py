from __future__ import annotations

from typing import Any

from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache

from .services import (
    get_analytics_performance_data,
    get_creator_video_drilldown,
    get_filter_options,
    get_summary_performance_data,
    parse_multi_param,
    validate_dimension,
)


def _base_filter_context(request: HttpRequest, filter_options: dict[str, Any]) -> dict[str, Any]:
    dimension = validate_dimension(request.GET.get("dimension"))
    selected_brand_groups = parse_multi_param(request.GET.getlist("brand_group"))
    selected_brands = parse_multi_param(request.GET.getlist("brand"))
    selected_platforms = parse_multi_param(request.GET.getlist("platform"))
    selected_channels = parse_multi_param(request.GET.getlist("channel_type"))

    return {
        "dimension": dimension,
        "brand_groups": filter_options["brand_groups"],
        "brand_group_labels": filter_options["brand_group_labels"],
        "brands": filter_options["brands"],
        "platforms": filter_options["platforms"],
        "channel_types": filter_options["channel_types"],
        "min_date": filter_options["min_date"],
        "latest_date": filter_options["latest_date"],
        "selected_brand_groups": selected_brand_groups,
        "selected_brands": selected_brands,
        "selected_platforms": selected_platforms,
        "selected_channels": selected_channels,
    }


@never_cache
@login_required
def summary_view(request: HttpRequest) -> HttpResponse:
    """Renders the Short Video Performance Executive Summary page."""
    filter_options = get_filter_options(request.user)
    context = _base_filter_context(request, filter_options)
    context["active_page"] = "summary"
    context["as_of_date"] = request.GET.get("as_of_date") or filter_options["latest_date"]
    return render(request, "short_video_performance/summary.html", context)


@never_cache
@login_required
def summary_api(request: HttpRequest) -> JsonResponse:
    """Returns calculated executive summary metrics & matrices from video_daily_performance."""
    dimension = validate_dimension(request.GET.get("dimension"))
    as_of_date = request.GET.get("as_of_date")
    selected_brand_groups = parse_multi_param(request.GET.getlist("brand_group"))
    selected_brands = parse_multi_param(request.GET.getlist("brand"))
    selected_platforms = parse_multi_param(request.GET.getlist("platform"))
    selected_channels = parse_multi_param(request.GET.getlist("channel_type"))

    data = get_summary_performance_data(
        user=request.user,
        as_of_date_str=as_of_date,
        selected_brand_groups=selected_brand_groups or None,
        selected_brands=selected_brands or None,
        selected_platforms=selected_platforms or None,
        selected_channels=selected_channels or None,
        dimension=dimension,
    )
    return JsonResponse(data)


@never_cache
@login_required
def analytics_view(request: HttpRequest) -> HttpResponse:
    """Renders the Short Video Performance Periodic Analytics & Creator Drilldown page."""
    filter_options = get_filter_options(request.user)
    context = _base_filter_context(request, filter_options)
    context["active_page"] = "analytics"
    context["start_date"] = request.GET.get("start_date") or filter_options["default_start_date"]
    context["end_date"] = request.GET.get("end_date") or filter_options["default_end_date"]
    return render(request, "short_video_performance/analytics.html", context)


@never_cache
@login_required
def analytics_api(request: HttpRequest) -> JsonResponse:
    """Returns periodic analytics (trends, funnel, platform split, entity breakdown)."""
    start_date = request.GET.get("start_date")
    end_date = request.GET.get("end_date")
    if start_date and end_date and end_date < start_date:
        return JsonResponse(
            {
                "status": "error",
                "message": "End Date cannot be earlier than Start Date.",
                "code": "INVALID_DATE_RANGE",
            },
            status=400,
        )

    dimension = validate_dimension(request.GET.get("dimension"))
    preset = request.GET.get("preset")
    selected_brand_groups = parse_multi_param(request.GET.getlist("brand_group"))
    selected_brands = parse_multi_param(request.GET.getlist("brand"))
    selected_platforms = parse_multi_param(request.GET.getlist("platform"))
    selected_channels = parse_multi_param(request.GET.getlist("channel_type"))

    data = get_analytics_performance_data(
        user=request.user,
        start_date_str=start_date,
        end_date_str=end_date,
        preset=preset,
        dimension=dimension,
        selected_brand_groups=selected_brand_groups or None,
        selected_brands=selected_brands or None,
        selected_platforms=selected_platforms or None,
        selected_channels=selected_channels or None,
    )
    return JsonResponse(data)


@never_cache
@login_required
def creators_api(request: HttpRequest) -> JsonResponse:
    """Returns lazy-loaded, paginated TikTok Creator & Top Video drilldown with TikTok URLs."""
    start_date = request.GET.get("start_date")
    end_date = request.GET.get("end_date")
    if start_date and end_date and end_date < start_date:
        return JsonResponse(
            {
                "status": "error",
                "message": "End Date cannot be earlier than Start Date.",
                "code": "INVALID_DATE_RANGE",
            },
            status=400,
        )

    dimension = validate_dimension(request.GET.get("dimension"))
    selected_brand_groups = parse_multi_param(request.GET.getlist("brand_group"))
    selected_brands = parse_multi_param(request.GET.getlist("brand"))
    selected_channels = parse_multi_param(request.GET.getlist("channel_type"))

    tab = request.GET.get("tab", "creators")
    search = request.GET.get("search", "")
    sort_by = request.GET.get("sort_by", "video_gmv")

    try:
        page = int(request.GET.get("page", 1))
    except (ValueError, TypeError):
        page = 1
    try:
        page_size = int(request.GET.get("page_size", 20))
    except (ValueError, TypeError):
        page_size = 20

    data = get_creator_video_drilldown(
        user=request.user,
        start_date_str=start_date,
        end_date_str=end_date,
        dimension=dimension,
        selected_brand_groups=selected_brand_groups or None,
        selected_brands=selected_brands or None,
        selected_channels=selected_channels or None,
        tab=tab,
        search=search,
        sort_by=sort_by,
        page=page,
        page_size=page_size,
    )
    return JsonResponse(data)
