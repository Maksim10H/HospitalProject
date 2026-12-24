
from django.db import models


class Diagnosis(models.Model):
    """
    Справочник диагнозов.
    """

    code = models.CharField(
        "Код МКБ-10",
        max_length=10,
        unique=True
    )

    name = models.CharField(
        "Название диагноза",
        max_length=255
    )

    description = models.TextField(
        "Описание",
        blank=True
    )

    class Meta:
        verbose_name = "Диагноз"
        verbose_name_plural = "Диагнозы"
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} — {self.name}"


class DiseaseCase(models.Model):
    """
    Конкретный случай заболевания у пациента.
    """

    class CaseType(models.TextChoices):
        NEW = "new", "Впервые выявленный"
        RELAPSE = "relapse", "Рецидив"
        OTHER = "other", "Другой"
        UNKNOWN = "unknown", "Неизвестно"

    class Status(models.TextChoices):
        ACTIVE = "active", "Активный"
        CLOSED = "closed", "Завершён"
        UNKNOWN = "unknown", "Неизвестно"

    patient = models.ForeignKey(
        "patients.Patient",
        on_delete=models.PROTECT,
        related_name="disease_cases",
        verbose_name="Пациент"
    )

    is_archived = models.BooleanField(
        default=False,
        verbose_name="В архиве"
    )

    diagnosis = models.ForeignKey(
        Diagnosis,
        on_delete=models.PROTECT,
        related_name="disease_cases",
        verbose_name="Диагноз",
        null=True,
        blank=True
    )

    case_type = models.CharField(
        "Тип случая",
        max_length=20,
        choices=CaseType.choices,
        default=CaseType.UNKNOWN
    )

    status = models.CharField(
        "Статус случая",
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE
    )

    detection_date = models.DateField(
        "Дата выявления",
        null=True,
        blank=True
    )

    confirmation_date = models.DateField(
        "Дата подтверждения диагноза",
        null=True,
        blank=True
    )

    registration_date = models.DateField(
        "Дата постановки на учёт",
        null=True,
        blank=True
    )

    detection_place = models.CharField(
        "Место выявления",
        max_length=255,
        blank=True
    )

    detection_method = models.CharField(
        "Метод выявления",
        max_length=255,
        blank=True
    )

    disease_localization = models.CharField(
        "Локализация заболевания",
        max_length=255,
        blank=True
    )

    decay_present = models.CharField(
        "Наличие распада",
        max_length=20,
        choices=[
            ("yes", "Есть"),
            ("no", "Нет"),
            ("unknown", "Неизвестно"),
            ("not_examined", "Не исследовалось"),
        ],
        default="unknown"
    )

    notes = models.TextField(
        "Примечания",
        blank=True
    )

    created_at = models.DateTimeField(
        "Дата создания записи",
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        "Дата изменения записи",
        auto_now=True
    )

    class Meta:
        verbose_name = "Случай заболевания"
        verbose_name_plural = "Случаи заболевания"
        ordering = ["-detection_date"]

    def __str__(self):
        return f"Случай заболевания №{self.pk}"
