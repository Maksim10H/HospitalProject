
from django.conf import settings
from django.db import models


class AuditLog(models.Model):
    """
    Журнал действий пользователей приложения.
    """

    class Action(models.TextChoices):
        CREATE = "create", "Создание"
        UPDATE = "update", "Изменение"
        DELETE = "delete", "Удаление"
        LOGIN = "login", "Вход в систему"
        LOGOUT = "logout", "Выход из системы"
        EXPORT = "export", "Экспорт данных"
        IMPORT = "import", "Импорт данных"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
        verbose_name="Пользователь"
    )

    action = models.CharField(
        "Действие",
        max_length=20,
        choices=Action.choices
    )

    entity = models.CharField(
        "Тип объекта",
        max_length=100
    )

    object_id = models.CharField(
        "Идентификатор объекта",
        max_length=100,
        blank=True
    )

    description = models.TextField(
        "Описание действия",
        blank=True
    )

    changes = models.JSONField(
        "Изменённые данные",
        default=dict,
        blank=True
    )

    created_at = models.DateTimeField(
        "Дата и время действия",
        auto_now_add=True
    )

    class Meta:
        verbose_name = "Запись журнала действий"
        verbose_name_plural = "Журнал действий"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_action_display()} — {self.entity}"
