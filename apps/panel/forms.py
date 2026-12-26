from mimetypes import guess_type

from django import forms

from apps.documents.models import Document, DocumentType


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
