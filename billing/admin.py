from django.contrib import admin

from .models import Plan, PlanPrice, Subscription, SubscriptionEvent


class PlanPriceInline(admin.TabularInline):
    model = PlanPrice
    extra = 0


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = ["name", "code", "country", "max_projects", "max_payrolls_per_month", "active"]
    list_filter = ["country", "active"]
    search_fields = ["code", "name"]
    prepopulated_fields = {"code": ("name",)}
    inlines = [PlanPriceInline]


class SubscriptionEventInline(admin.TabularInline):
    model = SubscriptionEvent
    extra = 0
    readonly_fields = ["action", "detail", "user", "created_at"]
    can_delete = False


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ["company", "plan", "status", "start_date", "end_date", "grace_days"]
    list_filter = ["status", "plan"]
    search_fields = ["company__name", "company__slug"]
    autocomplete_fields = ["company", "plan"]
    inlines = [SubscriptionEventInline]
