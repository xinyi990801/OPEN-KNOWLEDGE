from django.contrib import admin

from .models import (AnalyticsEvent, Contribution, Crop, Evidence, Feedback, GuestProfile, Intake,
                     KnowledgeBlock, Method, Protocol, Source, Trial, Version)

admin.site.site_header = "知耕资料管理"
admin.site.site_title = "知耕 OpenGrow"

admin.site.register(Crop)
admin.site.register(Method)


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ("kind", "status", "created_at", "page_url")
    list_filter = ("kind", "status")
    search_fields = ("message", "contact", "page_url")


@admin.register(GuestProfile)
class GuestProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "created_at", "last_seen_at")
    search_fields = ("user__username",)


@admin.register(AnalyticsEvent)
class AnalyticsEventAdmin(admin.ModelAdmin):
    list_display = ("kind", "path", "crop_key", "created_at")
    list_filter = ("kind",)
    date_hierarchy = "created_at"


@admin.register(Source)
class SourceAdmin(admin.ModelAdmin):
    list_display = ("title", "kind", "region", "access", "standard_status", "license")
    list_filter = ("kind", "access", "standard_status")
    search_fields = ("title", "standard_number", "url")


class AuditAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


for model in (Contribution, Evidence, Intake, Protocol, Trial, Version):
    admin.site.register(model, AuditAdmin)



@admin.register(KnowledgeBlock)
class KnowledgeBlockAdmin(admin.ModelAdmin):
    list_display = ("title", "kind", "slug", "updated")
    list_filter = ("kind",)
    search_fields = ("title", "slug")
