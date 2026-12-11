# Sistema de Control de Producción para una Panadería

Base de datos (`panaderia_db`) diseñada para registrar la elaboración diaria de productos, controlar el uso de ingredientes y llevar el historial de lotes producidos.

## Resolución de los cinco problemas

1. **Registrar productos e ingredientes necesarios para su elaboración:**  
   Se cuenta con las tablas `producto` (`nombre`, `descripcion`, `unidad_producto`, `estado`) e `ingrediente` (`nombre`, `unidad_medida`), relacionadas mediante la tabla `receta_detalle` (`id_producto`, `id_ingrediente`, `cantidad_por_unidad`), que define qué ingredientes y en qué cantidad requiere cada unidad de producto.

2. **Registrar lotes de producción indicando cantidades y fechas:**  
   La tabla `lote_produccion` (`id_producto`, `fecha_produccion`, `cantidad_planificada`, `cantidad_producida`) registra cada tanda de elaboración con su fecha correspondiente, el producto fabricado y las cantidades planificadas frente a las realmente producidas.

3. **Controlar el consumo de ingredientes durante la producción:**  
   La tabla `consumo_detalle` (`id_lote`, `id_ingrediente`, `cantidad_consumida`) asocia cada lote de producción con los ingredientes empleados y la cantidad exacta consumida en dicho lote (por ejemplo, calculada a partir de `cantidad_producida` y `cantidad_por_unidad` de `receta_detalle`).

4. **Consultar el historial de producción por producto o fecha:**  
   Mediante la relación entre `lote_produccion` y `producto` (`id_producto`) junto con el campo `fecha_produccion`, es posible consultar el historial de producción filtrando por producto, por una fecha exacta o por un rango de fechas.

5. **Obtener reportes de productos elaborados y consumo de ingredientes:**  
   La estructura relacional con claves foráneas permite realizar consultas con `JOIN`, `SUM` y `GROUP BY` para obtener totales de unidades producidas en `lote_produccion` y el consumo acumulado de cada ingrediente en `consumo_detalle` en el resumen general, además de consultar el consumo de un lote concreto.

## Instalación local en Windows

Necesitarás Git, Python de 64 bits (se recomienda 3.12), pip y MySQL o MariaDB. Los pasos siguientes usan PowerShell y XAMPP.

### 1. Abrir el proyecto

Si ya tienes el repositorio en tu PC, abre su carpeta en VS Code. Para una instalación nueva:

```powershell
git clone https://github.com/Mercer-sk/Administraci-nPanaderia-Umsa-.git
cd Administraci-nPanaderia-Umsa-
```

### 2. Instalar las librerías

Ejecuta desde la carpeta que contiene `app.py` y `requirements.txt`. Si ya tienes el entorno `env`, empieza por el segundo comando.

```powershell
py -m venv env
.\env\Scripts\python.exe -m pip install -r requirements.txt
```

En Git Bash:

```bash
py -m venv env
source env/Scripts/activate
pip install -r requirements.txt
```

Flask sirve la API y las páginas estáticas. Flask-MySQLdb conecta con la base de datos, Flask-JWT-Extended gestiona los tokens y python-dotenv carga la configuración local.

### 3. Migraciones: crear la base de datos

El proyecto no usa un ORM con migraciones automáticas (como Flask-Migrate): la estructura y los datos se crean importando el script `panaderia_db.sql`.

1. Inicia **Apache** y **MySQL** desde el panel de XAMPP y abre phpMyAdmin con el botón **Admin** de MySQL.
2. Crea una base vacía llamada `panaderia_db`, con juego de caracteres `utf8mb4`.
3. Selecciona esa base. En **Importar**, elige `panaderia_db.sql` y ejecuta la importación una sola vez.
4. Comprueba que aparecen las 8 tablas: `producto`, `ingrediente`, `receta_detalle`, `lote_produccion`, `consumo_detalle`, `usuario`, `rol` y `usuario_rol`. El mismo archivo SQL contiene sus datos de ejemplo.

También se puede hacer por consola:

```powershell
mysql -u root -e "CREATE DATABASE panaderia_db CHARACTER SET utf8mb4"
mysql -u root panaderia_db < panaderia_db.sql
```

Si tu base ya funciona y contiene lotes de tus pruebas, consérvala y continúa con la configuración.

### 4. Configurar el entorno

Copia `.env.example` como `.env` (junto a `app.py`) y ajusta el usuario y la contraseña de tu instalación de MySQL. Con `FLASK_DEBUG=1` Flask se recarga al guardar cambios; déjalo en `0` para la demostración.

```dotenv
DB_HOST=localhost
DB_USER=root
DB_PASSWORD=
DB_NAME=panaderia_db
JWT_SECRET_KEY=reemplazar_por_una_clave_aleatoria
FLASK_DEBUG=0
```

Genera el valor de `JWT_SECRET_KEY` con este comando, cópialo en tu `.env` y conserva ese archivo solo en tu equipo:

```powershell
.\env\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
```

### 5. Ejecutar y comprobar

```powershell
.\env\Scripts\python.exe app.py
```

Abre **http://127.0.0.1:5000/**. Para la demostración local, la versión actual usa el usuario `admin` y la contraseña `123`. Al ingresar, el catálogo debe mostrar los productos cargados desde MySQL. En **Reportes**, prueba el historial de **Pan Integral** entre el 20 y el 22 de noviembre de 2026. Con el respaldo original aparecen los lotes 5 y 1. Para detener Flask, pulsa **Ctrl+C**.

## Estructura del repositorio

- `app.py`: rutas Flask, validación de solicitudes y autenticación JWT.
- `modelos/produccion.py`: registro del lote y sus consumos en una transacción.
- `modelos/usuarios.py`: controla el rol de los usuarios.
- `static/`: páginas HTML, estilos y JavaScript del frontend (catálogo, recetas, registrar producción, lotes, reportes y usuarios).
- `panaderia_db.sql`: tablas, relaciones y datos de ejemplo.
- `requirements.txt`: dependencias Python, generado con `pip freeze > requirements.txt` desde el entorno virtual.
- `.env.example`: plantilla de configuración; el archivo `.env` real no se sube al repositorio.

## Roles incluidos

- `administrador`: administra usuarios y modifica productos, ingredientes y recetas; también registra producción y consulta.
- `produccion`: registra lotes, consumos y producción; puede consultar catálogo, ingredientes, recetas, lotes y reportes.
- `consulta`: puede consultar esas pantallas y reportes, sin registrar ni modificar datos.

Los permisos se revisan en cada endpoint de la API usando el rol guardado en MySQL. Ocultar el enlace **Usuarios** en la página solo mejora la navegación; la protección real ocurre en el servidor.

## API de administración

- `GET /api/usuarios`: lista cuentas y roles (solo administrador).
- `POST /api/usuarios`: crea una cuenta. JSON esperado: `{"username":"operador","nombre":"Nombre","password":"una-clave-larga","rol":"produccion"}`. La contraseña debe tener al menos 10 caracteres.
- `PATCH /api/usuarios/<id>/activo`: activa o desactiva una cuenta con `{"activo":false}`.

## API de recetas, lotes y consumo de ingredientes

Todas las rutas requieren `Authorization: Bearer <token>`. Las fechas se envían y se reciben como `AAAA-MM-DD`; las cantidades admiten hasta dos decimales.

| Método | Ruta | Rol | Descripción |
|---|---|---|---|
| GET | `/api/recetas` | todos | Líneas de receta con producto, ingrediente y unidad |
| POST | `/api/recetas` | administrador | `{"id_producto":1,"id_ingrediente":2,"cantidad_por_unidad":0.05}` |
| GET / PUT / DELETE | `/api/recetas/<id_producto>/<id_ingrediente>` | GET todos · PUT/DELETE administrador | PUT: `{"cantidad_por_unidad":0.06}` |
| GET | `/api/lotes?id_producto=&desde=&hasta=` | todos | Lotes con producto, cantidades, número de consumos, rendimiento (%) e ingredientes con exceso; filtros opcionales |
| GET | `/api/lotes/<id_lote>` | todos | Datos de un lote |
| POST | `/api/lotes` | administrador, produccion | Solo el lote: `{"id_producto":1,"fecha_produccion":"2026-12-10","cantidad_planificada":100,"cantidad_producida":95}` |
| PUT | `/api/lotes/<id_lote>` | administrador, produccion | Fecha y cantidades (el producto no cambia) |
| DELETE | `/api/lotes/<id_lote>` | administrador | Elimina el lote y sus consumos en una transacción |
| POST | `/api/produccion` | administrador, produccion | Lote y consumos de toda la receta en una sola transacción |
| GET | `/api/lotes/<id_lote>/consumo` | todos | Consumo real, previsto por la receta y diferencia por ingrediente |
| POST | `/api/lotes/<id_lote>/consumo` | administrador, produccion | `{"id_ingrediente":6,"cantidad_consumida":3.5}` (un registro por ingrediente) |
| PUT | `/api/consumos/<id_consumo>` | administrador, produccion | `{"cantidad_consumida":3.6}` |
| DELETE | `/api/consumos/<id_consumo>` | administrador | Elimina un consumo |
| GET | `/api/reportes/historial?producto=&fecha=&desde=&hasta=` | todos | Historial de lotes por producto o fecha |
| GET | `/api/reportes/resumen?desde=&hasta=` | todos | Totales producidos por producto y consumidos por ingrediente en el período |

Respuestas de error: `400` datos inválidos, `401` sin sesión, `403` rol sin permiso, `404` no existe, `409` registro duplicado o con relaciones.
