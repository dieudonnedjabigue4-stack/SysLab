
"""
Django settings for SysLab.

Configuration destinée à l'application de bureau Windows.
Le serveur Django fonctionne uniquement en local avec Waitress.
"""

import os
from pathlib import Path


# =====================================================
# 1. CHEMINS DU PROJET
# =====================================================

BASE_DIR = Path(__file__).resolve().parent.parent


# =====================================================
# 2. CONFIGURATION DE SÉCURITÉ
# =====================================================

DEBUG = os.environ.get("SYSLAB_DEBUG", "0").strip() == "1"

SECRET_KEY = os.environ.get("SYSLAB_SECRET_KEY", "").strip()

if not SECRET_KEY:
    raise RuntimeError(
        "La variable SYSLAB_SECRET_KEY est obligatoire."
    )

if len(SECRET_KEY) < 50:
    raise RuntimeError(
        "La clé secrète SysLab est trop courte ou invalide."
    )

ALLOWED_HOSTS = [
    "127.0.0.1",
    "localhost",
]


# =====================================================
# 3. PROTECTION DES SESSIONS ET DES COOKIES
# =====================================================

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"

# Le cookie CSRF reste accessible au JavaScript de PyWebView
# comme solution de secours si le formulaire ne contient pas
# de champ csrfmiddlewaretoken.
CSRF_COOKIE_HTTPONLY = False
CSRF_COOKIE_SAMESITE = "Lax"

# SysLab utilise HTTP sur l'adresse locale 127.0.0.1.
# Ces deux options doivent donc rester désactivées.
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False


# =====================================================
# 4. PROTECTION DES RÉPONSES HTTP
# =====================================================

SECURE_CONTENT_TYPE_NOSNIFF = True

X_FRAME_OPTIONS = "DENY"

SECURE_REFERRER_POLICY = "same-origin"

# Ne pas activer SECURE_SSL_REDIRECT :
# le serveur local de SysLab utilise HTTP.


# =====================================================
# 5. APPLICATIONS INSTALLÉES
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
# 6. MIDDLEWARE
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
# 7. URLS ET WSGI
# =====================================================

ROOT_URLCONF = "config.urls"

WSGI_APPLICATION = "config.wsgi.application"


# =====================================================
# 8. CONFIGURATION DES TEMPLATES HTML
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
# 9. DOSSIER DES DONNÉES LOCALES
# =====================================================

DATA_DIR = Path(
    os.environ.get(
        "SYSLAB_DATA_DIR",
        str(BASE_DIR)
    )
).expanduser()

DATA_DIR.mkdir(
    parents=True,
    exist_ok=True
)

if not DATA_DIR.is_dir():
    raise RuntimeError(
        "Le dossier de données locales SysLab est invalide."
    )


# =====================================================
# 10. BASE DE DONNÉES
# =====================================================

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",

        "NAME": DATA_DIR / "db.sqlite3",

        "OPTIONS": {
            "timeout": 20,
        },
    }
}


# =====================================================
# 11. VALIDATION DES MOTS DE PASSE
# =====================================================

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "UserAttributeSimilarityValidator"
        ),
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "MinimumLengthValidator"
        ),
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "CommonPasswordValidator"
        ),
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "NumericPasswordValidator"
        ),
    },
]


# =====================================================
# 12. LANGUE ET FUSEAU HORAIRE
# =====================================================

LANGUAGE_CODE = "fr-fr"

TIME_ZONE = "Africa/Ouagadougou"

USE_I18N = True

USE_TZ = True


# =====================================================
# 13. FICHIERS STATIQUES
# =====================================================

STATIC_URL = "/static/"

STATIC_ROOT = DATA_DIR / "staticfiles"


# =====================================================
# 14. CONFIGURATION EMAIL
# =====================================================

EMAIL_BACKEND = (
    "django.core.mail.backends.console.EmailBackend"
)


# =====================================================
# 15. LIMITES DE REQUÊTES
# =====================================================

# Les imports de projets SysLab sont limités à 5 Mo.
# Cette limite complète les validations effectuées dans views.py.
DATA_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024

FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024


# =====================================================
# 16. CLÉ PRIMAIRE PAR DÉFAUT
# =====================================================

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
