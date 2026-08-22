from django.urls import path

from . import views

urlpatterns = [
    path('inscripciones/', views.InscripcionListView.as_view(), name='inscripcion-list'),
    path('inscripciones/registrar/', views.InscripcionCreateView.as_view(), name='inscripcion-create'),
    path('eventos/<int:evento_id>/ganadores/', views.GanadoresView.as_view(), name='evento-ganadores'),
    path('eventos/<int:evento_id>/estadisticas/', views.EstadisticasView.as_view(), name='evento-estadisticas'),
    path('eventos/<int:evento_id>/fecha/', views.ActualizarFechaEventoView.as_view(), name='evento-actualizar-fecha'),
]
