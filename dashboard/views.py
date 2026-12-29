from __future__ import annotations

from datetime import date, timedelta
from typing import Any
from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import render, redirect
from django.utils.dateparse import parse_date
from django.views.decorators.cache import never_cache
from dashboard.models import (
    OrderMartDashboardBrandDF as OrderMart,
    # User, UserBrand
)
import time
from dashboard.services.dashboard_performance import get_cards
from django.contrib import messages
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth import update_session_auth_hash
from .forms import UserProfileForm

from .services.dashboard_performance import (
    filter_data,
    get_brand_performance_data,
    get_nmv_line,
    get_order_mart_dashboard_brand,
    brand_filter,
    get_base_queryset,
    get_user_brands,
    get_brand_variants,
)

# ===== NEW: Consolidate Sales imports =====
from .services.consolidated_sales import (
    get_consolidate_sales_data,
    get_consolidate_brand_groups,
    get_consolidate_platforms,
)

from .services.ads_dashboard import (
    get_ads_dashboard_data,
    get_ads_brand_variants,
    get_ads_platforms,
    get_ads_types,
)

from .services.dashboard_insight import (
    get_insight_dashboard_data,
    get_insight_brand_variants,
    get_insight_platforms,
    get_insight_categories,
)

# def get_user_brands(user: User) -> list[str]:
#     return list(
#         user.userbrand_set.values_list(
#             "brand__name",
#             flat=True,
#         ).distinct()
#     )

# def brand_filter(queryset: QuerySet, brand_list: list[str]) -> QuerySet:
#     """Filters a queryset using case-insensitive partial matching (OR logic)"""
#     if not brand_list:
#         return queryset.none()
#     conditions = [Q(brand__istartswith=brand) for brand in brand_list]
#     return queryset.filter(reduce(operator.or_, conditions))

# def get_base_queryset(
#     user: User,
# ) -> QuerySet[OrderMart]:
#     # return OrderMart.objects.filter(brand__in=get_user_brands(user))
#     user_brands = get_user_brands(user)
#     return brand_filter(OrderMart.objects.all(), user_brands)

@never_cache
@login_required
def brand_performance_new(
    request: HttpRequest,
) -> HttpResponse:
    # queryset = get_base_queryset(request.user)
    today = date.today()
    context: dict[str, Any] = {
        # "brands": list(
        #     queryset.values_list(
        #         "brand",
        #         flat=True,
        #     )
        #     .distinct()
        #     .order_by("brand")
        # ),
        # "brands" : sorted(get_user_brands(request.user)),
        "brands": get_brand_variants(request.user),
        # "platforms": list(
        #     queryset.values_list(
        #         "platform",
        #         flat=True,
        #     )
        #     .distinct()
        #     .order_by("platform")
        # ),
        "platforms": list(
            OrderMart.objects.values_list(
                "platform",
                flat=True,
            ).distinct()
        ),
        "start_date": today.replace(day=1).isoformat(),
        "end_date": today.isoformat(),
    }

    return render(
        request,
        "brand_performance_new.html",
        context,
    )

@never_cache
@login_required
def brand_performance_api_new(
    request: HttpRequest,
) -> JsonResponse:

    today = date.today()
    start_date = parse_date(request.GET.get("start_date", ""))

    end_date = parse_date(request.GET.get("end_date", ""))

    if start_date is None:
        start_date = today.replace(day=1)

    if end_date is None:
        end_date = today

    selected_brands = request.GET.getlist("brand")
    selected_platforms = request.GET.getlist("platform")

    t1 = time.time()
    queryset = OrderMart.objects.filter(
        date__range=[
            start_date,
            end_date,
        ]
    )
    print("Execution Time all object:")
    print("Execution Time start brand:")
    print(f"execute in :{time.time()-t1} s")
    if selected_brands:
        queryset = queryset.filter(brand__in=selected_brands)
        print("Execution Time brand filter:")
        print(f"execute in :{time.time()-t1} s")
    else:
        queryset = brand_filter(queryset, get_user_brands(request.user))

    if selected_platforms:
        queryset = queryset.filter(platform__in=selected_platforms)
        print("Execution Time platform filter:")
        print(f"execute in :{time.time()-t1} s")
    print(
        queryset.explain(
            analyze=True,
            verbose=True,
            buffers=True,
        )
    )
    cards = queryset.aggregate(
        total_nmv=Sum("nmv"),
        total_gmv=Sum("gmv"),
    )
    print("Execution Time card :")
    print(f"execute in :{time.time()-t1} s")

    trend = [
        {
            "date": row["date"].isoformat(),
            "nmv": float(row["nmv"] or 0),
            "gmv": float(row["gmv"] or 0),
        }
        for row in (
            queryset.values("date")
            .annotate(
                nmv=Sum("nmv"),
                gmv=Sum("gmv"),
            )
            .order_by("date")
        )
    ]
    return JsonResponse(
        {
            "cards": {
                "total_nmv": float(cards["total_nmv"] or 0),
                "total_gmv": float(cards["total_gmv"] or 0),
            },
            "trend": trend,
        }
    )

@never_cache
@login_required
def brand_performance(
    request: HttpRequest,
) -> HttpResponse:
    # queryset = get_base_queryset(request.user)
    today = date.today() - timedelta(days=1)
    context: dict[str, Any] = {
        "brands": get_brand_variants(request.user),
        "platforms": list(
            OrderMart.objects.values_list(
                "platform",
                flat=True,
            ).distinct()
        ),
        "start_date": request.GET.get("start_date") or today.replace(day=1).isoformat(),
        "end_date": request.GET.get("end_date") or today.isoformat(),
    }

    return render(
        request,
        "brand_performance.html",
        context,
    )

def _parse_iso_date(value: str | None) -> date | None:
    if not value:
        return None
    return date.fromisoformat(value)

@never_cache
@login_required
def brand_performance_api(
    request: HttpRequest,
) -> JsonResponse:

    start_date = request.GET.get("start_date")
    end_date = request.GET.get("end_date")

    # try:
    #     start = _parse_iso_date(start_date)
    #     end = _parse_iso_date(end_date)
    # except ValueError:
    #     return JsonResponse(
    #         {"error": "Invalid date format. Expected YYYY-MM-DD."},
    #         status=400,
    #     )

    # if start and end and start > end:
    #     return JsonResponse(
    #         {"error": "start_date must be less than or equal to end_date."},
    #         status=400,
    #     )

    selected_brands = request.GET.getlist("brand")
    selected_platforms = request.GET.getlist("platform")

    data = get_brand_performance_data(
        user=request.user,
        start_date=start_date,
        end_date=end_date,
        selected_brands=selected_brands,
        selected_platforms=selected_platforms,
    )
    # if not data:
    #     return JsonResponse(
    #                 {"error": "Data not Found in selected filters."},
    #                 status=400,
    #             )
    return JsonResponse(data)


# ======================================================================
# ===== NEW: Consolidate Sales — same flow/pattern as brand_performance
# ======================================================================

@never_cache
@login_required
def consolidate_sales(
    request: HttpRequest,
) -> HttpResponse:
    today = date.today() - timedelta(days=1)
    context: dict[str, Any] = {
        "brands": get_consolidate_brand_groups(request.user),
        "platforms": get_consolidate_platforms(),
        "start_date": request.GET.get("start_date") or today.replace(day=1).isoformat(),
        "end_date": request.GET.get("end_date") or today.isoformat(),
    }

    return render(
        request,
        "consolidated_sales.html",
        context,
    )

@never_cache
@login_required
def consolidate_sales_api(
    request: HttpRequest,
) -> JsonResponse:

    start_date = request.GET.get("start_date")
    end_date = request.GET.get("end_date")

    selected_brands = request.GET.getlist("brand")
    selected_platforms = request.GET.getlist("platform")

    data = get_consolidate_sales_data(
        user=request.user,
        start_date=start_date,
        end_date=end_date,
        selected_brands=selected_brands,
        selected_platforms=selected_platforms,
    )
    return JsonResponse(data)

@never_cache
@login_required
def ads_dashboard(
    request: HttpRequest,
) -> HttpResponse:
    today = date.today() - timedelta(days=1)
    context: dict[str, Any] = {
        "brands": get_ads_brand_variants(request.user),
        "platforms": get_ads_platforms(),
        "ads_types": get_ads_types(),
        "start_date": request.GET.get("start_date") or today.replace(day=1).isoformat(),
        "end_date": request.GET.get("end_date") or today.isoformat(),
    }
 
    return render(
        request,
        "ads_dashboard.html",
        context,
    )
 
@never_cache
@login_required 
def ads_dashboard_api(
    request: HttpRequest,
) -> JsonResponse:
 
    start_date = request.GET.get("start_date")
    end_date = request.GET.get("end_date")
 
    selected_brands = request.GET.getlist("brand")
    selected_platforms = request.GET.getlist("platform")
    selected_ads_types = request.GET.getlist("ads_type")
 
    data = get_ads_dashboard_data(
        user=request.user,
        start_date=start_date,
        end_date=end_date,
        selected_brands=selected_brands,
        selected_platforms=selected_platforms,
        selected_ads_types=selected_ads_types,
    )
    return JsonResponse(data)

@never_cache
@login_required
def insight_dashboard(
    request: HttpRequest,
) -> HttpResponse:
    today = date.today() - timedelta(days=1)
    context: dict[str, Any] = {
        "brands": get_insight_brand_variants(request.user),
        "platforms": get_insight_platforms(),
        "categories": get_insight_categories(),
        "start_date": request.GET.get("start_date") or today.replace(day=1).isoformat(),
        "end_date": request.GET.get("end_date") or today.isoformat(),
    }

    return render(
        request,
        "dashboard_insight.html",
        context,
    )

@never_cache
@login_required
def insight_dashboard_api(
    request: HttpRequest,
) -> JsonResponse:

    start_date = request.GET.get("start_date")
    end_date = request.GET.get("end_date")

    selected_brands = request.GET.getlist("brand")
    selected_platforms = request.GET.getlist("platform")
    selected_categories = request.GET.getlist("category")

    data = get_insight_dashboard_data(
        user=request.user,
        start_date=start_date,
        end_date=end_date,
        selected_brands=selected_brands,
        selected_platforms=selected_platforms,
        selected_categories=selected_categories,
    )
    return JsonResponse(data)


@never_cache
@login_required
def update_profile(request):
    is_ajax = request.headers.get("x-requested-with") == "XMLHttpRequest" or request.POST.get("ajax") == "1"
    if request.method == "POST":
        form = UserProfileForm(request.POST, instance=request.user)
        if form.is_valid():
            user = form.save()
            if is_ajax:
                first = user.first_name or ""
                last = user.last_name or ""
                display_name = f"{first} {last}".strip() or user.username
                if first and last:
                    initials = f"{first[:1]}{last[:1]}".upper()
                elif first:
                    initials = first[:2].upper()
                else:
                    initials = user.username[:2].upper()

                return JsonResponse({
                    "status": "success",
                    "message": "Profile updated successfully!",
                    "first_name": user.first_name,
                    "last_name": user.last_name,
                    "username": user.username,
                    "email": user.email,
                    "display_name": display_name,
                    "initials": initials,
                })
            messages.success(request, "Your profile was successfully updated!")
            return redirect("/profile")
        else:
            if is_ajax:
                err_messages = []
                for field, errs in form.errors.items():
                    for err in errs:
                        err_messages.append(f"{field.replace('_', ' ').capitalize()}: {err}")
                return JsonResponse({
                    "status": "error",
                    "message": " ".join(err_messages) or "Failed to update profile. Please check your input.",
                    "errors": form.errors
                }, status=400)
    else:
        form = UserProfileForm(instance=request.user)
    assigned_brands = request.user.brands.all()
    context = {"form": form, "assigned_brands": assigned_brands}
    return render(request, "profile.html", context)


@never_cache
@login_required
def change_password_api(request):
    if request.method == "POST":
        form = PasswordChangeForm(user=request.user, data=request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            return JsonResponse({
                "status": "success",
                "message": "Password changed successfully!"
            })
        else:
            err_messages = []
            for field, errs in form.errors.items():
                for err in errs:
                    err_messages.append(str(err))
            return JsonResponse({
                "status": "error",
                "message": " ".join(err_messages) or "Failed to change password. Please check your input.",
                "errors": form.errors
            }, status=400)
    return JsonResponse({"status": "error", "message": "Method not allowed"}, status=405)

def tiktok_shop_callback(request):
    auth_code = request.GET.get('code')
    state = request.GET.get('state')
    
    # Log the code for debugging/testing
    print(f"TikTok Shop auth code: {auth_code}")
    print(f"State: {state}")
    
    if not auth_code:
        return HttpResponse("Error: Authorization code is missing.", status=400)
        
    # For now, return a simple success response so you can copy the code if needed
    return HttpResponse(
        f"<h3>TikTok Shop authorization received!</h3>"
        f"<p>Auth Code: <code>{auth_code}</code></p>"
        f"<p>You can close this page or proceed to exchange this code for an access token.</p>"
    )


@login_required
def guide_book(request):
    """
    Bilingual (EN/ID), print-ready A4 PDF Guide Book covering the entire
    Jetcommerce BI Dashboard (overview, data coverage, how-to, and insight playbook).
    """
    from datetime import date as _date
    from .guide_book_data import (
        DATA_COVERAGE,
        FORMULA_REFERENCE,
        GOVERNANCE_NOTES,
        GUIDE_CHAPTERS,
        GUIDE_META,
        PLAYBOOK_RECIPES,
        TOC_GROUPS_META,
    )

    all_toc_items = [
        {
            "id": ch["id"],
            "group": ch["group"],
            "num": ch["num"],
            "title_en": ch["title_en"],
            "title_id": ch["title_id"],
            "scope_en": ch["scope_en"],
            "scope_id": ch["scope_id"],
            "children": [
                {
                    "id": st["id"],
                    "code": st["code"],
                    "title_en": st["name_en"],
                    "title_id": st["name_id"],
                }
                for st in ch.get("subtabs", [])
            ],
        }
        for ch in GUIDE_CHAPTERS
    ] + [
        {
            "id": "ch-playbook",
            "group": "reference",
            "num": "08",
            "title_en": "Decision playbook & formula cheat sheet",
            "title_id": "Playbook keputusan & kamus rumus",
            "scope_en": "8 signal-to-action recipes & 13 master commercial/social formulas",
            "scope_id": "8 resep sinyal-ke-aksi & 13 rumus komersial/social commerce utama",
            "children": [
                {"id": "sub-8-a", "code": "8A", "title_en": "Signal → Action Playbook", "title_id": "Playbook Gejala → Aksi"},
                {"id": "sub-8-b", "code": "8B", "title_en": "Master Formula Reference", "title_id": "Kamus Rumus Utama"},
            ],
        },
        {
            "id": "ch-data-coverage",
            "group": "reference",
            "num": "09",
            "title_en": "Data coverage & governance",
            "title_id": "Cakupan data & tata kelola",
            "scope_en": "8 plain-language datasets, granularity & brand isolation rules",
            "scope_id": "8 kelompok data bisnis, tingkat detail & aturan isolasi brand",
            "children": [],
        },
    ]

    # Attach prev / next links for smooth chapter-to-chapter reading flow
    nav_map = {}
    for idx, item in enumerate(all_toc_items):
        nav_map[item["id"]] = {
            "prev": all_toc_items[idx - 1] if idx > 0 else None,
            "next": all_toc_items[idx + 1] if idx + 1 < len(all_toc_items) else None,
        }

    chapters_with_nav = []
    for ch in GUIDE_CHAPTERS:
        ch_copy = dict(ch)
        ch_copy["nav"] = nav_map.get(ch["id"], {})
        chapters_with_nav.append(ch_copy)

    toc_groups = [
        {
            **grp,
            "items": [it for it in all_toc_items if it["group"] == grp["key"]],
        }
        for grp in TOC_GROUPS_META
    ]

    context = {
        "meta": GUIDE_META,
        "chapters": chapters_with_nav,
        "toc_items": all_toc_items,
        "toc_groups": toc_groups,
        "playbook_nav": nav_map["ch-playbook"],
        "coverage_nav": nav_map["ch-data-coverage"],
        "playbook_recipes": PLAYBOOK_RECIPES,
        "formula_ref": FORMULA_REFERENCE,
        "data_coverage": DATA_COVERAGE,
        "governance_notes": GOVERNANCE_NOTES,
        "exported_date": _date.today().strftime("%d %b %Y"),
    }
    return render(request, "guide_book.html", context)

