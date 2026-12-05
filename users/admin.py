from django.contrib import admin
from users.models import User

# Декоратор @admin.register(User) регистрирует модель User в стандартной админ-панели Django
# и связывает её с настройками отображения, описанными в классе UserAdmin ниже.
@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    # Поля модели, которые будут выводиться в виде столбцов в общем списке пользователей
    list_display = ('id', 'email', 'is_staff', 'is_superuser', 'is_active')

    # Поля, по которым будет работать строка поиска в верхней части списка пользователей
    search_fields = ("email", "first_name", "last_name", "phone")

    # Фильтруем заблокированных/активных пользователей или менеджеров
    list_filter = ("groups", "is_active", "is_staff")

