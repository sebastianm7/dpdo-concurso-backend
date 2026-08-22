"""
Capa de servicios: llama a los procedimientos almacenados de SQL Server
para toda la lógica de negocio con validaciones o agregaciones
(inscripción, ganadores, estadísticas, actualización de fecha del
evento).

Estas funciones son la ÚNICA parte del código que ejecuta SQL directo,
y siempre lo hace con parámetros enlazados (placeholders %s), nunca
concatenando valores en el texto de la consulta. El nombre del
procedimiento es literal y fijo en el código; el dato variable siempre
viaja como parámetro.
"""
from django.db import connection


def registrar_inscripcion(documento, evento_id, categoria_id):
    """
    Ejecuta sp_RegistrarInscripcion.

    Devuelve una tupla (codigo_resultado, inscripcion_id).
    inscripcion_id es None si el código de resultado no es 'OK'.
    """
    with connection.cursor() as cursor:
        cursor.execute(
            """
            DECLARE @Resultado NVARCHAR(40), @NuevaInscripcionId INT;
            EXEC sp_RegistrarInscripcion
                @Documento = %s,
                @EventoId = %s,
                @CategoriaId = %s,
                @ResultadoCodigo = @Resultado OUTPUT,
                @InscripcionId = @NuevaInscripcionId OUTPUT;
            SELECT @Resultado, @NuevaInscripcionId;
            """,
            [documento, evento_id, categoria_id],
        )
        row = cursor.fetchone()
        return row[0], row[1]


def obtener_ganadores(evento_id, categoria_id=None):
    """Ejecuta sp_ObtenerGanadores y devuelve una lista de diccionarios."""
    with connection.cursor() as cursor:
        cursor.execute(
            'EXEC sp_ObtenerGanadores @EventoId = %s, @CategoriaId = %s',
            [evento_id, categoria_id],
        )
        columnas = [col[0] for col in cursor.description]
        return [dict(zip(columnas, fila)) for fila in cursor.fetchall()]


def estadisticas_inscripciones_asesores(evento_id):
    """Ejecuta sp_EstadisticasInscripcionesAsesores."""
    with connection.cursor() as cursor:
        cursor.execute(
            'EXEC sp_EstadisticasInscripcionesAsesores @EventoId = %s',
            [evento_id],
        )
        columnas = [col[0] for col in cursor.description]
        return [dict(zip(columnas, fila)) for fila in cursor.fetchall()]


def estadisticas_intentos_rechazados(evento_id=None):
    """Ejecuta sp_EstadisticasIntentosRechazados."""
    with connection.cursor() as cursor:
        cursor.execute(
            'EXEC sp_EstadisticasIntentosRechazados @EventoId = %s',
            [evento_id],
        )
        columnas = [col[0] for col in cursor.description]
        return [dict(zip(columnas, fila)) for fila in cursor.fetchall()]


def actualizar_fecha_evento(evento_id, nueva_fecha, documento_solicitante):
    """
    Ejecuta sp_ActualizarFechaEvento (extra mile).

    Devuelve el código de resultado: OK, EMPLEADO_NO_EXISTE,
    NO_AUTORIZADO o EVENTO_NO_EXISTE.
    """
    with connection.cursor() as cursor:
        cursor.execute(
            """
            DECLARE @Resultado NVARCHAR(40);
            EXEC sp_ActualizarFechaEvento
                @EventoId = %s,
                @NuevaFecha = %s,
                @DocumentoSolicitante = %s,
                @ResultadoCodigo = @Resultado OUTPUT;
            SELECT @Resultado;
            """,
            [evento_id, nueva_fecha, documento_solicitante],
        )
        row = cursor.fetchone()
        return row[0]
