from typing import Any

from django.conf import settings
from django.core.cache import cache
from django.core.mail import send_mail

from mailing.models import Client, Mailing, MailingAttempt


def send_mailing(mailing: Mailing) -> tuple[bool, str]:
    """
        Выполняет отправку сообщений по требованию для указанной рассылки (всем её получателям).

        Актуализирует статус рассылки и проверяет, попадает ли текущее время
        в интервал между start_time и end_time. Если время не подходит,
        прерывает выполнение и возвращает статус ошибки.

        При успешной проверке отправляет письмо (mailing.message) каждому
        связанному получателю (mailing.recipients) через send_mail(), фиксируя
        результат каждой отправки в модели попытки рассылки и сохраняя все
        созданные записи в базу данных пакетом (через bulk_create).

        Args:
            mailing (Mailing): Экземпляр модели рассылки для запуска.

        Returns:
            tuple[bool, str]: Кортеж вида (успех_запуска, текстовое_сообщение).
        """

    # Обновляем статус рассылки в БД
    mailing.update_status()

    # Проверяем, разрешена ли отправка прямо сейчас
    if mailing.status != "started":
        return False, "Ошибка: текущее время не входит в интервал проведения рассылки."

    # Получаем список получателей и проверяем, что он не пустой
    recipients = mailing.recipients.all()
    if not recipients.exists():
        return False, "Ошибка: у рассылки нет получателей."

    # Подготавливаем список для пакетного сохранения (batch), чтобы не делать отдельный INSERT-запрос в БД
    # на каждого из 100 или 1000 клиентов внутри цикла. В него мы будем складывать объекты модели MailingAttempt  (
    # используя конструктор MailingAttempt(...), который не делает запись в БД сразу, в отличие от
    # MailingAttempt.objects.create(...)).
    attempts = []

    # Проверяем, привязано ли к рассылке сообщение (на случай, если оно было удалено)
    if mailing.message is None:
        return False, "Ошибка: к рассылке не привязано сообщение для отправки."

    # Цикл отправки писем (send_mail) и обработка ошибок (try ... except)
    for recipient in recipients:
        try:
            # Отправка сообщения
            send_mail(
                subject=mailing.message.email_subject, # тема письма из связанного сообщения
                message=mailing.message.email_body,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[recipient.email],
                fail_silently=False, # включаем возврат ошибки, если сообщение не ушло
            )

            # Если случится ошибка отправки сообщения, мгновенно прерывается блок try и дальше код в нем не выполняется

            # Создаем объект модели попытки (успешной) в памяти и добавляем его в список attempts
            attempts.append(
                MailingAttempt(
                    status="successfully",
                    server_response="Письмо успешно отправлено",
                    mailing=mailing,
                )
            )

        # Ловим любую сетевую/почтовую ошибку и фиксируем неудачную попытку
        except Exception as e:
            # Создаем объект модели попытки (не успешной) в памяти и добавляем его в список attempts
            attempts.append(
                MailingAttempt(
                    status="unsuccessful",
                    server_response=str(e),
                    mailing=mailing,
                )
            )

    # Пакетно сохраняем все попытки в БД и возвращаем итог
    if attempts: # если не пустой
        MailingAttempt.objects.bulk_create(attempts)

    return True, f"Рассылка завершена. Обработано писем: {len(attempts)}."

def get_home_statistics(user: Any) -> dict[str, int]:
    """
    Возвращает общую статистику и статистику попыток рассылок для главной страницы
    с низкоуровневым серверным кешированием в Redis, если CACHE_ENABLED = True (на 60 секунд).
    """

    # Формируем индивидуальный ключ кеша для каждого пользователя (или общий для гостей),
    # чтобы статистика разных пользователей не смешивалась
    cache_key: str = f"home_stats_{user.pk if user.is_authenticated else 'anon'}"

    # 1. Если кеш включён в settings.py — пробуем взять готовые цифры из Redis
    if settings.CACHE_ENABLED:
        stats: dict[str, int] | None = cache.get(cache_key)
        if stats is not None:
            return stats

    # 2. Если кеш выключен ИЛИ в Redis ещё нет записи — считаем статистику напрямую по БД
    # Гость и менеджер (с правом can_view_all_mailings) видят статистику по всему сервису,
    # обычный авторизованный пользователь — только по своим рассылкам и клиентам
    if not user.is_authenticated or user.has_perm("mailing.can_view_all_mailings"):
        mailings = Mailing.objects.all()
        clients = Client.objects.all()
        attempts = MailingAttempt.objects.all()
    else:
        mailings = Mailing.objects.filter(owner=user)
        clients = Client.objects.filter(owner=user)
        attempts = MailingAttempt.objects.filter(mailing__owner=user)

    stats = {
        "total_mailings": mailings.count(),
        "active_mailings": mailings.filter(status="started").count(),
        "unique_clients": clients.values("email").distinct().count(),
        "successful_attempts": attempts.filter(status="successfully").count(),
        "failed_attempts": attempts.filter(status="unsuccessful").count(),
        "total_attempts": attempts.count(),
    }

    # 3. Сохраняем результат в Redis на 60 секунд только если кеш включён
    if settings.CACHE_ENABLED:
        cache.set(cache_key, stats, 60)

    return stats
