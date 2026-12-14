import mimetypes

from django.http import FileResponse
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Ingreso, Servicio
from .permissions import EsDuenoOStaff
from .serializers import IngresoSerializer, ServicioSerializer
from .views import _inicializar_servicios_base


class ServicioListAPIView(generics.ListAPIView):
    """Lista pública de servicios disponibles y sus precios por vehículo."""

    serializer_class = ServicioSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        _inicializar_servicios_base()
        return Servicio.objects.all().order_by('id')


class ServicioDetailAPIView(generics.RetrieveAPIView):
    """Detalle público de un servicio."""

    queryset = Servicio.objects.all()
    serializer_class = ServicioSerializer
    permission_classes = [permissions.AllowAny]


class IngresoListCreateAPIView(generics.ListCreateAPIView):
    """Lista reservas según rol (propias o todas si es staff) y crea nuevas reservas."""

    serializer_class = IngresoSerializer
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_queryset(self):
        queryset = Ingreso.objects.select_related('cliente', 'servicio_fk').order_by('-id')
        if self.request.user.is_staff:
            return queryset
        return queryset.filter(cliente=self.request.user)

    def perform_create(self, serializer):
        _inicializar_servicios_base()
        serializer.save(cliente=self.request.user)


class IngresoDetailAPIView(generics.RetrieveUpdateDestroyAPIView):
    """Consulta, actualiza (PUT/PATCH) o elimina (204) una reserva verificando permisos."""

    queryset = Ingreso.objects.select_related('cliente', 'servicio_fk').all()
    serializer_class = IngresoSerializer
    permission_classes = [permissions.IsAuthenticated, EsDuenoOStaff]
    parser_classes = [MultiPartParser, FormParser, JSONParser]


class IngresoFotoAPIView(APIView):
    """Entrega la fotografía de la reserva verificando permisos de dueño o staff."""

    permission_classes = [permissions.IsAuthenticated, EsDuenoOStaff]

    def get(self, request, pk):
        ingreso = get_object_or_404(Ingreso, pk=pk)
        self.check_object_permissions(request, ingreso)

        if not ingreso.fotoVehiculo or not ingreso.fotoVehiculo.storage.exists(ingreso.fotoVehiculo.name):
            return Response(
                {'detail': 'Esta reserva no tiene una fotografía disponible.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        content_type, _ = mimetypes.guess_type(ingreso.fotoVehiculo.name)
        return FileResponse(
            ingreso.fotoVehiculo.open('rb'),
            content_type=content_type or 'application/octet-stream',
        )
