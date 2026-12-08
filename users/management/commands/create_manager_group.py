from typing import Any

from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    """
    Кастомная management-команда Django для создания группы «Менеджер»
    и автоматического назначения ей всех прав согласно ТЗ.

    Запуск в терминале:
        poetry run python manage.py create_manager_group
    """

    help: str = "Создаёт группу «Менеджер» и назначает ей необходимые права доступа"

    def handle(self, *args: Any, **options: Any) -> None:
        group_name: str = "Менеджер"

        # get_or_create ищет группу по имени; если её нет — создаёт новую
        # created будет True, если группа создана впервые, и False, если уже существовала.
        group: Group
        created: bool
        group, created = Group.objects.get_or_create(name=group_name)

        if created:
            self.stdout.write(self.style.SUCCESS(f"Группа «{group_name}» успешно создана."))
        else:
            self.stdout.write(
                self.style.WARNING(f"Группа «{group_name}» уже существует. Обновляем список прав...")
            )

        # Список прав в формате "имя_приложения.codename_права",
        # которые должны быть у менеджера по техническому заданию:
        # 1. Просмотр всех клиентов (стандартное право Django view_client)
        # 2. Просмотр всех сообщений (стандартное право Django view_message)
        # 3. Просмотр всех рассылок (кастомное право can_view_all_mailings)
        # 4. Отключение рассылок (кастомное право can_disable_mailing)
        # 5. Просмотр и блокировка пользователей (кастомное право can_block_user)
        permissions_codenames: list[tuple[str, str]] = [
            ("mailing", "view_client"),
            ("mailing", "view_message"),
            ("mailing", "can_view_all_mailings"),
            ("mailing", "can_disable_mailing"),
            ("users", "can_block_user"),
        ]

        permissions_to_set: list[Permission] = []

        app_label: str
        codename: str
        for app_label, codename in permissions_codenames:
            try:
                # Ищем конкретное право в таблице auth_permission по приложению и кодовому имени
                perm: Permission = Permission.objects.get(
                    content_type__app_label=app_label,
                    codename=codename,
                )
                permissions_to_set.append(perm)
            except Permission.DoesNotExist:
                # На случай, если миграции ещё не были применены
                self.stdout.write(
                    self.style.ERROR(
                        f"Право '{app_label}.{codename}' не найдено в БД. "
                        f"Убедитесь, что выполнены все миграции (python manage.py migrate)."
                    )
                )

        # Привязываем найденные права к группе (метод set перезаписывает набор прав без дублей)
        group.permissions.set(permissions_to_set)

        self.stdout.write(
            self.style.SUCCESS(
                f"Группе «{group_name}» успешно назначено прав: {len(permissions_to_set)} шт."
            )
        )
