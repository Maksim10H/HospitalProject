
from django.db import models


class ExaminationType(models.Model):
    """
    Справочник видов обследований.
    """

    name = models.CharField(
        "Название обследования",
        max_length=150,
        unique=True
    )

    description = models.TextField(
        "Описание",
        blank=True
    )

    class Meta:
        verbose_name = "Вид обследования"
        verbose_name_plural = "Виды обследований"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Examination(models.Model):
    """
    Результат конкретного обследования пациента.
    """

    class Result(models.TextChoices):
        POSITIVE = "positive", "Положительный"
        NEGATIVE = "negative", "Отрицательный"
        UNKNOWN = "unknown", "Неизвестно"
        NOT_EXAMINED = "not_examined", "Не исследовалось"
        NOT_APPLICABLE = "not_applicable", "Не применимо"

    patient = models.ForeignKey(
        "patients.Patient",
        on_delete=models.PROTECT,
        related_name="examinations",
        verbose_name="Пациент"
    )

    disease_case = models.ForeignKey(
        "diseases.DiseaseCase",
        on_delete=models.SET_NULL,
        related_name="examinations",
        verbose_name="Случай заболевания",
        null=True,
        blank=True
    )

    examination_type = models.ForeignKey(
        ExaminationType,
        on_delete=models.PROTECT,
        related_name="examinations",
        verbose_name="Вид обследования"
    )

    examination_date = models.DateField(
        "Дата обследования",
        null=True,
        blank=True
    )

    method = models.CharField(
        "Метод исследования",
        max_length=255,
        blank=True
    )

    is_archived = models.BooleanField(
        default=False,
        verbose_name="В архиве"
    )

    result = models.CharField(
        "Результат",
        max_length=20,
        choices=Result.choices,
        default=Result.UNKNOWN
    )

    result_details = models.TextField(
        "Подробности результата",
        blank=True
    )

    bacteriological_result = models.CharField(
        "Результат бактериологического исследования",
        max_length=20,
        choices=Result.choices,
        default=Result.UNKNOWN
    )

    drug_sensitivity = models.TextField(
        "Лекарственная чувствительность",
        blank=True
    )

    notes = models.TextField(
        "Примечания",
        blank=True
    )

    created_at = models.DateTimeField(
        "Дата создания записи",
        auto_now_add=True
    )

    class Meta:
        verbose_name = "Обследование"
        verbose_name_plural = "Обследования"
        ordering = ["-examination_date"]

    def __str__(self):
        return f"{self.examination_type} — {self.patient}"
