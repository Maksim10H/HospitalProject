from django.contrib import admin
from .models import Diagnosis, DiseaseCase


@admin.register(Diagnosis)
class DiagnosisAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "name",
    )

    search_fields = (
        "code",
        "name",
    )


@admin.register(DiseaseCase)
class DiseaseCaseAdmin(admin.ModelAdmin):
    list_display = (
        "patient",
        "diagnosis",
        "case_type",
        "status",
        "detection_date",
    )

    list_filter = (
        "case_type",
        "status",
        "detection_date",
        "decay_present",
    )

    search_fields = (
        "patient__last_name",
        "patient__first_name",
        "diagnosis__code",
        "diagnosis__name",
    )

    date_hierarchy = "detection_date"
    