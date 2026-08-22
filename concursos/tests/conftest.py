from datetime import date, timedelta

import pytest

from concursos.models import Cargo, Categoria, Ciudad, Empleado, Evento, EventoCategoria


@pytest.fixture
def escenario_basico(db):
    """
    Escenario de datos reutilizable:
      - Ciudades: Bogotá y Medellín (habilitadas), Cali (no habilitada)
      - Cargos: Asesor, Director
      - Categoría: Canto, con cupo_maximo = 2
      - Evento activo, dentro de plazo de inscripción
      - 3 empleados: uno válido, uno con cargo no autorizado,
        uno con ciudad no permitida
    """
    bogota = Ciudad.objects.create(nombre='Bogotá', permite_concurso=True)
    Ciudad.objects.create(nombre='Medellín', permite_concurso=True)
    cali = Ciudad.objects.create(nombre='Cali', permite_concurso=False)

    asesor = Cargo.objects.create(nombre='Asesor')
    director = Cargo.objects.create(nombre='Director')

    canto = Categoria.objects.create(nombre='Canto')

    evento = Evento.objects.create(
        nombre='Concurso DPDO 2026',
        fecha_evento=date.today() + timedelta(days=30),
        dias_cierre_previo=3,
    )
    evento_categoria = EventoCategoria.objects.create(evento=evento, categoria=canto, cupo_maximo=2)

    empleado_valido = Empleado.objects.create(
        documento='1000000001', nombres='Ana', apellidos='Pérez', cargo=asesor, ciudad=bogota
    )
    empleado_cargo_no_valido = Empleado.objects.create(
        documento='1000000002', nombres='Luis', apellidos='Gómez', cargo=director, ciudad=bogota
    )
    empleado_ciudad_no_valida = Empleado.objects.create(
        documento='1000000003', nombres='Carlos', apellidos='Ruiz', cargo=asesor, ciudad=cali
    )

    return {
        'evento': evento,
        'categoria': canto,
        'evento_categoria': evento_categoria,
        'asesor': asesor,
        'ciudad_bogota': bogota,
        'empleado_valido': empleado_valido,
        'empleado_cargo_no_valido': empleado_cargo_no_valido,
        'empleado_ciudad_no_valida': empleado_ciudad_no_valida,
    }
