from django.db import models
from datetime import datetime
from django.utils import timezone
from django.conf import settings


class Client(models.Model):
    """
    Модель Клиент (клиент сервиса - получатель рассылки).

    Хранит контактные данные и дополнительную информацию о клиенте,
    которому отправляются сообщения в рамках рассылок.

    Attributes:
        email (EmailField): Уникальный адрес электронной почты получателя.
        full_name (CharField): Фамилия, имя и отчество клиента.
        comment (TextField): Дополнительный комментарий о клиенте.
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
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        verbose_name="Владелец",
        null=True,
        blank=True,
    )

    def __str__(self) -> str:
        """Возвращает строковое представление класса Client (Клиент)."""
        return f"{self.full_name}, {self.email}"

    class Meta:
        verbose_name = "Клиент"
        verbose_name_plural = "Клиенты"


class Message(models.Model):
    """
    Модель сообщения (шаблона письма) для рассылки.

    Хранит заголовок и основной текст электронного письма,
    которые используются при отправке сообщений получателям.

    Attributes:
        email_subject (CharField): Тема отправляемого письма
        email_body (TextField): Основной текст (тело) письма.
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
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        verbose_name="Владелец",
        null=True,
        blank=True,
    )

    def __str__(self) -> str:
        """Возвращает строковое представление класса Message (Сообщенипе)."""
        return f"{self.email_subject}"

    class Meta:
        verbose_name = "Сообщение"
        verbose_name_plural = "Сообщения"


class Mailing(models.Model):
    """
    Модель рассылки сообщений для группы получателей.

    Хранит параметры запуска (временной интервал и текущий статус),
    связь с шаблоном письма и список клиентов, которым адресована рассылка.

    Attributes:
        start_time (DateTimeField): Дата и время начала отправки (обязательно).
        end_time (DateTimeField): Дата и время окончания отправки (обязательно).
        status (CharField): Текущий статус ('Создана', 'Запущена', 'Завершена').
        message (ForeignKey): Внешний ключ на отправляемое сообщение (Message).
        recipients (ManyToManyField): Связь «многие ко многим» с получателями (Client).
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
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        verbose_name="Владелец",
        null=True,
        blank=True,
    )

    def __str__(self) -> str:
        """Возвращает строковое представление класса Mailing (Рассылка)."""
        return f"Рассылка {self.pk} (с {self.start_time})"

    def update_status(self) -> None:
        """
            Динамически вычисляет и обновляет статус рассылки на основе текущего времени.

            Сравнивает timezone.now() с полями start_time и end_time:
            - 'Создана' (created), если текущее время раньше start_time;
            - 'Запущена' (started), если текущее время между start_time и end_time;
            - 'Завершена' (completed), если текущее время позже end_time.

            Если вычисленный статус отличается от текущего значения в базе данных,
            сохраняет обновлённый статус в БД.
            """

        # Защита от перезаписи рассылок, остановленных менеджером
        if self.status == "completed":
            return

        # Получаем текущие дату и время (объект datetime) с учётом настроек часового пояса из settings.py
        now: datetime = timezone.now()

        # Логика сравнения времени
        new_status: str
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

        # Кастомные права доступа
        permissions = [
            ("can_view_all_mailings", "Может просматривать все рассылки"),
            ("can_disable_mailing", "Может отключать рассылки"),
        ]


class MailingAttempt(models.Model):
    """
    Модель попытки отправки сообщения в рамках рассылки.

    Фиксирует результат каждой отдельной отправки письма получателю.
    Используется для отслеживания эффективности рассылок, формирования
    статистики и диагностики ошибок доставки.

    Attributes:
        attempt_time (DateTimeField): Дата и время совершения попытки.
        status (CharField): Статус попытки ('Успешно' или 'Не успешно').
        server_response (TextField): Ответ почтового сервера или текст ошибки.
        mailing (ForeignKey): Внешний ключ на связанную рассылку (Mailing).
    """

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
        """Возвращает строковое представление класса MailingAttempt (Попытка рассылки)."""
        return f"Попытка рассылки {self.pk} ({self.get_status_display()})"

    class Meta:
        verbose_name = "Попытка рассылки"
        verbose_name_plural = "Попытки рассылки"
