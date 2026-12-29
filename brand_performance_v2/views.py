from __future__ import annotations

import json
from typing import Any
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from dashboard.ai_insights import (
    AIDisabledError,
    AIQuotaExceededError,
    ai_error_response,
    build_sales_analytics_snapshot,
    build_sales_summary_snapshot,
    generate_cached_insight,
)

from .services import get_filter_options, get_summary_performance_data
from .analytics_services import (
    get_analytics_filter_options,
    get_analytics_performance_data,
    get_analytics_raw_daily_data,
)
from .payment_delivery_services import (
    get_analytics_payment_delivery_data,
    get_summary_payment_delivery_data,
)
from .geo_district_services import (
    get_analytics_geo_overview_data,
    get_analytics_geo_sku_detail,
    get_summary_geo_pulse_data,
)


@never_cache
@login_required
def summary_view(request: HttpRequest) -> HttpResponse:
    """Renders the Brand Performance v2 Summary matrix page."""
    dimension = request.GET.get("dimension", "brand").lower()
    if dimension not in ("brand", "brand_group"):
        dimension = "brand"

    filter_options = get_filter_options(request.user)
    as_of_date = request.GET.get("as_of_date")
    end_date = request.GET.get("end_date") or as_of_date or filter_options["default_end_date"]
    start_date = request.GET.get("start_date") or (
        f"{end_date[:8]}01" if as_of_date and len(as_of_date) >= 10 else filter_options["default_start_date"]
    )
    preset = request.GET.get("preset") or ("mtd" if not (request.GET.get("start_date") and request.GET.get("end_date")) else "")

    user_brand_groups = filter_options.get("brand_groups", [])
    default_brand_group = user_brand_groups[0] if user_brand_groups else "All"

    raw_brand_groups = request.GET.getlist("brand_group")
    selected_brand_groups = []
    for bg in raw_brand_groups:
        selected_brand_groups.extend([x.strip() for x in bg.split(",") if x.strip()])

    raw_brands = request.GET.getlist("brand")
    selected_brands = []
    for b in raw_brands:
        selected_brands.extend([x.strip() for x in b.split(",") if x.strip()])

    raw_platforms = request.GET.getlist("platform")
    selected_platforms = []
    for p in raw_platforms:
        selected_platforms.extend([x.strip() for x in p.split(",") if x.strip()])

    context: dict[str, Any] = {
        "dimension": dimension,
        "brand_groups": user_brand_groups,
        "brands": filter_options["brands"],
        "platforms": filter_options["platforms"],
        "min_date": filter_options["min_date"],
        "latest_date": filter_options["latest_date"],
        "as_of_date": end_date,
        "start_date": start_date,
        "end_date": end_date,
        "preset": preset,
        "selected_brand_groups": selected_brand_groups,
        "selected_brand_group": selected_brand_groups[0] if selected_brand_groups else "All",
        "selected_brands": selected_brands,
        "selected_brand": selected_brands[0] if selected_brands else "All",
        "selected_platforms": selected_platforms,
        "selected_platform": selected_platforms[0] if selected_platforms else "All",
    }

    return render(request, "brand_performance_v2/summary.html", context)


@never_cache
@login_required
def summary_api(request: HttpRequest) -> JsonResponse:
    """Returns calculated summary performance data for the executive matrix (MTD + Custom Period)."""
    dimension = request.GET.get("dimension", "brand").lower()
    if dimension not in ("brand", "brand_group"):
        dimension = "brand"

    as_of_date = request.GET.get("as_of_date")
    start_date = request.GET.get("start_date")
    end_date = request.GET.get("end_date")
    preset = request.GET.get("preset")

    if start_date and end_date and end_date < start_date:
        return JsonResponse(
            {"status": "error", "message": "End Date cannot be earlier than Start Date.", "code": "INVALID_DATE_RANGE"},
            status=400,
        )

    # Support multiple brand_groups (via getlist or comma-separated)
    raw_brand_groups = request.GET.getlist("brand_group")
    selected_brand_groups = []
    for bg in raw_brand_groups:
        selected_brand_groups.extend([x.strip() for x in bg.split(",") if x.strip()])

    # Support multiple brands (via getlist or comma-separated)
    raw_brands = request.GET.getlist("brand")
    selected_brands = []
    for b in raw_brands:
        selected_brands.extend([x.strip() for x in b.split(",") if x.strip()])

    # Support multiple platforms (via getlist or comma-separated)
    raw_platforms = request.GET.getlist("platform")
    selected_platforms = []
    for p in raw_platforms:
        selected_platforms.extend([x.strip() for x in p.split(",") if x.strip()])

    data = get_summary_performance_data(
        user=request.user,
        as_of_date_str=as_of_date,
        start_date_str=start_date,
        end_date_str=end_date,
        preset=preset,
        selected_brand_group=selected_brand_groups if selected_brand_groups else None,
        selected_brand=selected_brands if selected_brands else None,
        selected_platform=selected_platforms if selected_platforms else None,
        dimension=dimension,
    )

    return JsonResponse(data)


@never_cache
@login_required
def summary_payment_delivery_api(request: HttpRequest) -> JsonResponse:
    """Lightweight Payment, Delivery & Regional pulse for Sales Summary (MTD + Custom Period)."""
    dimension = request.GET.get("dimension", "brand").lower()
    if dimension not in ("brand", "brand_group"):
        dimension = "brand"

    as_of_date = request.GET.get("as_of_date")
    start_date = request.GET.get("start_date")
    end_date = request.GET.get("end_date")
    preset = request.GET.get("preset")
    if start_date and end_date and end_date < start_date:
        return JsonResponse({"status": "error", "message": "End Date cannot be earlier than Start Date."}, status=400)

    selected_brand_groups = [x.strip() for bg in request.GET.getlist("brand_group") for x in bg.split(",") if x.strip()]
    selected_brands = [x.strip() for b in request.GET.getlist("brand") for x in b.split(",") if x.strip()]
    selected_platforms = [x.strip() for p in request.GET.getlist("platform") for x in p.split(",") if x.strip()]

    data = get_summary_payment_delivery_data(
        user=request.user,
        as_of_date_str=as_of_date,
        start_date_str=start_date,
        end_date_str=end_date,
        preset=preset,
        selected_brand_group=selected_brand_groups if selected_brand_groups else None,
        selected_brand=selected_brands if selected_brands else None,
        selected_platform=selected_platforms if selected_platforms else None,
        dimension=dimension,
    )
    return JsonResponse(data)


@never_cache
@login_required
def summary_geo_pulse_api(request: HttpRequest) -> JsonResponse:
    """Lightweight 514-District Pulse for Sales Summary (MTD + Custom Period)."""
    dimension = request.GET.get("dimension", "brand").lower()
    if dimension not in ("brand", "brand_group"):
        dimension = "brand"

    as_of_date = request.GET.get("as_of_date")
    start_date = request.GET.get("start_date")
    end_date = request.GET.get("end_date")
    preset = request.GET.get("preset")
    if start_date and end_date and end_date < start_date:
        return JsonResponse({"status": "error", "message": "End Date cannot be earlier than Start Date."}, status=400)

    selected_brand_groups = [x.strip() for bg in request.GET.getlist("brand_group") for x in bg.split(",") if x.strip()]
    selected_brands = [x.strip() for b in request.GET.getlist("brand") for x in b.split(",") if x.strip()]
    selected_platforms = [x.strip() for p in request.GET.getlist("platform") for x in p.split(",") if x.strip()]

    data = get_summary_geo_pulse_data(
        user=request.user,
        as_of_date_str=as_of_date,
        start_date_str=start_date,
        end_date_str=end_date,
        preset=preset,
        selected_brand_group=selected_brand_groups if selected_brand_groups else None,
        selected_brand=selected_brands if selected_brands else None,
        selected_platform=selected_platforms if selected_platforms else None,
        dimension=dimension,
    )
    return JsonResponse(data)


@never_cache
@login_required
def analytics_view(request: HttpRequest) -> HttpResponse:
    """Renders the Brand Performance v2 Periodic Analytics page."""
    dimension = request.GET.get("dimension", "brand").lower()
    if dimension not in ("brand", "brand_group"):
        dimension = "brand"

    filter_options = get_analytics_filter_options(request.user)
    start_date = request.GET.get("start_date") or filter_options["default_start_date"]
    end_date = request.GET.get("end_date") or filter_options["default_end_date"]

    user_brand_groups = filter_options.get("brand_groups", [])
    raw_brand_groups = request.GET.getlist("brand_group")
    selected_brand_groups = []
    for bg in raw_brand_groups:
        selected_brand_groups.extend([x.strip() for x in bg.split(",") if x.strip()])

    default_brand_group = user_brand_groups[0] if user_brand_groups else "All"
    selected_brand_group = selected_brand_groups[0] if selected_brand_groups else default_brand_group

    user_brands = filter_options.get("brands", [])
    raw_brands = request.GET.getlist("brand")
    selected_brands = []
    for b in raw_brands:
        selected_brands.extend([x.strip() for x in b.split(",") if x.strip()])

    default_brand = "Senka" if "Senka" in user_brands else (user_brands[0] if user_brands else "All")
    selected_brand = selected_brands[0] if selected_brands else default_brand

    context: dict[str, Any] = {
        "dimension": dimension,
        "brand_groups": user_brand_groups,
        "brands": user_brands,
        "platforms": filter_options["platforms"],
        "min_date": filter_options["min_date"],
        "latest_date": filter_options["latest_date"],
        "start_date": start_date,
        "end_date": end_date,
        "selected_brand_groups": selected_brand_groups,
        "selected_brand_group": selected_brand_group,
        "selected_brands": selected_brands,
        "selected_brand": selected_brand,
        "selected_platform": request.GET.get("platform", "All"),
    }

    return render(request, "brand_performance_v2/analytics.html", context)


def _parse_analytics_request_filters(request: HttpRequest) -> tuple[dict[str, Any] | None, JsonResponse | None]:
    dimension = request.GET.get("dimension", "brand").lower()
    if dimension not in ("brand", "brand_group"):
        dimension = "brand"

    start_date = request.GET.get("start_date")
    end_date = request.GET.get("end_date")
    preset = request.GET.get("preset")

    filter_options = get_analytics_filter_options(request.user)
    user_brand_groups = filter_options.get("brand_groups", [])
    default_brand_group = user_brand_groups[0] if user_brand_groups else None

    user_brands = filter_options.get("brands", [])
    default_brand = "Senka" if "Senka" in user_brands else (user_brands[0] if user_brands else None)

    if start_date and end_date and end_date < start_date:
        return None, JsonResponse(
            {
                "status": "error",
                "message": "End Date Cannot be earlier than Start Date.",
                "code": "INVALID_DATE_RANGE",
            },
            status=400,
        )

    if dimension == "brand_group":
        selected_brands = None
        raw_brand_groups = request.GET.getlist("brand_group")
        selected_brand_groups = []
        for bg in raw_brand_groups:
            selected_brand_groups.extend([x.strip() for x in bg.split(",") if x.strip()])

        if not selected_brand_groups:
            target_brand_group = default_brand_group
        elif "all" in [bg.lower() for bg in selected_brand_groups]:
            target_brand_group = None
        else:
            target_brand_group = selected_brand_groups[0]
    else:
        target_brand_group = None
        raw_brands = request.GET.getlist("brand")
        selected_brands = []
        for b in raw_brands:
            selected_brands.extend([x.strip() for x in b.split(",") if x.strip()])

        if not selected_brands:
            selected_brands = [default_brand] if default_brand else None
        elif "all" in [b.lower() for b in selected_brands]:
            selected_brands = None

    raw_platforms = request.GET.getlist("platform")
    selected_platforms = []
    for p in raw_platforms:
        selected_platforms.extend([x.strip() for x in p.split(",") if x.strip()])

    return {
        "dimension": dimension,
        "start_date": start_date,
        "end_date": end_date,
        "preset": preset,
        "target_brand_group": target_brand_group,
        "selected_brands": selected_brands if selected_brands else None,
        "selected_platforms": selected_platforms if selected_platforms else None,
    }, None


@never_cache
@login_required
def analytics_api(request: HttpRequest) -> JsonResponse:
    """Returns calculated periodic analytics data (OrderMartSummary & ProductMartSummary)."""
    parsed, err = _parse_analytics_request_filters(request)
    if err is not None:
        return err

    data = get_analytics_performance_data(
        user=request.user,
        start_date_str=parsed["start_date"],
        end_date_str=parsed["end_date"],
        preset=parsed["preset"],
        dimension=parsed["dimension"],
        selected_brand_group=parsed["target_brand_group"],
        selected_brands=parsed["selected_brands"],
        selected_platforms=parsed["selected_platforms"],
    )

    return JsonResponse(data)


@never_cache
@login_required
def analytics_raw_daily_api(request: HttpRequest) -> JsonResponse:
    """Lazy-loaded, server-paginated Daily Raw Data API (plus full on-demand export with export=1)."""
    parsed, err = _parse_analytics_request_filters(request)
    if err is not None:
        return err

    search = request.GET.get("search", "").strip()
    export_all = request.GET.get("export", "").strip().lower() in ("1", "true", "yes")
    try:
        page = int(request.GET.get("page", "1"))
    except ValueError:
        page = 1
    try:
        page_size = int(request.GET.get("page_size", "50"))
    except ValueError:
        page_size = 50

    data = get_analytics_raw_daily_data(
        user=request.user,
        start_date_str=parsed["start_date"],
        end_date_str=parsed["end_date"],
        dimension=parsed["dimension"],
        selected_brand_group=parsed["target_brand_group"],
        selected_brands=parsed["selected_brands"],
        selected_platforms=parsed["selected_platforms"],
        search=search,
        page=page,
        page_size=page_size,
        export_all=export_all,
    )
    return JsonResponse(data)


@never_cache
@login_required
def analytics_payment_delivery_api(request: HttpRequest) -> JsonResponse:
    """Lazy-loaded Payment, Delivery & Regional deep-dive API for Sales Analytics."""
    parsed, err = _parse_analytics_request_filters(request)
    if err is not None:
        return err

    exclude_others = request.GET.get("exclude_others", "").strip().lower() in ("1", "true", "yes")
    export_all = request.GET.get("export", "").strip().lower() in ("1", "true", "yes")

    data = get_analytics_payment_delivery_data(
        user=request.user,
        start_date_str=parsed["start_date"],
        end_date_str=parsed["end_date"],
        preset=parsed["preset"],
        dimension=parsed["dimension"],
        selected_brand_group=parsed["target_brand_group"],
        selected_brands=parsed["selected_brands"],
        selected_platforms=parsed["selected_platforms"],
        exclude_others=exclude_others,
        export_all=export_all,
    )
    return JsonResponse(data)


@never_cache
@login_required
def analytics_geo_overview_api(request: HttpRequest) -> JsonResponse:
    """Lazy-loaded Geo & 514-District Intelligence overview for Sales Analytics."""
    parsed, err = _parse_analytics_request_filters(request)
    if err is not None:
        return err

    bg = parsed["target_brand_group"]
    bg_list = [bg] if isinstance(bg, str) and bg else (bg if isinstance(bg, list) else None)

    data = get_analytics_geo_overview_data(
        user=request.user,
        start_date_str=parsed["start_date"],
        end_date_str=parsed["end_date"],
        selected_brand_group=bg_list,
        selected_brand=parsed["selected_brands"],
        selected_platform=parsed["selected_platforms"],
        dimension=parsed["dimension"],
    )
    return JsonResponse(data)


@never_cache
@login_required
def analytics_geo_sku_detail_api(request: HttpRequest) -> JsonResponse:
    """On-demand District Inspector (Platform + Local Hero SKUs) & SKU White-Space Finder."""
    parsed, err = _parse_analytics_request_filters(request)
    if err is not None:
        return err

    bg = parsed["target_brand_group"]
    bg_list = [bg] if isinstance(bg, str) and bg else (bg if isinstance(bg, list) else None)
    mode = (request.GET.get("mode") or "district").strip().lower()
    if mode not in ("district", "sku_whitespace", "sku_geo_map", "sku_search", "compare"):
        mode = "district"
    district_code = (request.GET.get("district_code") or "").strip() or None
    sku_code = (request.GET.get("sku_code") or "").strip() or None
    search_q = (request.GET.get("q") or "").strip() or None
    raw_codes = request.GET.get("district_codes") or ""
    district_codes = [c.strip() for c in raw_codes.split(",") if c.strip()][:3]

    data = get_analytics_geo_sku_detail(
        user=request.user,
        start_date_str=parsed["start_date"],
        end_date_str=parsed["end_date"],
        selected_brand_group=bg_list,
        selected_brand=parsed["selected_brands"],
        selected_platform=parsed["selected_platforms"],
        dimension=parsed["dimension"],
        mode=mode,
        district_code=district_code,
        sku_code=sku_code,
        search_q=search_q,
        district_codes=district_codes,
    )
    return JsonResponse(data)


def _normalize_list(val: Any) -> list[str]:
    if not val:
        return []
    if isinstance(val, str):
        return [x.strip() for x in val.split(",") if x.strip()]
    if isinstance(val, list):
        out: list[str] = []
        for item in val:
            if isinstance(item, str):
                out.extend([x.strip() for x in item.split(",") if x.strip()])
        return out
    return []


@never_cache
@login_required
@require_POST
def summary_ai_insight_api(request: HttpRequest) -> JsonResponse:
    """Generates (or returns cached) comprehensive AI Executive Brief & follow-up drilldowns for Sales Summary."""
    try:
        body = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"status": "error", "message": "Invalid JSON body."}, status=400)

    dimension = str(body.get("dimension") or "brand").lower()
    if dimension not in ("brand", "brand_group"):
        dimension = "brand"

    as_of_date = body.get("as_of_date") or None
    start_date = body.get("start_date") or None
    end_date = body.get("end_date") or None
    preset = body.get("preset") or None
    if start_date and end_date and end_date < start_date:
        return JsonResponse({"status": "error", "message": "End Date cannot be earlier than Start Date."}, status=400)

    selected_brand_groups = _normalize_list(body.get("brand_group"))
    selected_brands = _normalize_list(body.get("brand"))
    selected_platforms = _normalize_list(body.get("platform"))
    template_key = str(body.get("template_key") or "").strip()
    prompt = str(body.get("prompt") or "").strip()
    history = body.get("history") if isinstance(body.get("history"), list) else []
    lang = str(body.get("lang") or "id").strip().lower()
    force_refresh = bool(body.get("force_refresh", False))

    data = get_summary_performance_data(
        user=request.user,
        as_of_date_str=as_of_date,
        start_date_str=start_date,
        end_date_str=end_date,
        preset=preset,
        selected_brand_group=selected_brand_groups if selected_brand_groups else None,
        selected_brand=selected_brands if selected_brands else None,
        selected_platform=selected_platforms if selected_platforms else None,
        dimension=dimension,
    )

    dm = data.get("date_meta") or {}
    filters_meta = {
        "as_of_date": data.get("as_of_date"),
        "start_date": data.get("start_date"),
        "end_date": data.get("end_date"),
        "mode": dm.get("mode", "mtd"),
        "period_label": dm.get("period_label"),
        "comp_label": dm.get("comp_label"),
        "dimension": dimension,
        "brand_groups": selected_brand_groups or ["All"],
        "brands": selected_brands or ["All"],
        "platforms": selected_platforms or ["All"],
    }
    snapshot = build_sales_summary_snapshot(data, filters_meta)

    try:
        result = generate_cached_insight(
            scope="sales_summary",
            snapshot=snapshot,
            template_key=template_key,
            prompt=prompt,
            history=history,
            lang=lang,
            force_refresh=force_refresh,
            user=request.user,
        )
        return JsonResponse(result)
    except (AIDisabledError, AIQuotaExceededError, ValueError, RuntimeError) as e:
        return ai_error_response(e)


@never_cache
@login_required
@require_POST
def analytics_ai_insight_api(request: HttpRequest) -> JsonResponse:
    """Generates (or returns cached) comprehensive AI Executive Brief & follow-up drilldowns for Sales Analytics."""
    try:
        body = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"status": "error", "message": "Invalid JSON body."}, status=400)

    dimension = str(body.get("dimension") or "brand").lower()
    if dimension not in ("brand", "brand_group"):
        dimension = "brand"

    start_date = body.get("start_date") or None
    end_date = body.get("end_date") or None
    preset = body.get("preset") or None
    template_key = str(body.get("template_key") or "").strip()
    prompt = str(body.get("prompt") or "").strip()
    history = body.get("history") if isinstance(body.get("history"), list) else []
    lang = str(body.get("lang") or "id").strip().lower()
    force_refresh = bool(body.get("force_refresh", False))

    filter_options = get_analytics_filter_options(request.user)
    user_brand_groups = filter_options.get("brand_groups", [])
    default_brand_group = user_brand_groups[0] if user_brand_groups else None
    user_brands = filter_options.get("brands", [])
    default_brand = "Senka" if "Senka" in user_brands else (user_brands[0] if user_brands else None)

    if not start_date:
        start_date = filter_options["default_start_date"]
    if not end_date:
        end_date = filter_options["default_end_date"]
    if end_date < start_date:
        return JsonResponse({"status": "error", "message": "End Date cannot be earlier than Start Date."}, status=400)

    if dimension == "brand_group":
        selected_brands = None
        selected_brand_groups = _normalize_list(body.get("brand_group"))
        if not selected_brand_groups:
            target_brand_group = default_brand_group
        elif "all" in [bg.lower() for bg in selected_brand_groups]:
            target_brand_group = None
        else:
            target_brand_group = selected_brand_groups[0]
    else:
        target_brand_group = None
        selected_brands = _normalize_list(body.get("brand"))
        if not selected_brands:
            selected_brands = [default_brand] if default_brand else None
        elif "all" in [b.lower() for b in selected_brands]:
            selected_brands = None

    selected_platforms = _normalize_list(body.get("platform"))
    if selected_platforms and "all" in [p.lower() for p in selected_platforms]:
        selected_platforms = []

    data = get_analytics_performance_data(
        user=request.user,
        start_date_str=start_date,
        end_date_str=end_date,
        preset=preset,
        dimension=dimension,
        selected_brand_group=target_brand_group,
        selected_brands=selected_brands if selected_brands else None,
        selected_platforms=selected_platforms if selected_platforms else None,
    )

    filters_meta = {
        "start_date": data.get("start_date"),
        "end_date": data.get("end_date"),
        "dimension": dimension,
        "brand_group": target_brand_group or "All",
        "brands": selected_brands or ["All"],
        "platforms": selected_platforms or ["All"],
    }
    geo_data = None
    try:
        bg_list = [target_brand_group] if isinstance(target_brand_group, str) and target_brand_group else None
        geo_data = get_analytics_geo_overview_data(
            user=request.user,
            start_date_str=start_date,
            end_date_str=end_date,
            selected_brand_group=bg_list,
            selected_brand=selected_brands if selected_brands else None,
            selected_platform=selected_platforms if selected_platforms else None,
            dimension=dimension,
        )
    except Exception:
        geo_data = None

    snapshot = build_sales_analytics_snapshot(data, filters_meta, geo_data=geo_data)

    try:
        result = generate_cached_insight(
            scope="sales_analytics",
            snapshot=snapshot,
            template_key=template_key,
            prompt=prompt,
            history=history,
            lang=lang,
            force_refresh=force_refresh,
            user=request.user,
        )
        return JsonResponse(result)
    except (AIDisabledError, AIQuotaExceededError, ValueError, RuntimeError) as e:
        return ai_error_response(e)

