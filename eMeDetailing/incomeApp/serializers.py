from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from django.urls import reverse
from .models import Ingreso, Servicio
from .validators import (
    eliminar_archivo_si_no_compartido,
    validar_direccion_cliente,
    validar_disponibilidad_bloque,
    validar_fecha_reserva,
    validar_foto_vehiculo,
    validar_hora_reserva,
    validar_nombre_cliente,
    validar_servicio_disponible,
    validar_telefono_chileno,
    validar_vehiculo_permitido,
)


def _ejecutar_validador(func, *args, **kwargs):
    """Convierte ValidationError de Django en ValidationError de DRF (HTTP 400)."""
    try:
        return func(*args, **kwargs)
    except DjangoValidationError as exc:
        raise serializers.ValidationError(exc.messages)


class ServicioSerializer(serializers.ModelSerializer):
    class Meta:
        model = Servicio
        fields = [
            'id',
            'nombre',
            'descripcion',
            'precio_citycar',
            'precio_sedan',
            'precio_suv',
        ]
        read_only_fields = fields


class IngresoSerializer(serializers.ModelSerializer):
    cliente = serializers.PrimaryKeyRelatedField(read_only=True)
    cliente_username = serializers.CharField(source='cliente.username', read_only=True)
    servicio_fk = serializers.PrimaryKeyRelatedField(read_only=True)
    estado = serializers.ChoiceField(choices=Ingreso.ESTADOS, required=False)
    fotoVehiculo = serializers.ImageField(required=False, allow_null=True, write_only=True)
    foto_url = serializers.SerializerMethodField()

    class Meta:
        model = Ingreso
        fields = [
            'id',
            'cliente',
            'cliente_username',
            'servicio_fk',
            'servicio',
            'nombre',
            'email',
            'telefono',
            'vehiculo',
            'direccion',
            'fechaReserva',
            'horaReserva',
            'estado',
            'fotoVehiculo',
            'foto_url',
        ]
        read_only_fields = ['id', 'cliente', 'cliente_username', 'servicio_fk', 'foto_url']

    def get_foto_url(self, obj):
        if not obj.fotoVehiculo:
            return None
        request = self.context.get('request')
        ruta = reverse('api_ingresos_foto', args=[obj.pk])
        if request:
            return request.build_absolute_uri(ruta)
        return ruta

    def validate_servicio(self, value):
        return _ejecutar_validador(validar_servicio_disponible, value)

    def validate_nombre(self, value):
        return _ejecutar_validador(validar_nombre_cliente, value)

    def validate_telefono(self, value):
        return _ejecutar_validador(validar_telefono_chileno, value)

    def validate_vehiculo(self, value):
        return _ejecutar_validador(validar_vehiculo_permitido, value)

    def validate_direccion(self, value):
        return _ejecutar_validador(validar_direccion_cliente, value)

    def validate_fechaReserva(self, value):
        return _ejecutar_validador(validar_fecha_reserva, value)

    def validate_horaReserva(self, value):
        return _ejecutar_validador(validar_hora_reserva, value)

    def validate_fotoVehiculo(self, value):
        return _ejecutar_validador(validar_foto_vehiculo, value)

    def validate(self, attrs):
        request = self.context.get('request')
        usuario = getattr(request, 'user', None)
        es_staff = bool(usuario and usuario.is_staff)

        if 'estado' in attrs and not es_staff:
            if self.instance is None:
                if attrs['estado'] != 'Pendiente':
                    raise serializers.ValidationError({
                        'estado': "Solo el personal autorizado puede asignar un estado distinto de Pendiente."
                    })
            elif attrs['estado'] != self.instance.estado:
                raise serializers.ValidationError({
                    'estado': "Solo el personal autorizado puede cambiar el estado de la reserva."
                })

        estado_efectivo = attrs.get(
            'estado',
            self.instance.estado if self.instance is not None else 'Pendiente',
        )
        fecha = attrs.get('fechaReserva', getattr(self.instance, 'fechaReserva', None))
        hora = attrs.get('horaReserva', getattr(self.instance, 'horaReserva', None))

        if estado_efectivo != 'Cancelada' and fecha and hora:
            exclude_id = self.instance.pk if self.instance is not None else None
            try:
                validar_disponibilidad_bloque(fecha, hora, exclude_id=exclude_id)
            except DjangoValidationError as exc:
                raise serializers.ValidationError({'non_field_errors': exc.messages})

        return attrs

    def _resolver_servicio_fk(self, nombre_servicio):
        if not nombre_servicio:
            return None
        return Servicio.objects.filter(nombre__iexact=nombre_servicio).first()

    def create(self, validated_data):
        request = self.context.get('request')
        usuario = getattr(request, 'user', None)

        if usuario and usuario.is_authenticated:
            validated_data['cliente'] = usuario
        if not (usuario and usuario.is_staff):
            validated_data['estado'] = 'Pendiente'

        servicio_obj = self._resolver_servicio_fk(validated_data.get('servicio'))
        if servicio_obj:
            validated_data['servicio_fk'] = servicio_obj

        return super().create(validated_data)

    def update(self, instance, validated_data):
        old_foto_name = instance.fotoVehiculo.name if instance.fotoVehiculo else None
        old_storage = instance.fotoVehiculo.storage if instance.fotoVehiculo else None
        reemplaza_foto = 'fotoVehiculo' in validated_data

        if 'servicio' in validated_data:
            servicio_obj = self._resolver_servicio_fk(validated_data['servicio'])
            validated_data['servicio_fk'] = servicio_obj

        instancia = super().update(instance, validated_data)

        if reemplaza_foto and old_foto_name and old_storage:
            nuevo_nombre = instancia.fotoVehiculo.name if instancia.fotoVehiculo else None
            if nuevo_nombre != old_foto_name:
                eliminar_archivo_si_no_compartido(
                    old_storage,
                    old_foto_name,
                    exclude_id=instancia.pk,
                )

        return instancia
