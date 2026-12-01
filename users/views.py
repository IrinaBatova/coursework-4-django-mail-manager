# Генерирует случайную 32-символьную шестнадцатеричную строку, которую невозможно угадать или подобрать перебором
import secrets

from django.shortcuts import get_object_or_404, redirect
from django.contrib import messages
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView
from django.contrib.auth.views import LoginView, LogoutView
from django.core.mail import send_mail
from django.conf import settings
from users.models import User
from .forms import CustomUserCreationForm, CustomAuthenticationForm


class UserRegisterView(CreateView):
    """
    Контроллер регистрации нового пользователя с подтверждением электронной почты.

    Отображает форму создания учётной записи, сохраняет нового пользователя
    в неактивном состоянии (is_active=False), генерирует одноразовый токен
    и отправляет на указанный email письмо со ссылкой для активации аккаунта.
    """
    form_class = CustomUserCreationForm
    template_name = 'users/register.html'  # Путь к шаблону регистрации
    success_url = reverse_lazy('users:login')  # Перенаправление после успешной регистрации

    def form_valid(self, form):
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
        user = form.save(commit=False)

        # Задаём нужные значения до записи в БД
        user.is_active = False # блокируем пользователя "замораживаем" учетную запись до проверки
        token = secrets.token_hex(16) # создаем криптографический надежный одноразовый ключ
        user.token = token # привязываем пропуск к конкретному пользователю в БД

        # Сохраняем в базу данных один раз уже с готовыми is_active=False и token
        user.save()

        # Берем текущий адрес сайта из запроса (например, 127.0.0.1:8000)
        host = self.request.get_host()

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
    form_class = CustomAuthenticationForm
    template_name = 'users/login.html'  # Путь к шаблону авторизации


class UserLogoutView(LogoutView):
    """Контроллер для выхода пользователя"""
    next_page = reverse_lazy('mailing:home')  # Куда перенаправлять после выхода


def email_verification(request, token):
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
    user = get_object_or_404(User, token=token)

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
