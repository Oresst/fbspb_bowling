from io import BytesIO

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image, ImageOps


# Пропорции обычной карточки в архиве новостей (static/css/news.css).
CARD_RATIO = 2.18


def crop_cover(upload, x, y, zoom):
    if upload.size > 20 * 1024 * 1024:
        raise ValidationError("Размер обложки не должен превышать 20 МБ.")
    try:
        with Image.open(upload, formats=["JPEG", "PNG", "WEBP"]) as image:
            if image.width * image.height > 32_000_000:
                raise ValidationError("Выберите изображение до 32 мегапикселей.")
            ImageOps.exif_transpose(image, in_place=True)
            width = min(image.width, image.height * CARD_RATIO) / zoom
            height = width / CARD_RATIO
            # Положение в долях свободного пространства, как в редакторе.
            left = (image.width - width) * x
            top = (image.height - height) * y
            box = (left, top, min(image.width, left + width), min(image.height, top + height))
            target = min(1744, max(1, round(width)))
            size = (target, max(1, round(target / CARD_RATIO)))
            cover = image.convert("RGB").resize(size, Image.Resampling.LANCZOS, box=box)
            output = BytesIO()
            cover.save(output, format="WEBP", quality=90)
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as error:
        raise ValidationError("Не удалось прочитать обложку. Выберите изображение JPEG, PNG или WebP.") from error
    return SimpleUploadedFile("cover.webp", output.getvalue(), content_type="image/webp")
