from typing import Any

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.db.models import QuerySet
from django.forms import ModelForm
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    TemplateView,
    UpdateView,
)

from mailing.forms import ClientForm, MailingForm, MessageForm
from mailing.mixins import (
    MailingStatusUpdateMixin,
    OwnerOrPermissionQuerysetMixin,
    OwnerRequiredMixin,
)
from mailing.models import Client, Mailing, MailingAttempt, Message
from mailing.services import get_home_statistics, send_mailing


# ==============================================================================
# КОНТРОЛЛЕР ГЛАВНОЙ СТРАНИЦЫ СО СТАТИСТИКОЙ
# ==============================================================================
class HomeView(TemplateView):
    """
    Контроллер главной страницы со статистикой по сервису рассылок.
    TemplateView — базовый класс для страниц, которые не привязаны к одной конкретной
    модели, а просто отображают HTML-шаблон с набором произвольных данных.

    Доступен всем (включая неавторизованных пользователей), но показывает статистику в зависимости от роли:
    - неавторизованному: общую статистику;
    - обычному пользователю: статистику только по его рассылкам и клиентам;
    - менеджеру с правами просмотра: общую статистику по всему сервису.
    """

    # Обязательный атрибут для TemplateView: путь к HTML-шаблону главной страницы внутри папки templates
    template_name: str = "mailing/home.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        """
        Метод для передачи дополнительных переменных в HTML-шаблон.
        Всё, что мы положим в словарь context, станет доступно в шаблоне через {{ имя_ключа }}.
        """
        # Получаем стандартный словарь контекста от родительского класса
        context: dict[str, Any] = super().get_context_data(**kwargs)

        # Получаем из services.py (get_home_statistics) закешированную статистику (общую и по попыткам отправки)
        stats: dict[str, int] = get_home_statistics(self.request.user)

        # Добавляем полученную статистику в стандартный словарь контекста от родительского класса
        context.update(stats)

        # Возвращаем наполненный словарь обратно в Django
        return context


        # """
        # Доступен всем (включая неавторизованных пользователей), но показывает статистику в зависимости от роли:
        #     - неавторизованному: нули;
        #     - обычному пользователю: статистику только по его рассылкам и клиентам;
        #     - менеджеру с правами просмотра: общую статистику по всему сервису.
        # """
        #
        # Достаём пользователя из запроса, он может быть либо нашей моделью User, либо гостем AnonymousUser
        # user: User | AnonymousUser = self.request.user
        #
        # # Если пользователь не авторизован (AnonymousUser), отдаём нули, чтобы без ошибки при
        # фильтрации по owner=user
        # if not user.is_authenticated:
        #     context["total_mailings"] = 0
        #     context["active_mailings"] = 0
        #     context["unique_clients"] = 0
        #     return context
        #
        # # Заранее объявляем типы выборок, которые наполним в блоках if / else
        # mailings: QuerySet[Mailing]
        # clients: QuerySet[Client]
        #
        # # Проверяем, есть ли у пользователя право менеджера на просмотр всех рассылок
        # if user.has_perm("mailing.can_view_all_mailings"):
        #     # Менеджер видит статистику по всем рассылкам в системе
        #     mailings = Mailing.objects.all()
        # else:
        #     # Обычный пользователь видит статистику только по своим рассылкам
        #     mailings = Mailing.objects.filter(owner=user)
        #
        # # Аналогично проверяем право на просмотр всех клиентов
        # if user.has_perm("mailing.view_client"):
        #     clients = Client.objects.all()
        # else:
        #     clients = Client.objects.filter(owner=user)
        #
        # # Считаем статистику и записываем в контекст шаблона
        # context["total_mailings"] = mailings.count() # общее количество доступных пользователю рассылок
        # context["active_mailings"] = mailings.filter(status="started").count() # кол-во запущенных доступных рассылок
        # # Считаем уникальных клиентов среди доступных пользователю записей по полю email:
        # # .values("email") — берём только столбец email
        # # .distinct() — убираем повторяющиеся адреса
        # # .count() — считаем итоговое число уникальных записей
        # context["unique_clients"] = clients.values("email").distinct().count()
        #
        # # Возвращаем наполненный словарь обратно в Django
        # return context


# ==============================================================================
# КОНТРОЛЛЕРЫ ДЛЯ МОДЕЛИ CLIENT (CRUD-операции)
# ==============================================================================

class ClientListView(LoginRequiredMixin, OwnerOrPermissionQuerysetMixin, ListView):
    """
    Контроллер отображает список доступных получателей рассылок (клиентов).
    LoginRequiredMixin перенаправит неавторизованного пользователя на страницу входа.
    OwnerOrPermissionQuerysetMixin если у пользователя есть право, указанное в view_permission, возвращаются все
    объекты; - иначе возвращаются только объекты, принадлежащие текущему пользователю (owner=user).
    Read (Список): отображает страницу со списком доступных объектов модели Client.
    """

    # Указываем модель, из которой Django достанет все записи (Client.objects.all())
    model = Client
    # По умолчанию ищет шаблон: templates/mailing/client_list.html
    # Внутри шаблона список клиентов доступен под двумя именами: object_list или client_list
    # Django автоматически кладёт в context базового класса ListView один и тот же список данных под двумя именами —
    # универсальным (object_list) и именным (client_list) — для удобства разработчика (используем object_list)

    # Явно указываем имя шаблона (хотя это путь по умолчанию, но явное лучше неявного)
    template_name: str = "mailing/client_list.html"

    # Переопределяем атрибут миксина OwnerOrPermissionQuerysetMixin и сообщаем ему, какое именно право доступа в
    # Django разрешает пользователю видеть все записи, а не только свои
    view_permission: str = "mailing.view_client" # mailing — имя приложения, view_client — подкапотное название права
    # на просмотр модели Client (Django создаёт его автоматически при миграциях)


class ClientDetailView(LoginRequiredMixin, OwnerOrPermissionQuerysetMixin, DetailView):
    """
    Контроллер отображает карточку с подробной информацией об одном конкретном клиенте.
    LoginRequiredMixin перенаправит неавторизованного пользователя на страницу входа.
    OwnerOrPermissionQuerysetMixin если у пользователя есть право, указанное в view_permission, возвращает подробную
    информацию об одном конкретном клиенте; - иначе возвращает информацию только если объект, принадлежит текущему
    пользователю (owner=user).
    Read (Детальный просмотр): отображает карточку одного конкретного клиента по его ID (pk).
    """

    # Django сам возьмёт <int:pk> из URL-адреса, найдёт клиента в БД по этому ID и передаст его
    # в шаблон под именем object (или client)
    model = Client
    # По умолчанию ищет шаблон: templates/mailing/client_detail.html
    # Внутри шаблона конкретный клиент будет доступен под именами: object или client
    # Django автоматически кладёт в context базового класса DetailView одну и ту же информацию об объекте модели под
    # двумя именами — универсальным (object) и именным (client) — для удобства разработчика (используем object)

    # Явно указываем имя шаблона (хотя это путь по умолчанию, но явное лучше неявного)
    template_name: str = "mailing/client_detail.html"

    # Переопределяем атрибут миксина OwnerOrPermissionQuerysetMixin и сообщаем ему, какое именно право доступа в
    # Django разрешает пользователю видеть любого клиента, а не только своего
    view_permission: str = "mailing.view_client"  # mailing — имя приложения, view_client — подкапотное название
    # права на просмотр модели Client (Django создаёт его автоматически при миграциях)


class ClientCreateView(LoginRequiredMixin, CreateView):
    """
    Контроллер отображает форму создания нового клиента, автоматически привязывает его к владельцу
    и сохраняет его в базу при отправке.
    Create (Создание): отображает пустую форму (GET) и сохраняет нового клиента в БД (POST).
    """

    model = Client
    # Подключаем класс формы с Bootstrap-стилями из forms.py
    form_class = ClientForm
    # Явно указываем имя шаблона (хотя это путь по умолчанию, но явное лучше неявного)
    template_name: str = "mailing/client_form.html"
    # Адрес перенаправления после успешного сохранения формы. Используем именно reverse_lazy (а не reverse), потому что
    # на момент загрузки файла views.py маршруты из urls.py ещё не инициализированы в памяти Django.
    success_url = reverse_lazy("mailing:client_list")

    def form_valid(self, form: "ModelForm[Any]") -> HttpResponse:
        """
        Метод привязывает создаваемого клиента к текущему пользователю, вызывается после успешной валидации формы, но
        ДО сохранения объекта в базу данных. Здесь мы подставляем текущего авторизованного пользователя в поле owner.
        """

        # form.instance — это ещё не сохранённый в БД объект модели Client
        form.instance.owner = self.request.user
        # Вызываем родительский form_valid, который сохранит объект в БД и сделает редирект на success_url
        return super().form_valid(form)


class ClientUpdateView(LoginRequiredMixin, OwnerRequiredMixin, UpdateView):
    """
    Контроллер отображает заполненную форму для редактирования существующего клиента.
    Update (Редактирование): загружает данные клиента по его ID (pk) в форму и обновляет запись в БД.
    Порядок наследования важен: сначала проверяем вход (LoginRequiredMixin), затем владельца (OwnerRequiredMixin).
    """

    model = Client
    # Подключаем класс формы с Bootstrap-стилями из forms.py
    form_class = ClientForm
    # По умолчанию использует тот же самый шаблон, что и CreateView: templates/mailing/client_form.html, но указываем
    # явно, так как явное лучше неявного. Внутри шаблона отличаем создание от редактирования проверкой: {% if object %}
    template_name: str = "mailing/client_form.html"
    # Адрес перенаправления после успешного сохранения формы.
    success_url = reverse_lazy("mailing:client_list")



class ClientDeleteView(LoginRequiredMixin, OwnerRequiredMixin, DeleteView):
    """
    Контроллер отображает страницу подтверждения удаления и удаляет клиента (только владелец) при POST-запросе.
    Delete (Удаление): при GET-запросе показывает страницу подтверждения удаления,
    а при POST-запросе (нажатии кнопки «Подтвердить») удаляет запись из БД.
    """

    model = Client
    template_name: str = "mailing/client_confirm_delete.html"
    success_url = reverse_lazy("mailing:client_list")
    # По умолчанию ищет шаблон: templates/mailing/client_confirm_delete.html

# ==============================================================================
# КОНТРОЛЛЕРЫ ДЛЯ МОДЕЛИ MESSAGE (CRUD-операции)
# ==============================================================================
class MessageListView(LoginRequiredMixin, OwnerOrPermissionQuerysetMixin, ListView):
    """
    Контроллер отображает список всех шаблонов сообщений для рассылок.
    Read (Список): отображает страницу со списком всех объектов модели Message.
    """

    # Указываем модель, из которой Django достанет все записи (Message.objects.all())
    model = Message
    # По умолчанию ищет шаблон: templates/mailing/message_list.html, но указываем явно, так как явное лучше неявного.
    # Внутри шаблона список доступен под именами object_list или message_list (используем object_list)
    template_name: str = "mailing/message_list.html"
    view_permission: str = "mailing.view_message"


class MessageDetailView(LoginRequiredMixin, OwnerOrPermissionQuerysetMixin, DetailView):
    """
    Контроллер отображает карточку с подробной информацией об одном конкретном сообщении.
    Read (Детальный просмотр): отображает тему и полный текст письма по его ID (pk).
    """

    # Django сам возьмёт <int:pk> из URL, найдёт сообщение в БД и передаст в шаблон как object (или message)
    model = Message
    # По умолчанию ищет шаблон: templates/mailing/message_detail.html, но указываем явно, так как явное лучше неявного.
    template_name: str = "mailing/message_detail.html"
    view_permission: str = "mailing.view_message"


class MessageCreateView(LoginRequiredMixin, CreateView):
    """
    Контроллер отображает форму создания нового сообщения и сохраняет его в БД.
    Create (Создание): отображает пустую форму (GET) и сохраняет новое письмо (POST).
    """

    model = Message
    # Подключаем класс формы с Bootstrap-стилями из forms.py
    form_class = MessageForm
    # По умолчанию ищет шаблон: templates/mailing/message_form.html
    template_name: str = "mailing/message_form.html"
    # Перенаправляем на список сообщений после успешного создания
    success_url = reverse_lazy("mailing:message_list")

    def form_valid(self, form: "ModelForm[Any]") -> HttpResponse:
        form.instance.owner = self.request.user
        return super().form_valid(form)


class MessageUpdateView(LoginRequiredMixin, OwnerRequiredMixin, UpdateView):
    """
    Контроллер отображает заполненную форму для редактирования существующего сообщения (только владельцем).
    Update (Редактирование): загружает тему и текст письма по ID (pk) и обновляет запись в БД.
    """

    model = Message
    form_class = MessageForm
    # Использует тот же шаблон, что и CreateView: templates/mailing/message_form.html
    template_name: str = "mailing/message_form.html"
    success_url = reverse_lazy("mailing:message_list")


class MessageDeleteView(LoginRequiredMixin, OwnerRequiredMixin, DeleteView):
    """
    Контроллер отображает страницу подтверждения удаления и удаляет сообщение при POST-запросе.
    Delete (Удаление): при GET показывает страницу подтверждения, при POST удаляет запись из БД.
    """

    model = Message

    # По умолчанию ищет шаблон: templates/mailing/message_confirm_delete.html

    success_url = reverse_lazy("mailing:message_list")


# ==============================================================================
# КОНТРОЛЛЕРЫ ДЛЯ МОДЕЛИ MAILING (CRUD-операции)
# ==============================================================================
class MailingListView(LoginRequiredMixin, OwnerOrPermissionQuerysetMixin, ListView):
    """
    Контроллер отображает список всех созданных рассылок и их текущие статусы.
    Read (Список): отображает страницу со списком всех объектов модели Mailing.
    """

    model = Mailing
    # По умолчанию ищет шаблон: templates/mailing/mailing_list.html
    # В шаблоне список рассылок доступен через универсальную переменную object_list (или mailing_list)
    template_name: str = "mailing/mailing_list.html"
    view_permission: str = "mailing.can_view_all_mailings"

    def get_queryset(self) -> QuerySet[Mailing]:
        """
        Возвращает список рассылок, предварительно актуализируя статус каждой из них.

        Переопределяет стандартный метод ListView, чтобы при каждом открытии
        или обновлении страницы со списком рассылок их статусы соответствовали
        текущему времени (start_time <= now <= end_time), даже если пользователь
        не заходил на детальную страницу конкретной рассылки.

        Returns:
            QuerySet[Mailing]: Набор объектов рассылок с обновлёнными статусами.
        """
        # Получаем отфильтрованный миксином набор рассылок из БД,
        # вызвав родительский метод get_queryset() класса ListView.
        queryset: QuerySet[Mailing] = super().get_queryset()

        # Актуализируем статус каждой рассылки по текущему времени
        mailing: Mailing
        for mailing in queryset:# Проходим по каждой рассылке из полученного списка.
            # Вызываем метод модели update_status(), который сверяет текущее время границами start_time и end_time и
            # при необходимости перезаписывает статус рассылки в базе данных.
            mailing.update_status()

        # Возвращаем обновлённый QuerySet для дальнейшей передачи в HTML-шаблон.
        return queryset


class MailingDetailView(LoginRequiredMixin, OwnerOrPermissionQuerysetMixin, DetailView):
    """
    Контроллер отображает карточку с подробной информацией о конкретной рассылке.
    Read (Детальный просмотр): показывает даты старта/окончания, статус, выбранное сообщение и список получателей.
    """

    model: type[Mailing] = Mailing
    # По умолчанию ищет шаблон: templates/mailing/mailing_detail.html
    template_name: str = "mailing/mailing_detail.html"
    view_permission: str = "mailing.can_view_all_mailings"

    # Переопределяем метод, чтобы вклиниться в стандартный процесс между получением записи из БД и отправкой в шаблон.
    def get_object(self, queryset: QuerySet[Mailing] | None = None) -> Mailing:
        """
        Переопределяет метод получения объекта, чтобы при каждом открытии
        страницы рассылки её статус автоматически актуализировался в БД.
        """
        obj = super().get_object(queryset)
        obj.update_status()  # пересчёт и сохранение статуса

        return obj


class MailingCreateView(LoginRequiredMixin, MailingStatusUpdateMixin, CreateView):
    """
    Контроллер отображает форму создания новой рассылки и сохраняет её в БД.
    Create (Создание): позволяет выбрать время, сообщение и получателей (ManyToMany) и сохраняет рассылку,
    с обновлением статуса.
    """

    model: type[Mailing] = Mailing
    # Подключаем форму с виджетами выбора даты/времени и чекбоксами получателей из forms.py
    form_class: type[MailingForm] = MailingForm
    # По умолчанию ищет шаблон: templates/mailing/mailing_form.html
    template_name: str = "mailing/mailing_form.html"
    # Перенаправляем на список рассылок после успешного сохранения
    success_url = reverse_lazy("mailing:mailing_list")

    def get_form_kwargs(self) -> dict[str, Any]:
        # Передаём текущего пользователя в форму MailingForm, чтобы отфильтровать сообщения и получателей
        kwargs: dict[str, Any] = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form: "ModelForm[Any]") -> HttpResponse:
        # Привязываем создаваемую рассылку к текущему пользователю
        form.instance.owner = self.request.user
        return super().form_valid(form)


class MailingUpdateView(LoginRequiredMixin, OwnerRequiredMixin, MailingStatusUpdateMixin, UpdateView):
    """
    Контроллер отображает заполненную форму для редактирования существующей рассылки (только владелец).
    Update (Редактирование): загружает настройки рассылки по ID (pk) и обновляет запись в БД
    с обновлением статуса.
    """

    model: type[Mailing] = Mailing
    form_class: type[MailingForm] = MailingForm
    # Использует тот же шаблон, что и CreateView: templates/mailing/mailing_form.html
    template_name: str = "mailing/mailing_form.html"
    success_url = reverse_lazy("mailing:mailing_list")

    def get_form_kwargs(self) -> dict[str, Any]:
        # Передаём текущего пользователя в форму MailingForm
        kwargs: dict[str, Any] = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class MailingDeleteView(LoginRequiredMixin, OwnerRequiredMixin, DeleteView):
    """
    Контроллер отображает страницу подтверждения удаления и удаляет рассылку (только владелец) при POST-запросе.
    Delete (Удаление): при GET показывает страницу подтверждения, при POST удаляет запись из БД.
    """

    model: type[Mailing] = Mailing
    # По умолчанию ищет шаблон: templates/mailing/mailing_confirm_delete.html
    success_url = reverse_lazy("mailing:mailing_list")


class MailingAttemptListView(LoginRequiredMixin, OwnerOrPermissionQuerysetMixin, ListView):
    """
    Контроллер отображает историю всех попыток отправки писем (логи рассылок).
    """

    model: type[MailingAttempt] = MailingAttempt
    template_name: str = "mailing/mailing_attempt_list.html"
    # Сортируем от самых свежих попыток к более старым
    ordering: list[str] = ["-attempt_time"]
    view_permission: str = "mailing.can_view_all_mailings"
    owner_field: str = "mailing__owner"


# ==============================================================================
# КОНТРОЛЛЕР ДЛЯ ЗАПУСКА РАССЫЛКИ (MAILING)
# ==============================================================================
class SendMailingView(LoginRequiredMixin, View):
    """
    Контроллер для принудительного запуска рассылки владельцем по требованию.

    Наследуется от базового класса View, так как нам не нужно отображать
    отдельную HTML-страницу с формой — достаточно обработать нажатие кнопки
    (POST-запрос), вызвать сервисную функцию отправки и вернуть пользователя обратно.
    """

    def post(self, request: HttpRequest, pk: int) -> HttpResponseRedirect:
        """
        Обрабатывает POST-запрос на запуск конкретной рассылки.

        Args:
            request (HttpRequest): Объект текущего HTTP-запроса.
            pk (int): Первичный ключ (ID) рассылки, переданный из URL.
        Returns:
            HttpResponseRedirect: Перенаправление на страницу детального просмотра рассылки.
        """

        # Ищем рассылку по её первичному ключу (pk).
        # Если рассылка с таким ID не найдена в базе, автоматически вернётся ошибка 404.
        mailing: Mailing = get_object_or_404(Mailing, pk=pk, owner=request.user)

        # Вызываем сервисную функцию из services.py. Она возвращает кортеж из двух значений:
        # 1) is_success (bool) — True, если отправка состоялась, или False, если произошла ошибка;
        # 2) message_text (str) — готовый текст уведомления для пользователя.
        is_success: bool
        message_text: str
        is_success, message_text = send_mailing(mailing) # внутри send_mailing статус рассылки обновляется

        # В зависимости от результата запуска добавляем одноразовое flash-сообщение в сессию.
        # Оно отобразится на следующей странице после редиректа и сразу исчезнет при обновлении.
        if is_success:
            messages.success(request, message_text)  # Зелёное уведомление об успехе
        else:
            messages.error(request, message_text)  # Красное уведомление об ошибке (например, не подходит время)

        # Перенаправляем пользователя обратно на страницу деталей этой же рассылки,
        # передавая её pk в параметры маршрута.
        return redirect("mailing:mailing_detail", pk=pk)

# ==============================================================================
# КОНТРОЛЛЕР ДЛЯ ПРИНУДИТЕЛЬНОГО ОТКЛЮЧЕНИЯ РАССЫЛКИ (MAILING)
# ==============================================================================

class DisableMailingView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """
    Контроллер принудительного отключения (завершения) рассылки менеджером.
    PermissionRequiredMixin проверяет наличие права 'mailing.can_disable_mailing'
    и при его отсутствии автоматически возвращает ошибку 403 Forbidden.
    """

    permission_required: str = "mailing.can_disable_mailing"

    def post(self, request: HttpRequest, pk: int) -> HttpResponseRedirect:
        # Находим рассылку по pk (менеджеру доступны все рассылки, поэтому owner не фильтруем)
        mailing: Mailing = get_object_or_404(Mailing, pk=pk)

        # Переводим статус рассылки в «Завершена» (или ваш статус отключения из модели Mailing)
        mailing.status = "completed"
        mailing.save(update_fields=["status"])

        messages.warning(request, f"Рассылка «{mailing}» была принудительно отключена менеджером.")
        return redirect("mailing:mailing_detail", pk=pk)
