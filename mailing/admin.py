from django.contrib import admin

from mailing.models import Client, Mailing, MailingAttempt, Message


# Декоратор @admin.register(Client) регистрирует модель Client в стандартной админ-панели Django
# и связывает её с настройками отображения, описанными в классе ClientAdmin ниже.
@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    """Настройки отображения модели получателя рассылки (Client) в админ-панели."""

    # Поля модели, которые будут выводиться в виде столбцов в общем списке клиентов
    list_display = ("id", "email", "full_name")

    # Поля, по которым будет работать строка поиска в верхней части списка клиентов
    search_fields = ("email", "full_name")


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    """Настройки отображения модели шаблона письма (Message) в админ-панели."""

    # Отображаем ID и тему письма в списке сообщений
    list_display = ("id", "email_subject")

    # Поиск по теме и основному тексту письма
    search_fields = ("email_subject", "email_body")


@admin.register(Mailing)
class MailingAdmin(admin.ModelAdmin):
    """Настройки отображения модели рассылки (Mailing) в админ-панели."""

    # Выводим ID, временные границы запуска/окончания, текущий статус и привязанное сообщение
    list_display = ("id", "start_time", "end_time", "status", "message")

    # Добавляем боковую панель фильтрации справа для быстрой выборки рассылок по статусу
    list_filter = ("status",)


@admin.register(MailingAttempt)
class MailingAttemptAdmin(admin.ModelAdmin):
    """Настройки отображения модели попытки отправки (MailingAttempt) в админ-панели."""

    # Выводим время попытки, её результат, связанную рассылку и ответ почтового сервера
    list_display = ("id", "attempt_time", "status", "mailing", "server_response")

    # Фильтрация попыток по результату ('Успешно' / 'Не успешно')
    list_filter = ("status",)
