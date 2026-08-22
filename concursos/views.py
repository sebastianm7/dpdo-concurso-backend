import django_filters
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .models import Evento, Inscripcion
from .serializers import (
    ActualizarFechaEventoSerializer,
    GanadorSerializer,
    InscripcionCreateSerializer,
    InscripcionSerializer,
)

# Mapeo de códigos de resultado de negocio -> código HTTP
RESULTADO_HTTP = {
    'OK': status.HTTP_201_CREATED,
    'EMPLEADO_NO_EXISTE': status.HTTP_404_NOT_FOUND,
    'CARGO_NO_AUTORIZADO': status.HTTP_403_FORBIDDEN,
    'CIUDAD_NO_PERMITIDA': status.HTTP_403_FORBIDDEN,
    'CATEGORIA_INEXISTENTE': status.HTTP_404_NOT_FOUND,
    'INSCRIPCIONES_CERRADAS': status.HTTP_409_CONFLICT,
    'INSCRIPCION_DUPLICADA': status.HTTP_409_CONFLICT,
    'CUPO_AGOTADO': status.HTTP_409_CONFLICT,
}

RESULTADO_MENSAJE = {
    'EMPLEADO_NO_EXISTE': 'El empleado indicado no existe o está inactivo.',
    'CARGO_NO_AUTORIZADO': 'Solo los empleados con cargo de Asesor pueden participar.',
    'CIUDAD_NO_PERMITIDA': 'Solo empleados de Medellín o Bogotá pueden participar.',
    'CATEGORIA_INEXISTENTE': 'La categoría indicada no existe para este evento.',
    'INSCRIPCIONES_CERRADAS': 'Las inscripciones para este evento están cerradas.',
    'INSCRIPCION_DUPLICADA': 'El empleado ya está inscrito en esta categoría.',
    'CUPO_AGOTADO': 'No hay cupos disponibles para esta categoría.',
}


class InscripcionCreateView(APIView):
    """POST /api/inscripciones/registrar/ — registra una inscripción."""

    def post(self, request):
        serializer = InscripcionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        codigo, inscripcion_id = services.registrar_inscripcion(
            documento=data['documento'],
            evento_id=data['evento_id'],
            categoria_id=data['categoria_id'],
        )

        if codigo == 'OK':
            inscripcion = Inscripcion.objects.select_related(
                'empleado', 'empleado__ciudad', 'evento_categoria__categoria', 'evento_categoria__evento'
            ).get(pk=inscripcion_id)
            return Response(InscripcionSerializer(inscripcion).data, status=status.HTTP_201_CREATED)

        return Response(
            {'codigo': codigo, 'detalle': RESULTADO_MENSAJE.get(codigo, 'Error al procesar la inscripción.')},
            status=RESULTADO_HTTP.get(codigo, status.HTTP_400_BAD_REQUEST),
        )


class InscripcionFilter(django_filters.FilterSet):
    """Filtros mínimos requeridos: empleado, ciudad, categoría y fecha."""

    empleado = django_filters.CharFilter(field_name='empleado__documento')
    ciudad = django_filters.CharFilter(field_name='empleado__ciudad__nombre', lookup_expr='iexact')
    categoria = django_filters.CharFilter(field_name='evento_categoria__categoria__nombre', lookup_expr='iexact')
    fecha = django_filters.DateFilter(field_name='fecha_inscripcion', lookup_expr='date')
    evento = django_filters.NumberFilter(field_name='evento_categoria__evento_id')

    class Meta:
        model = Inscripcion
        fields = ['empleado', 'ciudad', 'categoria', 'fecha', 'evento']


class InscripcionListView(generics.ListAPIView):
    """GET /api/inscripciones/?empleado=&ciudad=&categoria=&fecha=&evento="""

    serializer_class = InscripcionSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_class = InscripcionFilter

    def get_queryset(self):
        return Inscripcion.objects.select_related(
            'empleado', 'empleado__ciudad', 'evento_categoria__categoria', 'evento_categoria__evento'
        ).order_by('-fecha_inscripcion')


class GanadoresView(APIView):
    """GET /api/eventos/<evento_id>/ganadores/?categoria_id= — top 1 a 10 por categoría."""

    def get(self, request, evento_id):
        get_object_or_404(Evento, pk=evento_id)

        categoria_id = request.query_params.get('categoria_id')
        if categoria_id is not None:
            try:
                categoria_id = int(categoria_id)
            except ValueError:
                return Response(
                    {'detalle': 'categoria_id debe ser un número entero.'}, status=status.HTTP_400_BAD_REQUEST
                )

        resultados = services.obtener_ganadores(evento_id, categoria_id)
        return Response(GanadorSerializer(resultados, many=True).data)


class EstadisticasView(APIView):
    """GET /api/eventos/<evento_id>/estadisticas/"""

    def get(self, request, evento_id):
        get_object_or_404(Evento, pk=evento_id)

        inscripciones_por_categoria_ciudad = services.estadisticas_inscripciones_asesores(evento_id)
        intentos = services.estadisticas_intentos_rechazados(evento_id)

        no_autorizados = sum(
            i['total'] for i in intentos if i['motivo_rechazo'] in ('CARGO_NO_AUTORIZADO', 'CIUDAD_NO_PERMITIDA')
        )
        duplicados = sum(i['total'] for i in intentos if i['motivo_rechazo'] == 'INSCRIPCION_DUPLICADA')

        return Response(
            {
                'total_inscripciones_asesores': sum(
                    i['total_inscripciones'] for i in inscripciones_por_categoria_ciudad
                ),
                'inscripciones_por_categoria_ciudad': inscripciones_por_categoria_ciudad,
                'intentos_empleados_no_autorizados': no_autorizados,
                'intentos_inscripcion_duplicada': duplicados,
                'detalle_intentos_rechazados': intentos,
            }
        )


class ActualizarFechaEventoView(APIView):
    """
    PATCH /api/eventos/<evento_id>/fecha/  — extra mile, opcional.
    Restringido a empleados con cargo Director (validado también en la BD).
    """

    def patch(self, request, evento_id):
        serializer = ActualizarFechaEventoSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        codigo = services.actualizar_fecha_evento(
            evento_id=evento_id,
            nueva_fecha=data['fecha_evento'],
            documento_solicitante=data['documento_solicitante'],
        )

        if codigo == 'OK':
            evento = get_object_or_404(Evento, pk=evento_id)
            return Response({'evento_id': evento.evento_id, 'fecha_evento': evento.fecha_evento})

        mensajes = {
            'EMPLEADO_NO_EXISTE': ('El empleado solicitante no existe o está inactivo.', status.HTTP_404_NOT_FOUND),
            'NO_AUTORIZADO': ('Solo empleados con cargo de Director pueden modificar la fecha.', status.HTTP_403_FORBIDDEN),
            'EVENTO_NO_EXISTE': ('El evento indicado no existe.', status.HTTP_404_NOT_FOUND),
        }
        detalle, http_code = mensajes.get(codigo, ('Error al actualizar el evento.', status.HTTP_400_BAD_REQUEST))
        return Response({'codigo': codigo, 'detalle': detalle}, status=http_code)
