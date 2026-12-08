# Генерирует случайную 32-символьную шестнадцатеричную строку, которую невозможно угадать или подобрать перебором
import secrets
from typing import Any

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.contrib.auth.views import LoginView, LogoutView
from django.core.mail import send_mail
from django.db.models import QuerySet
from django.forms import ModelForm
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.views import View
from django.views.generic import CreateView, ListView

from users.forms import CustomAuthenticationForm, CustomUserCreationForm
from users.models import User


class UserRegisterView(CreateView):
    """
    Контроллер регистрации нового пользователя с подтверждением электронной почты.

    Отображает форму создания учётной записи, сохраняет нового пользователя
    в неактивном состоянии (is_active=False), генерирует одноразовый токен
    и отправляет на указанный email письмо со ссылкой для активации аккаунта.
    """
    form_class: type[CustomUserCreationForm] = CustomUserCreationForm
    template_name: str = 'users/register.html'  # Путь к шаблону регистрации
    success_url = reverse_lazy('users:login')  # Перенаправление после успешной регистрации

    def form_valid(self, form: "ModelForm[Any]") -> HttpResponse:
        """
        Сохраняет нового пользователя в неактивном состоянии и отправляет письмо с токеном.

        Создаёт запись пользователя с флагом is_active=False, генерирует уникальный
        одноразовый токен подтверждения, отправляет ссылку активации на указанный
        email и перенаправляет на страницу входа с информационным уведомлением.

        Args:
            form (CustomUserCreationForm): Валидная форма регистрации пользователя.

        Returns:
            HttpResponseRedirect: Перенаправление на страницу авторизации (success_url).
        """
        # Создаём объект пользователя в памяти Python, но ПОКА НЕ записываем в базу commit=False
        user: User = form.save(commit=False)

        # Задаём нужные значения до записи в БД
        user.is_active = False # блокируем пользователя "замораживаем" учетную запись до проверки
        token: str = secrets.token_hex(16) # создаем криптографический надежный одноразовый ключ
        user.token = token # привязываем пропуск к конкретному пользователю в БД

        # Сохраняем в базу данных один раз уже с готовыми is_active=False и token
        user.save()

        # Берем текущий адрес сайта из запроса (например, 127.0.0.1:8000)
        host: str = self.request.get_host()

        # Логика отправки приветственного письма
        send_mail(
            subject='Добро пожаловать!',
            message=f'Здравствуйте! Чтобы успешно зарегистрироваться на сайте сервиса управления рассылками'
                    f' MailManager пройдите по ссылке: http://{host}/users/email-confirm/{token}/',
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False,
        )

        messages.info(
            self.request,
            "На вашу почту отправлено письмо со ссылкой для подтверждения регистрации.",
        )
        return redirect(self.success_url)


class UserLoginView(LoginView):
    """Контроллер для авторизации пользователя"""
    form_class: type[CustomAuthenticationForm] = CustomAuthenticationForm
    template_name: str = 'users/login.html'  # Путь к шаблону авторизации


class UserLogoutView(LogoutView):
    """Контроллер для выхода пользователя"""
    def get_default_redirect_url(self) -> str:
        return reverse("mailing:home")  # Куда перенаправлять после выхода


def email_verification(request: HttpRequest, token: str) -> HttpResponseRedirect:
    """
    Контроллер подтверждения электронной почты по-одноразовому токену.

    Срабатывает, когда пользователь переходит по ссылке из письма.
    Находит неактивного пользователя по токену, активирует его учётную запись,
    удаляет использованный токен и перенаправляет на страницу входа.

    Args:
        request (HttpRequest): Объект входящего HTTP-запроса.
        token (str): Уникальная 32-символьная строка токена, переданная в URL.

    Returns:
        HttpResponseRedirect: Перенаправление на страницу авторизации (users:login).
    """
    # Ищем в базе данных пользователя с переданным в URL токеном.
    # Если токен неверный, устарел или уже был использован ранее (стал None),
    # Django автоматически вернёт пользователю страницу с ошибкой 404 (Not Found).
    user: User = get_object_or_404(User, token=token)

    # Активируем учётную запись пользователя — теперь встроенный LoginView
    # разрешит ему войти на сайт с его email и паролем.
    user.is_active = True

    # Очищаем поле token (делаем его пустым), чтобы токен стал одноразовым
    # и этой ссылкой больше нельзя было воспользоваться повторно.
    user.token = None

    # Сохраняем обновлённые поля is_active и token в базе данных.
    user.save()

    # Добавляем зелёное всплывающее уведомление в сессию пользователя,
    # которое отобразится на странице входа сразу после редиректа.
    messages.success(request, "Email успешно подтверждён! Теперь вы можете войти в систему.")

    # Функция reverse("users:login") преобразует имя маршрута в реальный URL (например, "/users/login/"),
    # а redirect() отправляет браузер пользователя по этому адресу.
    return redirect(reverse("users:login"))


class UserListView(LoginRequiredMixin, PermissionRequiredMixin, ListView):
    """
    Контроллер списка пользователей сервиса для менеджера.
    Доступен только пользователям с правом 'users.can_block_user'.
    """

    model: type[User] = User
    template_name: str = "users/user_list.html"
    permission_required: str = "users.can_block_user"

    def get_queryset(self) -> QuerySet[User]:
        # Исключаем суперпользователей (админов), чтобы менеджер не мог их заблокировать
        return User.objects.filter(is_superuser=False).order_by("email")


class ToggleUserBlockView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """
    Контроллер блокировки и разблокировки пользователя менеджером.
    Меняет флаг is_active на противоположный (True <-> False).
    """

    permission_required: str = "users.can_block_user"

    def post(self, request: HttpRequest, pk: int) -> HttpResponseRedirect:
        # Запрещаем блокировать суперпользователей и самого себя
        target_user: User = get_object_or_404(User, pk=pk, is_superuser=False)

        if target_user == request.user:
            messages.error(request, "Вы не можете заблокировать собственную учётную запись.")
            return redirect("users:user_list")

        # Инвертируем активность пользователя и сохраняем только это поле
        target_user.is_active = not target_user.is_active
        target_user.save(update_fields=["is_active"])

        if target_user.is_active:
            messages.success(request, f"Пользователь {target_user.email} разблокирован.")
        else:
            messages.warning(request, f"Пользователь {target_user.email} заблокирован.")

        return redirect("users:user_list")
