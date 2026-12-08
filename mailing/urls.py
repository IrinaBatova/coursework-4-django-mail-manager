from django.urls import path
from mailing.apps import MailingConfig
from mailing.views import (
    ClientCreateView,
    ClientDeleteView,
    ClientDetailView,
    ClientListView,
    ClientUpdateView,
    HomeView,
    MailingCreateView,
    MailingDeleteView,
    MailingDetailView,
    MailingListView,
    MailingUpdateView,
    MessageCreateView,
    MessageDeleteView,
    MessageDetailView,
    MessageListView,
    MessageUpdateView,
    MailingAttemptListView,
    SendMailingView,
    DisableMailingView,
)

# Обязательная переменная app_name — связывает это приложение с namespace="mailing" в config/urls.py
app_name = MailingConfig.name  # или просто: app_name = "mailing"

# Маршрутизация (URL-адреса) на уровне приложения "mailing".
# Связывает конкретные пути с контроллерами (функциями-представлениями или классами-представлениями) в views.py
urlpatterns = [
    # --- Главная страница ---
    # Метод .as_view() превращает класс HomeView в обычную функцию-обработчик для Django
    path("", HomeView.as_view(), name="home"),

    # --- Маршруты для Клиентов (Client) ---
    path("clients/", ClientListView.as_view(), name="client_list"),
    path("clients/create/", ClientCreateView.as_view(), name="client_create"),
    # <int:pk> ловит числовой ID клиента из адресной строки (например, /clients/5/)
    # и передаёт его в DetailView / UpdateView / DeleteView для поиска нужной записи в БД
    path("clients/<int:pk>/", ClientDetailView.as_view(), name="client_detail"),
    path("clients/<int:pk>/update/", ClientUpdateView.as_view(), name="client_update"),
    path("clients/<int:pk>/delete/", ClientDeleteView.as_view(), name="client_delete"),

    # --- Маршруты для Сообщений (Message) ---
    path("messages/", MessageListView.as_view(), name="message_list"),
    path("messages/create/", MessageCreateView.as_view(), name="message_create"),
    path("messages/<int:pk>/", MessageDetailView.as_view(), name="message_detail"),
    path("messages/<int:pk>/update/", MessageUpdateView.as_view(), name="message_update"),
    path("messages/<int:pk>/delete/", MessageDeleteView.as_view(), name="message_delete"),

    # --- Маршруты для Рассылок (Mailing) ---
    path("mailings/", MailingListView.as_view(), name="mailing_list"),
    path("mailings/create/", MailingCreateView.as_view(), name="mailing_create"),
    path("mailings/<int:pk>/", MailingDetailView.as_view(), name="mailing_detail"),
    path("mailings/<int:pk>/update/", MailingUpdateView.as_view(), name="mailing_update"),
    path("mailings/<int:pk>/delete/", MailingDeleteView.as_view(), name="mailing_delete"),
    path("mailings/<int:pk>/send/", SendMailingView.as_view(), name="mailing_send"),
    path("mailings/<int:pk>/disable/", DisableMailingView .as_view(), name="mailing_disable"),

    # --- Маршрут для Попыток рассылок (MailingAttempt) ---
    path("attempts/", MailingAttemptListView.as_view(), name="attempt_list"),
]
