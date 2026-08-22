"""
Configuración de pytest-django a nivel de proyecto.

Como los modelos de 'concursos' son managed = False, 'migrate' no crea
las tablas del negocio en la base de datos de pruebas. Este fixture
ejecuta los scripts sql/01_schema.sql y sql/02_stored_procedures.sql
contra la base de pruebas antes de que corra cualquier test, así que
las pruebas siempre corren contra el mismo esquema y los mismos
procedimientos almacenados que se usarían en producción.

Requiere que la base de pruebas (test_<DB_NAME>) exista y que el
usuario configurado en .env tenga permisos para crear tablas allí.
Ver SETUP.md para más detalle sobre cómo correr los tests.
"""
import os

import pytest
from django.db import connection

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SQL_DIR = os.path.join(BASE_DIR, 'sql')


def _ejecutar_script_sql(path):
    with open(path, 'r', encoding='utf-8') as f:
        contenido = f.read()

    # Los scripts usan GO como separador de lotes (batch) de sqlcmd/SSMS,
    # que no es una sentencia T-SQL válida para pyodbc/cursor.execute.
    sentencias = [s.strip() for s in contenido.split('\nGO') if s.strip()]

    with connection.cursor() as cursor:
        for sentencia in sentencias:
            cursor.execute(sentencia)


@pytest.fixture(scope='session')
def django_db_setup(django_db_setup, django_db_blocker):
    with django_db_blocker.unblock():
        _ejecutar_script_sql(os.path.join(SQL_DIR, '01_schema.sql'))
        _ejecutar_script_sql(os.path.join(SQL_DIR, '02_stored_procedures.sql'))
    yield
