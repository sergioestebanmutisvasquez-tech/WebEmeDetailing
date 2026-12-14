import os
import re
from datetime import date, datetime, time, timedelta

from django.core.exceptions import ValidationError
from PIL import Image

MAX_FOTO_SIZE_MB = 5
MAX_FOTO_SIZE_BYTES = MAX_FOTO_SIZE_MB * 1024 * 1024
ALLOWED_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png'}
ALLOWED_IMAGE_FORMATS = {'JPEG', 'PNG'}

VEHICULOS_PERMITIDOS = ('Citycar', 'Sedan', 'SUV')
SERVICIOS_BASE_NOMBRES = ('Express', 'Full', 'Full Detallado')
HORA_INICIO_ATENCION = time(9, 0)
HORA_FIN_ATENCION = time(19, 0)
DURACION_BLOQUE_HORAS = 3


def validar_nombre_cliente(nombre):
    """Valida que el nombre tenga entre 3 y 50 caracteres y solo letras y espacios."""
    valor = (nombre or '').strip()
    if len(valor) < 3 or len(valor) > 50:
        raise ValidationError("El nombre debe tener entre 3 y 50 caracteres.")
    if not re.match(r'^[a-zA-ZáéíóúÁÉÍÓÚñÑ\s]+$', valor):
        raise ValidationError("El nombre solo puede contener letras y espacios.")
    return valor


def validar_telefono_chileno(telefono):
    """Valida que el teléfono tenga exactamente 9 dígitos numéricos."""
    valor = (telefono or '').strip()
    if not valor.isdigit():
        raise ValidationError("El teléfono debe contener solo números.")
    if len(valor) != 9:
        raise ValidationError("El teléfono debe tener exactamente 9 números.")
    return valor


def validar_vehiculo_permitido(vehiculo):
    """Valida que el tipo de vehículo corresponda a las categorías del negocio."""
    valor = (vehiculo or '').strip()
    mapa = {item.lower(): item for item in VEHICULOS_PERMITIDOS}
    if valor.lower() not in mapa:
        raise ValidationError(
            f"Vehículo inválido. Opciones permitidas: {', '.join(VEHICULOS_PERMITIDOS)}."
        )
    return mapa[valor.lower()]


def validar_direccion_cliente(direccion):
    """Valida que la dirección tenga entre 8 y 60 caracteres."""
    valor = (direccion or '').strip()
    if len(valor) < 8 or len(valor) > 60:
        raise ValidationError("La dirección debe tener entre 8 y 60 caracteres.")
    return valor


def validar_servicio_disponible(servicio_nombre):
    """Valida que el servicio exista en el catálogo y devuelve su nombre canónico."""
    from .models import Servicio

    valor = (servicio_nombre or '').strip()
    if not valor:
        raise ValidationError("Debes seleccionar un servicio válido.")

    servicios_existentes = Servicio.objects.all()
    if servicios_existentes.exists():
        servicio_obj = servicios_existentes.filter(nombre__iexact=valor).first()
        if not servicio_obj:
            disponibles = ', '.join(servicios_existentes.values_list('nombre', flat=True))
            raise ValidationError(f"Servicio no disponible. Opciones: {disponibles}.")
        return servicio_obj.nombre

    mapa = {nombre.lower(): nombre for nombre in SERVICIOS_BASE_NOMBRES}
    if valor.lower() not in mapa:
        raise ValidationError(
            f"Servicio no disponible. Opciones: {', '.join(SERVICIOS_BASE_NOMBRES)}."
        )
    return mapa[valor.lower()]


def validar_fecha_reserva(fecha):
    """Valida que la fecha de reserva no sea anterior al día actual."""
    if fecha < date.today():
        raise ValidationError("La fecha no puede ser anterior a hoy.")
    return fecha


def validar_hora_reserva(hora):
    """Valida que la hora esté dentro del horario de atención (09:00 a 19:00)."""
    if hora < HORA_INICIO_ATENCION or hora > HORA_FIN_ATENCION:
        raise ValidationError("La hora debe estar entre las 09:00 y las 19:00.")
    return hora


def validar_foto_vehiculo(foto):
    """Valida extensión, tamaño máximo (5 MB) e integridad real de imagen JPG/PNG."""
    if not foto:
        return foto

    if foto.size > MAX_FOTO_SIZE_BYTES:
        raise ValidationError(
            f"La imagen supera el límite máximo permitido de {MAX_FOTO_SIZE_MB} MB."
        )

    extension = os.path.splitext(getattr(foto, 'name', '') or '')[1].lower()
    if extension not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError("Formato no permitido. Usa una imagen .jpg, .jpeg o .png.")

    try:
        imagen = Image.open(foto)
        imagen.verify()
        formato = (imagen.format or '').upper()
    except Exception:
        raise ValidationError("Debes seleccionar un archivo de imagen válido.")
    finally:
        if hasattr(foto, 'seek'):
            foto.seek(0)

    if formato not in ALLOWED_IMAGE_FORMATS:
        raise ValidationError("El contenido del archivo debe ser una imagen JPG o PNG real.")

    return foto


def validar_disponibilidad_bloque(fecha, hora, exclude_id=None):
    """Verifica que no exista traslape de bloques de 3 horas con reservas activas."""
    from .models import Ingreso

    if not fecha or not hora:
        return

    nueva_inicio = datetime.combine(fecha, hora)
    nueva_fin = nueva_inicio + timedelta(hours=DURACION_BLOQUE_HORAS)

    reservas = Ingreso.objects.filter(fechaReserva=fecha).exclude(estado='Cancelada')
    if exclude_id is not None:
        reservas = reservas.exclude(pk=exclude_id)

    for reserva in reservas:
        reserva_inicio = datetime.combine(reserva.fechaReserva, reserva.horaReserva)
        reserva_fin = reserva_inicio + timedelta(hours=DURACION_BLOQUE_HORAS)

        if nueva_inicio < reserva_fin and nueva_fin > reserva_inicio:
            raise ValidationError(
                "Ese horario no está disponible. "
                "La reserva ocupa tres horas. "
                "Selecciona otro horario."
            )


def eliminar_archivo_si_no_compartido(storage, nombre_archivo, exclude_id=None):
    """Elimina un archivo físico solo si ningún otro registro Ingreso lo referencia."""
    if not nombre_archivo:
        return
    from .models import Ingreso

    en_uso = Ingreso.objects.filter(fotoVehiculo=nombre_archivo)
    if exclude_id is not None:
        en_uso = en_uso.exclude(pk=exclude_id)

    if not en_uso.exists() and storage.exists(nombre_archivo):
        storage.delete(nombre_archivo)
