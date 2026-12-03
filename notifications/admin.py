from django.contrib import admin

from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ["title", "user", "company", "kind", "level", "read_at", "created_at"]
    list_filter = ["kind", "level", "company"]
    search_fields = ["title", "user__username", "company__slug"]
    readonly_fields = ["dedupe_key", "created_at", "sent_email_at"]
