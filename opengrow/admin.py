from django.contrib import admin

from .models import (Contribution, Crop, Evidence, Intake, KnowledgeBlock, Method, Protocol, Source,
                     Trial, Version)

admin.site.site_header = "知耕资料管理"
admin.site.site_title = "知耕 OpenGrow"

admin.site.register(Crop)
admin.site.register(Method)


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
