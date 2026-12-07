import sys
import os
from pathlib import Path
from urllib.parse import unquote, urlsplit

BASE_DIR = Path(__file__).resolve().parent.parent
DEBUG = os.getenv("OPENGROW_DEBUG", "1") == "1"
SECRET_KEY = os.getenv("OPENGROW_SECRET_KEY") or ("local-preview-secret-key-only-not-for-deployment" if DEBUG else "")
if not SECRET_KEY:
    raise RuntimeError("Set OPENGROW_SECRET_KEY in production")
ALLOWED_HOSTS = os.getenv("OPENGROW_HOSTS", "localhost,127.0.0.1").split(",")
ROOT_URLCONF = "opengrow.urls"
WSGI_APPLICATION = "opengrow.wsgi.application"
INSTALLED_APPS = [
    "django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes",
    "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles", "opengrow",
]
GUEST_MODE = False  # 兼容旧配置；公测体验改为显式 /try/ 一次性账号

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware", "django.middleware.gzip.GZipMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware", "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware", "django.contrib.auth.middleware.AuthenticationMiddleware",
    "opengrow.middleware.VisitorMiddleware",
    "opengrow.middleware.AnalyticsMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware", "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "APP_DIRS": True,
              "OPTIONS": {"context_processors": ["django.template.context_processors.request",
                          "django.contrib.auth.context_processors.auth",
                          "django.contrib.messages.context_processors.messages"]}}]
db = os.getenv("DATABASE_URL")
if db:
    uri = urlsplit(db)
    if uri.scheme not in {"postgres", "postgresql"}:
        raise RuntimeError("DATABASE_URL must point to PostgreSQL")
    DATABASES = {"default": {"ENGINE": "django.db.backends.postgresql", "NAME": unquote(uri.path[1:]),
                             "USER": unquote(uri.username or ""), "PASSWORD": unquote(uri.password or ""),
                             "HOST": uri.hostname or "", "PORT": uri.port or 5432,
                             "OPTIONS": {"sslmode": os.getenv("PGSSLMODE", "prefer")}}}
else:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3",
                             "NAME": os.getenv("OPENGROW_SQLITE", BASE_DIR / "opengrow.sqlite3"),
                             "OPTIONS": {"timeout": 30, "transaction_mode": "IMMEDIATE"}}}
    if not DEBUG and os.getenv("OPENGROW_ALLOW_SQLITE") != "1":
        raise RuntimeError("Set DATABASE_URL, or OPENGROW_ALLOW_SQLITE=1 for a single-host SQLite deployment")
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
AUTH_PASSWORD_VALIDATORS = [{"NAME": f"django.contrib.auth.password_validation.{name}"} for name in (
    "UserAttributeSimilarityValidator", "MinimumLengthValidator", "CommonPasswordValidator", "NumericPasswordValidator")]
LOGIN_URL = "/login/"
LOGIN_REDIRECT_URL = "/learn/"
LOGOUT_REDIRECT_URL = "/"
LANGUAGE_CODE = "zh-hans"
TIME_ZONE = "Asia/Shanghai"
USE_TZ = True
# 正式账号保持登录 30 天；关闭浏览器后仍然有效。
SESSION_COOKIE_AGE = 60 * 60 * 24 * 30
SESSION_SAVE_EVERY_REQUEST = False
SESSION_EXPIRE_AT_BROWSER_CLOSE = False
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = False
X_FRAME_OPTIONS = "DENY"
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
FILE_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 12 * 1024 * 1024
CSRF_TRUSTED_ORIGINS = [value for value in os.getenv("OPENGROW_TRUSTED_ORIGINS", "").split(",") if value]
if not DEBUG:
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = 3600
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_REFERRER_POLICY = "same-origin"
    SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
    if os.getenv("OPENGROW_TRUST_PROXY", "1") == "1":
        SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

WEATHER_ENABLED = os.environ.get("OPENGROW_WEATHER", "1") != "0" and "test" not in sys.argv
