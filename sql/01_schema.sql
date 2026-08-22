-- =============================================================
-- 01_schema.sql
-- Esquema relacional (3FN) del concurso de asesores DPDO.
-- Ejecutar ya conectado a la base de datos DPDO_Concurso
-- (ver 00_create_database.sql).
--
-- Entidades:
--   Ciudad, Cargo, Empleado, Categoria, Evento, EventoCategoria,
--   Inscripcion, IntentoInscripcion, Resultado
--
-- Notas de diseño (3FN):
--   - Cada tabla tiene una llave primaria propia (IDENTITY).
--   - Ningún atributo no clave depende de otro atributo no clave
--     (p.ej. la ciudad y el cargo del empleado no se repiten en
--     Inscripcion; se llega a ellos vía Empleado).
--   - EventoCategoria evita repetir el cupo_maximo o la fecha del
--     evento por cada inscripción, y permite que un mismo evento
--     tenga varias categorías, cada una con su propio cupo.
--   - IntentoInscripcion es una tabla de auditoría de intentos
--     rechazados, requerida para las estadísticas del punto 3.
-- =============================================================

-- =========================================================
-- Ciudad
-- =========================================================
CREATE TABLE Ciudad (
    ciudad_id           INT IDENTITY(1,1) NOT NULL,
    nombre               NVARCHAR(100)     NOT NULL,
    permite_concurso     BIT               NOT NULL DEFAULT 0,
    CONSTRAINT PK_Ciudad PRIMARY KEY (ciudad_id),
    CONSTRAINT UQ_Ciudad_Nombre UNIQUE (nombre)
);
GO

-- =========================================================
-- Cargo
-- =========================================================
CREATE TABLE Cargo (
    cargo_id     INT IDENTITY(1,1) NOT NULL,
    nombre        NVARCHAR(50)      NOT NULL,
    CONSTRAINT PK_Cargo PRIMARY KEY (cargo_id),
    CONSTRAINT UQ_Cargo_Nombre UNIQUE (nombre)
);
GO

-- =========================================================
-- Empleado
-- =========================================================
CREATE TABLE Empleado (
    empleado_id      INT IDENTITY(1,1) NOT NULL,
    documento         NVARCHAR(20)      NOT NULL,
    nombres           NVARCHAR(100)     NOT NULL,
    apellidos         NVARCHAR(100)     NOT NULL,
    email             NVARCHAR(150)     NULL,
    cargo_id          INT               NOT NULL,
    ciudad_id         INT               NOT NULL,
    activo            BIT               NOT NULL DEFAULT 1,
    fecha_creacion    DATETIME2         NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_Empleado PRIMARY KEY (empleado_id),
    CONSTRAINT UQ_Empleado_Documento UNIQUE (documento),
    CONSTRAINT FK_Empleado_Cargo FOREIGN KEY (cargo_id) REFERENCES Cargo(cargo_id),
    CONSTRAINT FK_Empleado_Ciudad FOREIGN KEY (ciudad_id) REFERENCES Ciudad(ciudad_id)
);
GO
CREATE INDEX IX_Empleado_Cargo ON Empleado(cargo_id);
CREATE INDEX IX_Empleado_Ciudad ON Empleado(ciudad_id);
GO

-- =========================================================
-- Categoria
-- =========================================================
CREATE TABLE Categoria (
    categoria_id  INT IDENTITY(1,1) NOT NULL,
    nombre         NVARCHAR(50)      NOT NULL,
    CONSTRAINT PK_Categoria PRIMARY KEY (categoria_id),
    CONSTRAINT UQ_Categoria_Nombre UNIQUE (nombre)
);
GO

-- =========================================================
-- Evento
-- =========================================================
CREATE TABLE Evento (
    evento_id            INT IDENTITY(1,1) NOT NULL,
    nombre                NVARCHAR(150)     NOT NULL,
    fecha_evento          DATE              NOT NULL,
    dias_cierre_previo    INT               NOT NULL DEFAULT 3,
    estado                NVARCHAR(20)      NOT NULL DEFAULT 'ACTIVO',
    fecha_creacion        DATETIME2         NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_Evento PRIMARY KEY (evento_id),
    CONSTRAINT CK_Evento_Estado CHECK (estado IN ('ACTIVO','CERRADO','CANCELADO')),
    CONSTRAINT CK_Evento_DiasCierre CHECK (dias_cierre_previo >= 0)
);
GO
CREATE INDEX IX_Evento_Fecha ON Evento(fecha_evento);
GO

-- =========================================================
-- EventoCategoria (categorías habilitadas por evento + cupo)
-- =========================================================
CREATE TABLE EventoCategoria (
    evento_categoria_id  INT IDENTITY(1,1) NOT NULL,
    evento_id             INT               NOT NULL,
    categoria_id          INT               NOT NULL,
    cupo_maximo           INT               NOT NULL,
    CONSTRAINT PK_EventoCategoria PRIMARY KEY (evento_categoria_id),
    CONSTRAINT FK_EvCat_Evento FOREIGN KEY (evento_id) REFERENCES Evento(evento_id),
    CONSTRAINT FK_EvCat_Categoria FOREIGN KEY (categoria_id) REFERENCES Categoria(categoria_id),
    CONSTRAINT UQ_EvCat_Evento_Categoria UNIQUE (evento_id, categoria_id),
    CONSTRAINT CK_EvCat_Cupo CHECK (cupo_maximo > 0)
);
GO
CREATE INDEX IX_EvCat_Evento ON EventoCategoria(evento_id);
CREATE INDEX IX_EvCat_Categoria ON EventoCategoria(categoria_id);
GO

-- =========================================================
-- Inscripcion
-- =========================================================
CREATE TABLE Inscripcion (
    inscripcion_id       INT IDENTITY(1,1) NOT NULL,
    empleado_id           INT               NOT NULL,
    evento_categoria_id   INT               NOT NULL,
    fecha_inscripcion     DATETIME2         NOT NULL DEFAULT SYSUTCDATETIME(),
    estado                NVARCHAR(20)      NOT NULL DEFAULT 'CONFIRMADA',
    CONSTRAINT PK_Inscripcion PRIMARY KEY (inscripcion_id),
    CONSTRAINT FK_Inscripcion_Empleado FOREIGN KEY (empleado_id) REFERENCES Empleado(empleado_id),
    CONSTRAINT FK_Inscripcion_EvCat FOREIGN KEY (evento_categoria_id) REFERENCES EventoCategoria(evento_categoria_id),
    CONSTRAINT UQ_Inscripcion_Empleado_Categoria UNIQUE (empleado_id, evento_categoria_id),
    CONSTRAINT CK_Inscripcion_Estado CHECK (estado IN ('CONFIRMADA','CANCELADA'))
);
GO
-- Cubre filtros por empleado, por evento/categoria y por fecha (punto 3, "Consulta de inscripciones")
CREATE INDEX IX_Inscripcion_EvCat ON Inscripcion(evento_categoria_id);
CREATE INDEX IX_Inscripcion_Empleado ON Inscripcion(empleado_id);
CREATE INDEX IX_Inscripcion_Fecha ON Inscripcion(fecha_inscripcion);
GO

-- =========================================================
-- IntentoInscripcion (auditoría de intentos rechazados)
-- =========================================================
CREATE TABLE IntentoInscripcion (
    intento_id            INT IDENTITY(1,1) NOT NULL,
    documento_ingresado    NVARCHAR(20)      NOT NULL,
    empleado_id            INT               NULL,
    evento_categoria_id    INT               NULL,
    motivo_rechazo         NVARCHAR(40)      NOT NULL,
    fecha_intento          DATETIME2         NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_IntentoInscripcion PRIMARY KEY (intento_id),
    CONSTRAINT FK_Intento_Empleado FOREIGN KEY (empleado_id) REFERENCES Empleado(empleado_id),
    CONSTRAINT FK_Intento_EvCat FOREIGN KEY (evento_categoria_id) REFERENCES EventoCategoria(evento_categoria_id),
    CONSTRAINT CK_Intento_Motivo CHECK (motivo_rechazo IN (
        'EMPLEADO_NO_EXISTE',
        'CARGO_NO_AUTORIZADO',
        'CIUDAD_NO_PERMITIDA',
        'CATEGORIA_INEXISTENTE',
        'INSCRIPCIONES_CERRADAS',
        'INSCRIPCION_DUPLICADA',
        'CUPO_AGOTADO'
    ))
);
GO
-- Soporta las estadísticas del punto 3 (conteo por motivo de rechazo)
CREATE INDEX IX_Intento_Motivo ON IntentoInscripcion(motivo_rechazo);
CREATE INDEX IX_Intento_Fecha ON IntentoInscripcion(fecha_intento);
GO

-- =========================================================
-- Resultado (ganadores por categoría/evento)
-- =========================================================
CREATE TABLE Resultado (
    resultado_id           INT IDENTITY(1,1) NOT NULL,
    evento_categoria_id     INT               NOT NULL,
    inscripcion_id          INT               NOT NULL,
    puesto                  INT               NOT NULL,
    puntaje                 DECIMAL(5,2)      NULL,
    CONSTRAINT PK_Resultado PRIMARY KEY (resultado_id),
    CONSTRAINT FK_Resultado_EvCat FOREIGN KEY (evento_categoria_id) REFERENCES EventoCategoria(evento_categoria_id),
    CONSTRAINT FK_Resultado_Inscripcion FOREIGN KEY (inscripcion_id) REFERENCES Inscripcion(inscripcion_id),
    CONSTRAINT UQ_Resultado_EvCat_Puesto UNIQUE (evento_categoria_id, puesto),
    CONSTRAINT UQ_Resultado_EvCat_Inscripcion UNIQUE (evento_categoria_id, inscripcion_id),
    CONSTRAINT CK_Resultado_Puesto CHECK (puesto BETWEEN 1 AND 10)
);
GO
-- Cubre la consulta de ganadores ordenados por puesto (punto 3, "Ganadores")
CREATE INDEX IX_Resultado_EvCat_Puesto ON Resultado(evento_categoria_id, puesto);
GO
