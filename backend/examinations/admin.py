from django.contrib import admin
from .models import ExaminationType, Examination


@admin.register(ExaminationType)
class ExaminationTypeAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "description",
    )

    search_fields = (
        "name",
    )


@admin.register(Examination)
class ExaminationAdmin(admin.ModelAdmin):
    list_display = (
        "patient",
        "examination_type",
        "examination_date",
        "result",
        "bacteriological_result",
    )

    list_filter = (
        "examination_type",
        "result",
        "bacteriological_result",
        "examination_date",
    )

    search_fields = (
        "patient__last_name",
        "patient__first_name",
        "examination_type__name",
    )

    date_hierarchy = "examination_date"