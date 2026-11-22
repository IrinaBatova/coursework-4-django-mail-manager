from django.db import models
from django.utils import timezone


class Client(models.Model):
    """
    Модель Клиент (клиент сервиса - получатель рассылки).
    """
    # Стандартный менеджер записей, делает запросы к БД, создается автоматически, здесь прописан явно для линтеров
    objects = models.Manager()

    # Объявление полей модели (колонок таблицы 'Client' в БД)
    email = models.EmailField(
        unique=True,
        verbose_name="Контактный email"
    )
    full_name = models.CharField(
        max_length=150,
        verbose_name="ФИО клиента"
    )
    comment = models.TextField(
        blank=True,
        null=True,
        verbose_name="Комментарий"
    )

    def __str__(self) -> str:
        return f"{self.full_name}, {self.email}"

    class Meta:
        verbose_name = "Клиент"
        verbose_name_plural = "Клиенты"


class Message(models.Model):
    """
    Модель Сообщение.
    """
    # Стандартный менеджер записей, делает запросы к БД, создается автоматически, здесь прописан явно для линтеров
    objects = models.Manager()

    email_subject = models.CharField(
        max_length=250,
        verbose_name="Тема письма"
    )
    email_body = models.TextField(
        verbose_name="Тело письма"
    )

    def __str__(self) -> str:
        return f"{self.email_subject}"

    class Meta:
        verbose_name = "Сообщение"
        verbose_name_plural = "Сообщения"


class Mailing(models.Model):
    """
    Модель Рассылка.
    """
    # Стандартный менеджер записей, делает запросы к БД, создается автоматически, здесь прописан явно для линтеров
    objects = models.Manager()

    STATUS_CHOICES = [
        ("created", "Создана"),
        ("started", "Запущена"),
        ("completed", "Завершена"),
    ]

    PERIOD_CHOICES = [
        ("daily", "Раз в день"),
        ("weekly", "Раз в неделю"),
        ("monthly", "Раз в месяц"),
    ]

    start_time = models.DateTimeField(
        verbose_name="Дата и время начала отправки",
        unique=True
    )
    end_time = models.DateTimeField(
        verbose_name="Дата и время окончания отправки",
        unique=True
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="created",
        verbose_name="Статус"
    )
    periodicity = models.CharField(
        max_length=20,
        choices=PERIOD_CHOICES,
        default="daily",
        verbose_name="Периодичность"
    )

    # Связь ForeignKey — Один ко многим (One-to-Many), всегда добавляется в «дочернюю» модель (ту, которой много).
    message = models.ForeignKey(
        Message,
        on_delete=models.SET_NULL,
        verbose_name="Сообщение",
        blank=True,
        null=True,
        related_name="mailings" # переименовываем техническое имя связи
    )

    # Связь ManyToManyField — Многие ко многим (Many-to-Many), добавляется в любую из двух моделей (обычно в ту,
    # которую логичнее редактировать в админке). Django создаст скрытую третью таблицу в БД для хранения этих связей.
    recipients = models.ManyToManyField(
        Client,
        verbose_name="Получатели",
        blank=True,
        related_name="mailings"
    )

    def __str__(self):
        return f"Рассылка {self.pk} (с {self.start_time})"

    def update_status(self):
        # Получаем текущие дату и время (объект datetime) с учётом настроек часового пояса из settings.py
        now = timezone.now()

        # Логика сравнения времени
        if now < self.start_time:
            new_status = "created"
        elif self.start_time <= now <= self.end_time:
            new_status = "started"
        else:
            new_status = "completed"

        # Если статус изменился, сохраняем его в базу
        if self.status != new_status:
            self.status = new_status
            self.save(update_fields=["status"])

    class Meta:
        verbose_name = "Рассылка"
        verbose_name_plural = "Рассылки"

class MailingAttempt(models.Model):
    """ Модель Попытка рассылки."""

    STATUS_MAILING = [
        ("successfully", "Успешно"),
        ("unsuccessful", "Не успешно"),
    ]

    attempt_time = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Дата и время рассылки"
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_MAILING,
        default="successfully",
        verbose_name="Статус",
    )

    server_response = models.TextField(
        verbose_name="Ответ почтового сервера",
        blank=True,
        null=True,
    )

    mailing = models.ForeignKey(
        Mailing,
        on_delete=models.CASCADE,
        verbose_name="Рассылка",
        related_name="mailing_attempts" # переименовываем техническое имя связи
    )

    def __str__(self):
        return f"Попытка рассылки {self.pk} ({self.get_status_display()})"

    class Meta:
        verbose_name = "Попытка рассылки"
        verbose_name_plural = "Попытки рассылки"
