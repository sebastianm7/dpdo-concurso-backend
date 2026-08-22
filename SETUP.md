# SETUP — Cómo reproducir el proyecto

## 0. Obtener el código

Descomprimir el archivo entregado y entrar a la carpeta del proyecto:

```bash
unzip dpdo-concurso-backend.zip
cd dpdo-concurso-backend
```

(El historial de Git ya viene incluido dentro del `.zip` — `git log` debería
mostrar los commits del desarrollo. Si vas a subirlo a un repositorio
remoto propio, basta con `git remote add origin <tu-url>` y `git push -u
origin master`.)

## 1. Requisitos previos

- Python 3.11+
- SQL Server 2019+ (local, Docker, o Azure SQL)
- [ODBC Driver 17 o 18 for SQL Server](https://learn.microsoft.com/sql/connect/odbc/download-odbc-driver-for-sql-server)
  instalado en tu máquina (lo usa `pyodbc`)
- `sqlcmd` o SQL Server Management Studio (SSMS) / Azure Data Studio para
  ejecutar los scripts SQL

**Opción rápida con Docker para SQL Server:**
```bash
docker run -e "ACCEPT_EULA=Y" -e "MSSQL_SA_PASSWORD=YourStrong!Passw0rd" \
  -p 1433:1433 --name sqlserver -d mcr.microsoft.com/mssql/server:2022-latest
```

## 2. Instalar dependencias de Python

```bash
python -m venv venv
source venv/bin/activate        # En Windows: venv\Scripts\activate

pip install -r requirements.txt
```

## 3. Configurar variables de entorno

```bash
cp .env.example .env
```

Editar `.env` con las credenciales de tu instancia de SQL Server
(`DB_HOST`, `DB_USER`, `DB_PASSWORD`, `DB_DRIVER`, etc.). `DJANGO_SECRET_KEY`
debe cambiarse por una llave propia en cualquier entorno que no sea tu
máquina local.

## 4. Crear y poblar la base de datos

Ejecutar, en este orden, contra tu instancia de SQL Server (con `sqlcmd`,
SSMS o Azure Data Studio):

```bash
sqlcmd -S localhost -U sa -P 'YourStrong!Passw0rd' -i sql/00_create_database.sql
sqlcmd -S localhost -U sa -P 'YourStrong!Passw0rd' -d DPDO_Concurso -i sql/01_schema.sql
sqlcmd -S localhost -U sa -P 'YourStrong!Passw0rd' -d DPDO_Concurso -i sql/02_stored_procedures.sql
sqlcmd -S localhost -U sa -P 'YourStrong!Passw0rd' -d DPDO_Concurso -i sql/populate_database.sql
```

> Nota: `01_schema.sql` y `02_stored_procedures.sql` no crean ni seleccionan
> la base de datos (`00_create_database.sql` sí la crea); por eso arriba se
> pasa `-d DPDO_Concurso` explícitamente. `populate_database.sql` está
> pensado para ejecutarse una sola vez sobre una base de datos recién
> creada (no es idempotente: si se corre dos veces sobre la misma base
> fallará por las restricciones `UNIQUE`, lo cual es intencional).

Django **no crea el esquema** con `migrate`: los modelos de la app
`concursos` están marcados como `managed = False` porque el esquema es
responsabilidad de los scripts SQL de arriba (uno de los entregables
pedidos). `migrate` solo es necesario para las tablas internas de Django
(`auth`, `sessions`, etc., usadas por el panel de administración):

```bash
python manage.py migrate
```

## 5. (Opcional) Crear un superusuario para el panel de administración

```bash
python manage.py createsuperuser
```

## 6. Ejecutar el servidor

```bash
python manage.py runserver
```

La API queda disponible en `http://localhost:8000/api/`. Ver `README.md`
para el detalle de cada endpoint.

## 7. Ejecutar las pruebas automatizadas

Las pruebas usan `pytest-django`. Antes de correr cualquier prueba, el
fixture de sesión definido en `conftest.py` ejecuta automáticamente
`sql/01_schema.sql` y `sql/02_stored_procedures.sql` contra la base de
datos de pruebas (`test_<DB_NAME>`), así que **no hace falta poblarla
manualmente**: cada prueba crea los datos que necesita con el ORM.

```bash
pytest
```

Requisitos para que esto funcione:
- El usuario configurado en `.env` debe tener permiso para crear bases de
  datos (Django crea `test_DPDO_Concurso` automáticamente) y tablas dentro
  de ella.
- Si tu usuario **no** tiene permiso `CREATEDB` (común en instancias
  administradas o compartidas): crea manualmente una base vacía llamada
  `test_<DB_NAME>` (por ejemplo `test_DPDO_Concurso`) con un usuario que sí
  tenga permisos de `db_owner` sobre ella, y corre `pytest --reuse-db` para
  que reutilice esa base en vez de intentar crearla.
- Si quieres reutilizar la base de pruebas entre corridas (más rápido):
  `pytest --reuse-db`. Si cambiaste el esquema y quieres forzar que se
  recree: `pytest --create-db`.

Para ver el detalle de casos cubiertos, ver `concursos/tests/`:
- `test_inscripciones.py` — validaciones de `sp_RegistrarInscripcion`
  (empleado inexistente/inactivo, cargo no autorizado, ciudad no
  permitida, categoría inexistente, duplicada, cupo agotado, inscripciones
  cerradas, registro de intentos rechazados).
- `test_ganadores_estadisticas.py` — `sp_ObtenerGanadores`,
  `sp_EstadisticasInscripcionesAsesores`, `sp_EstadisticasIntentosRechazados`
  y `sp_ActualizarFechaEvento`.
- `test_api.py` — códigos de estado HTTP de cada endpoint.

## 8. Regenerar el diagrama relacional (opcional)

El diagrama ya está renderizado en `docs/diagrama_relacional.png`. Si
modificas el esquema y quieres regenerarlo a partir de la fuente Graphviz:

```bash
dot -Tpng docs/diagrama_relacional.dot -o docs/diagrama_relacional.png
```

(También existe una fuente equivalente en Mermaid en
`docs/diagrama_relacional.mmd`, por si se prefiere esa herramienta.)

## Problemas comunes

| Problema | Causa probable |
|---|---|
| `pyodbc.InterfaceError: ... driver not found` | El nombre en `DB_DRIVER` no coincide con el driver ODBC instalado. Verifica con `odbcinst -q -d` (Linux/Mac) o el "ODBC Data Source Administrator" (Windows). |
| `Login failed for user 'sa'` | Contraseña incorrecta o SQL Server aún iniciando (si usas Docker, espera unos segundos tras el `docker run`). |
| Error de certificado SSL al conectar | Ya se incluye `TrustServerCertificate=yes` en `OPTIONS.extra_params` de `settings.py` para entornos locales/de prueba; en producción usa un certificado válido en lugar de esta opción. |
| `relation "Empleado" does not exist` (o similar) al usar la API | Olvidaste ejecutar los scripts del paso 4 antes de levantar el servidor. |
