from typing import TYPE_CHECKING  # Константа, которая равна True только при статическом анализе кода (в PyCharm)

from django.views.generic.edit import ModelFormMixin

# Импортируем модель Mailing исключительно для подсказок типов. Во время реального запуска сайта этот блок
# пропускается, поэтому мы гарантированно защищены от циклических импортов между файлами.
if TYPE_CHECKING:
    from mailing.models import Mailing


class MailingStatusUpdateMixin(ModelFormMixin):
    """
    Миксин для автоматического пересчёта статуса рассылки при сохранении формы.

    Используется в представлениях создания и редактирования (CreateView, UpdateView),
    чтобы сразу после записи новых дат start_time и end_time в БД актуализировать
    статус рассылки без ожидания открытия её детальной страницы.
    """

    # Аннотация типа для IDE: подсказываем редактору, что атрибут self.object, который появится
    # в CreateView/UpdateView, является экземпляром модели Mailing.
    object: "Mailing"

    def form_valid(self, form):
        # Сохраняем объект через родительский метод (он запишет данные в self.object)
        response = super().form_valid(form)
        # Пересчитываем и сохраняем актуальный статус под новые временные границы
        self.object.update_status()
        return response
