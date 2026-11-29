
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

# =====================================================
# CHEMINS DU PROJET
# =====================================================

BASE_DIR = Path(__file__).resolve().parent.parent

# =====================================================
# MODE DE FONCTIONNEMENT
# =====================================================

DEBUG = os.environ.get("SYSLAB_DEBUG", "0") == "1"

# =====================================================
# CLÉ SECRÈTE DJANGO
# =====================================================

SECRET_KEY = os.environ.get("SYSLAB_SECRET_KEY")

if not SECRET_KEY:
    if DEBUG:
        # Clé réservée au développement local.
        SECRET_KEY = "django-insecure-syslab-development-only-key"
    else:
        raise ImproperlyConfigured(
            "SYSLAB_SECRET_KEY doit être définie en production."
        )

# =====================================================
# HÔTES AUTORISÉS
# =====================================================

ALLOWED_HOSTS = [
    "127.0.0.1",
    "localhost",
]

# =====================================================
# APPLICATIONS
# =====================================================

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "simulator",
]

# =====================================================
# MIDDLEWARE
# =====================================================

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

# =====================================================
# URLS ET WSGI
# =====================================================

ROOT_URLCONF = "config.urls"

WSGI_APPLICATION = "config.wsgi.application"

# =====================================================
# TEMPLATES
# =====================================================

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# =====================================================
# DOSSIER DES DONNÉES
# =====================================================

DATA_DIR = Path(
    os.environ.get("SYSLAB_DATA_DIR", str(BASE_DIR))
)

DATA_DIR.mkdir(parents=True, exist_ok=True)

# =====================================================
# BASE DE DONNÉES
# =====================================================

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": DATA_DIR / "db.sqlite3",
    }
}

# =====================================================
# VALIDATION DES MOTS DE PASSE
# =====================================================

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

# =====================================================
# LANGUE ET HEURE
# =====================================================

LANGUAGE_CODE = "fr-fr"

TIME_ZONE = "Africa/Ouagadougou"

USE_I18N = True
USE_TZ = True

# =====================================================
# FICHIERS STATIQUES
# =====================================================

STATIC_URL = "static/"

# =====================================================
# SÉCURITÉ DES COOKIES ET DES RÉPONSES
# =====================================================

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"

CSRF_COOKIE_SAMESITE = "Lax"

SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "same-origin"

# SysLab utilise HTTP sur 127.0.0.1 dans sa fenêtre locale.
# Ne pas activer les options imposant HTTPS pour cette configuration.

# =====================================================
# CLÉ PRIMAIRE PAR DÉFAUT
# =====================================================

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
