from django.contrib.auth.views import (
    PasswordResetCompleteView,
    PasswordResetConfirmView,
    PasswordResetDoneView,
    PasswordResetView,
)
from django.urls import path, reverse_lazy
from users.apps import UsersConfig
from users.views import (
    UserLoginView,
    UserLogoutView,
    UserRegisterView,
    email_verification,
    ToggleUserBlockView,
    UserListView,
)

app_name = UsersConfig.name # Это имя пространства имен для шаблонов

# Маршрутизация (URL-адреса) на уровне приложения "users".
# Связывает конкретные пути с контроллерами (функциями-представлениями) в views.
urlpatterns = [
    # Регистрация и подтверждение email
    # Статический маршрут для страницы регистрации и подтверждение email по адресу users/register/
    path('register/', UserRegisterView.as_view(), name='register'),
    # Динамический маршрут связывает URL-ссылку из письма подтверждения с функцией-контроллером email_verification,
    # передавая ей уникальный токен из адреса
    path("email-confirm/<str:token>/", email_verification, name="email_confirm"),

    # Статический маршрут для страницы входа по адресу users/login/
    path('login/', UserLoginView.as_view(), name='login'),

    # Статический маршрут для страницы выхода по адресу users/logout/
    path('logout/', UserLogoutView.as_view(), name='logout'),


    # =========================================================================================================
    # ВОССТАНОВЛЕНИЕ ПАРОЛЯ (стандартный 4-шаговый сценарий Django)
    # Используем готовые классы представлений из django.contrib.auth.views, передавая в метод .as_view() пути к
    # HTML-шаблонам, чтобы дизайн страниц совпадал с общим стилем сайта.
    # =========================================================================================================

    # ШАГ 1: Страница ввода email для сброса пароля.
    # Пользователь вводит свой почтовый ящик и нажимает «Восстановить».
    # Если такой email есть в базе, Django сам генерирует одноразовый криптографический
    # токен и отправляет письмо по шаблону email_template_name.
    path(
        "password-reset/",
        PasswordResetView.as_view(
            # HTML-страница с формой, куда пользователь вводит свой email
            template_name="users/password_reset_form.html",
            # Текстовый или HTML-шаблон самого письма со ссылкой для сброса, которое уйдёт на почту
            email_template_name="users/password_reset_email.html",
            # Куда перенаправить пользователя сразу после отправки письма (на Шаг 2)
            success_url=reverse_lazy("users:password_reset_done"),
        ),
        name="password_reset",
    ),

    # ШАГ 2: Информационная страница «Письмо отправлено».
    # Сообщает пользователю, что инструкции по сбросу пароля высланы на указанный email
    # (не раскрывая при этом злоумышленникам, зарегистрирован ли такой адрес в базе).
    path(
        "password-reset/done/",
        PasswordResetDoneView.as_view(
            template_name="users/password_reset_done.html"
        ),
        name="password_reset_done",
    ),

    # ШАГ 3: Страница ввода нового пароля (открывается при клике по ссылке из письма).
    # Django автоматически расшифровывает <uidb64> (закодированный ID пользователя)
    # и проверяет валидность <token>. Если ссылка верна, показывает форму для нового пароля.
    path(
        "password-reset/<uidb64>/<token>/",
        PasswordResetConfirmView.as_view(
            # HTML-шаблон с двумя полями: «Новый пароль» и «Подтверждение нового пароля»
            template_name="users/password_reset_confirm.html",
            # Куда перенаправить после успешного сохранения нового пароля (на Шаг 4)
            success_url=reverse_lazy("users:password_reset_complete"),
        ),
        name="password_reset_confirm",
    ),

    # ШАГ 4: Финальная страница «Пароль успешно изменён».
    # Поздравляет пользователя с обновлением пароля и предлагает ссылку на страницу входа.
    path(
        "password-reset/complete/",
        PasswordResetCompleteView.as_view(
            template_name="users/password_reset_complete.html"
        ),
        name="password_reset_complete",
    ),

    # ==========================================================================
    # ФУНКЦИОНАЛ МЕНЕДЖЕРА (просмотр и блокировка пользователей)
    # ==========================================================================

    # Статический маршрут для страницы списка всех пользователей по адресу users/list/
    path("list/", UserListView.as_view(), name="user_list"),

    # Динамический маршрут связывает URL-запрос на блокировку/разблокировку пользователя
    # с контроллером ToggleUserBlockView, передавая ему первичный ключ (pk) пользователя из адреса
    path("<int:pk>/toggle-block/", ToggleUserBlockView.as_view(), name="user_toggle_block"),

]
