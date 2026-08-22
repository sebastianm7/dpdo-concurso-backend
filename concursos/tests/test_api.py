from datetime import date, timedelta

import pytest
from rest_framework.test import APIClient

from concursos.models import Categoria, Empleado, EventoCategoria


@pytest.fixture
def client():
    return APIClient()


@pytest.mark.django_db
def test_post_inscripcion_exitosa_devuelve_201(client, escenario_basico):
    respuesta = client.post(
        '/api/inscripciones/registrar/',
        {
            'documento': escenario_basico['empleado_valido'].documento,
            'evento_id': escenario_basico['evento'].evento_id,
            'categoria_id': escenario_basico['categoria'].categoria_id,
        },
        format='json',
    )
    assert respuesta.status_code == 201
    assert respuesta.data['estado'] == 'CONFIRMADA'


@pytest.mark.django_db
def test_post_inscripcion_empleado_inexistente_devuelve_404(client, escenario_basico):
    respuesta = client.post(
        '/api/inscripciones/registrar/',
        {
            'documento': '0000000000',
            'evento_id': escenario_basico['evento'].evento_id,
            'categoria_id': escenario_basico['categoria'].categoria_id,
        },
        format='json',
    )
    assert respuesta.status_code == 404
    assert respuesta.data['codigo'] == 'EMPLEADO_NO_EXISTE'


@pytest.mark.django_db
def test_post_inscripcion_cargo_no_autorizado_devuelve_403(client, escenario_basico):
    respuesta = client.post(
        '/api/inscripciones/registrar/',
        {
            'documento': escenario_basico['empleado_cargo_no_valido'].documento,
            'evento_id': escenario_basico['evento'].evento_id,
            'categoria_id': escenario_basico['categoria'].categoria_id,
        },
        format='json',
    )
    assert respuesta.status_code == 403
    assert respuesta.data['codigo'] == 'CARGO_NO_AUTORIZADO'


@pytest.mark.django_db
def test_post_inscripcion_ciudad_no_permitida_devuelve_403(client, escenario_basico):
    respuesta = client.post(
        '/api/inscripciones/registrar/',
        {
            'documento': escenario_basico['empleado_ciudad_no_valida'].documento,
            'evento_id': escenario_basico['evento'].evento_id,
            'categoria_id': escenario_basico['categoria'].categoria_id,
        },
        format='json',
    )
    assert respuesta.status_code == 403
    assert respuesta.data['codigo'] == 'CIUDAD_NO_PERMITIDA'


@pytest.mark.django_db
def test_post_inscripcion_categoria_inexistente_devuelve_404(client, escenario_basico):
    respuesta = client.post(
        '/api/inscripciones/registrar/',
        {
            'documento': escenario_basico['empleado_valido'].documento,
            'evento_id': escenario_basico['evento'].evento_id,
            'categoria_id': 99999,
        },
        format='json',
    )
    assert respuesta.status_code == 404
    assert respuesta.data['codigo'] == 'CATEGORIA_INEXISTENTE'


@pytest.mark.django_db
def test_post_inscripcion_duplicada_devuelve_409(client, escenario_basico):
    payload = {
        'documento': escenario_basico['empleado_valido'].documento,
        'evento_id': escenario_basico['evento'].evento_id,
        'categoria_id': escenario_basico['categoria'].categoria_id,
    }
    client.post('/api/inscripciones/registrar/', payload, format='json')
    respuesta = client.post('/api/inscripciones/registrar/', payload, format='json')
    assert respuesta.status_code == 409
    assert respuesta.data['codigo'] == 'INSCRIPCION_DUPLICADA'


@pytest.mark.django_db
def test_post_inscripcion_cupo_agotado_devuelve_409(client, escenario_basico):
    asesor = escenario_basico['asesor']
    bogota = escenario_basico['ciudad_bogota']
    empleado_2 = Empleado.objects.create(documento='8000000001', nombres='X', apellidos='Y', cargo=asesor, ciudad=bogota)
    empleado_3 = Empleado.objects.create(documento='8000000002', nombres='W', apellidos='Z', cargo=asesor, ciudad=bogota)

    for empleado in (escenario_basico['empleado_valido'], empleado_2):
        client.post(
            '/api/inscripciones/registrar/',
            {
                'documento': empleado.documento,
                'evento_id': escenario_basico['evento'].evento_id,
                'categoria_id': escenario_basico['categoria'].categoria_id,
            },
            format='json',
        )

    respuesta = client.post(
        '/api/inscripciones/registrar/',
        {
            'documento': empleado_3.documento,
            'evento_id': escenario_basico['evento'].evento_id,
            'categoria_id': escenario_basico['categoria'].categoria_id,
        },
        format='json',
    )
    assert respuesta.status_code == 409
    assert respuesta.data['codigo'] == 'CUPO_AGOTADO'


@pytest.mark.django_db
def test_post_inscripcion_parametros_invalidos_devuelve_400(client):
    respuesta = client.post('/api/inscripciones/registrar/', {'documento': ''}, format='json')
    assert respuesta.status_code == 400


@pytest.mark.django_db
def test_listar_inscripciones_filtra_por_ciudad(client, escenario_basico):
    client.post(
        '/api/inscripciones/registrar/',
        {
            'documento': escenario_basico['empleado_valido'].documento,
            'evento_id': escenario_basico['evento'].evento_id,
            'categoria_id': escenario_basico['categoria'].categoria_id,
        },
        format='json',
    )

    respuesta = client.get('/api/inscripciones/', {'ciudad': 'Bogotá'})
    assert respuesta.status_code == 200
    assert respuesta.data['count'] == 1

    respuesta_otra_ciudad = client.get('/api/inscripciones/', {'ciudad': 'Medellín'})
    assert respuesta_otra_ciudad.data['count'] == 0


@pytest.mark.django_db
def test_ganadores_evento_inexistente_devuelve_404(client):
    respuesta = client.get('/api/eventos/99999/ganadores/')
    assert respuesta.status_code == 404


@pytest.mark.django_db
def test_estadisticas_evento_devuelve_200(client, escenario_basico):
    respuesta = client.get(f"/api/eventos/{escenario_basico['evento'].evento_id}/estadisticas/")
    assert respuesta.status_code == 200
    assert 'intentos_empleados_no_autorizados' in respuesta.data


@pytest.mark.django_db
def test_actualizar_fecha_evento_no_autorizado_devuelve_403(client, escenario_basico):
    respuesta = client.patch(
        f"/api/eventos/{escenario_basico['evento'].evento_id}/fecha/",
        {
            'fecha_evento': str(date.today() + timedelta(days=45)),
            'documento_solicitante': escenario_basico['empleado_valido'].documento,
        },
        format='json',
    )
    assert respuesta.status_code == 403


@pytest.mark.django_db
def test_actualizar_fecha_evento_director_devuelve_200(client, escenario_basico):
    respuesta = client.patch(
        f"/api/eventos/{escenario_basico['evento'].evento_id}/fecha/",
        {
            'fecha_evento': str(date.today() + timedelta(days=45)),
            'documento_solicitante': escenario_basico['empleado_cargo_no_valido'].documento,
        },
        format='json',
    )
    assert respuesta.status_code == 200
