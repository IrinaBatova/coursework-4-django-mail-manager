from django import forms
from django.utils import timezone

from mailing.models import Client, Message, Mailing


class StyleFormMixin:
    """Миксин для автоматической стилизации полей формы под Bootstrap 5."""

    fields: dict[str, forms.Field]  # Подсказка для PyCharm

    # Вызываем конструктор целевой формы (к которой примешаемся), он создаст все поля формы (self.fields)
    def __init__(self, *args, **kwargs):
        """Инициализирует базовую форму через MRO и применяет стили ко всем ее полям."""

        super().__init__(*args, **kwargs)

        # Проходим по всем полям формы: field_name — имя поля, field — объект поля
        for field_name, field in self.fields.items():
            # Если виджет поля — чекбокс (галочка), назначаем класс Bootstrap для чекбоксов
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs.update({"class": "form-check-input"})
            # Если виджет — обычный выпадающий список (ForeignKey или choices), назначаем form-select
            elif isinstance(field.widget, forms.Select) and not isinstance(
                field.widget, forms.SelectMultiple
            ):
                field.widget.attrs.update({"class": "form-select"})
            # Все остальные поля (текст, числа, файлы, дата/время, SelectMultiple), назначаем form-control
            else:
                field.widget.attrs.update({"class": "form-control"})


class ClientForm(StyleFormMixin, forms.ModelForm):
    """Форма создания и редактирования получателя рассылки (клиента). Модель Client (клиент)."""

    class Meta:
        """Специальный служебный класс, где указываются глобальные параметры для Django"""

        # Указываем с какой моделью связана эта форма
        model = Client

        # Перечисляем поля модели, которые пользователь будет заполнять на форме. Указываем конкретный список полей
        # вместо '__all__' — это стандарт безопасности, защищает модель от подмены служебных данных через форму
        fields = ("email", "full_name", "comment")


class MessageForm(StyleFormMixin, forms.ModelForm):
    """Форма создания и редактирования сообщения для рассылки. Модель Message (Сообщение)"""

    class Meta:
        """Специальный служебный класс, где указываются глобальные параметры для Django"""

        # Указываем с какой моделью связана эта форма
        model = Message

        # Перечисляем поля модели, которые пользователь будет заполнять на форме. Указываем конкретный список полей
        # вместо '__all__' — это стандарт безопасности, защищает модель от подмены служебных данных через форму
        fields = ("email_subject", "email_body")


class MailingForm(StyleFormMixin, forms.ModelForm):
    """Форма создания и редактирования рассылки. Модель Mailing (Рассылка)"""

    class Meta:
        """Специальный служебный класс, где указываются глобальные параметры для Django"""

        # Указываем с какой моделью связана эта форма
        model = Mailing

        # Перечисляем поля модели, которые пользователь будет заполнять на форме, здесь не все поля используем
        fields = ('start_time', 'end_time', 'periodicity', "message", 'recipients',)

        # Класс Meta внутри ModelForm имеет специальный словарь widgets — он позволяет поменять внешний вид
        # (HTML-элемент) конкретных полей, не меняя саму модель в models.py
        widgets = {
            "start_time": forms.DateTimeInput(
                # Превращаем обычное текстовое поле <input type="text"> в удобный выбор даты и времени из календаря
                attrs={"type": "datetime-local"},
                format="%Y-%m-%dT%H:%M",
            ),
            "end_time": forms.DateTimeInput(
                attrs={"type": "datetime-local"},
                format="%Y-%m-%dT%H:%M",
            ),
        }

    # Переопределяем конструктор формы, чтобы принять дополнительный именованный аргумент user
    def __init__(self, *args, **kwargs):
        # Извлекаем значение по ключу "user" из словаря kwargs и одновременно удаляем этот ключ из kwargs (если ключ не
        # передан, вернётся None). Удалить нужно ДО вызова super().__init__, иначе ModelForm выдаст ошибку TypeError
        user = kwargs.pop("user", None)

        # Вызываем родительский конструктор (StyleFormMixin -> ModelForm), чтобы Django создал словарь полей self.fields и применил стили
        super().__init__(*args, **kwargs)

        # Проверяем, что объект пользователя был передан в форму (а не равен None)
        if user is not None:
            # Перезаписываем выборку (queryset) для поля "message": оставляем только те сообщения, где владелец — текущий user
            self.fields["message"].queryset = Message.objects.filter(owner=user)
            # Перезаписываем выборку (queryset) для поля "recipients": оставляем только тех клиентов, которых создал текущий user
            self.fields["recipients"].queryset = Client.objects.filter(owner=user)


    # Используется тогда, когда правильность одного поля зависит от значения другого поля в этой же форме
    def clean(self):
        # Вызываем стандартную проверку родительского класса ModelForm.
        # Она собирает все уже проверенные по отдельности поля формы MailingForm в словарь cleaned_data.
        cleaned_data = super().clean()

        # Достаём стандартно проверенные значения полей из словаря через .get()
        # Метод .get() безопасно возвращает None, если пользователь не заполнил поле или ввёл кривую дату.
        start_time = cleaned_data.get("start_time")
        end_time = cleaned_data.get("end_time")

        # Получаем текущую дату и время с учётом настроек часового пояса проекта (USE_TZ) в setting.py.
        now = timezone.now()

        # Проверяем, что дата начала заполнена (start_time is not None) и она меньше текущего времени.
        # Проверка if not self.instance.pk проверяет «прошлое» только при создании новой рассылки, and start_time`
        # защищает от ошибки TypeError при сравнении None < now.
        if not self.instance.pk and start_time and start_time < now:
            raise forms.ValidationError("Дата начала рассылки не может быть в прошлом.")

        # Проверяем, что обе даты заполнены и дата начала больше или равна дате окончания (>=).
        # Если start_time >= end_time, значит рассылка заканчивается раньше или в ту же секунду, что и начинается.
        if start_time and end_time and start_time >= end_time:
            raise forms.ValidationError("Дата начала рассылки должна быть строго раньше даты окончания.")

        # Обязательно возвращаем словарь cleaned_data обратно в Django, иначе форма потеряет все введённые
        # пользователем данные перед сохранением в БД.
        return cleaned_data
