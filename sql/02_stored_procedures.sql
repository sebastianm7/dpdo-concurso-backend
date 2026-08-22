-- =============================================================
-- 02_stored_procedures.sql
-- Procedimientos almacenados del concurso de asesores DPDO.
-- Ejecutar ya conectado a la base de datos DPDO_Concurso,
-- después de 01_schema.sql.
-- =============================================================

-- =============================================================
-- sp_RegistrarInscripcion
--
-- Valida y registra la inscripción de un empleado en una
-- categoría de un evento. Toda la lógica de negocio se ejecuta
-- dentro de una transacción con bloqueos (UPDLOCK/HOLDLOCK) para
-- evitar condiciones de carrera en cupos e inscripciones
-- duplicadas ante solicitudes concurrentes.
--
-- Los intentos rechazados quedan registrados en
-- IntentoInscripcion para alimentar las estadísticas.
--
-- @ResultadoCodigo (OUTPUT) uno de:
--   OK, EMPLEADO_NO_EXISTE, CATEGORIA_INEXISTENTE,
--   CARGO_NO_AUTORIZADO, CIUDAD_NO_PERMITIDA,
--   INSCRIPCIONES_CERRADAS, INSCRIPCION_DUPLICADA, CUPO_AGOTADO
-- =============================================================
CREATE OR ALTER PROCEDURE sp_RegistrarInscripcion
    @Documento          NVARCHAR(20),
    @EventoId           INT,
    @CategoriaId        INT,
    @ResultadoCodigo    NVARCHAR(40) OUTPUT,
    @InscripcionId      INT OUTPUT
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    DECLARE @EmpleadoId INT, @CargoNombre NVARCHAR(50), @CiudadPermite BIT;
    DECLARE @EventoCategoriaId INT, @CupoMaximo INT, @FechaEvento DATE,
            @DiasCierre INT, @EstadoEvento NVARCHAR(20);
    DECLARE @InscritosActuales INT, @YaInscrito INT;

    SET @InscripcionId = NULL;

    BEGIN TRANSACTION;

    -- 1. El empleado debe existir y estar activo
    SELECT
        @EmpleadoId = e.empleado_id,
        @CargoNombre = c.nombre,
        @CiudadPermite = ci.permite_concurso
    FROM Empleado e
    JOIN Cargo c  ON c.cargo_id  = e.cargo_id
    JOIN Ciudad ci ON ci.ciudad_id = e.ciudad_id
    WHERE e.documento = @Documento AND e.activo = 1;

    IF @EmpleadoId IS NULL
    BEGIN
        INSERT INTO IntentoInscripcion(documento_ingresado, empleado_id, evento_categoria_id, motivo_rechazo)
        VALUES (@Documento, NULL, NULL, 'EMPLEADO_NO_EXISTE');
        SET @ResultadoCodigo = 'EMPLEADO_NO_EXISTE';
        COMMIT TRANSACTION;
        RETURN;
    END

    -- 2. La categoría debe existir dentro del evento indicado
    SELECT
        @EventoCategoriaId = ec.evento_categoria_id,
        @CupoMaximo = ec.cupo_maximo,
        @FechaEvento = ev.fecha_evento,
        @DiasCierre = ev.dias_cierre_previo,
        @EstadoEvento = ev.estado
    FROM EventoCategoria ec
    JOIN Evento ev ON ev.evento_id = ec.evento_id
    WHERE ec.evento_id = @EventoId AND ec.categoria_id = @CategoriaId;

    IF @EventoCategoriaId IS NULL
    BEGIN
        INSERT INTO IntentoInscripcion(documento_ingresado, empleado_id, evento_categoria_id, motivo_rechazo)
        VALUES (@Documento, @EmpleadoId, NULL, 'CATEGORIA_INEXISTENTE');
        SET @ResultadoCodigo = 'CATEGORIA_INEXISTENTE';
        COMMIT TRANSACTION;
        RETURN;
    END

    -- 3. Solo empleados con cargo "Asesor" y de Bogotá/Medellín pueden participar
    IF @CargoNombre <> 'Asesor'
    BEGIN
        INSERT INTO IntentoInscripcion(documento_ingresado, empleado_id, evento_categoria_id, motivo_rechazo)
        VALUES (@Documento, @EmpleadoId, @EventoCategoriaId, 'CARGO_NO_AUTORIZADO');
        SET @ResultadoCodigo = 'CARGO_NO_AUTORIZADO';
        COMMIT TRANSACTION;
        RETURN;
    END

    IF @CiudadPermite = 0
    BEGIN
        INSERT INTO IntentoInscripcion(documento_ingresado, empleado_id, evento_categoria_id, motivo_rechazo)
        VALUES (@Documento, @EmpleadoId, @EventoCategoriaId, 'CIUDAD_NO_PERMITIDA');
        SET @ResultadoCodigo = 'CIUDAD_NO_PERMITIDA';
        COMMIT TRANSACTION;
        RETURN;
    END

    -- 4. El evento debe estar activo y dentro del plazo de inscripción
    --    (cierran 3 días -- dias_cierre_previo -- antes del evento)
    IF @EstadoEvento <> 'ACTIVO' OR CAST(SYSUTCDATETIME() AS DATE) > DATEADD(DAY, -@DiasCierre, @FechaEvento)
    BEGIN
        INSERT INTO IntentoInscripcion(documento_ingresado, empleado_id, evento_categoria_id, motivo_rechazo)
        VALUES (@Documento, @EmpleadoId, @EventoCategoriaId, 'INSCRIPCIONES_CERRADAS');
        SET @ResultadoCodigo = 'INSCRIPCIONES_CERRADAS';
        COMMIT TRANSACTION;
        RETURN;
    END

    -- 5. No debe existir una inscripción previa del mismo empleado en la categoría
    SELECT @YaInscrito = COUNT(*)
    FROM Inscripcion WITH (UPDLOCK, HOLDLOCK)
    WHERE empleado_id = @EmpleadoId
      AND evento_categoria_id = @EventoCategoriaId
      AND estado = 'CONFIRMADA';

    IF @YaInscrito > 0
    BEGIN
        INSERT INTO IntentoInscripcion(documento_ingresado, empleado_id, evento_categoria_id, motivo_rechazo)
        VALUES (@Documento, @EmpleadoId, @EventoCategoriaId, 'INSCRIPCION_DUPLICADA');
        SET @ResultadoCodigo = 'INSCRIPCION_DUPLICADA';
        COMMIT TRANSACTION;
        RETURN;
    END

    -- 6. Debe existir disponibilidad de cupos
    SELECT @InscritosActuales = COUNT(*)
    FROM Inscripcion WITH (UPDLOCK, HOLDLOCK)
    WHERE evento_categoria_id = @EventoCategoriaId
      AND estado = 'CONFIRMADA';

    IF @InscritosActuales >= @CupoMaximo
    BEGIN
        INSERT INTO IntentoInscripcion(documento_ingresado, empleado_id, evento_categoria_id, motivo_rechazo)
        VALUES (@Documento, @EmpleadoId, @EventoCategoriaId, 'CUPO_AGOTADO');
        SET @ResultadoCodigo = 'CUPO_AGOTADO';
        COMMIT TRANSACTION;
        RETURN;
    END

    -- 7. Todo validado: registrar la inscripción
    INSERT INTO Inscripcion(empleado_id, evento_categoria_id)
    VALUES (@EmpleadoId, @EventoCategoriaId);

    SET @InscripcionId = SCOPE_IDENTITY();
    SET @ResultadoCodigo = 'OK';

    COMMIT TRANSACTION;
END
GO


-- =============================================================
-- sp_ObtenerGanadores
--
-- Devuelve los ganadores de una o todas las categorías de un
-- evento, del primer al décimo puesto, marcando el podio
-- (puestos 1 a 3) con la columna es_podio.
-- =============================================================
CREATE OR ALTER PROCEDURE sp_ObtenerGanadores
    @EventoId       INT,
    @CategoriaId    INT = NULL
AS
BEGIN
    SET NOCOUNT ON;

    SELECT
        ec.evento_id,
        ev.nombre                                    AS evento_nombre,
        cat.categoria_id,
        cat.nombre                                    AS categoria_nombre,
        r.puesto,
        CASE WHEN r.puesto <= 3 THEN 1 ELSE 0 END     AS es_podio,
        e.empleado_id,
        e.nombres,
        e.apellidos,
        e.documento,
        ci.nombre                                     AS ciudad,
        r.puntaje
    FROM Resultado r
    JOIN EventoCategoria ec ON ec.evento_categoria_id = r.evento_categoria_id
    JOIN Evento ev           ON ev.evento_id = ec.evento_id
    JOIN Categoria cat       ON cat.categoria_id = ec.categoria_id
    JOIN Inscripcion i       ON i.inscripcion_id = r.inscripcion_id
    JOIN Empleado e          ON e.empleado_id = i.empleado_id
    JOIN Ciudad ci           ON ci.ciudad_id = e.ciudad_id
    WHERE ec.evento_id = @EventoId
      AND (@CategoriaId IS NULL OR cat.categoria_id = @CategoriaId)
    ORDER BY cat.nombre, r.puesto;
END
GO


-- =============================================================
-- sp_EstadisticasInscripcionesAsesores
--
-- Cantidad de inscripciones confirmadas por categoría y ciudad
-- para un evento determinado.
-- =============================================================
CREATE OR ALTER PROCEDURE sp_EstadisticasInscripcionesAsesores
    @EventoId   INT
AS
BEGIN
    SET NOCOUNT ON;

    SELECT
        cat.categoria_id,
        cat.nombre        AS categoria,
        ci.ciudad_id,
        ci.nombre          AS ciudad,
        COUNT(*)           AS total_inscripciones
    FROM Inscripcion i
    JOIN EventoCategoria ec ON ec.evento_categoria_id = i.evento_categoria_id
    JOIN Categoria cat       ON cat.categoria_id = ec.categoria_id
    JOIN Empleado e          ON e.empleado_id = i.empleado_id
    JOIN Ciudad ci           ON ci.ciudad_id = e.ciudad_id
    WHERE ec.evento_id = @EventoId
      AND i.estado = 'CONFIRMADA'
    GROUP BY cat.categoria_id, cat.nombre, ci.ciudad_id, ci.nombre
    ORDER BY cat.nombre, ci.nombre;
END
GO


-- =============================================================
-- sp_EstadisticasIntentosRechazados
--
-- Cantidad de intentos rechazados agrupados por motivo, para un
-- evento determinado (o para todos si @EventoId es NULL).
-- Alimenta tanto "intentos de empleados no autorizados" como
-- "intentos de doble inscripción" (el llamador agrupa los
-- motivos CARGO_NO_AUTORIZADO / CIUDAD_NO_PERMITIDA como "no
-- autorizados").
-- =============================================================
CREATE OR ALTER PROCEDURE sp_EstadisticasIntentosRechazados
    @EventoId   INT = NULL
AS
BEGIN
    SET NOCOUNT ON;

    SELECT
        ii.motivo_rechazo,
        COUNT(*) AS total
    FROM IntentoInscripcion ii
    LEFT JOIN EventoCategoria ec ON ec.evento_categoria_id = ii.evento_categoria_id
    WHERE @EventoId IS NULL
       OR ec.evento_id = @EventoId
       OR (ii.evento_categoria_id IS NULL AND @EventoId IS NOT NULL)
    GROUP BY ii.motivo_rechazo
    ORDER BY ii.motivo_rechazo;
END
GO


-- =============================================================
-- sp_ActualizarFechaEvento  (Extra mile - opcional)
--
-- Permite modificar la fecha de un evento. Restringido a
-- empleados con cargo "Director". La validación de autorización
-- se hace también en la base de datos, como segunda barrera
-- además de la que aplica la API.
--
-- @ResultadoCodigo (OUTPUT) uno de:
--   OK, EMPLEADO_NO_EXISTE, NO_AUTORIZADO, EVENTO_NO_EXISTE
-- =============================================================
CREATE OR ALTER PROCEDURE sp_ActualizarFechaEvento
    @EventoId               INT,
    @NuevaFecha              DATE,
    @DocumentoSolicitante    NVARCHAR(20),
    @ResultadoCodigo         NVARCHAR(40) OUTPUT
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @CargoNombre NVARCHAR(50);

    SELECT @CargoNombre = c.nombre
    FROM Empleado e
    JOIN Cargo c ON c.cargo_id = e.cargo_id
    WHERE e.documento = @DocumentoSolicitante AND e.activo = 1;

    IF @CargoNombre IS NULL
    BEGIN
        SET @ResultadoCodigo = 'EMPLEADO_NO_EXISTE';
        RETURN;
    END

    IF @CargoNombre <> 'Director'
    BEGIN
        SET @ResultadoCodigo = 'NO_AUTORIZADO';
        RETURN;
    END

    IF NOT EXISTS (SELECT 1 FROM Evento WHERE evento_id = @EventoId)
    BEGIN
        SET @ResultadoCodigo = 'EVENTO_NO_EXISTE';
        RETURN;
    END

    UPDATE Evento SET fecha_evento = @NuevaFecha WHERE evento_id = @EventoId;
    SET @ResultadoCodigo = 'OK';
END
GO
