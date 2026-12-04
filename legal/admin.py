from django.contrib import admin

from .models import LegalParameterSet


@admin.register(LegalParameterSet)
class LegalParameterSetAdmin(admin.ModelAdmin):
    list_display = ["name", "country", "effective_from", "active"]
    list_filter = ["country", "active"]
    search_fields = ["name"]
    ordering = ["country", "-effective_from"]
