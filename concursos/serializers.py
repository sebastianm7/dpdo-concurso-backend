from rest_framework import serializers

from .models import Inscripcion


class InscripcionCreateSerializer(serializers.Serializer):
    """Datos de entrada para registrar una inscripción."""

    documento = serializers.CharField(max_length=20)
    evento_id = serializers.IntegerField(min_value=1)
    categoria_id = serializers.IntegerField(min_value=1)


class InscripcionSerializer(serializers.ModelSerializer):
    """Representación de una inscripción para consulta/listado."""

    empleado_documento = serializers.CharField(source='empleado.documento', read_only=True)
    empleado_nombre = serializers.SerializerMethodField()
    ciudad = serializers.CharField(source='empleado.ciudad.nombre', read_only=True)
    categoria = serializers.CharField(source='evento_categoria.categoria.nombre', read_only=True)
    evento = serializers.CharField(source='evento_categoria.evento.nombre', read_only=True)
    evento_id = serializers.IntegerField(source='evento_categoria.evento_id', read_only=True)

    class Meta:
        model = Inscripcion
        fields = [
            'inscripcion_id',
            'empleado_documento',
            'empleado_nombre',
            'ciudad',
            'categoria',
            'evento',
            'evento_id',
            'fecha_inscripcion',
            'estado',
        ]

    def get_empleado_nombre(self, obj):
        return f'{obj.empleado.nombres} {obj.empleado.apellidos}'


class GanadorSerializer(serializers.Serializer):
    """Representa una fila devuelta por sp_ObtenerGanadores."""

    evento_id = serializers.IntegerField()
    evento_nombre = serializers.CharField()
    categoria_id = serializers.IntegerField()
    categoria_nombre = serializers.CharField()
    puesto = serializers.IntegerField()
    es_podio = serializers.SerializerMethodField()
    empleado_id = serializers.IntegerField()
    nombres = serializers.CharField()
    apellidos = serializers.CharField()
    documento = serializers.CharField()
    ciudad = serializers.CharField()
    puntaje = serializers.DecimalField(max_digits=5, decimal_places=2, allow_null=True)

    def get_es_podio(self, obj):
        return bool(obj['es_podio'])


class ActualizarFechaEventoSerializer(serializers.Serializer):
    """Datos de entrada para el endpoint extra (cambio de fecha del evento)."""

    fecha_evento = serializers.DateField()
    documento_solicitante = serializers.CharField(max_length=20)
