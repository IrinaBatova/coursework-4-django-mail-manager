from typing import TYPE_CHECKING, Any  # TYPE_CHECKING константа, которая равна True только при статическом анализе
# кода (в PyCharm)

from django.contrib.auth.mixins import UserPassesTestMixin
from django.contrib.auth.models import AnonymousUser
from django.db.models import QuerySet
from django.views.generic.list import MultipleObjectMixin
from django.views.generic.detail import SingleObjectMixin
from django.views.generic.edit import ModelFormMixin

# Импортируем модель Mailing исключительно для подсказок типов. Во время реального запуска сайта этот блок
# пропускается, поэтому мы гарантированно защищены от циклических импортов между файлами.
if TYPE_CHECKING:
    from django.http import HttpRequest
    from users.models import User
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
    object: "Mailing | None"

    def form_valid(self, form):
        # Сохраняем объект через родительский метод (он запишет данные в self.object)
        response = super().form_valid(form)
        # Пересчитываем и сохраняем актуальный статус под новые временные границы
        self.object.update_status()
        return response

class OwnerRequiredMixin(UserPassesTestMixin, SingleObjectMixin):
    """
    Миксин для защиты объектов от изменения или удаления чужими пользователями.
    Наследуется от UserPassesTestMixin — встроенного класса Django для проверки произвольных условий,
    и SingleObjectMixin — чтобы PyCharm знал о наличии метода self.get_object().
    """

    request: "HttpRequest"

    def test_func(self) -> bool:
        """
        Метод вызывается автоматически перед обработкой запроса (GET или POST).
        Если вернёт True — доступ разрешён; если False — Django вернёт ошибку 403 Forbidden.
        """
        # Получаем текущий объект (Client, Message или Mailing) по pk из URL
        obj: Any = self.get_object()
        # Разрешаем доступ только тому, кто является владельцем этого объекта
        return obj.owner == self.request.user

class OwnerOrPermissionQuerysetMixin(MultipleObjectMixin):
    """
    Миксин для фильтрации QuerySet по владельцу или праву доступа:
    - если у пользователя есть право, указанное в view_permission, возвращаются все объекты;
    - иначе возвращаются только объекты, принадлежащие текущему пользователю (owner=user).
    """

    request: "HttpRequest"
    view_permission: str | None = None
    # По умолчанию считаем, что поле владельца в модели называется 'owner'
    owner_field: str = "owner"

    def get_queryset(self) -> QuerySet[Any]:
        # Получаем базовый queryset (сохраняет model = ... и ordering = ...)
        queryset: QuerySet[Any] = super().get_queryset()
        user: User | AnonymousUser = self.request.user

        # Если право задано и оно есть у пользователя (например, у менеджера), отдаём все записи
        if self.view_permission and user.has_perm(self.view_permission):
            return queryset

        # Иначе оставляем только записи текущего пользователя
        # return queryset.filter(owner=user)
        # Формируем словарь для фильтрации динамически: {"owner": user} или {"mailing__owner": user}
        # Двойная звёздочка (**) распаковывает словарь в именованный аргумент для .filter()
        return queryset.filter(**{self.owner_field: user})
