import os
from datetime import timedelta
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BASE_DIR.parent
load_dotenv(PROJECT_DIR / '.env')
DEBUG = os.getenv('POWER_DEBUG', '1') == '1'
DEMO_MODE = os.getenv('POWER_DEMO', '0') == '1'
SECRET_KEY = os.getenv('POWER_SECRET_KEY', 'development-only-power-capstone-change-this-secret')
if not DEBUG and (len(SECRET_KEY) < 40 or SECRET_KEY.startswith(('development-only', 'replace-with'))):
    raise RuntimeError('生产部署必须配置独立的POWER_SECRET_KEY')
ALLOWED_HOSTS = os.getenv('POWER_ALLOWED_HOSTS', '127.0.0.1,localhost,testserver').split(',')
INSTALLED_APPS = ['django.contrib.auth', 'django.contrib.contenttypes', 'django.contrib.sessions',
                  'django.contrib.staticfiles', 'rest_framework', 'rest_framework_simplejwt.token_blacklist', 'ops']
MIDDLEWARE = ['django.middleware.security.SecurityMiddleware', 'django.contrib.sessions.middleware.SessionMiddleware',
              'django.middleware.common.CommonMiddleware', 'django.middleware.csrf.CsrfViewMiddleware',
              'django.contrib.auth.middleware.AuthenticationMiddleware', 'django.middleware.clickjacking.XFrameOptionsMiddleware']
ROOT_URLCONF = 'power_config.urls'
WSGI_APPLICATION = 'power_config.wsgi.application'
DATABASES = {'default': {'ENGINE': 'django.db.backends.mysql', 'NAME': os.getenv('POWER_DB_NAME', 'powerops'),
    'USER': os.getenv('POWER_DB_USER', 'powerops'), 'PASSWORD': os.getenv('POWER_DB_PASSWORD', ''),
    'HOST': os.getenv('POWER_DB_HOST', '127.0.0.1'), 'PORT': os.getenv('POWER_DB_PORT', '3307'),
    'OPTIONS': {'charset': 'utf8mb4', 'init_command': "SET sql_mode='STRICT_TRANS_TABLES'"},
    'TEST': {'CHARSET': 'utf8mb4'}}}
# Unit tests may explicitly select SQLite; acceptance and deployments use MySQL.
if os.getenv('POWER_TEST_SQLITE') == '1':
    DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': BASE_DIR / 'unit.sqlite3'}}
AUTH_USER_MODEL = 'ops.User'
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 10}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'}]
REST_FRAMEWORK = {'DEFAULT_AUTHENTICATION_CLASSES': ['rest_framework_simplejwt.authentication.JWTAuthentication'],
    'DEFAULT_PERMISSION_CLASSES': ['rest_framework.permissions.IsAuthenticated'],
    'DEFAULT_PAGINATION_CLASS': 'ops.framework.Page', 'PAGE_SIZE': 30,
    'DEFAULT_RENDERER_CLASSES': ['rest_framework.renderers.JSONRenderer'],
    'DEFAULT_THROTTLE_CLASSES': ['ops.framework.UserThrottle'],
    'DEFAULT_THROTTLE_RATES': {'user': '1200/min', 'login': '15/min'},
    'EXCEPTION_HANDLER': 'ops.framework.exception_handler'}
SIMPLE_JWT = {'ACCESS_TOKEN_LIFETIME': timedelta(minutes=30), 'REFRESH_TOKEN_LIFETIME': timedelta(days=1),
              'ROTATE_REFRESH_TOKENS': True, 'BLACKLIST_AFTER_ROTATION': True, 'CHECK_REVOKE_TOKEN': True}
LANGUAGE_CODE = 'zh-hans'
TIME_ZONE = 'Asia/Shanghai'
USE_I18N = True
USE_TZ = True
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
MEDIA_ROOT = PROJECT_DIR / 'var' / 'attachments'
ARTIFACT_ROOT = Path(os.getenv('POWER_ARTIFACT_ROOT', str(PROJECT_DIR / 'artifacts')))
DATA_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
CACHES = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'},
          'throttle': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}}
if os.getenv('POWER_REDIS_URL'):
    CACHES['default'] = {'BACKEND': 'django.core.cache.backends.redis.RedisCache',
        'LOCATION': os.environ['POWER_REDIS_URL'], 'OPTIONS': {'socket_connect_timeout': .5, 'socket_timeout': .5}}
if os.getenv('POWER_CACHE_DISABLED') == '1':
    CACHES['default'] = {'BACKEND': 'django.core.cache.backends.dummy.DummyCache'}
SECURE_CONTENT_TYPE_NOSNIFF = True
SESSION_COOKIE_HTTPONLY = True
X_FRAME_OPTIONS = 'DENY'
