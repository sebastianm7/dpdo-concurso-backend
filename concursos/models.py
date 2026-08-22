"""
Modelos del concurso de talentos DPDO.

IMPORTANTE: managed = False en todos los modelos. El esquema real de
la base de datos lo crean los scripts en sql/ (01_schema.sql), no las
migraciones de Django. Estos modelos son un mapeo 1:1 de esas tablas
para poder usar el ORM en lecturas y en las validaciones de negocio
que sí se implementan en Python (no todo vive en los procedimientos
almacenados: la lista/filtro de inscripciones, por ejemplo, se resuelve
por completo con el ORM).
"""
from django.db import models


class Ciudad(models.Model):
    ciudad_id = models.AutoField(primary_key=True)
    nombre = models.CharField(max_length=100, unique=True)
    permite_concurso = models.BooleanField(default=False)

    class Meta:
        managed = False
        db_table = 'Ciudad'
        verbose_name = 'Ciudad'
        verbose_name_plural = 'Ciudades'

    def __str__(self):
        return self.nombre


class Cargo(models.Model):
    cargo_id = models.AutoField(primary_key=True)
    nombre = models.CharField(max_length=50, unique=True)

    class Meta:
        managed = False
        db_table = 'Cargo'
        verbose_name = 'Cargo'
        verbose_name_plural = 'Cargos'

    def __str__(self):
        return self.nombre


class Empleado(models.Model):
    empleado_id = models.AutoField(primary_key=True)
    documento = models.CharField(max_length=20, unique=True)
    nombres = models.CharField(max_length=100)
    apellidos = models.CharField(max_length=100)
    email = models.EmailField(max_length=150, null=True, blank=True)
    cargo = models.ForeignKey(Cargo, on_delete=models.PROTECT, db_column='cargo_id')
    ciudad = models.ForeignKey(Ciudad, on_delete=models.PROTECT, db_column='ciudad_id')
    activo = models.BooleanField(default=True)
    fecha_creacion = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = False
        db_table = 'Empleado'
        verbose_name = 'Empleado'
        verbose_name_plural = 'Empleados'

    def __str__(self):
        return f'{self.nombres} {self.apellidos} ({self.documento})'


class Categoria(models.Model):
    categoria_id = models.AutoField(primary_key=True)
    nombre = models.CharField(max_length=50, unique=True)

    class Meta:
        managed = False
        db_table = 'Categoria'
        verbose_name = 'Categoría'
        verbose_name_plural = 'Categorías'

    def __str__(self):
        return self.nombre


class Evento(models.Model):
    ESTADO_ACTIVO = 'ACTIVO'
    ESTADO_CERRADO = 'CERRADO'
    ESTADO_CANCELADO = 'CANCELADO'
    ESTADOS = (
        (ESTADO_ACTIVO, 'Activo'),
        (ESTADO_CERRADO, 'Cerrado'),
        (ESTADO_CANCELADO, 'Cancelado'),
    )

    evento_id = models.AutoField(primary_key=True)
    nombre = models.CharField(max_length=150)
    fecha_evento = models.DateField()
    dias_cierre_previo = models.IntegerField(default=3)
    estado = models.CharField(max_length=20, choices=ESTADOS, default=ESTADO_ACTIVO)
    fecha_creacion = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = False
        db_table = 'Evento'
        verbose_name = 'Evento'
        verbose_name_plural = 'Eventos'

    def __str__(self):
        return self.nombre


class EventoCategoria(models.Model):
    evento_categoria_id = models.AutoField(primary_key=True)
    evento = models.ForeignKey(Evento, on_delete=models.CASCADE, db_column='evento_id', related_name='categorias')
    categoria = models.ForeignKey(Categoria, on_delete=models.PROTECT, db_column='categoria_id')
    cupo_maximo = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'EventoCategoria'
        unique_together = ('evento', 'categoria')
        verbose_name = 'Categoría del evento'
        verbose_name_plural = 'Categorías del evento'

    def __str__(self):
        return f'{self.evento} · {self.categoria} (cupo {self.cupo_maximo})'


class Inscripcion(models.Model):
    ESTADO_CONFIRMADA = 'CONFIRMADA'
    ESTADO_CANCELADA = 'CANCELADA'
    ESTADOS = (
        (ESTADO_CONFIRMADA, 'Confirmada'),
        (ESTADO_CANCELADA, 'Cancelada'),
    )

    inscripcion_id = models.AutoField(primary_key=True)
    empleado = models.ForeignKey(Empleado, on_delete=models.PROTECT, db_column='empleado_id')
    evento_categoria = models.ForeignKey(
        EventoCategoria, on_delete=models.PROTECT, db_column='evento_categoria_id', related_name='inscripciones'
    )
    fecha_inscripcion = models.DateTimeField(auto_now_add=True)
    estado = models.CharField(max_length=20, choices=ESTADOS, default=ESTADO_CONFIRMADA)

    class Meta:
        managed = False
        db_table = 'Inscripcion'
        unique_together = ('empleado', 'evento_categoria')
        verbose_name = 'Inscripción'
        verbose_name_plural = 'Inscripciones'

    def __str__(self):
        return f'{self.empleado} -> {self.evento_categoria}'


class IntentoInscripcion(models.Model):
    MOTIVO_EMPLEADO_NO_EXISTE = 'EMPLEADO_NO_EXISTE'
    MOTIVO_CARGO_NO_AUTORIZADO = 'CARGO_NO_AUTORIZADO'
    MOTIVO_CIUDAD_NO_PERMITIDA = 'CIUDAD_NO_PERMITIDA'
    MOTIVO_CATEGORIA_INEXISTENTE = 'CATEGORIA_INEXISTENTE'
    MOTIVO_INSCRIPCIONES_CERRADAS = 'INSCRIPCIONES_CERRADAS'
    MOTIVO_INSCRIPCION_DUPLICADA = 'INSCRIPCION_DUPLICADA'
    MOTIVO_CUPO_AGOTADO = 'CUPO_AGOTADO'
    MOTIVOS = (
        (MOTIVO_EMPLEADO_NO_EXISTE, 'Empleado no existe'),
        (MOTIVO_CARGO_NO_AUTORIZADO, 'Cargo no autorizado'),
        (MOTIVO_CIUDAD_NO_PERMITIDA, 'Ciudad no permitida'),
        (MOTIVO_CATEGORIA_INEXISTENTE, 'Categoría inexistente'),
        (MOTIVO_INSCRIPCIONES_CERRADAS, 'Inscripciones cerradas'),
        (MOTIVO_INSCRIPCION_DUPLICADA, 'Inscripción duplicada'),
        (MOTIVO_CUPO_AGOTADO, 'Cupo agotado'),
    )

    intento_id = models.AutoField(primary_key=True)
    documento_ingresado = models.CharField(max_length=20)
    empleado = models.ForeignKey(Empleado, null=True, on_delete=models.SET_NULL, db_column='empleado_id')
    evento_categoria = models.ForeignKey(
        EventoCategoria, null=True, on_delete=models.SET_NULL, db_column='evento_categoria_id'
    )
    motivo_rechazo = models.CharField(max_length=40, choices=MOTIVOS)
    fecha_intento = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = False
        db_table = 'IntentoInscripcion'
        verbose_name = 'Intento de inscripción'
        verbose_name_plural = 'Intentos de inscripción'

    def __str__(self):
        return f'{self.documento_ingresado} · {self.motivo_rechazo}'


class Resultado(models.Model):
    resultado_id = models.AutoField(primary_key=True)
    evento_categoria = models.ForeignKey(
        EventoCategoria, on_delete=models.PROTECT, db_column='evento_categoria_id', related_name='resultados'
    )
    inscripcion = models.ForeignKey(Inscripcion, on_delete=models.PROTECT, db_column='inscripcion_id')
    puesto = models.IntegerField()
    puntaje = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'Resultado'
        unique_together = (('evento_categoria', 'puesto'), ('evento_categoria', 'inscripcion'))
        verbose_name = 'Resultado'
        verbose_name_plural = 'Resultados'

    def __str__(self):
        return f'{self.evento_categoria} · puesto {self.puesto}'
