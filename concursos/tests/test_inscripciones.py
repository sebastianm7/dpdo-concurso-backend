from datetime import date, timedelta

import pytest

from concursos import services
from concursos.models import Categoria, Empleado, Evento, EventoCategoria


@pytest.mark.django_db
def test_inscripcion_exitosa(escenario_basico):
    codigo, inscripcion_id = services.registrar_inscripcion(
        documento=escenario_basico['empleado_valido'].documento,
        evento_id=escenario_basico['evento'].evento_id,
        categoria_id=escenario_basico['categoria'].categoria_id,
    )
    assert codigo == 'OK'
    assert inscripcion_id is not None


@pytest.mark.django_db
def test_empleado_inexistente(escenario_basico):
    codigo, inscripcion_id = services.registrar_inscripcion(
        documento='9999999999',
        evento_id=escenario_basico['evento'].evento_id,
        categoria_id=escenario_basico['categoria'].categoria_id,
    )
    assert codigo == 'EMPLEADO_NO_EXISTE'
    assert inscripcion_id is None


@pytest.mark.django_db
def test_empleado_inactivo_se_trata_como_inexistente(escenario_basico):
    inactivo = Empleado.objects.create(
        documento='5000000001',
        nombres='Pablo',
        apellidos='Suárez',
        cargo=escenario_basico['asesor'],
        ciudad=escenario_basico['ciudad_bogota'],
        activo=False,
    )
    codigo, _ = services.registrar_inscripcion(
        documento=inactivo.documento,
        evento_id=escenario_basico['evento'].evento_id,
        categoria_id=escenario_basico['categoria'].categoria_id,
    )
    assert codigo == 'EMPLEADO_NO_EXISTE'


@pytest.mark.django_db
def test_cargo_no_autorizado(escenario_basico):
    codigo, _ = services.registrar_inscripcion(
        documento=escenario_basico['empleado_cargo_no_valido'].documento,
        evento_id=escenario_basico['evento'].evento_id,
        categoria_id=escenario_basico['categoria'].categoria_id,
    )
    assert codigo == 'CARGO_NO_AUTORIZADO'


@pytest.mark.django_db
def test_ciudad_no_permitida(escenario_basico):
    codigo, _ = services.registrar_inscripcion(
        documento=escenario_basico['empleado_ciudad_no_valida'].documento,
        evento_id=escenario_basico['evento'].evento_id,
        categoria_id=escenario_basico['categoria'].categoria_id,
    )
    assert codigo == 'CIUDAD_NO_PERMITIDA'


@pytest.mark.django_db
def test_categoria_inexistente(escenario_basico):
    codigo, _ = services.registrar_inscripcion(
        documento=escenario_basico['empleado_valido'].documento,
        evento_id=escenario_basico['evento'].evento_id,
        categoria_id=99999,
    )
    assert codigo == 'CATEGORIA_INEXISTENTE'


@pytest.mark.django_db
def test_inscripcion_duplicada(escenario_basico):
    services.registrar_inscripcion(
        documento=escenario_basico['empleado_valido'].documento,
        evento_id=escenario_basico['evento'].evento_id,
        categoria_id=escenario_basico['categoria'].categoria_id,
    )
    codigo, inscripcion_id = services.registrar_inscripcion(
        documento=escenario_basico['empleado_valido'].documento,
        evento_id=escenario_basico['evento'].evento_id,
        categoria_id=escenario_basico['categoria'].categoria_id,
    )
    assert codigo == 'INSCRIPCION_DUPLICADA'
    assert inscripcion_id is None


@pytest.mark.django_db
def test_cupo_agotado(escenario_basico):
    asesor = escenario_basico['asesor']
    bogota = escenario_basico['ciudad_bogota']

    empleado_2 = Empleado.objects.create(documento='1000000004', nombres='Marta', apellidos='López', cargo=asesor, ciudad=bogota)
    empleado_3 = Empleado.objects.create(documento='1000000005', nombres='Pedro', apellidos='Díaz', cargo=asesor, ciudad=bogota)

    # cupo_maximo = 2 en el escenario básico
    services.registrar_inscripcion(escenario_basico['empleado_valido'].documento, escenario_basico['evento'].evento_id, escenario_basico['categoria'].categoria_id)
    services.registrar_inscripcion(empleado_2.documento, escenario_basico['evento'].evento_id, escenario_basico['categoria'].categoria_id)

    codigo, _ = services.registrar_inscripcion(
        empleado_3.documento, escenario_basico['evento'].evento_id, escenario_basico['categoria'].categoria_id
    )
    assert codigo == 'CUPO_AGOTADO'


@pytest.mark.django_db
def test_inscripciones_cerradas_por_proximidad_al_evento(escenario_basico):
    """El evento es en 1 día, con cierre 3 días antes -> ya deberían estar cerradas."""
    baile = Categoria.objects.create(nombre='Baile')
    evento_cercano = Evento.objects.create(
        nombre='Evento cercano', fecha_evento=date.today() + timedelta(days=1), dias_cierre_previo=3
    )
    evento_categoria = EventoCategoria.objects.create(evento=evento_cercano, categoria=baile, cupo_maximo=5)

    codigo, _ = services.registrar_inscripcion(
        escenario_basico['empleado_valido'].documento, evento_cercano.evento_id, baile.categoria_id
    )
    assert codigo == 'INSCRIPCIONES_CERRADAS'
    assert evento_categoria.cupo_maximo == 5  # solo para evitar warning de variable no usada


@pytest.mark.django_db
def test_intentos_rechazados_quedan_registrados(escenario_basico):
    from concursos.models import IntentoInscripcion

    services.registrar_inscripcion(
        documento=escenario_basico['empleado_cargo_no_valido'].documento,
        evento_id=escenario_basico['evento'].evento_id,
        categoria_id=escenario_basico['categoria'].categoria_id,
    )

    intento = IntentoInscripcion.objects.get(documento_ingresado=escenario_basico['empleado_cargo_no_valido'].documento)
    assert intento.motivo_rechazo == 'CARGO_NO_AUTORIZADO'
