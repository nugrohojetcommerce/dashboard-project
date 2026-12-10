from __future__ import annotations

import json
from decimal import Decimal
from typing import Any

from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache

from double_date.services import standardize_brand_name
from .services import (
    get_brand_breakdown_payload,
    get_creator_breakdown_payload,
    get_creator_deep_dive,
    get_creators_payload,
    get_filter_metadata,
    get_summary_payload,
    parse_date_range,
)


class DecimalEncoder(json.JSONEncoder):
    def default(self, obj: Any) -> Any:
        if isinstance(obj, Decimal):
            return float(obj)
        return super().default(obj)


def _parse_multi_param(request: HttpRequest, name: str, standardize: bool = False) -> list[str]:
    raw_vals = request.GET.getlist(name)
    out: list[str] = []
    for item in raw_vals:
        for part in item.split(","):
            val = part.strip()
            if val:
                out.append(standardize_brand_name(val) if standardize else val)
    return list(dict.fromkeys(out))


@never_cache
@login_required
def index_view(request: HttpRequest) -> HttpResponse:
    """Renders the Livestream Performance Dashboard (2-tab Summary & Creator Detail)."""
    user = request.user
    meta = get_filter_metadata(user)

    start_d, end_d = parse_date_range(
        request.GET.get("start_date"),
        request.GET.get("end_date"),
        meta,
    )
    selected_brands = _parse_multi_param(request, "brand", standardize=True)
    selected_platforms = _parse_multi_param(request, "platform")
    selected_creator_types = _parse_multi_param(request, "creator_type")
    active_tab = request.GET.get("tab", "summary").strip().lower()
    if active_tab not in ("summary", "detail"):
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
        "selected_creator_types": selected_creator_types,
        "selected_creator_types_json": json.dumps(selected_creator_types),
        "active_tab": active_tab,
        "initial_summary_json": json.dumps(initial_summary, cls=DecimalEncoder),
    }
    return render(request, "livestream/index.html", context)


@never_cache
@login_required
def api_summary_data(request: HttpRequest) -> JsonResponse:
    """JSON endpoint for Tab 1 (Summary — Daily & Brand Level)."""
    user = request.user
    meta = get_filter_metadata(user)
    start_d, end_d = parse_date_range(
        request.GET.get("start_date"),
        request.GET.get("end_date"),
        meta,
    )
    selected_brands = _parse_multi_param(request, "brand", standardize=True)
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
    """JSON endpoint for Brand Performance Leaderboard breakdown (All/Monthly/Daily x Combined/Split/Shopee/TikTok)."""
    user = request.user
    meta = get_filter_metadata(user)
    start_d, end_d = parse_date_range(
        request.GET.get("start_date"),
        request.GET.get("end_date"),
        meta,
    )
    selected_brands = _parse_multi_param(request, "brand", standardize=True)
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
def api_creators_data(request: HttpRequest) -> JsonResponse:
    """JSON endpoint for Tab 2 (Creator Detail — Account-Level Breakdown)."""
    user = request.user
    meta = get_filter_metadata(user)
    start_d, end_d = parse_date_range(
        request.GET.get("start_date"),
        request.GET.get("end_date"),
        meta,
    )
    selected_brands = _parse_multi_param(request, "brand", standardize=True)
    selected_platforms = _parse_multi_param(request, "platform")
    selected_creator_types = _parse_multi_param(request, "creator_type")

    payload = get_creators_payload(
        user=user,
        start_date=start_d,
        end_date=end_d,
        selected_brands=selected_brands or None,
        selected_platforms=selected_platforms or None,
        selected_creator_types=selected_creator_types or None,
    )
    return JsonResponse(payload, encoder=DecimalEncoder, safe=False)


@never_cache
@login_required
def api_creator_breakdown(request: HttpRequest) -> JsonResponse:
    """JSON endpoint for Account Performance breakdown (All/Monthly/Daily x Combined/Split/Shopee/TikTok)."""
    user = request.user
    meta = get_filter_metadata(user)
    start_d, end_d = parse_date_range(
        request.GET.get("start_date"),
        request.GET.get("end_date"),
        meta,
    )
    selected_brands = _parse_multi_param(request, "brand", standardize=True)
    selected_platforms = _parse_multi_param(request, "platform")
    selected_creator_types = _parse_multi_param(request, "creator_type")
    granularity = request.GET.get("granularity", "all").strip().lower()
    platform_mode = request.GET.get("platform_mode", "all_combined").strip()

    payload = get_creator_breakdown_payload(
        user=user,
        start_date=start_d,
        end_date=end_d,
        selected_brands=selected_brands or None,
        selected_platforms=selected_platforms or None,
        selected_creator_types=selected_creator_types or None,
        granularity=granularity,
        platform_mode=platform_mode,
    )
    return JsonResponse(payload, encoder=DecimalEncoder, safe=False)


@never_cache
@login_required
def api_creator_detail(request: HttpRequest) -> JsonResponse:
    """JSON endpoint for the Creator Slide-Over Deep-Dive Drawer."""
    user = request.user
    meta = get_filter_metadata(user)
    start_d, end_d = parse_date_range(
        request.GET.get("start_date"),
        request.GET.get("end_date"),
        meta,
    )
    creator_id = request.GET.get("creator_id", "").strip()
    brand = request.GET.get("brand", "").strip()
    platform = request.GET.get("platform", "").strip()

    payload = get_creator_deep_dive(
        user=user,
        creator_id=creator_id,
        brand=brand,
        platform=platform,
        start_date=start_d,
        end_date=end_d,
    )
    return JsonResponse(payload, encoder=DecimalEncoder, safe=False)


@never_cache
@login_required
def api_ai_insight(request: HttpRequest) -> JsonResponse:
    """Page-tuned AI Insight chat endpoint for Livestream Performance."""
    if request.method != "POST":
        return JsonResponse({"status": "error", "message": "Method not allowed."}, status=405)
    from dashboard.ai_insights import (
        AIDisabledError,
        AIQuotaExceededError,
        ai_error_response,
        build_livestream_snapshot,
        generate_cached_insight,
    )

    try:
        body = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"status": "error", "message": "Invalid JSON body."}, status=400)

    user = request.user
    meta = get_filter_metadata(user)
    start_d, end_d = parse_date_range(body.get("start_date"), body.get("end_date"), meta)

    raw_brands = body.get("brand") or []
    if isinstance(raw_brands, str):
        raw_brands = [x.strip() for x in raw_brands.split(",") if x.strip()]
    selected_brands = list(dict.fromkeys(standardize_brand_name(b) for b in raw_brands if b))

    raw_platforms = body.get("platform") or []
    if isinstance(raw_platforms, str):
        raw_platforms = [x.strip() for x in raw_platforms.split(",") if x.strip()]

    raw_ctypes = body.get("creator_type") or []
    if isinstance(raw_ctypes, str):
        raw_ctypes = [x.strip() for x in raw_ctypes.split(",") if x.strip()]

    summary_payload = get_summary_payload(
        user=user,
        start_date=start_d,
        end_date=end_d,
        selected_brands=selected_brands or None,
        selected_platforms=raw_platforms or None,
    )
    creators_payload = get_creators_payload(
        user=user,
        start_date=start_d,
        end_date=end_d,
        selected_brands=selected_brands or None,
        selected_platforms=raw_platforms or None,
        selected_creator_types=raw_ctypes or None,
    )
    filters_meta = {
        "start_date": start_d.isoformat(),
        "end_date": end_d.isoformat(),
        "brands": selected_brands or ["All"],
        "platforms": raw_platforms or ["All"],
        "creator_types": raw_ctypes or ["All"],
    }
    snapshot = build_livestream_snapshot(summary_payload, creators_payload, filters_meta)
    try:
        result = generate_cached_insight(
            scope="livestream",
            snapshot=snapshot,
            template_key=str(body.get("template_key") or "").strip(),
            prompt=str(body.get("prompt") or "").strip(),
            history=body.get("history") if isinstance(body.get("history"), list) else [],
            lang=str(body.get("lang") or "id").strip().lower(),
            force_refresh=bool(body.get("force_refresh", False)),
            user=request.user,
        )
        return JsonResponse(result)
    except (AIDisabledError, AIQuotaExceededError, ValueError, RuntimeError) as e:
        return ai_error_response(e)
