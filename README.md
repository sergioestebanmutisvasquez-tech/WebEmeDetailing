# EMe Detailing — Sitio Web y API REST (Evaluación 4)

Proyecto Django para **EMe Detailing** (servicio de limpieza y cuidado automotriz a domicilio en Maipú y alrededores).  
Conserva el sitio web tradicional con sesiones Django y expone servicios REST con **Django REST Framework** y **Simple JWT** bajo `/api/`, priorizando el CRUD completo con fotografía sobre la tabla de reservas (`Ingreso`).

---

## 1. Arquitectura y procesos del negocio

- **Sitio Web (sesiones HTML)**: catálogo en `/`, registro/login en `/registro/` y `/login/`, reserva con fotografía en `/`, historial del cliente en `/mis-reservas/`, cancelación en `/cancelar-reserva/<id>/` y panel staff en `/ingresos/`.
- **API REST (`/api/` con JWT)**:
  - Autenticación JWT separada de las sesiones web (`POST /api/token/` y `POST /api/token/refresh/`).
  - Catálogo público de servicios (`GET /api/servicios/` y `GET /api/servicios/<id>/`).
  - CRUD completo de reservas con imagen (`Ingreso`): `GET/POST /api/ingresos/`, `GET/PUT/PATCH/DELETE /api/ingresos/<id>/` y descarga protegida de imagen en `GET /api/ingresos/<id>/foto/`.

---

## 2. Instalación y dependencias

1. Crea y activa un entorno virtual en la raíz del proyecto:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
2. Instala las dependencias:
   ```powershell
   pip install -r requirements.txt
   ```
3. Verifica las versiones exactas instaladas en tu entorno (útil para tu defensa):
   ```powershell
   pip list
   ```

---

## 3. Variables de entorno

Copia el archivo de ejemplo `eMeDetailing/.env.example` como `eMeDetailing/.env` y completa tus credenciales locales reales (`.env` está ignorado en `.gitignore` y **no debe subirse al repositorio**):

```env
DJANGO_SECRET_KEY=cambia-esta-clave-secreta-local-por-una-segura

# Base de datos principal (settings.py)
DB_NAME=emedetailing_db
DB_USER=root
DB_PASSWORD=
DB_HOST=127.0.0.1
DB_PORT=3306

# Base de datos MySQL separada y vacía para pruebas (settings_mysql.py)
MYSQL_DEV_DB_NAME=emedetailing_mysql_dev
MYSQL_DEV_USER=root
MYSQL_DEV_PASSWORD=
MYSQL_DEV_HOST=127.0.0.1
MYSQL_DEV_PORT=3306
```

---

## 4. Verificación de MySQL vs. MariaDB y base de desarrollo vacía

Aunque Django usa `"ENGINE": "django.db.backends.mysql"`, entornos como XAMPP/WAMP suelen ejecutar **MariaDB** en lugar de **MySQL**.

1. **Verifica el motor real** conectándote a tu servidor SQL y ejecutando:
   ```sql
   SELECT VERSION(), @@version_comment;
   ```
   - Si aparece `MariaDB`, el motor es MariaDB (no MySQL Community/Server).
   - Para pruebas limpias con **MySQL real** sin tocar ni migrar tu base anterior, el proyecto incluye la configuración separada `registroClientes.settings_mysql` (con `charset='utf8mb4'` y `STRICT_TRANS_TABLES`).

2. **Crea una base de datos MySQL vacía** para pruebas:
   ```sql
   CREATE DATABASE emedetailing_mysql_dev CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   ```

3. **Ejecuta las migraciones únicamente sobre la base vacía**:
   ```powershell
   cd eMeDetailing
   python manage.py check --settings=registroClientes.settings_mysql
   python manage.py migrate --settings=registroClientes.settings_mysql
   ```

*(Si usas tu configuración habitual `.env`, omite el parámetro `--settings`.)*

---

## 5. Creación de usuarios ficticios de prueba

Desde `eMeDetailing/` abre la consola de Django (`python manage.py shell --settings=registroClientes.settings_mysql`) o usa `/registro/` para crear usuarios de prueba sin datos reales:

```python
from django.contrib.auth.models import User
from incomeApp.models import PerfilCliente

c1 = User.objects.create_user(
    username='cliente1@example.com',
    email='cliente1@example.com',
    password='Password1!',
    first_name='Ana',
    last_name='Lopez',
)
PerfilCliente.objects.create(user=c1, telefono='912345678', direccion='Av Pajaritos 1234, Maipu')

c2 = User.objects.create_user(
    username='cliente2@example.com',
    email='cliente2@example.com',
    password='Password2!',
    first_name='Carlos',
    last_name='Diaz',
)
PerfilCliente.objects.create(user=c2, telefono='987654321', direccion='Camino Rinconada 456, Maipu')

admin = User.objects.create_user(
    username='admin@example.com',
    email='admin@example.com',
    password='AdminPassword1!',
    first_name='Admin',
    last_name='Eme',
    is_staff=True,
)
```

---

## 6. Ejecución del servidor y pruebas automáticas

Levantar el servidor de desarrollo (apuntando a la base MySQL de pruebas):
```powershell
cd eMeDetailing
python manage.py runserver --settings=registroClientes.settings_mysql
```

Ejecutar la suite de pruebas automáticas (regresión web, JWT, CRUD con imagen, permisos, validaciones e integridad de archivos):
```powershell
cd eMeDetailing
python manage.py test incomeApp --settings=registroClientes.settings_mysql
```

---

## 7. Endpoints de la API

| Método | Ruta | Auth / Permisos | Códigos esperados | Descripción |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/api/token/` | Pública (`AllowAny`) | `200`, `401` | Obtiene `access` y `refresh` JWT |
| `POST` | `/api/token/refresh/` | Pública (`AllowAny`) | `200`, `401` | Renueva `access` usando `refresh` |
| `GET` | `/api/servicios/` | Pública (`AllowAny`) | `200` | Lista los servicios del catálogo |
| `GET` | `/api/servicios/<id>/` | Pública (`AllowAny`) | `200`, `404` | Detalle de un servicio |
| `GET` | `/api/ingresos/` | JWT (`IsAuthenticated`) | `200`, `401` | Lista reservas del usuario (o todas si es `is_staff`) |
| `POST` | `/api/ingresos/` | JWT (`IsAuthenticated`) | `201`, `400`, `401` | Crea reserva (`multipart/form-data` o JSON) asignando `cliente` del token |
| `GET` | `/api/ingresos/<id>/` | JWT + Dueño o Staff | `200`, `401`, `403`, `404` | Consulta el detalle de una reserva |
| `PUT` | `/api/ingresos/<id>/` | JWT + Dueño o Staff | `200`, `400`, `401`, `403`, `404` | Actualiza reserva completa; conserva `fotoVehiculo` si no se envía |
| `PATCH` | `/api/ingresos/<id>/` | JWT + Dueño o Staff | `200`, `400`, `401`, `403`, `404` | Actualización parcial o reemplazo de `fotoVehiculo` |
| `DELETE` | `/api/ingresos/<id>/` | JWT + Dueño o Staff | `204`, `401`, `403`, `404` | Elimina reserva (`204` sin cuerpo) |
| `GET` | `/api/ingresos/<id>/foto/` | JWT + Dueño o Staff | `200`, `401`, `403`, `404` | Descarga/visualiza la foto validando permisos |

### Ejemplos de cuerpos

**Obtener JWT (`POST /api/token/`)**:
```json
{
  "username": "cliente1@example.com",
  "password": "Password1!"
}
```

**Crear reserva (`POST /api/ingresos/` como `multipart/form-data`)**:
- `servicio`: `Express` (`Express`, `Full` o `Full Detallado`)
- `nombre`: `Ana Lopez` (3–50 caracteres, solo letras y espacios)
- `email`: `cliente1@example.com`
- `telefono`: `912345678` (9 dígitos numéricos)
- `vehiculo`: `Sedan` (`Citycar`, `Sedan` o `SUV`)
- `direccion`: `Av Pajaritos 1234, Maipu` (8–60 caracteres)
- `fechaReserva`: `2026-12-20` (no anterior a hoy)
- `horaReserva`: `10:00` (entre `09:00` y `19:00`, bloque de 3 horas sin choque con reservas activas)
- `fotoVehiculo`: *(archivo `.jpg`, `.jpeg` o `.png`, máximo **5 MB**, validado con Pillow en el servidor)*

**Actualizar parcialmente sin perder la foto (`PATCH /api/ingresos/<id>/` como JSON)**:
```json
{
  "vehiculo": "SUV",
  "servicio": "Full"
}
```

### Política de imágenes y almacenamiento
- Límite máximo elegido: **5 MB** (`MAX_FOTO_SIZE_MB = 5`), suficiente para fotografías de vehículos desde teléfono sin saturar disco ni red.
- Al actualizar otros campos con `PUT` o `PATCH` sin enviar `fotoVehiculo`, la fotografía anterior se conserva intacta.
- Al reemplazar la foto o eliminar un registro, se borra el archivo físico antiguo **solo si ningún otro registro `Ingreso` apunta a esa misma ruta**, evitando eliminar archivos compartidos.

---

## 8. Colecciones para Postman y Bruno

Las colecciones listas para importar están en `docs/http_clients/` (sin credenciales reales ni tokens guardados):

### Postman (`docs/http_clients/postman/`)
1. Importa `EMeDetailing.postman_collection.json` y `EMeDetailing.postman_environment.json`.
2. Selecciona el entorno **EMe Detailing - Local (Sin Secretos)** y completa las contraseñas de tus usuarios de prueba en `password` y `password_user2`.
3. **Cómo seleccionar la foto local en Postman**:
   - En los requests `POST Crear Reserva con Foto`, `PATCH Reemplazar Foto`, `POST Imagen Inválida` y `[Paso 1] Crear en Postman`:
   - Ve a la pestaña **Body** -> **form-data**.
   - En la fila `fotoVehiculo` (tipo `File`), haz clic en **Select Files** y elige una imagen `.jpg`/`.png` local (o un `.txt` para la prueba de imagen inválida).

### Bruno (`docs/http_clients/bruno/`)
1. En Bruno, selecciona **Open Collection** y abre la carpeta `docs/http_clients/bruno/`.
2. Activa el environment **Local** y completa `password` y `password_user2` en la sección de variables secretas.
3. **Cómo seleccionar la foto local en Bruno**:
   - Abre `03-CRUD-Ingresos/02-Crear-Reserva-Con-Foto.bru` (o `06-Reemplazar-Foto-PATCH.bru` / `04-Errores-Seguridad/02-Imagen-Invalida-400.bru`).
   - Ve a la pestaña **Body** (`Multipart Form`), haz clic en el selector de archivo de `fotoVehiculo` y elige tu imagen local.

### Demostración cruzada (Postman <-> Bruno)
1. **En Postman**: ejecuta `01 - Autenticación JWT -> POST Obtener JWT (Usuario 1)` y luego `05 - Demostración Cruzada -> [Paso 1] Crear en Postman (multipart)` adjuntando una foto local. Anota el `id` devuelto.
2. **En Bruno**: obtén JWT con `01-Auth/01-Obtener-JWT-Usuario1`, coloca ese mismo `id` en la variable `ingreso_id` del environment `Local`, ejecuta `05-Demo-Cruzada/01-Paso2a-Consultar-Desde-Bruno` y luego `02-Paso2b-Editar-Desde-Bruno` (cambia servicio/vehículo/dirección manteniendo la foto).
3. **De vuelta en Postman**: ejecuta `05 - Demostración Cruzada -> [Paso 3] Verificar en Postman Cambio Hecho en Bruno` y comprueba que los cambios persisten y `foto_url` sigue presente.

---

## 9. Revisión de `.gitignore` y checklist para entrega

`.gitignore` excluye correctamente `.env`, `.env.*` (manteniendo `!.env.example`), `.venv/`, `media/`, `staticfiles/`, `*.sqlite3` y `__pycache__/`.

### Pasos para reunir evidencia y entregar en el portal del curso
1. Verifica que `git status` no muestre `.env`, archivos de `media/` ni contraseñas reales.
2. Ejecuta `python manage.py check`, `python manage.py test incomeApp` y toma captura de los resultados en consola (incluyendo `SELECT VERSION(), @@version_comment;` mostrando MySQL).
3. Toma capturas en **Postman** y **Bruno** mostrando:
   - Obtención y renovación de JWT (`200`).
   - CRUD completo con imagen `multipart/form-data` (`201`, `200`, `204`).
   - Pruebas negativas (`401` sin token, `400` imagen inválida, `404` ID inexistente, `403` segundo usuario).
   - Demostración cruzada (creación en Postman -> consulta y edición en Bruno -> verificación en Postman).
4. Sube tus commits cuando tú lo decidas (no se realizó `git push` automático) y entrega en el portal del curso:
   - La URL accesible del repositorio Git.
   - El documento/carpeta con las capturas de evidencia de ejecución, pruebas, MySQL, Postman y Bruno.
