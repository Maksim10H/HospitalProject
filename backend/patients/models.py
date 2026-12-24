
from django.db import models


class Patient(models.Model):
    """
    Основные сведения о пациенте.
    """

    class Sex(models.TextChoices):
        MALE = "M", "Мужской"
        FEMALE = "F", "Женский"
        UNKNOWN = "U", "Неизвестно"

    last_name = models.CharField(
        "Фамилия",
        max_length=100
    )

    first_name = models.CharField(
        "Имя",
        max_length=100
    )

    patronymic = models.CharField(
        "Отчество",
        max_length=100,
        blank=True
    )

    birth_date = models.DateField(
        "Дата рождения",
        null=True,
        blank=True
    )

    sex = models.CharField(
        "Пол",
        max_length=1,
        choices=Sex.choices,
        default=Sex.UNKNOWN
    )

    workplace = models.CharField(
        "Место работы и должность",
        max_length=255,
        blank=True
    )
    is_archived = models.BooleanField(
        "В архиве",
        default=False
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
        verbose_name = "Пациент"
        verbose_name_plural = "Пациенты"
        ordering = ["last_name", "first_name", "patronymic"]

    def __str__(self):
        return f"{self.last_name} {self.first_name} {self.patronymic}".strip()


class PatientAddress(models.Model):
    """
    Адрес пациента с возможностью поиска по отдельным компонентам.
    """

    class AddressType(models.TextChoices):
        ACTUAL = "actual", "Фактический"
        REGISTRATION = "registration", "По месту регистрации"
        OTHER = "other", "Другой"

    patient = models.ForeignKey(
        Patient,
        on_delete=models.CASCADE,
        related_name="addresses",
        verbose_name="Пациент"
    )

    address_type = models.CharField(
        "Тип адреса",
        max_length=20,
        choices=AddressType.choices,
        default=AddressType.ACTUAL
    )

    region = models.CharField(
        "Регион",
        max_length=150,
        blank=True
    )

    district = models.CharField(
        "Район",
        max_length=150,
        blank=True
    )

    locality = models.CharField(
        "Населённый пункт",
        max_length=150,
        blank=True
    )

    street = models.CharField(
        "Улица",
        max_length=150,
        blank=True
    )

    house = models.CharField(
        "Дом",
        max_length=30,
        blank=True
    )

    building = models.CharField(
        "Корпус",
        max_length=30,
        blank=True
    )

    apartment = models.CharField(
        "Квартира",
        max_length=30,
        blank=True
    )

    full_address = models.TextField(
        "Исходная запись адреса",
        blank=True
    )

    created_at = models.DateTimeField(
        "Дата добавления",
        auto_now_add=True
    )

    class Meta:
        verbose_name = "Адрес пациента"
        verbose_name_plural = "Адреса пациентов"

    def __str__(self):
        return self.full_address or ", ".join(
            part for part in [
                self.region,
                self.district,
                self.locality,
                self.street,
                self.house,
                self.building,
                self.apartment,
            ] if part
        )
