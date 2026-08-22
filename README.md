# Concurso de Talentos DPDO — Backend

Prueba técnica Data Engineer: **Django + Django REST Framework + SQL Server**.

API REST para gestionar el concurso de talentos (Canto, Baile, Ilustración) de
los asesores de DPDO en Medellín y Bogotá: inscripciones, consulta de
inscripciones, ganadores y estadísticas del proceso.

## Contenido del repositorio

```
config/                  Proyecto Django (settings, urls, wsgi/asgi)
concursos/                App con modelos, serializers, vistas, servicios y tests
  models.py                Modelos (managed=False, mapeados al esquema de sql/)
  services.py               Capa que invoca los procedimientos almacenados
  serializers.py             Serializers de DRF
  views.py                    Endpoints de la API
  admin.py                     Panel de administración (opcional, para explorar datos)
  tests/                        Pruebas automatizadas (pytest)
sql/
  00_create_database.sql    Creación de la base de datos (ejecutar una vez)
  01_schema.sql               Tablas, llaves, restricciones e índices (3FN)
  02_stored_procedures.sql     Procedimientos almacenados
  populate_database.sql         Datos de prueba
docs/
  diagrama_relacional.png    Diagrama entidad-relación (renderizado)
  diagrama_relacional.dot     Fuente Graphviz del diagrama
  diagrama_relacional.mmd      Fuente Mermaid del diagrama (alternativa)
.env.example                Variables de entorno de ejemplo
requirements.txt
SETUP.md                    Instrucciones para reproducir el proyecto
```

## Modelo de datos

Ver `docs/diagrama_relacional.png` y `sql/01_schema.sql`. Resumen de entidades:

| Tabla | Propósito |
|---|---|
| `Ciudad` | Ciudades; `permite_concurso` marca cuáles participan (Bogotá, Medellín) |
| `Cargo` | Cargos de los empleados (Asesor, Director, ...) |
| `Empleado` | Empleados, con su cargo y ciudad |
| `Categoria` | Canto, Baile, Ilustración |
| `Evento` | Edición del concurso, con `fecha_evento` y `dias_cierre_previo` |
| `EventoCategoria` | Categorías habilitadas por evento, con su `cupo_maximo` |
| `Inscripcion` | Inscripción de un empleado en una categoría de un evento |
| `IntentoInscripcion` | Auditoría de intentos rechazados (para estadísticas) |
| `Resultado` | Puesto (1-10) obtenido por cada inscripción |

Las decisiones de diseño detrás de este modelo (por qué `EventoCategoria`,
por qué `IntentoInscripcion` separada, etc.) están explicadas en
[Decisiones de diseño](#decisiones-de-diseño-modelo-índices-y-procedimientos-almacenados).

## Procedimientos almacenados

Toda la lógica de negocio con validaciones o agregaciones vive en SQL Server
(`sql/02_stored_procedures.sql`), y Django la invoca desde `concursos/services.py`
con parámetros enlazados (nunca concatenando strings):

| Procedimiento | Uso |
|---|---|
| `sp_RegistrarInscripcion` | Valida y registra una inscripción de forma atómica (transacción con `UPDLOCK`/`HOLDLOCK` para evitar condiciones de carrera en cupos y duplicados); registra los intentos rechazados |
| `sp_ObtenerGanadores` | Ganadores de una o todas las categorías de un evento, ordenados por puesto |
| `sp_EstadisticasInscripcionesAsesores` | Conteo de inscripciones confirmadas por categoría y ciudad |
| `sp_EstadisticasIntentosRechazados` | Conteo de intentos rechazados agrupados por motivo |
| `sp_ActualizarFechaEvento` | (Extra mile) Cambia la fecha de un evento, solo para cargo Director |

Las decisiones detrás de cada procedimiento (por qué una sola transacción,
por qué `UPDLOCK`/`HOLDLOCK`, por qué códigos de resultado explícitos) están
en [Decisiones de diseño](#decisiones-de-diseño-modelo-índices-y-procedimientos-almacenados).

## Decisiones de diseño: modelo, índices y procedimientos almacenados

*(Explicación pedida explícitamente en el enunciado — sección dedicada
para que sea fácil de ubicar.)*

### Modelo

- **3FN estricta.** Cada tabla depende solo de su propia llave; sin
  grupos repetidos ni dependencias transitivas (la ciudad del empleado
  no se repite en cada inscripción, se llega a ella vía `Empleado`).
- **`EventoCategoria` como entidad puente** entre `Evento` y
  `Categoria`, con `cupo_maximo` propio. Permite que un mismo evento
  tenga varias categorías, cada una con su cupo, sin duplicar la fecha
  del evento por cada categoría.
- **`IntentoInscripcion` separada de `Inscripcion`.** Un intento
  rechazado nunca toca la tabla de inscripciones válidas; simplifica
  tanto las consultas normales como las estadísticas (`GROUP BY
  motivo_rechazo`).
- **Catálogos (`Ciudad`, `Cargo`, `Categoria`) en vez de texto libre.**
  La regla "solo Bogotá/Medellín" vive como un flag
  (`Ciudad.permite_concurso`) en una fila de catálogo, no hardcodeada
  en Python — agregar una ciudad es un `UPDATE`, no un deploy.
- **`Resultado` como tabla separada**, no columnas extra en
  `Inscripcion`: el puesto no existe hasta después del evento, así que
  meterlo en `Inscripcion` dejaría esa tabla llena de `NULL` la mayoría
  del tiempo y violaría 3FN (el puesto depende del resultado del
  concurso, no de la inscripción en sí).
- **Estados con `CHECK`** (`Evento.estado`, `Inscripcion.estado`,
  `IntentoInscripcion.motivo_rechazo`) en vez de tablas catálogo
  aparte: son enumeraciones pequeñas y estables, una tabla catálogo ahí
  sería sobre-ingeniería.

### Índices

- **Los `UNIQUE` hacen doble función**: `Empleado.documento`,
  `Ciudad.nombre`, `Cargo.nombre`, `Categoria.nombre` son restricción de
  integridad *y* quedan indexados de una vez.
- **Índices explícitos sobre FKs realmente usadas en joins de la app**:
  `Empleado.cargo_id/ciudad_id`, `Inscripcion.empleado_id/evento_categoria_id`,
  `EventoCategoria.evento_id/categoria_id`. SQL Server no indexa FKs
  automáticamente (a diferencia de la PK); sin esto, esos joins hacen
  table scan.
- **Índice compuesto `Resultado(evento_categoria_id, puesto)`**,
  calcado al patrón de consulta de `sp_ObtenerGanadores` (filtra por
  categoría del evento, ordena por puesto).
- **`IntentoInscripcion.motivo_rechazo`**, para el `GROUP BY` del
  endpoint de estadísticas.
- **`Inscripcion.fecha_inscripcion` y `Evento.fecha_evento`**, para el
  filtro por fecha de la consulta de inscripciones y la validación de
  plazo de cierre.
- **Qué se decidió NO indexar**: columnas de baja cardinalidad como
  `Evento.estado` o `Empleado.activo` — con pocas filas y pocos valores
  distintos, el índice cuesta más en mantenimiento de lo que aporta.

### Procedimientos almacenados

- **Toda la lógica de negocio no trivial vive en SQL Server, no en
  Django**, cumpliendo el requisito de no construir SQL con strings
  desde el código Python y centralizando las reglas en un solo lugar.
- **`sp_RegistrarInscripcion` valida las 7 reglas dentro de una sola
  transacción**: si vivieran como validaciones sueltas en Python, dos
  requests simultáneos podrían leer "hay cupo" al mismo tiempo y ambos
  inscribirse, pasándose del límite.
- **`UPDLOCK` + `HOLDLOCK`** en los conteos de duplicado y cupo: sin
  estos hints, dos transacciones concurrentes podrían leer el mismo
  conteo antes de que la otra confirme su inserción.
- **Códigos de resultado explícitos vía `OUTPUT`** (`OK`,
  `CUPO_AGOTADO`, etc.) en vez de `THROW`/excepciones SQL: Django mapea
  cada código 1:1 a un HTTP status sin parsear mensajes de error de SQL
  Server.
- **Todo rechazo se audita antes de salir del procedimiento**, no solo
  "no autorizado" y "duplicada" como pide el mínimo del enunciado.
- **Separación lectura/escritura**: `sp_ObtenerGanadores` y las de
  estadísticas son de solo lectura, sin transacción explícita; se
  mantienen aparte de `sp_RegistrarInscripcion` porque tienen un patrón
  de uso y de optimización distinto.
- **`sp_ActualizarFechaEvento` revalida el cargo Director dentro del
  procedimiento**, aunque la API también lo valida — defensa en
  profundidad ante quien llame el procedimiento directamente.
- **`CREATE OR ALTER`** en vez de `DROP` + `CREATE`, para poder
  re-ejecutar el script de procedimientos sin romper permisos ya
  otorgados sobre ellos.

## Endpoints de la API

Base: `/api/`

### `POST /api/inscripciones/registrar/`
Registra la inscripción de un empleado.

**Body:**
```json
{ "documento": "1000000001", "evento_id": 1, "categoria_id": 1 }
```

**Respuestas:**
| Código | Cuándo |
|---|---|
| `201 Created` | Inscripción registrada |
| `400 Bad Request` | Parámetros inválidos/faltantes |
| `403 Forbidden` | Cargo no autorizado o ciudad no permitida |
| `404 Not Found` | Empleado o categoría inexistentes |
| `409 Conflict` | Inscripciones cerradas, duplicada o cupo agotado |

### `GET /api/inscripciones/`
Lista inscripciones. Filtros (todos opcionales, combinables):
`?empleado=<documento>&ciudad=<nombre>&categoria=<nombre>&fecha=<YYYY-MM-DD>&evento=<id>`

### `GET /api/eventos/<evento_id>/ganadores/`
Ganadores del 1° al 10° puesto. Filtro opcional `?categoria_id=<id>`.
Cada resultado incluye `es_podio` (`true` para los 3 primeros puestos).

### `GET /api/eventos/<evento_id>/estadisticas/`
Devuelve:
- `total_inscripciones_asesores`
- `inscripciones_por_categoria_ciudad` (detalle por categoría y ciudad)
- `intentos_empleados_no_autorizados` (cargo no autorizado + ciudad no permitida)
- `intentos_inscripcion_duplicada`
- `detalle_intentos_rechazados` (conteo por cada motivo)

### `PATCH /api/eventos/<evento_id>/fecha/` — extra mile, opcional
Cambia la fecha del evento. Solo empleados con cargo **Director**.

**Body:**
```json
{ "fecha_evento": "2026-12-15", "documento_solicitante": "2000000001" }
```
`403 Forbidden` si el solicitante no es Director; `404 Not Found` si el
empleado o el evento no existen.

## Panel de administración

`/admin/` permite explorar los datos (requiere crear un superusuario, ver
`SETUP.md`). No es un requisito de la prueba; se incluye como utilidad de
inspección, no reemplaza a la API REST.

## Pruebas

Pruebas automatizadas con `pytest` + `pytest-django`, cubriendo los
principales casos de éxito y error descritos en el enunciado (empleado
inexistente, cargo no autorizado, ciudad no permitida, categoría
inexistente, inscripción duplicada, inscripciones cerradas, cupo agotado, y
los endpoints de ganadores/estadísticas/actualización de fecha). Ver
`SETUP.md` para cómo ejecutarlas.

## Extra mile

Se implementó el endpoint opcional de actualización de fecha del evento,
restringido a cargo Director, validado tanto en la API como en el
procedimiento almacenado (doble barrera).

## Supuestos y decisiones de diseño

El enunciado deja algunos puntos abiertos a interpretación. Estas fueron
las decisiones tomadas, para que se puedan contrastar con lo que se
esperaba:

- **Cupo por categoría, no un único cupo global del evento.** El
  enunciado dice "el concurso tiene un límite de participantes" (en
  general) pero también "que exista disponibilidad de cupos" al validar
  una inscripción puntual. Se interpretó que cada categoría de cada
  evento tiene su propio cupo (`EventoCategoria.cupo_maximo`), porque es
  el escenario más realista (no tendría sentido, por ejemplo, que
  llenar Canto le quite cupo a Baile) y porque permite además que un
  mismo empleado se inscriba en varias categorías distintas (el
  enunciado dice explícitamente "que no exista una inscripción previa
  del mismo empleado **en la categoría**", lo que confirma que sí puede
  inscribirse en más de una). Si la intención era un único cupo global
  para todo el evento, el cambio es puntual: mover `cupo_maximo` de
  `EventoCategoria` a `Evento` y ajustar el `WHERE` de la validación de
  cupo en `sp_RegistrarInscripcion`.

- **Invocación de procedimientos almacenados desde Django.** La
  restricción "no se permite construir consultas SQL directamente
  mediante strings desde el código de Django" se interpretó como: no
  armar el *texto* de una consulta concatenando/interpolando valores
  variables (lo que abre paso a inyección SQL y acopla lógica de negocio
  en Python). `concursos/services.py` sí ejecuta texto SQL fijo (`EXEC
  nombre_procedimiento ...`) porque Django no tiene una API nativa para
  invocar procedimientos almacenados con parámetros de salida, pero ese
  texto es 100% estático y nunca cambia según el request — solo los
  *valores* viajan, y siempre como parámetros enlazados (`%s`), nunca
  interpolados en el string. Es el patrón estándar para este stack
  (Django + `mssql-django`/`pyodbc`). El resto de la aplicación (el
  listado/filtro de inscripciones) sí usa el ORM sin ningún SQL escrito
  a mano. Si se esperaba una interpretación más estricta (cero texto SQL
  en Python, incluso para invocar procedimientos), avísame y lo ajusto.

- **Motivos de rechazo registrados en `IntentoInscripcion`.** El
  enunciado pide registrar "empleado no autorizado" y "doble
  inscripción". Se registran también los demás rechazos (empleado
  inexistente, categoría inexistente, inscripciones cerradas, cupo
  agotado) en la misma tabla, con un motivo específico — es un
  superconjunto de lo pedido, útil para auditoría, y no cambia el
  cálculo de las estadísticas requeridas.

## Limitaciones conocidas

- **El proyecto no se ejecutó de punta a punta.** Este entorno de
  desarrollo no tiene SQL Server, Django ni acceso a red para
  instalarlos, así que no pude correr `pytest`, `manage.py runserver`
  ni los scripts SQL contra un servidor real. Se verificó que todo el
  código Python compila sin errores de sintaxis y se revisó a mano la
  lógica T-SQL, pero **antes de entregarlo** corre `pytest` siguiendo
  `SETUP.md` para confirmar que todo pasa en tu entorno — es el paso
  que me faltó poder hacer yo mismo.
- El historial de Git tiene commits agrupados por capa (esquema, app,
  vistas, tests, docs) en lugar de reflejar el orden real en que
  normalmente se desarrollaría esto de forma incremental con commits
  más pequeños.
