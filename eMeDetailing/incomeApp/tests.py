import io
import os
import tempfile
from datetime import date, timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image
from rest_framework import status
from rest_framework.test import APIClient

from .models import Ingreso, PerfilCliente, Servicio


def crear_imagen_prueba(nombre='vehiculo.png', formato='PNG', color=(0, 180, 216)):
    """Genera una imagen real en memoria para pruebas sin depender de archivos locales."""
    buffer = io.BytesIO()
    imagen = Image.new('RGB', (40, 40), color=color)
    imagen.save(buffer, format=formato)
    buffer.seek(0)
    content_type = 'image/png' if formato == 'PNG' else 'image/jpeg'
    return SimpleUploadedFile(nombre, buffer.read(), content_type=content_type)


class EmeDetailingBaseTestCase(TestCase):
    def setUp(self):
        self.temp_media = tempfile.TemporaryDirectory()
        self.override_media = override_settings(MEDIA_ROOT=self.temp_media.name)
        self.override_media.enable()

        self.fecha_valida = (date.today() + timedelta(days=2)).isoformat()
        self.fecha_alternativa = (date.today() + timedelta(days=3)).isoformat()

        self.cliente1 = User.objects.create_user(
            username='cliente1@example.com',
            email='cliente1@example.com',
            password='Password1!',
            first_name='Ana',
            last_name='Lopez',
        )
        PerfilCliente.objects.create(
            user=self.cliente1,
            telefono='912345678',
            direccion='Av Pajaritos 1234, Maipu',
            es_cliente=True,
        )

        self.cliente2 = User.objects.create_user(
            username='cliente2@example.com',
            email='cliente2@example.com',
            password='Password2!',
            first_name='Carlos',
            last_name='Diaz',
        )
        PerfilCliente.objects.create(
            user=self.cliente2,
            telefono='987654321',
            direccion='Camino Rinconada 456, Maipu',
            es_cliente=True,
        )

        self.staff_user = User.objects.create_user(
            username='admin@example.com',
            email='admin@example.com',
            password='AdminPassword1!',
            first_name='Admin',
            last_name='Eme',
            is_staff=True,
        )

        self.servicio_express = Servicio.objects.create(
            nombre='Express',
            descripcion='Aspirado y lavado exterior',
            precio_citycar=13000,
            precio_sedan=16000,
            precio_suv=19000,
        )
        self.servicio_full = Servicio.objects.create(
            nombre='Full',
            descripcion='Express + marcos y cera',
            precio_citycar=19000,
            precio_sedan=24000,
            precio_suv=29000,
        )

    def tearDown(self):
        self.override_media.disable()
        self.temp_media.cleanup()


class SitioWebRegresionTests(EmeDetailingBaseTestCase):
    def test_flujo_web_con_sesion_y_regresion(self):
        # Sitio público responde 200
        resp_index = self.client.get(reverse('index'))
        self.assertEqual(resp_index.status_code, 200)

        # Reserva web sin login redirige a login
        resp_anon = self.client.post(reverse('index'), {})
        self.assertEqual(resp_anon.status_code, 302)
        self.assertIn('/login/', resp_anon.url)

        # Cliente inicia sesión web y crea reserva con imagen
        self.assertTrue(self.client.login(username='cliente1@example.com', password='Password1!'))
        foto = crear_imagen_prueba('auto_web.png')
        resp_reserva = self.client.post(
            reverse('index'),
            data={
                'servicio': 'Express',
                'nombre': 'Ana Lopez',
                'email': 'cliente1@example.com',
                'telefono': '912345678',
                'vehiculo': 'Sedan',
                'direccion': 'Av Pajaritos 1234, Maipu',
                'fechaReserva': self.fecha_valida,
                'horaReserva': '10:00',
                'fotoVehiculo': foto,
            },
        )
        self.assertEqual(resp_reserva.status_code, 302)
        self.assertIn('/mis-reservas/', resp_reserva.url)

        ingreso = Ingreso.objects.get(cliente=self.cliente1)
        self.assertEqual(ingreso.servicio_fk, self.servicio_express)
        self.assertTrue(bool(ingreso.fotoVehiculo))

        # Mis reservas y cancelación
        resp_mis = self.client.get(reverse('mis_reservas'))
        self.assertEqual(resp_mis.status_code, 200)
        self.assertContains(resp_mis, 'Express')

        resp_cancel = self.client.get(reverse('cancelar_reserva', args=[ingreso.id]))
        self.assertEqual(resp_cancel.status_code, 302)
        ingreso.refresh_from_db()
        self.assertEqual(ingreso.estado, 'Cancelada')

        # Panel staff protegido para cliente normal y accesible para staff
        resp_staff_denied = self.client.get(reverse('listado_ingreso'))
        self.assertEqual(resp_staff_denied.status_code, 302)

        self.client.logout()
        self.assertTrue(self.client.login(username='admin@example.com', password='AdminPassword1!'))
        resp_staff_ok = self.client.get(reverse('listado_ingreso'))
        self.assertEqual(resp_staff_ok.status_code, 200)


class ApiIngresoJWTTests(EmeDetailingBaseTestCase):
    def setUp(self):
        super().setUp()
        self.api = APIClient()

    def _obtener_tokens(self, username, password):
        resp = self.api.post(
            reverse('api_token_obtain_pair'),
            {'username': username, 'password': password},
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        return resp.data['access'], resp.data['refresh']

    def _datos_base(self, **overrides):
        datos = {
            'servicio': 'Express',
            'nombre': 'Ana Lopez',
            'email': 'cliente1@example.com',
            'telefono': '912345678',
            'vehiculo': 'Sedan',
            'direccion': 'Av Pajaritos 1234, Maipu',
            'fechaReserva': self.fecha_valida,
            'horaReserva': '10:00',
        }
        datos.update(overrides)
        return datos

    def test_servicios_publicos_y_jwt_separado_de_sesiones(self):
        # Catálogo público accesible sin token
        resp_srv = self.api.get(reverse('api_servicios_list'))
        self.assertEqual(resp_srv.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(resp_srv.data), 2)

        resp_srv_det = self.api.get(reverse('api_servicios_detail', args=[self.servicio_express.id]))
        self.assertEqual(resp_srv_det.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_srv_det.data['nombre'], 'Express')

        # Sin token JWT responde 401 aunque exista sesión web activa
        self.api.force_login(self.cliente1)
        resp_sin_jwt = self.api.get(reverse('api_ingresos_list_create'))
        self.assertEqual(resp_sin_jwt.status_code, status.HTTP_401_UNAUTHORIZED)
        self.api.logout()

        # Obtener y renovar token
        access, refresh = self._obtener_tokens('cliente1@example.com', 'Password1!')
        self.assertTrue(access)
        self.assertTrue(refresh)

        resp_refresh = self.api.post(
            reverse('api_token_refresh'),
            {'refresh': refresh},
            format='json',
        )
        self.assertEqual(resp_refresh.status_code, status.HTTP_200_OK)
        self.assertIn('access', resp_refresh.data)

    def test_crud_completo_con_imagen_y_conservacion_de_foto(self):
        access, _ = self._obtener_tokens('cliente1@example.com', 'Password1!')
        self.api.credentials(HTTP_AUTHORIZATION=f'Bearer {access}')

        # POST multipart/form-data con imagen real, intentando forzar campos internos
        foto1 = crear_imagen_prueba('auto1.png', color=(10, 20, 30))
        payload = self._datos_base(
            fotoVehiculo=foto1,
            cliente=self.cliente2.id,
            estado='Confirmada',
        )
        # No debe permitir que un cliente fuerce estado='Confirmada'
        resp_estado_forzado = self.api.post(
            reverse('api_ingresos_list_create'),
            payload,
            format='multipart',
        )
        self.assertEqual(resp_estado_forzado.status_code, status.HTTP_400_BAD_REQUEST)

        # Creación válida (sin enviar estado; cliente siempre se asigna del token)
        foto1 = crear_imagen_prueba('auto1.png', color=(10, 20, 30))
        resp_create = self.api.post(
            reverse('api_ingresos_list_create'),
            self._datos_base(fotoVehiculo=foto1, cliente=self.cliente2.id),
            format='multipart',
        )
        self.assertEqual(resp_create.status_code, status.HTTP_201_CREATED)
        ingreso_id = resp_create.data['id']
        self.assertEqual(resp_create.data['cliente'], self.cliente1.id)
        self.assertEqual(resp_create.data['servicio_fk'], self.servicio_express.id)
        self.assertEqual(resp_create.data['estado'], 'Pendiente')
        self.assertNotIn('fotoVehiculo', resp_create.data)
        ruta = reverse('api_ingresos_foto', args=[ingreso_id])
        self.assertEqual(resp_create.data['foto_url'], 'http://testserver' + ruta)

        ingreso = Ingreso.objects.get(pk=ingreso_id)
        ruta_foto_1 = ingreso.fotoVehiculo.path
        self.assertTrue(os.path.exists(ruta_foto_1))

        # GET lista y detalle
        resp_list = self.api.get(reverse('api_ingresos_list_create'))
        self.assertEqual(resp_list.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp_list.data), 1)

        resp_detail = self.api.get(reverse('api_ingresos_detail', args=[ingreso_id]))
        self.assertEqual(resp_detail.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_detail.data['id'], ingreso_id)

        # GET foto protegida
        resp_foto = self.api.get(
            reverse('api_ingresos_foto', args=[ingreso_id])
        )
        try:
            self.assertEqual(resp_foto.status_code, status.HTTP_200_OK)
            self.assertEqual(resp_foto['Content-Type'], 'image/png')
        finally:
            resp_foto.close()

        # PUT sin enviar fotoVehiculo debe conservar la imagen existente
        resp_put = self.api.put(
            reverse('api_ingresos_detail', args=[ingreso_id]),
            self._datos_base(vehiculo='SUV', estado='Pendiente'),
            format='json',
        )
        self.assertEqual(resp_put.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_put.data['vehiculo'], 'SUV')
        ingreso.refresh_from_db()
        self.assertTrue(bool(ingreso.fotoVehiculo))
        self.assertTrue(os.path.exists(ruta_foto_1))

        # PATCH cambiando otro campo conserva la foto
        resp_patch_texto = self.api.patch(
            reverse('api_ingresos_detail', args=[ingreso_id]),
            {'servicio': 'Full'},
            format='json',
        )
        self.assertEqual(resp_patch_texto.status_code, status.HTTP_200_OK)
        ingreso.refresh_from_db()
        self.assertEqual(ingreso.servicio_fk, self.servicio_full)
        self.assertEqual(ingreso.fotoVehiculo.path, ruta_foto_1)

        # PATCH reemplazando la foto elimina la anterior del disco
        foto2 = crear_imagen_prueba('auto2.jpg', formato='JPEG', color=(200, 100, 50))
        resp_patch_foto = self.api.patch(
            reverse('api_ingresos_detail', args=[ingreso_id]),
            {'fotoVehiculo': foto2},
            format='multipart',
        )
        self.assertEqual(resp_patch_foto.status_code, status.HTTP_200_OK)
        ingreso.refresh_from_db()
        ruta_foto_2 = ingreso.fotoVehiculo.path
        self.assertNotEqual(ruta_foto_1, ruta_foto_2)
        self.assertFalse(os.path.exists(ruta_foto_1))
        self.assertTrue(os.path.exists(ruta_foto_2))

        # DELETE devuelve 204 sin cuerpo y borra el archivo físico
        resp_delete = self.api.delete(reverse('api_ingresos_detail', args=[ingreso_id]))
        self.assertEqual(resp_delete.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(resp_delete.content, b'')
        self.assertFalse(Ingreso.objects.filter(pk=ingreso_id).exists())
        self.assertFalse(os.path.exists(ruta_foto_2))

    def test_no_borra_archivo_compartido_al_eliminar(self):
        foto = crear_imagen_prueba('compartida.png')
        reserva1 = Ingreso.objects.create(
            cliente=self.cliente1,
            servicio_fk=self.servicio_express,
            servicio='Express',
            nombre='Ana Lopez',
            email='cliente1@example.com',
            telefono='912345678',
            vehiculo='Sedan',
            direccion='Av Pajaritos 1234, Maipu',
            fechaReserva=self.fecha_valida,
            horaReserva='10:00',
            fotoVehiculo=foto,
        )
        reserva2 = Ingreso.objects.create(
            cliente=self.cliente1,
            servicio_fk=self.servicio_express,
            servicio='Express',
            nombre='Ana Lopez',
            email='cliente1@example.com',
            telefono='912345678',
            vehiculo='Citycar',
            direccion='Av Pajaritos 1234, Maipu',
            fechaReserva=self.fecha_alternativa,
            horaReserva='10:00',
            fotoVehiculo=reserva1.fotoVehiculo.name,
        )
        ruta_compartida = reserva1.fotoVehiculo.path

        access, _ = self._obtener_tokens('cliente1@example.com', 'Password1!')
        self.api.credentials(HTTP_AUTHORIZATION=f'Bearer {access}')

        resp_del_1 = self.api.delete(reverse('api_ingresos_detail', args=[reserva1.id]))
        self.assertEqual(resp_del_1.status_code, status.HTTP_204_NO_CONTENT)
        self.assertTrue(os.path.exists(ruta_compartida))

        resp_del_2 = self.api.delete(reverse('api_ingresos_detail', args=[reserva2.id]))
        self.assertEqual(resp_del_2.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(os.path.exists(ruta_compartida))

    def test_permisos_segundo_usuario_staff_y_404(self):
        reserva_c1 = Ingreso.objects.create(
            cliente=self.cliente1,
            servicio_fk=self.servicio_express,
            servicio='Express',
            nombre='Ana Lopez',
            email='cliente1@example.com',
            telefono='912345678',
            vehiculo='Sedan',
            direccion='Av Pajaritos 1234, Maipu',
            fechaReserva=self.fecha_valida,
            horaReserva='10:00',
            fotoVehiculo=crear_imagen_prueba('c1.png'),
        )

        # Segundo usuario: listado filtrado, 403 en detalle/edición/borrado/foto de otro
        access_c2, _ = self._obtener_tokens('cliente2@example.com', 'Password2!')
        self.api.credentials(HTTP_AUTHORIZATION=f'Bearer {access_c2}')

        self.assertEqual(len(self.api.get(reverse('api_ingresos_list_create')).data), 0)
        self.assertEqual(
            self.api.get(reverse('api_ingresos_detail', args=[reserva_c1.id])).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.api.patch(
                reverse('api_ingresos_detail', args=[reserva_c1.id]),
                {'vehiculo': 'SUV'},
                format='json',
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.api.delete(reverse('api_ingresos_detail', args=[reserva_c1.id])).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.api.get(reverse('api_ingresos_foto', args=[reserva_c1.id])).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.api.get(reverse('api_ingresos_detail', args=[99999])).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # Staff puede ver todas y cambiar estado
        access_staff, _ = self._obtener_tokens('admin@example.com', 'AdminPassword1!')
        self.api.credentials(HTTP_AUTHORIZATION=f'Bearer {access_staff}')
        self.assertEqual(len(self.api.get(reverse('api_ingresos_list_create')).data), 1)
        resp_staff_patch = self.api.patch(
            reverse('api_ingresos_detail', args=[reserva_c1.id]),
            {'estado': 'Confirmada'},
            format='json',
        )
        self.assertEqual(resp_staff_patch.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_staff_patch.data['estado'], 'Confirmada')

    def test_validaciones_de_negocio_e_imagen_en_servidor(self):
        access, _ = self._obtener_tokens('cliente1@example.com', 'Password1!')
        self.api.credentials(HTTP_AUTHORIZATION=f'Bearer {access}')

        # Archivo falso con extensión .jpg pero contenido texto
        falsa = SimpleUploadedFile('falsa.jpg', b'no soy una imagen', content_type='image/jpeg')
        resp_img_invalida = self.api.post(
            reverse('api_ingresos_list_create'),
            self._datos_base(fotoVehiculo=falsa),
            format='multipart',
        )
        self.assertEqual(resp_img_invalida.status_code, status.HTTP_400_BAD_REQUEST)

        # Imagen que supera el límite de tamaño (5 MB)
        foto_grande = crear_imagen_prueba('grande.png')
        with patch('incomeApp.validators.MAX_FOTO_SIZE_BYTES', 10):
            resp_size = self.api.post(
                reverse('api_ingresos_list_create'),
                self._datos_base(fotoVehiculo=foto_grande),
                format='multipart',
            )
            self.assertEqual(resp_size.status_code, status.HTTP_400_BAD_REQUEST)

        # Reglas de negocio sin JS
        resp_malos_datos = self.api.post(
            reverse('api_ingresos_list_create'),
            self._datos_base(
                telefono='123',
                vehiculo='Camion',
                servicio='Inexistente',
                fechaReserva=(date.today() - timedelta(days=1)).isoformat(),
                horaReserva='22:00',
            ),
            format='json',
        )
        self.assertEqual(resp_malos_datos.status_code, status.HTTP_400_BAD_REQUEST)

        # Bloque de 3 horas y excepción para reservas Canceladas
        reserva_activa = Ingreso.objects.create(
            cliente=self.cliente1,
            servicio_fk=self.servicio_express,
            servicio='Express',
            nombre='Ana Lopez',
            email='cliente1@example.com',
            telefono='912345678',
            vehiculo='Sedan',
            direccion='Av Pajaritos 1234, Maipu',
            fechaReserva=self.fecha_valida,
            horaReserva='10:00',
            estado='Pendiente',
        )
        resp_choque = self.api.post(
            reverse('api_ingresos_list_create'),
            self._datos_base(horaReserva='11:30'),
            format='json',
        )
        self.assertEqual(resp_choque.status_code, status.HTTP_400_BAD_REQUEST)

        reserva_activa.estado = 'Cancelada'
        reserva_activa.save()
        resp_libre = self.api.post(
            reverse('api_ingresos_list_create'),
            self._datos_base(horaReserva='11:30'),
            format='json',
        )
        self.assertEqual(resp_libre.status_code, status.HTTP_201_CREATED)
