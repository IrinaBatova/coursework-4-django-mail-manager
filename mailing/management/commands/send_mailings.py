from django.core.management.base import BaseCommand
from django.utils import timezone

from mailing.models import Mailing
from mailing.services import send_mailing


class Command(BaseCommand):
    """Консольная команда для запуска активных рассылок по расписанию или вручную из терминала."""

    help = "Запускает все рассылки, текущее время которых попадает в интервал start_time - end_time."

    def handle(self, *args, **options):
        """Находит подходящие по времени рассылки и запускает их отправку."""
        now = timezone.now()

        # Выбираем рассылки, у которых сейчас активное временное окно
        # и статус ещё не 'completed' (проверьте точное значение завершённого статуса в models.py)
        active_mailings = Mailing.objects.filter(
            start_time__lte=now,
            end_time__gte=now,
        ).exclude(status="completed")

        if not active_mailings.exists():
            self.stdout.write(self.style.WARNING("Нет активных рассылок для отправки."))
            return

        for mailing in active_mailings:
            is_success, message_text = send_mailing(mailing)

            if is_success:
                self.stdout.write(
                    self.style.SUCCESS(f"Рассылка #{mailing.pk}: {message_text}")
                )
            else:
                self.stdout.write(
                    self.style.ERROR(f"Рассылка #{mailing.pk}: {message_text}")
                )
