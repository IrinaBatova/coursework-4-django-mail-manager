from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.views import View
from django.urls import reverse_lazy
from django.views.generic import (
    TemplateView,
    CreateView,
    ListView,
    DetailView,
    UpdateView,
    DeleteView,
)

from mailing.mixins import MailingStatusUpdateMixin
from mailing.models import Client, Message, Mailing, MailingAttempt
from mailing.forms import ClientForm, MailingForm, MessageForm
from mailing.services import send_mailing

# ==============================================================================
# КОНТРОЛЛЕР ГЛАВНОЙ СТРАНИЦЫ СО СТАТИСТИКОЙ
# ==============================================================================
class HomeView(TemplateView):
    """
    Контроллер главной страницы со статистикой по сервису рассылок.
    TemplateView — базовый класс для страниц, которые не привязаны к одной конкретной
    модели, а просто отображают HTML-шаблон с набором произвольных данных.
    """

    # Обязательный атрибут для TemplateView: путь к HTML-шаблону главной страницы внутри папки templates
    template_name = "mailing/home.html"

    def get_context_data(self, **kwargs):
        """
        Метод для передачи дополнительных переменных в HTML-шаблон.
        Всё, что мы положим в словарь context, станет доступно в шаблоне через {{ имя_ключа }}.
        """
        # Получаем стандартный словарь контекста от родительского класса
        context = super().get_context_data(**kwargs)

        # Считаем общее количество всех рассылок в базе данных (SQL: SELECT COUNT(*))
        context["total_mailings"] = Mailing.objects.count()

        # Фильтруем рассылки со статусом 'started' (активные/запущенные) и считаем их количество
        context["active_mailings"] = Mailing.objects.filter(status="started").count()

        # Считаем количество уникальных клиентов по полю email:
        # .values("email") — берём только столбец email
        # .distinct() — убираем повторяющиеся адреса
        # .count() — считаем итоговое число уникальных записей
        context["unique_clients"] = Client.objects.values("email").distinct().count()

        # Возвращаем наполненный словарь обратно в Django
        return context


# ==============================================================================
# КОНТРОЛЛЕРЫ ДЛЯ МОДЕЛИ CLIENT (CRUD-операции)
# ==============================================================================

class ClientListView(ListView):
    """
    Контроллер отображает список всех получателей рассылок (клиентов).
    Read (Список): отображает страницу со списком всех объектов модели Client.
    """

    # Указываем модель, из которой Django достанет все записи (Client.objects.all())
    model = Client
    # По умолчанию ищет шаблон: templates/mailing/client_list.html
    # Внутри шаблона список клиентов доступен под двумя именами: object_list или client_list
    # Django автоматически кладёт в context базового класса ListView один и тот же список данных под двумя именами —
    # универсальным (object_list) и именным (client_list) — для удобства разработчика (используем object_list)

    # Явно указываем имя шаблона (хотя это путь по умолчанию, но явное лучше неявного)
    template_name = "mailing/client_list.html"


class ClientDetailView(DetailView):
    """
    Контроллер отображает карточку с подробной информацией об одном конкретном клиенте.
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
    template_name = "mailing/client_detail.html"


class ClientCreateView(CreateView):
    """
    Контроллер отображает форму создания нового клиента и сохраняет его в базу при отправке.
    Create (Создание): отображает пустую форму (GET) и сохраняет нового клиента в БД (POST).
    """

    model = Client
    # Подключаем класс формы с Bootstrap-стилями из forms.py
    form_class = ClientForm
    # Явно указываем имя шаблона (хотя это путь по умолчанию, но явное лучше неявного)
    template_name = "mailing/client_form.html"
    # Адрес перенаправления после успешного сохранения формы. Используем именно reverse_lazy (а не reverse), потому что
    # на момент загрузки файла views.py маршруты из urls.py ещё не инициализированы в памяти Django.
    success_url = reverse_lazy("mailing:client_list")



class ClientUpdateView(UpdateView):
    """
    Контроллер отображает заполненную форму для редактирования существующего клиента.
    Update (Редактирование): загружает данные клиента по его ID (pk) в форму и обновляет запись в БД.
    """

    model = Client
    # Подключаем класс формы с Bootstrap-стилями из forms.py
    form_class = ClientForm
    # По умолчанию использует тот же самый шаблон, что и CreateView: templates/mailing/client_form.html, но указываем
    # явно, так как явное лучше неявного. Внутри шаблона отличаем создание от редактирования проверкой: {% if object %}
    template_name = "mailing/client_form.html"
    # Адрес перенаправления после успешного сохранения формы.
    success_url = reverse_lazy("mailing:client_list")



class ClientDeleteView(DeleteView):
    """
    Контроллер отображает страницу подтверждения удаления и удаляет клиента при POST-запросе.
    Delete (Удаление): при GET-запросе показывает страницу подтверждения удаления,
    а при POST-запросе (нажатии кнопки «Подтвердить») удаляет запись из БД.
    """

    model = Client
    success_url = reverse_lazy("mailing:client_list")
    # По умолчанию ищет шаблон: templates/mailing/client_confirm_delete.html

# ==============================================================================
# КОНТРОЛЛЕРЫ ДЛЯ МОДЕЛИ MESSAGE (CRUD-операции)
# ==============================================================================
class MessageListView(ListView):
    """
    Контроллер отображает список всех шаблонов сообщений для рассылок.
    Read (Список): отображает страницу со списком всех объектов модели Message.
    """

    # Указываем модель, из которой Django достанет все записи (Message.objects.all())
    model = Message
    # По умолчанию ищет шаблон: templates/mailing/message_list.html, но указываем явно, так как явное лучше неявного.
    # Внутри шаблона список доступен под именами object_list или message_list (используем object_list)
    template_name = "mailing/message_list.html"


class MessageDetailView(DetailView):
    """
    Контроллер отображает карточку с подробной информацией об одном конкретном сообщении.
    Read (Детальный просмотр): отображает тему и полный текст письма по его ID (pk).
    """

    # Django сам возьмёт <int:pk> из URL, найдёт сообщение в БД и передаст в шаблон как object (или message)
    model = Message
    # По умолчанию ищет шаблон: templates/mailing/message_detail.html, но указываем явно, так как явное лучше неявного.
    template_name = "mailing/message_detail.html"


class MessageCreateView(CreateView):
    """
    Контроллер отображает форму создания нового сообщения и сохраняет его в БД.
    Create (Создание): отображает пустую форму (GET) и сохраняет новое письмо (POST).
    """

    model = Message
    # Подключаем класс формы с Bootstrap-стилями из forms.py
    form_class = MessageForm
    # По умолчанию ищет шаблон: templates/mailing/message_form.html
    template_name = "mailing/message_form.html"
    # Перенаправляем на список сообщений после успешного создания
    success_url = reverse_lazy("mailing:message_list")


class MessageUpdateView(UpdateView):
    """
    Контроллер отображает заполненную форму для редактирования существующего сообщения.
    Update (Редактирование): загружает тему и текст письма по ID (pk) и обновляет запись в БД.
    """

    model = Message
    form_class = MessageForm
    # Использует тот же шаблон, что и CreateView: templates/mailing/message_form.html
    template_name = "mailing/message_form.html"
    success_url = reverse_lazy("mailing:message_list")


class MessageDeleteView(DeleteView):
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
class MailingListView(ListView):
    """
    Контроллер отображает список всех созданных рассылок и их текущие статусы.
    Read (Список): отображает страницу со списком всех объектов модели Mailing.
    """

    model = Mailing
    # По умолчанию ищет шаблон: templates/mailing/mailing_list.html
    # В шаблоне список рассылок доступен через универсальную переменную object_list (или mailing_list)
    template_name = "mailing/mailing_list.html"

    def get_queryset(self):
        """
        Возвращает список рассылок, предварительно актуализируя статус каждой из них.

        Переопределяет стандартный метод ListView, чтобы при каждом открытии
        или обновлении страницы со списком рассылок их статусы соответствовали
        текущему времени (start_time <= now <= end_time), даже если пользователь
        не заходил на детальную страницу конкретной рассылки.

        Returns:
            QuerySet[Mailing]: Набор объектов рассылок с обновлёнными статусами.
        """
        # Получаем стандартный набор всех рассылок из БД, вызвав родительский метод get_queryset() класса ListView.
        queryset = super().get_queryset()

        # Проходим по каждой рассылке из полученного списка.
        for mailing in queryset:
            # Вызываем метод модели update_status(), который сверяет текущее время границами start_time и end_time и
            # при необходимости перезаписывает статус рассылки в базе данных.
            mailing.update_status()

        # Возвращаем обновлённый QuerySet для дальнейшей передачи в HTML-шаблон.
        return queryset


class MailingDetailView(DetailView):
    """
    Контроллер отображает карточку с подробной информацией о конкретной рассылке.
    Read (Детальный просмотр): показывает даты старта/окончания, статус, выбранное сообщение и список получателей.
    """

    model = Mailing
    # По умолчанию ищет шаблон: templates/mailing/mailing_detail.html
    template_name = "mailing/mailing_detail.html"

    # Переопределяем метод, чтобы вклиниться в стандартный процесс между получением записи из БД и её отправкой в шаблон
    def get_object(self, queryset=None):
        """
        Переопределяет метод получения объекта, чтобы при каждом открытии
        страницы рассылки её статус автоматически актуализировался в БД.
        """
        obj = super().get_object(queryset)
        obj.update_status()  # пересчёт и сохранение статуса

        return obj


class MailingCreateView(MailingStatusUpdateMixin, CreateView):
    """
    Контроллер отображает форму создания новой рассылки и сохраняет её в БД.
    Create (Создание): позволяет выбрать время, сообщение и получателей (ManyToMany) и сохраняет рассылку,
    с обновлением статуса.
    """

    model = Mailing
    # Подключаем форму с виджетами выбора даты/времени и чекбоксами получателей из forms.py
    form_class = MailingForm
    # По умолчанию ищет шаблон: templates/mailing/mailing_form.html
    template_name = "mailing/mailing_form.html"
    # Перенаправляем на список рассылок после успешного сохранения
    success_url = reverse_lazy("mailing:mailing_list")


class MailingUpdateView(MailingStatusUpdateMixin, UpdateView):
    """
    Контроллер отображает заполненную форму для редактирования существующей рассылки.
    Update (Редактирование): загружает настройки рассылки по ID (pk) и обновляет запись в БД
    с обновлением статуса.
    """

    model = Mailing
    form_class = MailingForm
    # Использует тот же шаблон, что и CreateView: templates/mailing/mailing_form.html
    template_name = "mailing/mailing_form.html"
    success_url = reverse_lazy("mailing:mailing_list")


class MailingDeleteView(DeleteView):
    """
    Контроллер отображает страницу подтверждения удаления и удаляет рассылку при POST-запросе.
    Delete (Удаление): при GET показывает страницу подтверждения, при POST удаляет запись из БД.
    """

    model = Mailing
    # По умолчанию ищет шаблон: templates/mailing/mailing_confirm_delete.html
    success_url = reverse_lazy("mailing:mailing_list")


class MailingAttemptListView(ListView):
    """
    Контроллер отображает историю всех попыток отправки писем (логи рассылок).
    """

    model = MailingAttempt
    template_name = "mailing/mailing_attempt_list.html"
    # Сортируем от самых свежих попыток к более старым
    ordering = ["-attempt_time"]


# ==============================================================================
# КОНТРОЛЛЕР ДЛЯ ЗАПУСКА РАССЫЛКИ (MAILING)
# ==============================================================================
class SendMailingView(View):
    """
    Контроллер для принудительного запуска рассылки по требованию.

    Наследуется от базового класса View, так как нам не нужно отображать
    отдельную HTML-страницу с формой — достаточно обработать нажатие кнопки
    (POST-запрос), вызвать сервисную функцию отправки и вернуть пользователя обратно.
    """

    def post(self, request, pk):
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
        mailing = get_object_or_404(Mailing, pk=pk)

        # Вызываем сервисную функцию из services.py. Она возвращает кортеж из двух значений:
        # 1) is_success (bool) — True, если отправка состоялась, или False, если произошла ошибка;
        # 2) message_text (str) — готовый текст уведомления для пользователя.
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
