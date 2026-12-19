import re


LIST_ITEM = re.compile(r"(?:(\d{1,4})[.)]|[-•])\s+(.+)")


def information_blocks(text):
    """Разбирает обычный текст из админки, сохраняя номера пунктов повестки."""
    blocks = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        match = LIST_ITEM.fullmatch(line)
        if match:
            number, content = match.groups()
            kind = "ordered" if number else "bullets"
            if not blocks or blocks[-1]["kind"] != kind:
                if blocks and blocks[-1]["kind"] == "paragraph" and blocks[-1]["text"].endswith(":"):
                    blocks[-1]["kind"] = "heading"
                blocks.append({"kind": kind, "items": []})
            blocks[-1]["items"].append({"number": number, "text": content})
        elif line.startswith("## "):
            blocks.append({"kind": "heading", "text": line[3:].strip()})
        else:
            blocks.append({"kind": "paragraph", "text": line})
    return blocks
