from django.contrib import admin

from .models import Company, Membership


class MembershipInline(admin.TabularInline):
    model = Membership
    extra = 0
    autocomplete_fields = ["user"]


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ["name", "slug", "country", "currency", "timezone", "active"]
    list_filter = ["country", "active"]
    search_fields = ["name", "slug", "tax_id"]
    prepopulated_fields = {"slug": ("name",)}
    inlines = [MembershipInline]


@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ["user", "company", "role", "active"]
    list_filter = ["company", "role", "active"]
    search_fields = ["user__username", "company__name"]
    autocomplete_fields = ["user", "company"]
