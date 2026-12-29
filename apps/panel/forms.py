from mimetypes import guess_type

from django import forms

from apps.documents.models import Document, DocumentType
from apps.news.models import News
from .covers import crop_cover


class DocumentForm(forms.ModelForm):
    type = forms.ChoiceField(label="Тип документа", choices=[("", "Выберите тип"), *DocumentType.choices])

    class Meta:
        model = Document
        fields = ("title", "type", "year", "file_key")
        labels = {"title": "Название документа"}
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "Например, Устав федерации"}),
            "file_key": forms.FileInput(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, label_suffix="", **kwargs)
        # При проверке нового файла модель меняет filename ещё до записи в хранилище.
        self.current_filename = self.instance.filename
        self.fields["year"].empty_label = "Выберите год"

    def clean_file_key(self):
        file = self.cleaned_data["file_key"]
        if self.add_prefix("file_key") in self.files:
            # Файлы доступны с домена сайта. Не используем MIME-тип из запроса
            # для показа активного содержимого в браузере.
            mime, _ = guess_type(file.name)
            file.content_type = mime if mime in {
                "application/pdf", "image/jpeg", "image/png", "image/webp", "text/plain",
            } else "application/octet-stream"
        return file


class NewsForm(forms.ModelForm):
    crop_x = forms.FloatField(required=False, min_value=0, max_value=1, widget=forms.HiddenInput)
    crop_y = forms.FloatField(required=False, min_value=0, max_value=1, widget=forms.HiddenInput)
    zoom = forms.FloatField(required=False, min_value=1, max_value=4, widget=forms.HiddenInput)
    remove_cover = forms.BooleanField(required=False, label="Использовать системную обложку")

    class Meta:
        model = News
        fields = ("title", "short_description", "description", "cover_key")
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "Заголовок новости"}),
            "short_description": forms.Textarea(attrs={"rows": 2, "placeholder": "Анонс для карточки новости"}),
            "description": forms.Textarea(attrs={"rows": 12, "placeholder": "Напишите текст новости в Markdown"}),
            "cover_key": forms.FileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, label_suffix="", **kwargs)

    def clean(self):
        data = super().clean()
        if self.errors:
            return data
        if self.add_prefix("cover_key") in self.files:
            x, y = data["crop_x"], data["crop_y"]
            try:
                data["cover_key"] = crop_cover(
                    data["cover_key"], .5 if x is None else x, .5 if y is None else y, data["zoom"] or 1,
                )
            except forms.ValidationError as error:
                self.add_error("cover_key", error)
        elif data["remove_cover"]:
            data["cover_key"] = False
        return data
