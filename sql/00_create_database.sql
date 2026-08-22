-- =============================================================
-- 00_create_database.sql
-- Crea la base de datos del concurso de asesores DPDO.
-- Ejecutar UNA sola vez, de forma manual, contra el servidor.
-- Los demás scripts (01, 02, populate) se ejecutan ya conectados
-- a esta base de datos.
-- =============================================================

IF DB_ID('DPDO_Concurso') IS NULL
BEGIN
    CREATE DATABASE DPDO_Concurso;
END
GO
