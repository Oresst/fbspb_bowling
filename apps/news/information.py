import re

from django.utils.safestring import mark_safe
from markdown_it import MarkdownIt


# Не разрешаем HTML и внешние изображения в тексте, в том числе в предпросмотре.
markdown = (
    MarkdownIt("commonmark", {"html": False, "linkify": True, "breaks": True})
    .enable(["linkify", "strikethrough"])
    .disable("image")
)
LIST_ITEM = re.compile(r"(?:\d{1,4}[.)]|[-•])\s+\S")


def render_information(text, short_description=""):
    """Общая разметка информационной новости для панели и сайта."""
    body = text.strip()
    if not body or body == short_description.strip():
        return ""

    # Строки повестки в старых новостях могли начинаться с •, а заголовок
    # перед списком отмечался двоеточием вместо ##.
    lines = body.splitlines()
    before_list = False
    for i in reversed(range(len(lines))):
        line = lines[i].strip()
        if not line:
            continue
        if before_list and line.endswith(":") and not line.startswith("#") and not LIST_ITEM.match(line):
            lines[i] = "## " + line
        elif line.startswith("• "):
            lines[i] = lines[i].replace("•", "-", 1)
        before_list = bool(LIST_ITEM.match(line))

    tokens = markdown.parse("\n".join(lines))
    for token in tokens:
        if token.type == "list_item_open" and token.info.isdecimal():
            token.attrSet("value", token.info)
        if token.tag == "h1":
            token.tag = "h2"
    return mark_safe(markdown.renderer.render(tokens, markdown.options, {}))
