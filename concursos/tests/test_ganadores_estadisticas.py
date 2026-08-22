import pytest

from concursos import services
from concursos.models import Empleado, Inscripcion, Resultado


@pytest.mark.django_db
def test_ganadores_ordenados_por_puesto(escenario_basico):
    asesor = escenario_basico['asesor']
    bogota = escenario_basico['ciudad_bogota']
    evento_categoria = escenario_basico['evento_categoria']
    evento_categoria.cupo_maximo = 10
    evento_categoria.save()

    empleados = [
        Empleado.objects.create(documento=f'700000000{i}', nombres=f'Persona{i}', apellidos='Test', cargo=asesor, ciudad=bogota)
        for i in range(3)
    ]

    inscripciones = []
    for empleado in empleados:
        codigo, inscripcion_id = services.registrar_inscripcion(
            empleado.documento, escenario_basico['evento'].evento_id, escenario_basico['categoria'].categoria_id
        )
        assert codigo == 'OK'
        inscripciones.append(Inscripcion.objects.get(pk=inscripcion_id))

    # Puesto 1 para el último inscrito, para comprobar que el orden lo da 'puesto' y no el orden de inserción
    Resultado.objects.create(evento_categoria=evento_categoria, inscripcion=inscripciones[2], puesto=1, puntaje=98)
    Resultado.objects.create(evento_categoria=evento_categoria, inscripcion=inscripciones[0], puesto=2, puntaje=95)
    Resultado.objects.create(evento_categoria=evento_categoria, inscripcion=inscripciones[1], puesto=3, puntaje=90)

    ganadores = services.obtener_ganadores(escenario_basico['evento'].evento_id, escenario_basico['categoria'].categoria_id)

    assert [g['puesto'] for g in ganadores] == [1, 2, 3]
    assert ganadores[0]['documento'] == empleados[2].documento
    assert ganadores[0]['es_podio'] == 1
    assert ganadores[1]['es_podio'] == 1
    assert ganadores[2]['es_podio'] == 1


@pytest.mark.django_db
def test_ganadores_filtra_por_categoria(escenario_basico):
    from concursos.models import Categoria, EventoCategoria

    baile = Categoria.objects.create(nombre='Baile')
    evento_categoria_baile = EventoCategoria.objects.create(
        evento=escenario_basico['evento'], categoria=baile, cupo_maximo=5
    )

    empleado = Empleado.objects.create(
        documento='7100000001', nombres='Sofía', apellidos='Ríos',
        cargo=escenario_basico['asesor'], ciudad=escenario_basico['ciudad_bogota'],
    )
    codigo, inscripcion_id = services.registrar_inscripcion(
        empleado.documento, escenario_basico['evento'].evento_id, baile.categoria_id
    )
    assert codigo == 'OK'
    Resultado.objects.create(
        evento_categoria=evento_categoria_baile, inscripcion_id=inscripcion_id, puesto=1, puntaje=99
    )

    # Sin filtro de categoría, deben verse ganadores de Baile (y no haber de Canto porque no se registraron)
    ganadores_todos = services.obtener_ganadores(escenario_basico['evento'].evento_id)
    assert any(g['categoria_nombre'] == 'Baile' for g in ganadores_todos)

    # Filtrando por categoria_id de Canto no debe traer resultados de Baile
    ganadores_canto = services.obtener_ganadores(
        escenario_basico['evento'].evento_id, escenario_basico['categoria'].categoria_id
    )
    assert all(g['categoria_nombre'] == 'Canto' for g in ganadores_canto)


@pytest.mark.django_db
def test_estadisticas_inscripciones_por_categoria_y_ciudad(escenario_basico):
    asesor = escenario_basico['asesor']
    bogota = escenario_basico['ciudad_bogota']

    empleado_1 = Empleado.objects.create(documento='7200000001', nombres='A', apellidos='B', cargo=asesor, ciudad=bogota)
    empleado_2 = Empleado.objects.create(documento='7200000002', nombres='C', apellidos='D', cargo=asesor, ciudad=bogota)

    services.registrar_inscripcion(empleado_1.documento, escenario_basico['evento'].evento_id, escenario_basico['categoria'].categoria_id)
    services.registrar_inscripcion(empleado_2.documento, escenario_basico['evento'].evento_id, escenario_basico['categoria'].categoria_id)

    stats = services.estadisticas_inscripciones_asesores(escenario_basico['evento'].evento_id)
    fila = next(s for s in stats if s['categoria'] == 'Canto' and s['ciudad'] == 'Bogotá')
    assert fila['total_inscripciones'] == 2


@pytest.mark.django_db
def test_estadisticas_intentos_rechazados_por_motivo(escenario_basico):
    # Cargo no autorizado
    services.registrar_inscripcion(
        escenario_basico['empleado_cargo_no_valido'].documento,
        escenario_basico['evento'].evento_id,
        escenario_basico['categoria'].categoria_id,
    )
    # Ciudad no permitida
    services.registrar_inscripcion(
        escenario_basico['empleado_ciudad_no_valida'].documento,
        escenario_basico['evento'].evento_id,
        escenario_basico['categoria'].categoria_id,
    )
    # Inscripción válida y luego duplicada
    services.registrar_inscripcion(
        escenario_basico['empleado_valido'].documento,
        escenario_basico['evento'].evento_id,
        escenario_basico['categoria'].categoria_id,
    )
    services.registrar_inscripcion(
        escenario_basico['empleado_valido'].documento,
        escenario_basico['evento'].evento_id,
        escenario_basico['categoria'].categoria_id,
    )

    stats = services.estadisticas_intentos_rechazados(escenario_basico['evento'].evento_id)
    por_motivo = {s['motivo_rechazo']: s['total'] for s in stats}

    assert por_motivo.get('CARGO_NO_AUTORIZADO') == 1
    assert por_motivo.get('CIUDAD_NO_PERMITIDA') == 1
    assert por_motivo.get('INSCRIPCION_DUPLICADA') == 1


@pytest.mark.django_db
def test_actualizar_fecha_evento_solo_director(escenario_basico):
    from datetime import date, timedelta

    nueva_fecha = date.today() + timedelta(days=60)

    # Un Asesor no puede
    codigo = services.actualizar_fecha_evento(
        escenario_basico['evento'].evento_id, nueva_fecha, escenario_basico['empleado_valido'].documento
    )
    assert codigo == 'NO_AUTORIZADO'

    # Un Director sí puede
    codigo = services.actualizar_fecha_evento(
        escenario_basico['evento'].evento_id, nueva_fecha, escenario_basico['empleado_cargo_no_valido'].documento
    )
    assert codigo == 'OK'

    escenario_basico['evento'].refresh_from_db()
    assert escenario_basico['evento'].fecha_evento == nueva_fecha
