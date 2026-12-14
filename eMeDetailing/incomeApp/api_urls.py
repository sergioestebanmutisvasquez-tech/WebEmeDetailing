from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .api_views import (
    IngresoDetailAPIView,
    IngresoFotoAPIView,
    IngresoListCreateAPIView,
    ServicioDetailAPIView,
    ServicioListAPIView,
)

urlpatterns = [
    # Autenticación JWT (separada de las sesiones HTML del sitio)
    path('token/', TokenObtainPairView.as_view(), name='api_token_obtain_pair'),
    path('token/refresh/', TokenRefreshView.as_view(), name='api_token_refresh'),

    # Catálogo de servicios
    path('servicios/', ServicioListAPIView.as_view(), name='api_servicios_list'),
    path('servicios/<int:pk>/', ServicioDetailAPIView.as_view(), name='api_servicios_detail'),

    # CRUD de reservas (Ingreso) con fotografía
    path('ingresos/', IngresoListCreateAPIView.as_view(), name='api_ingresos_list_create'),
    path('ingresos/<int:pk>/', IngresoDetailAPIView.as_view(), name='api_ingresos_detail'),
    path('ingresos/<int:pk>/foto/', IngresoFotoAPIView.as_view(), name='api_ingresos_foto'),
]
