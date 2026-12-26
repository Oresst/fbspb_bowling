import os
from pathlib import Path

from dotenv import dotenv_values

from django.core.exceptions import ImproperlyConfigured
from django.core.management.utils import get_random_secret_key

BASE_DIR = Path(__file__).resolve().parent.parent

SITE_VERSION = os.getenv("SITE_VERSION", "1.0.60")
BACKUP_INDEX = Path("/run/fbspb-backups/index.json")

DEBUG = os.getenv("DJANGO_DEBUG", "1") == "1"
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured("Задайте DJANGO_SECRET_KEY")
    SECRET_KEY = get_random_secret_key()

ALLOWED_HOSTS = [
    host.strip() for host in os.getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,[::1]").split(",")
    if host.strip()
]

if os.getenv("DJANGO_HTTPS") == "1":
    # В production Nginx заменяет этот заголовок и единолично принимает внешний трафик.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000
    CSRF_TRUSTED_ORIGINS = [f"https://{host}" for host in ALLOWED_HOSTS]

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'apps.core',
    'apps.news',
    'apps.athletes',
    'apps.tournaments',
    'apps.documents',
    'apps.panel',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'apps.core.context_processors.site_version',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'


# Database
# https://docs.djangoproject.com/en/5.2/ref/settings/#databases

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("PGDATABASE", "fbspb"),
        "USER": os.getenv("PGUSER", ""),
        "PASSWORD": os.getenv("PGPASSWORD", ""),
        "HOST": os.getenv("PGHOST", "localhost"),
        "PORT": os.getenv("PGPORT", "5432"),
        "OPTIONS": {"options": "-c search_path=bowling,public"},
    }
}


# Password validation
# https://docs.djangoproject.com/en/5.2/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization
# https://docs.djangoproject.com/en/5.2/topics/i18n/

LANGUAGE_CODE = 'ru-ru'

TIME_ZONE = 'Europe/Moscow'

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.2/howto/static-files/

STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'
# Local development credentials are also available outside Compose.
local_env = dotenv_values(BASE_DIR / ".env", interpolate=False)
CALENDAR_API_TOKEN = os.getenv("CALENDAR_API_TOKEN", local_env.get("CALENDAR_API_TOKEN", ""))
RESULTS_API_TOKEN = os.getenv("RESULTS_API_TOKEN", local_env.get("RESULTS_API_TOKEN", ""))
MINIO_APP_PASSWORD = os.getenv("MINIO_APP_PASSWORD") or local_env.get("MINIO_APP_PASSWORD")
MINIO_PUBLIC_ENDPOINT = os.getenv("MINIO_PUBLIC_ENDPOINT", "http://127.0.0.1:9000")
MINIO_OPTIONS = {
    "access_key": "fbspb-django",
    "secret_key": MINIO_APP_PASSWORD,
    "bucket_name": "fbspb-media",
    "region_name": "us-east-1",
    "addressing_style": "path",
    "signature_version": "s3v4",
    "querystring_auth": False,
    "default_acl": None,
}
STORAGES = {
    "default": {
        "BACKEND": "apps.core.storage.PublicMediaStorage",
        "OPTIONS": {**MINIO_OPTIONS, "endpoint_url": os.getenv("MINIO_ENDPOINT", MINIO_PUBLIC_ENDPOINT)},
    },
    "media_urls": {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {**MINIO_OPTIONS, "endpoint_url": MINIO_PUBLIC_ENDPOINT},
    },
    "staticfiles": {"BACKEND": "apps.core.staticfiles.VersionedStaticFilesStorage"},
}

# Default primary key field type
# https://docs.djangoproject.com/en/5.2/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
