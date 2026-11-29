from django.conf import settings
from django.core.mail import send_mail

from mailing.models import MailingAttempt


def send_mailing(mailing):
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

