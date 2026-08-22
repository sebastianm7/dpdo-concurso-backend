from django.contrib import admin

from .models import (
    Cargo,
    Categoria,
    Ciudad,
    Empleado,
    Evento,
    EventoCategoria,
    IntentoInscripcion,
    Inscripcion,
    Resultado,
)


@admin.register(Ciudad)
class CiudadAdmin(admin.ModelAdmin):
    list_display = ('ciudad_id', 'nombre', 'permite_concurso')


@admin.register(Cargo)
class CargoAdmin(admin.ModelAdmin):
    list_display = ('cargo_id', 'nombre')


@admin.register(Empleado)
class EmpleadoAdmin(admin.ModelAdmin):
    list_display = ('empleado_id', 'documento', 'nombres', 'apellidos', 'cargo', 'ciudad', 'activo')
    list_filter = ('cargo', 'ciudad', 'activo')
    search_fields = ('documento', 'nombres', 'apellidos')


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ('categoria_id', 'nombre')


@admin.register(Evento)
class EventoAdmin(admin.ModelAdmin):
    list_display = ('evento_id', 'nombre', 'fecha_evento', 'dias_cierre_previo', 'estado')
    list_filter = ('estado',)


@admin.register(EventoCategoria)
class EventoCategoriaAdmin(admin.ModelAdmin):
    list_display = ('evento_categoria_id', 'evento', 'categoria', 'cupo_maximo')
    list_filter = ('evento', 'categoria')


@admin.register(Inscripcion)
class InscripcionAdmin(admin.ModelAdmin):
    list_display = ('inscripcion_id', 'empleado', 'evento_categoria', 'fecha_inscripcion', 'estado')
    list_filter = ('estado', 'evento_categoria')
    search_fields = ('empleado__documento', 'empleado__nombres', 'empleado__apellidos')


@admin.register(IntentoInscripcion)
class IntentoInscripcionAdmin(admin.ModelAdmin):
    list_display = ('intento_id', 'documento_ingresado', 'motivo_rechazo', 'fecha_intento')
    list_filter = ('motivo_rechazo',)


@admin.register(Resultado)
class ResultadoAdmin(admin.ModelAdmin):
    list_display = ('resultado_id', 'evento_categoria', 'puesto', 'puntaje')
    list_filter = ('evento_categoria',)
