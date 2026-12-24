from django.contrib import admin
from .models import Patient, PatientAddress

class PatientAddressInline(admin.TabularInline):
    model = PatientAddress
    extra = 1

@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = (
        "last_name",
        "first_name",
        "patronymic",
        "birth_date",
        "sex",
        "is_archived",
    )

    list_filter = (
        "sex",
        "is_archived",
    )

    search_fields = (
        "last_name",
        "first_name",
        "patronymic",
    )

    inlines = [PatientAddressInline]

@admin.register(PatientAddress)
class PatientAddressAdmin(admin.ModelAdmin):
    list_display = (
        "patient",
        "address_type",
        "locality",
        "street",
        "house",
    )

    search_fields = (
        "patient__last_name",
        "patient__first_name",
        "locality",
        "street",
        "house",
    )