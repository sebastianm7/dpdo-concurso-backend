-- =============================================================
-- populate_database.sql
-- Datos de prueba para el concurso de asesores DPDO.
-- Requiere que 01_schema.sql y 02_stored_procedures.sql ya se
-- hayan ejecutado sobre una base de datos NUEVA.
--
-- Cubre:
--   - Empleados de Medellín y Bogotá (y de otra ciudad no válida)
--   - Asesores y empleados con otros cargos (Director, Analista)
--   - Inscripciones en las 3 categorías
--   - Inscripciones duplicadas (registradas vía IntentoInscripcion)
--   - Intentos de empleados no autorizados (cargo y ciudad)
--   - Resultados y ganadores del concurso
-- =============================================================

-- =========================================================
-- Ciudades
-- =========================================================
INSERT INTO Ciudad (nombre, permite_concurso) VALUES
    ('Bogotá',   1),
    ('Medellín', 1),
    ('Cali',     0),   -- ciudad no habilitada para el concurso
    ('Barranquilla', 0);
GO

-- =========================================================
-- Cargos
-- =========================================================
INSERT INTO Cargo (nombre) VALUES
    ('Asesor'),
    ('Director'),
    ('Analista'),
    ('Coordinador');
GO

-- =========================================================
-- Categorías
-- =========================================================
INSERT INTO Categoria (nombre) VALUES
    ('Canto'),
    ('Baile'),
    ('Ilustración');
GO

-- =========================================================
-- Evento (dentro de plazo de inscripción: fecha futura > 3 días)
-- =========================================================
INSERT INTO Evento (nombre, fecha_evento, dias_cierre_previo, estado)
VALUES ('Concurso de Talentos DPDO 2026', DATEADD(DAY, 30, CAST(GETDATE() AS DATE)), 3, 'ACTIVO');
GO

-- Evento adicional ya cerrado (para probar el escenario "inscripciones cerradas")
INSERT INTO Evento (nombre, fecha_evento, dias_cierre_previo, estado)
VALUES ('Concurso de Talentos DPDO 2025 (cerrado)', DATEADD(DAY, 1, CAST(GETDATE() AS DATE)), 3, 'ACTIVO');
GO

-- =========================================================
-- EventoCategoria (categorías habilitadas + cupos del evento activo)
-- =========================================================
DECLARE @EventoActivo INT = (SELECT evento_id FROM Evento WHERE nombre = 'Concurso de Talentos DPDO 2026');
DECLARE @EventoCerrado INT = (SELECT evento_id FROM Evento WHERE nombre LIKE 'Concurso de Talentos DPDO 2025%');

DECLARE @Canto INT = (SELECT categoria_id FROM Categoria WHERE nombre = 'Canto');
DECLARE @Baile INT = (SELECT categoria_id FROM Categoria WHERE nombre = 'Baile');
DECLARE @Ilustracion INT = (SELECT categoria_id FROM Categoria WHERE nombre = 'Ilustración');

INSERT INTO EventoCategoria (evento_id, categoria_id, cupo_maximo) VALUES
    (@EventoActivo, @Canto, 3),        -- cupo pequeño a propósito, para poder probar "cupo agotado"
    (@EventoActivo, @Baile, 10),
    (@EventoActivo, @Ilustracion, 10),
    (@EventoCerrado, @Canto, 10);
GO

-- =========================================================
-- Empleados
-- =========================================================
DECLARE @Asesor INT = (SELECT cargo_id FROM Cargo WHERE nombre = 'Asesor');
DECLARE @Director INT = (SELECT cargo_id FROM Cargo WHERE nombre = 'Director');
DECLARE @Analista INT = (SELECT cargo_id FROM Cargo WHERE nombre = 'Analista');

DECLARE @Bogota INT = (SELECT ciudad_id FROM Ciudad WHERE nombre = 'Bogotá');
DECLARE @Medellin INT = (SELECT ciudad_id FROM Ciudad WHERE nombre = 'Medellín');
DECLARE @Cali INT = (SELECT ciudad_id FROM Ciudad WHERE nombre = 'Cali');

-- Asesores de Bogotá (elegibles)
INSERT INTO Empleado (documento, nombres, apellidos, email, cargo_id, ciudad_id) VALUES
    ('1000000001', 'Ana',     'Pérez',    'ana.perez@dpdo.com',     @Asesor, @Bogota),
    ('1000000002', 'Carlos',  'Ramírez',  'carlos.ramirez@dpdo.com',@Asesor, @Bogota),
    ('1000000003', 'Diana',   'Torres',   'diana.torres@dpdo.com',  @Asesor, @Bogota),
    ('1000000004', 'Felipe',  'Gómez',    'felipe.gomez@dpdo.com',  @Asesor, @Bogota),
    ('1000000005', 'Gloria',  'Salazar',  'gloria.salazar@dpdo.com',@Asesor, @Bogota);

-- Asesores de Medellín (elegibles)
INSERT INTO Empleado (documento, nombres, apellidos, email, cargo_id, ciudad_id) VALUES
    ('1000000006', 'Héctor',  'Londoño',  'hector.londono@dpdo.com',@Asesor, @Medellin),
    ('1000000007', 'Isabel',  'Marín',    'isabel.marin@dpdo.com',  @Asesor, @Medellin),
    ('1000000008', 'Jorge',   'Vélez',    'jorge.velez@dpdo.com',   @Asesor, @Medellin),
    ('1000000009', 'Karen',   'Restrepo', 'karen.restrepo@dpdo.com',@Asesor, @Medellin),
    ('1000000010','Luis',     'Zapata',   'luis.zapata@dpdo.com',   @Asesor, @Medellin);

-- Empleados con otros cargos en Bogotá/Medellín (NO elegibles por cargo)
INSERT INTO Empleado (documento, nombres, apellidos, email, cargo_id, ciudad_id) VALUES
    ('2000000001', 'Mónica',  'Cárdenas', 'monica.cardenas@dpdo.com', @Director, @Bogota),
    ('2000000002', 'Nicolás', 'Ospina',   'nicolas.ospina@dpdo.com',  @Analista, @Medellin);

-- Asesor de una ciudad NO habilitada (NO elegible por ciudad)
INSERT INTO Empleado (documento, nombres, apellidos, email, cargo_id, ciudad_id) VALUES
    ('3000000001', 'Olga',    'Herrera',  'olga.herrera@dpdo.com', @Asesor, @Cali);

-- Empleado inactivo (para probar validación de "empleado inexistente/no habilitado")
INSERT INTO Empleado (documento, nombres, apellidos, email, cargo_id, ciudad_id, activo) VALUES
    ('4000000001', 'Pablo',   'Suárez',   'pablo.suarez@dpdo.com', @Asesor, @Bogota, 0);
GO

-- =========================================================
-- Inscripciones válidas (usando el procedimiento almacenado,
-- igual que lo haría la API, para dejar el flujo completo
-- validado y con datos consistentes)
-- =========================================================
DECLARE @EventoActivo INT = (SELECT evento_id FROM Evento WHERE nombre = 'Concurso de Talentos DPDO 2026');
DECLARE @Canto INT = (SELECT categoria_id FROM Categoria WHERE nombre = 'Canto');
DECLARE @Baile INT = (SELECT categoria_id FROM Categoria WHERE nombre = 'Baile');
DECLARE @Ilustracion INT = (SELECT categoria_id FROM Categoria WHERE nombre = 'Ilustración');

DECLARE @Resultado NVARCHAR(40), @InscripcionId INT;

-- Categoría Canto (cupo_maximo = 3): 3 inscripciones válidas + 1 que agota el cupo
EXEC sp_RegistrarInscripcion '1000000001', @EventoActivo, @Canto, @Resultado OUTPUT, @InscripcionId OUTPUT; -- OK
EXEC sp_RegistrarInscripcion '1000000002', @EventoActivo, @Canto, @Resultado OUTPUT, @InscripcionId OUTPUT; -- OK
EXEC sp_RegistrarInscripcion '1000000006', @EventoActivo, @Canto, @Resultado OUTPUT, @InscripcionId OUTPUT; -- OK (cupo lleno: 3/3)
EXEC sp_RegistrarInscripcion '1000000007', @EventoActivo, @Canto, @Resultado OUTPUT, @InscripcionId OUTPUT; -- CUPO_AGOTADO (queda como intento)

-- Categoría Baile
EXEC sp_RegistrarInscripcion '1000000003', @EventoActivo, @Baile, @Resultado OUTPUT, @InscripcionId OUTPUT; -- OK
EXEC sp_RegistrarInscripcion '1000000004', @EventoActivo, @Baile, @Resultado OUTPUT, @InscripcionId OUTPUT; -- OK
EXEC sp_RegistrarInscripcion '1000000008', @EventoActivo, @Baile, @Resultado OUTPUT, @InscripcionId OUTPUT; -- OK
EXEC sp_RegistrarInscripcion '1000000009', @EventoActivo, @Baile, @Resultado OUTPUT, @InscripcionId OUTPUT; -- OK

-- Categoría Ilustración
EXEC sp_RegistrarInscripcion '1000000005', @EventoActivo, @Ilustracion, @Resultado OUTPUT, @InscripcionId OUTPUT; -- OK
EXEC sp_RegistrarInscripcion '1000000010', @EventoActivo, @Ilustracion, @Resultado OUTPUT, @InscripcionId OUTPUT; -- OK

-- =========================================================
-- Escenarios de RECHAZO (quedan registrados en IntentoInscripcion)
-- =========================================================

-- Inscripción duplicada: 1000000001 ya está inscrito en Canto
EXEC sp_RegistrarInscripcion '1000000001', @EventoActivo, @Canto, @Resultado OUTPUT, @InscripcionId OUTPUT; -- INSCRIPCION_DUPLICADA

-- Empleado no autorizado por cargo (Director / Analista)
EXEC sp_RegistrarInscripcion '2000000001', @EventoActivo, @Baile, @Resultado OUTPUT, @InscripcionId OUTPUT; -- CARGO_NO_AUTORIZADO
EXEC sp_RegistrarInscripcion '2000000002', @EventoActivo, @Ilustracion, @Resultado OUTPUT, @InscripcionId OUTPUT; -- CARGO_NO_AUTORIZADO

-- Empleado no autorizado por ciudad (Cali)
EXEC sp_RegistrarInscripcion '3000000001', @EventoActivo, @Canto, @Resultado OUTPUT, @InscripcionId OUTPUT; -- CIUDAD_NO_PERMITIDA

-- Empleado inexistente / inactivo
EXEC sp_RegistrarInscripcion '9999999999', @EventoActivo, @Canto, @Resultado OUTPUT, @InscripcionId OUTPUT; -- EMPLEADO_NO_EXISTE
EXEC sp_RegistrarInscripcion '4000000001', @EventoActivo, @Canto, @Resultado OUTPUT, @InscripcionId OUTPUT; -- EMPLEADO_NO_EXISTE (inactivo)

-- Categoría inexistente
EXEC sp_RegistrarInscripcion '1000000003', @EventoActivo, 9999, @Resultado OUTPUT, @InscripcionId OUTPUT; -- CATEGORIA_INEXISTENTE
GO

-- =========================================================
-- Resultados / ganadores (categoría Baile, 4 inscritos: se
-- registran los 4 puestos disponibles como ejemplo)
-- =========================================================
DECLARE @EvCatBaile INT = (
    SELECT ec.evento_categoria_id
    FROM EventoCategoria ec
    JOIN Evento ev ON ev.evento_id = ec.evento_id
    JOIN Categoria c ON c.categoria_id = ec.categoria_id
    WHERE ev.nombre = 'Concurso de Talentos DPDO 2026' AND c.nombre = 'Baile'
);

INSERT INTO Resultado (evento_categoria_id, inscripcion_id, puesto, puntaje)
SELECT @EvCatBaile, i.inscripcion_id,
       ROW_NUMBER() OVER (ORDER BY i.inscripcion_id),
       100 - (ROW_NUMBER() OVER (ORDER BY i.inscripcion_id) * 5)
FROM Inscripcion i
WHERE i.evento_categoria_id = @EvCatBaile AND i.estado = 'CONFIRMADA';
GO

-- Resultados también para Canto (cupo agotado: 3/3), para poder
-- probar el endpoint de ganadores en más de una categoría.
DECLARE @EvCatCanto INT = (
    SELECT ec.evento_categoria_id
    FROM EventoCategoria ec
    JOIN Evento ev ON ev.evento_id = ec.evento_id
    JOIN Categoria c ON c.categoria_id = ec.categoria_id
    WHERE ev.nombre = 'Concurso de Talentos DPDO 2026' AND c.nombre = 'Canto'
);

INSERT INTO Resultado (evento_categoria_id, inscripcion_id, puesto, puntaje)
SELECT @EvCatCanto, i.inscripcion_id,
       ROW_NUMBER() OVER (ORDER BY i.inscripcion_id),
       100 - (ROW_NUMBER() OVER (ORDER BY i.inscripcion_id) * 5)
FROM Inscripcion i
WHERE i.evento_categoria_id = @EvCatCanto AND i.estado = 'CONFIRMADA';
GO
