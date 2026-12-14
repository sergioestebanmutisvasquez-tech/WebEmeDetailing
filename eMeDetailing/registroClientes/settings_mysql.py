"""
Configuración separada para probar el proyecto sobre una base MySQL vacía de desarrollo.

No modifica ni migra la base de datos configurada en .env (DB_NAME).
Uso:
    python manage.py migrate --settings=registroClientes.settings_mysql
    python manage.py runserver --settings=registroClientes.settings_mysql
"""
import os

from django.core.management.utils import get_random_secret_key

from .settings import *  # noqa: F401, F403

if not SECRET_KEY:
    SECRET_KEY = get_random_secret_key()

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': os.environ.get('MYSQL_DEV_DB_NAME') or 'emedetailing_mysql_dev',
        'USER': os.environ.get('MYSQL_DEV_USER') or os.environ.get('DB_USER') or 'root',
        'PASSWORD': os.environ.get('MYSQL_DEV_PASSWORD', os.environ.get('DB_PASSWORD', '')),
        'HOST': os.environ.get('MYSQL_DEV_HOST') or os.environ.get('DB_HOST') or '127.0.0.1',
        'PORT': os.environ.get('MYSQL_DEV_PORT') or '3306',
        'OPTIONS': {
            'charset': 'utf8mb4',
            'init_command': "SET sql_mode='STRICT_TRANS_TABLES'",
        },
    }
}
