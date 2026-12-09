from django import forms
from django.contrib import admin
from django.contrib.auth.models import User

from .models import AIUsageLog, Brand, UserActivityLog, UserAIQuota, UserBrand


# =========================================================
# FORM: BRAND ADMIN (assign users to brand)
# =========================================================
class BrandForm(forms.ModelForm):
    users = forms.ModelMultipleChoiceField(
        queryset=User.objects.all(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label="Assigned Users",
    )

    class Meta:
        model = Brand
        fields = ("name", "users")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # preload existing users from UserBrand (source of truth)
        if self.instance.pk:
            self.fields["users"].initial = User.objects.filter(
                userbrand__brand=self.instance
            )


# =========================================================
# BRAND ADMIN
# =========================================================
@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    form = BrandForm
    list_display = ("name",)
    search_fields = ("name",)

    def save_model(self, request, obj, form, change):
        """
        Sync Brand <-> User through UserBrand table
        """
        super().save_model(request, obj, form, change)

        users = form.cleaned_data.get("users", [])

        # reset old relations
        UserBrand.objects.filter(brand=obj).delete()

        # recreate relations
        UserBrand.objects.bulk_create([
            UserBrand(user=u, brand=obj)
            for u in users
        ])


# =========================================================
# FORM: USER ADMIN (assign brands to user)
# =========================================================
class UserBrandForm(forms.ModelForm):
    assigned_brands = forms.ModelMultipleChoiceField(
        queryset=Brand.objects.all(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label="Assigned Brands",
    )

    class Meta:
        model = User
        fields = ("username", "email", "first_name", "last_name", "assigned_brands")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # preload from UserBrand (source of truth)
        if self.instance.pk:
            self.fields["assigned_brands"].initial = Brand.objects.filter(
                userbrand__user=self.instance
            )


# =========================================================
# USER ADMIN
# =========================================================
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

admin.site.unregister(User)


class UserAIQuotaInline(admin.StackedInline):
    model = UserAIQuota
    can_delete = False
    extra = 0
    max_num = 1
    verbose_name = "AI Insight Quota"
    verbose_name_plural = "AI Insight Quota (Daily Reset 00:00 WIB)"
    fields = ("ai_enabled", "is_unlimited", "daily_limit")


@admin.register(User)
class CustomUserAdmin(BaseUserAdmin):
    form = UserBrandForm
    inlines = (UserAIQuotaInline,)
    list_display = BaseUserAdmin.list_display + ("ai_quota_today",)

    fieldsets = BaseUserAdmin.fieldsets + (
        (
            "Brand Access Control",
            {
                "fields": ("assigned_brands",),
            },
        ),
    )

    @admin.display(description="AI Quota (Today)")
    def ai_quota_today(self, obj):
        from .ai_insights import get_user_ai_quota_status
        st = get_user_ai_quota_status(obj)
        if not st["enabled"]:
            return "Disabled"
        return st["badge_text"]

    def save_model(self, request, obj, form, change):
        """
        Sync User <-> Brand through UserBrand table
        """
        super().save_model(request, obj, form, change)

        brands = form.cleaned_data.get("assigned_brands", [])

        # reset old relations
        UserBrand.objects.filter(user=obj).delete()

        # recreate relations
        UserBrand.objects.bulk_create([
            UserBrand(user=obj, brand=b)
            for b in brands
        ])


# =========================================================
# OPTIONAL: Brand admin access restriction
# =========================================================
# @admin.register(Brand)
# class BrandAdminRestricted(admin.ModelAdmin):
#     """
#     (REMOVE THIS IF YOU ALREADY USE BrandAdmin ABOVE)
#     """
#     def has_module_permission(self, request):
#         return request.user.is_superuser



# from django import forms
# from django.contrib import admin
# from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
# from django.contrib.auth.models import User

# from .models import AIUsageLog, Brand, UserActivityLog, UserAIQuota, UserBrand


# class UserBrandForm(forms.ModelForm):
#     assigned_brands = forms.ModelMultipleChoiceField(
#         queryset=Brand.objects.all(),
#         widget=forms.CheckboxSelectMultiple,
#         required=False,
#         label="Assigned Brands",
#     )

#     class Meta:
#         model = User
#         fields = "__all__"

#     def __init__(self, *args, **kwargs):
#         super().__init__(*args, **kwargs)

#         if self.instance and self.instance.pk:
#             self.fields["assigned_brands"].initial = (
#                 UserBrand.objects.filter(user=self.instance)
#                 .values_list("brand_id", flat=True)
#             )


# admin.site.unregister(User)


# @admin.register(User)
# class CustomUserAdmin(BaseUserAdmin):
#     form = UserBrandForm

#     fieldsets = BaseUserAdmin.fieldsets + (
#         (
#             "Brand Access Control",
#             {
#                 "fields": (
#                     "assigned_brands",
#                 )
#             },
#         ),
#     )

#     # def save_model(self, request, obj, form, change):
#     #     super().save_model(request, obj, form, change)

#     #     selected_brands = form.cleaned_data.get(
#     #         "assigned_brands",
#     #         Brand.objects.none(),
#     #     )

#     #     UserBrand.objects.filter(user=obj).delete()

#     #     UserBrand.objects.bulk_create(
#     #         [
#     #             UserBrand(
#     #                 user=obj,
#     #                 brand=brand,
#     #             )
#     #             for brand in selected_brands
#     #         ]
#     #     )

#     def save_model(self, request, obj, form, change):
#         super().save_model(request, obj, form, change)

#         selected_brands = form.cleaned_data["assigned_brands"]

#         obj.brands.set(selected_brands)

#     def get_queryset(self, request):
#         qs = super().get_queryset(request)

#         if request.user.is_superuser:
#             return qs

#         return qs.filter(id=request.user.id)

#     def has_change_permission(self, request, obj=None):
#         if request.user.is_superuser:
#             return True

#         return obj is not None and obj.id == request.user.id

#     def has_delete_permission(self, request, obj=None):
#         return request.user.is_superuser


# @admin.register(Brand)
# class BrandAdmin(admin.ModelAdmin):
#     list_display = ("name",)

#     def has_module_permission(self, request):
#         return request.user.is_superuser


@admin.register(UserActivityLog)
class UserActivityLogAdmin(admin.ModelAdmin):
    list_display = ("username", "url", "ip_address", "timestamp")
    list_filter = ("username", "timestamp")
    search_fields = ("username", "url", "ip_address")
    readonly_fields = ("username", "url", "ip_address", "timestamp")

    def has_module_permission(self, request):
        return True

    def has_view_permission(self, request, obj=None):
        return True

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(UserAIQuota)
class UserAIQuotaAdmin(admin.ModelAdmin):
    list_display = ("user", "ai_enabled", "is_unlimited", "effective_limit", "used_today", "updated_at")
    list_filter = ("ai_enabled", "is_unlimited")
    search_fields = ("user__username", "user__email", "user__first_name", "user__last_name")
    autocomplete_fields = ("user",)
    actions = ("set_unlimited", "reset_default_limit", "enable_ai", "disable_ai")

    @admin.display(description="Daily Limit")
    def effective_limit(self, obj):
        if obj.is_unlimited or obj.user.is_superuser:
            return "Unlimited"
        return f"{obj.daily_limit} (override)" if obj.daily_limit is not None else "15 (default)"

    @admin.display(description="Used Today (WIB)")
    def used_today(self, obj):
        from .ai_insights import get_user_ai_quota_status
        st = get_user_ai_quota_status(obj.user)
        return st["badge_text"]

    @admin.action(description="Set selected users to Unlimited AI quota")
    def set_unlimited(self, request, queryset):
        queryset.update(ai_enabled=True, is_unlimited=True)

    @admin.action(description="Reset selected users to global default (15 calls/day)")
    def reset_default_limit(self, request, queryset):
        queryset.update(ai_enabled=True, is_unlimited=False, daily_limit=None)

    @admin.action(description="Enable AI Insight for selected users")
    def enable_ai(self, request, queryset):
        queryset.update(ai_enabled=True)

    @admin.action(description="Disable AI Insight for selected users")
    def disable_ai(self, request, queryset):
        queryset.update(ai_enabled=False)


@admin.register(AIUsageLog)
class AIUsageLogAdmin(admin.ModelAdmin):
    list_display = ("user", "wib_date", "scope", "cached", "prompt_tokens", "output_tokens", "total_tokens", "created_at")
    list_filter = ("wib_date", "scope", "cached", "user")
    search_fields = ("user__username", "scope")
    readonly_fields = ("user", "wib_date", "scope", "cached", "prompt_tokens", "output_tokens", "total_tokens", "created_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

