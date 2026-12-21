import re
from pathlib import Path
from urllib.parse import quote

from django.conf import settings
from django.contrib.staticfiles.storage import StaticFilesStorage


IMAGE_URL = re.compile(r"""url\(\s*['"]?\.\./images/[^'"?#)\s]+(?=['"#)\s])""")


def version_query():
    return "?version=" + quote(settings.SITE_VERSION, safe="")


class VersionedStaticFilesStorage(StaticFilesStorage):
    def url(self, name):
        url = super().url(name)
        return url + version_query() if name.startswith("images/") else url

    def post_process(self, paths, *, dry_run=False, **options):
        """Обновляем ссылки даже при смене версии без изменений исходного CSS."""
        if dry_run:
            return
        query = version_query()
        for name, (storage, source) in paths.items():
            if not name.startswith("css/") or not name.endswith(".css"):
                continue
            with storage.open(source) as file:
                css = file.read().decode("utf-8")
            updated = IMAGE_URL.sub(lambda match: match[0] + query, css)
            target = Path(self.path(name))
            if updated != target.read_text(encoding="utf-8"):
                target.write_text(updated, encoding="utf-8")
                yield name, name, True
