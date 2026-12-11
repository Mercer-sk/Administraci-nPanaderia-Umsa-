from modelos.produccion import guardar_lote_con_consumos
import os
from datetime import date
from decimal import Decimal, InvalidOperation
from dotenv import load_dotenv
from flask import Flask, request, jsonify, redirect, url_for
from flask.json.provider import DefaultJSONProvider
import MySQLdb
from flask_mysqldb import MySQL
from flask_jwt_extended import JWTManager, create_access_token, get_jwt_identity, jwt_required
from modelos.usuarios import ROLES_VALIDOS, hash_password, roles_requeridos, verificar_credenciales

load_dotenv(override=True)

app = Flask(__name__)


class JSONPanaderia(DefaultJSONProvider):
    """Devuelve las fechas como AAAA-MM-DD en lugar del formato HTTP."""
    @staticmethod
    def default(objeto):
        if isinstance(objeto, date):
            return objeto.isoformat()
        return DefaultJSONProvider.default(objeto)


app.json = JSONPanaderia(app)

# Conexion a la BD
app.config['MYSQL_HOST'] = os.getenv('DB_HOST', 'localhost')
app.config['MYSQL_USER'] = os.getenv('DB_USER', 'root')
app.config['MYSQL_PASSWORD'] = os.getenv('DB_PASSWORD', '')
app.config['MYSQL_DB'] = os.getenv('DB_NAME', 'panaderia_db')
app.config['MYSQL_CURSORCLASS'] = 'DictCursor'
app.config['JWT_SECRET_KEY'] = os.getenv('JWT_SECRET_KEY') or os.urandom(32)

mysql = MySQL(app)
jwt = JWTManager(app)


@app.errorhandler(MySQLdb.IntegrityError)
def error_integridad(error):
    codigo = error.args[0] if error.args else None
    if codigo == 1062:
        return jsonify({"error": "Ya existe un registro con esos datos"}), 409
    if codigo in (1451, 1452):
        return jsonify({"error": "Operación rechazada: hay registros relacionados o la referencia no existe"}), 409
    return jsonify({"error": "Datos inválidos para la base de datos"}), 400


@app.errorhandler(MySQLdb.OperationalError)
def error_conexion(error):
    return jsonify({"error": "No se pudo conectar con la base de datos"}), 503


@app.route('/')
def inicio():
    return redirect(url_for('static', filename='panaderia.html'))

@app.route('/login', methods=['POST'])
def login():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Se requiere un objeto JSON"}), 400
    username = data.get('username', '')
    password = data.get('password', '')
    if not isinstance(username, str) or not username.strip() or not isinstance(password, str):
        return jsonify({"error": "Credenciales incorrectas"}), 401
    username = username.strip()
    cursor = mysql.connection.cursor()
    try:
        id_usuario = verificar_credenciales(cursor, username, password)
        if id_usuario is None:
            return jsonify({"error": "Credenciales incorrectas"}), 401
        mysql.connection.commit()
        cursor.execute("""SELECT r.nombre FROM rol r
                          JOIN usuario_rol ur ON ur.id_rol = r.id_rol
                          WHERE ur.id_usuario = %s ORDER BY r.nombre""", (id_usuario,))
        roles = [fila['nombre'] for fila in cursor.fetchall()]
        token = create_access_token(identity=str(id_usuario))
        return jsonify(access_token=token, username=username, roles=roles)
    finally:
        cursor.close()


@app.route('/api/usuarios', methods=['GET'])
@jwt_required()
@roles_requeridos('administrador')
def listar_usuarios():
    cursor = mysql.connection.cursor()
    cursor.execute("""SELECT u.id_usuario, u.username, u.nombre, u.activo,
                             GROUP_CONCAT(r.nombre ORDER BY r.nombre SEPARATOR ',') AS roles
                      FROM usuario u LEFT JOIN usuario_rol ur ON ur.id_usuario = u.id_usuario
                      LEFT JOIN rol r ON r.id_rol = ur.id_rol
                      GROUP BY u.id_usuario ORDER BY u.username""")
    usuarios = cursor.fetchall()
    cursor.close()
    return jsonify(usuarios)


@app.route('/api/usuarios', methods=['POST'])
@jwt_required()
@roles_requeridos('administrador')
def crear_usuario():
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        return jsonify({"error": "Se requiere un objeto JSON"}), 400
    username = datos.get('username')
    nombre = datos.get('nombre')
    password = datos.get('password')
    rol = datos.get('rol')
    if not isinstance(username, str) or not 3 <= len(username.strip()) <= 50:
        return jsonify({"error": "El usuario debe tener entre 3 y 50 caracteres"}), 400
    if not isinstance(nombre, str) or not nombre.strip() or len(nombre.strip()) > 100:
        return jsonify({"error": "Nombre obligatorio (máximo 100 caracteres)"}), 400
    if not isinstance(password, str) or len(password) < 10 or len(password) > 128:
        return jsonify({"error": "La contraseña debe tener entre 10 y 128 caracteres"}), 400
    if rol not in ROLES_VALIDOS:
        return jsonify({"error": "Rol inválido"}), 400
    cursor = mysql.connection.cursor()
    try:
        cursor.execute("SELECT id_rol FROM rol WHERE nombre = %s", (rol,))
        fila_rol = cursor.fetchone()
        cursor.execute("""INSERT INTO usuario (username, nombre, password_hash)
                          VALUES (%s, %s, %s)""",
                       (username.strip(), nombre.strip(), hash_password(password)))
        id_usuario = cursor.lastrowid
        cursor.execute("INSERT INTO usuario_rol (id_usuario, id_rol) VALUES (%s, %s)",
                       (id_usuario, fila_rol['id_rol']))
        mysql.connection.commit()
    except Exception as error:
        mysql.connection.rollback()
        if getattr(error, 'args', [None])[0] == 1062:
            return jsonify({"error": "Ese nombre de usuario ya existe"}), 409
        raise
    finally:
        cursor.close()
    return jsonify({"mensaje": "Usuario creado", "id_usuario": id_usuario}), 201


@app.route('/api/usuarios/<int:id_usuario>/activo', methods=['PATCH'])
@jwt_required()
@roles_requeridos('administrador')
def cambiar_estado_usuario(id_usuario):
    datos = request.get_json(silent=True)
    activo = datos.get('activo') if isinstance(datos, dict) else None
    if type(activo) is not bool:
        return jsonify({"error": "Indica activo como true o false"}), 400
    if str(id_usuario) == str(get_jwt_identity()) and not activo:
        return jsonify({"error": "No puedes desactivar tu propia cuenta"}), 400
    cursor = mysql.connection.cursor()
    cursor.execute("UPDATE usuario SET activo = %s WHERE id_usuario = %s", (activo, id_usuario))
    if cursor.rowcount == 0:
        cursor.close()
        return jsonify({"error": "Usuario no encontrado"}), 404
    mysql.connection.commit()
    cursor.close()
    return jsonify({"mensaje": "Estado actualizado"})


# GET /api/productos
@app.route('/api/productos', methods=['GET'])
@jwt_required()
@roles_requeridos('administrador', 'produccion', 'consulta')
def listar_productos():
    cursor = mysql.connection.cursor()
    sql = "SELECT * FROM producto ORDER BY id_producto"
    cursor.execute(sql)
    productos = cursor.fetchall()
    cursor.close()
    return jsonify(productos)


# POST /api/productos
@app.route('/api/productos', methods=['POST'])
@jwt_required()
@roles_requeridos('administrador')
def registrar_producto():
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        return jsonify({"error": "Se requiere un objeto JSON"}), 400

    nombre = datos.get('nombre')
    descripcion = datos.get('descripcion')
    unidad_producto = datos.get('unidad_producto', 'Unidad')
    estado = datos.get('estado', 'Activo')

    if not isinstance(nombre, str) or not nombre.strip() or len(nombre.strip()) > 100:
        return jsonify({"error": "Nombre obligatorio (máximo 100 caracteres)"}), 400
    if descripcion is not None and (not isinstance(descripcion, str) or len(descripcion) > 255):
        return jsonify({"error": "Descripción inválida"}), 400
    if not isinstance(unidad_producto, str) or not unidad_producto.strip() or len(unidad_producto.strip()) > 50:
        return jsonify({"error": "Unidad inválida"}), 400
    if estado not in ("Activo", "Inactivo"):
        return jsonify({"error": "Estado inválido"}), 400

    cursor = mysql.connection.cursor()
    sql = "INSERT INTO producto (nombre, descripcion, unidad_producto, estado) VALUES (%s, %s, %s, %s)"
    cursor.execute(sql, (nombre.strip(), descripcion, unidad_producto.strip(), estado))
    id_producto = cursor.lastrowid
    mysql.connection.commit()
    cursor.close()

    return jsonify({"mensaje": "Producto registrado", "id_producto": id_producto}), 201


# GET /api/productos/<id_producto>
@app.route('/api/productos/<int:id_producto>', methods=['GET'])
@jwt_required()
@roles_requeridos('administrador', 'produccion', 'consulta')
def obtener_producto(id_producto):
    cursor = mysql.connection.cursor()
    sql = "SELECT * FROM producto WHERE id_producto = %s"
    cursor.execute(sql, (id_producto,))
    producto = cursor.fetchone()

    if producto is None:
        cursor.close()
        return jsonify({"error": "Producto no encontrado"}), 404

    cursor.close()
    return jsonify(producto)


# PUT /api/productos/<id_producto>
@app.route('/api/productos/<int:id_producto>', methods=['PUT'])
@jwt_required()
@roles_requeridos('administrador')
def actualizar_producto(id_producto):
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        return jsonify({"error": "Se requiere un objeto JSON"}), 400

    nombre = datos.get('nombre')
    descripcion = datos.get('descripcion')
    unidad_producto = datos.get('unidad_producto', 'Unidad')
    estado = datos.get('estado', 'Activo')

    if not isinstance(nombre, str) or not nombre.strip() or len(nombre.strip()) > 100:
        return jsonify({"error": "Nombre obligatorio (máximo 100 caracteres)"}), 400
    if descripcion is not None and (not isinstance(descripcion, str) or len(descripcion) > 255):
        return jsonify({"error": "Descripción inválida"}), 400
    if not isinstance(unidad_producto, str) or not unidad_producto.strip() or len(unidad_producto.strip()) > 50:
        return jsonify({"error": "Unidad inválida"}), 400
    if estado not in ("Activo", "Inactivo"):
        return jsonify({"error": "Estado inválido"}), 400

    cursor = mysql.connection.cursor()
    sql = "SELECT * FROM producto WHERE id_producto = %s"
    cursor.execute(sql, (id_producto,))
    producto = cursor.fetchone()

    if producto is None:
        cursor.close()
        return jsonify({"error": "Producto no encontrado"}), 404

    sql = "UPDATE producto SET nombre = %s, descripcion = %s, unidad_producto = %s, estado = %s WHERE id_producto = %s"
    cursor.execute(sql, (nombre.strip(), descripcion, unidad_producto.strip(), estado, id_producto))
    mysql.connection.commit()
    cursor.close()

    return jsonify({"mensaje": "Producto actualizado"})


# DELETE /api/productos/<id_producto>
@app.route('/api/productos/<int:id_producto>', methods=['DELETE'])
@jwt_required()
@roles_requeridos('administrador')
def eliminar_producto(id_producto):
    cursor = mysql.connection.cursor()
    sql = "SELECT * FROM producto WHERE id_producto = %s"
    cursor.execute(sql, (id_producto,))
    producto = cursor.fetchone()

    if producto is None:
        cursor.close()
        return jsonify({"error": "Producto no encontrado"}), 404

    sql = "SELECT id_producto FROM receta_detalle WHERE id_producto = %s LIMIT 1"
    cursor.execute(sql, (id_producto,))
    if cursor.fetchone() is not None:
        cursor.close()
        return jsonify({"error": "El producto tiene registros relacionados"}), 409

    sql = "SELECT id_producto FROM lote_produccion WHERE id_producto = %s LIMIT 1"
    cursor.execute(sql, (id_producto,))
    if cursor.fetchone() is not None:
        cursor.close()
        return jsonify({"error": "El producto tiene registros relacionados"}), 409

    sql = "DELETE FROM producto WHERE id_producto = %s"
    cursor.execute(sql, (id_producto,))
    mysql.connection.commit()
    cursor.close()

    return jsonify({"mensaje": "Producto eliminado"})


# GET /api/ingredientes
@app.route('/api/ingredientes', methods=['GET'])
@jwt_required()
@roles_requeridos('administrador', 'produccion', 'consulta')
def listar_ingredientes():
    cursor = mysql.connection.cursor()
    sql = "SELECT * FROM ingrediente ORDER BY id_ingrediente"
    cursor.execute(sql)
    ingredientes = cursor.fetchall()
    cursor.close()
    return jsonify(ingredientes)


# POST /api/ingredientes
@app.route('/api/ingredientes', methods=['POST'])
@jwt_required()
@roles_requeridos('administrador')
def registrar_ingrediente():
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        return jsonify({"error": "Se requiere un objeto JSON"}), 400

    nombre = datos.get('nombre')
    unidad_medida = datos.get('unidad_medida', 'Kilogramos')

    if not isinstance(nombre, str) or not nombre.strip() or len(nombre.strip()) > 100:
        return jsonify({"error": "Nombre obligatorio (máximo 100 caracteres)"}), 400
    if not isinstance(unidad_medida, str) or not unidad_medida.strip() or len(unidad_medida.strip()) > 50:
        return jsonify({"error": "Unidad inválida"}), 400

    cursor = mysql.connection.cursor()
    sql = "INSERT INTO ingrediente (nombre, unidad_medida) VALUES (%s, %s)"
    cursor.execute(sql, (nombre.strip(), unidad_medida.strip()))
    id_ingrediente = cursor.lastrowid
    mysql.connection.commit()
    cursor.close()

    return jsonify({"mensaje": "Ingrediente registrado", "id_ingrediente": id_ingrediente}), 201


# GET /api/ingredientes/<id_ingrediente>
@app.route('/api/ingredientes/<int:id_ingrediente>', methods=['GET'])
@jwt_required()
@roles_requeridos('administrador', 'produccion', 'consulta')
def obtener_ingrediente(id_ingrediente):
    cursor = mysql.connection.cursor()
    sql = "SELECT * FROM ingrediente WHERE id_ingrediente = %s"
    cursor.execute(sql, (id_ingrediente,))
    ingrediente = cursor.fetchone()

    if ingrediente is None:
        cursor.close()
        return jsonify({"error": "Ingrediente no encontrado"}), 404

    cursor.close()
    return jsonify(ingrediente)


# PUT /api/ingredientes/<id_ingrediente>
@app.route('/api/ingredientes/<int:id_ingrediente>', methods=['PUT'])
@jwt_required()
@roles_requeridos('administrador')
def actualizar_ingrediente(id_ingrediente):
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        return jsonify({"error": "Se requiere un objeto JSON"}), 400

    nombre = datos.get('nombre')
    unidad_medida = datos.get('unidad_medida', 'Kilogramos')

    if not isinstance(nombre, str) or not nombre.strip() or len(nombre.strip()) > 100:
        return jsonify({"error": "Nombre obligatorio (máximo 100 caracteres)"}), 400
    if not isinstance(unidad_medida, str) or not unidad_medida.strip() or len(unidad_medida.strip()) > 50:
        return jsonify({"error": "Unidad inválida"}), 400

    cursor = mysql.connection.cursor()
    sql = "SELECT * FROM ingrediente WHERE id_ingrediente = %s"
    cursor.execute(sql, (id_ingrediente,))
    ingrediente = cursor.fetchone()

    if ingrediente is None:
        cursor.close()
        return jsonify({"error": "Ingrediente no encontrado"}), 404

    sql = "UPDATE ingrediente SET nombre = %s, unidad_medida = %s WHERE id_ingrediente = %s"
    cursor.execute(sql, (nombre.strip(), unidad_medida.strip(), id_ingrediente))
    mysql.connection.commit()
    cursor.close()

    return jsonify({"mensaje": "Ingrediente actualizado"})


# DELETE /api/ingredientes/<id_ingrediente>
@app.route('/api/ingredientes/<int:id_ingrediente>', methods=['DELETE'])
@jwt_required()
@roles_requeridos('administrador')
def eliminar_ingrediente(id_ingrediente):
    cursor = mysql.connection.cursor()
    sql = "SELECT * FROM ingrediente WHERE id_ingrediente = %s"
    cursor.execute(sql, (id_ingrediente,))
    ingrediente = cursor.fetchone()

    if ingrediente is None:
        cursor.close()
        return jsonify({"error": "Ingrediente no encontrado"}), 404

    sql = "SELECT id_ingrediente FROM receta_detalle WHERE id_ingrediente = %s LIMIT 1"
    cursor.execute(sql, (id_ingrediente,))
    if cursor.fetchone() is not None:
        cursor.close()
        return jsonify({"error": "El ingrediente tiene registros relacionados"}), 409

    sql = "SELECT id_ingrediente FROM consumo_detalle WHERE id_ingrediente = %s LIMIT 1"
    cursor.execute(sql, (id_ingrediente,))
    if cursor.fetchone() is not None:
        cursor.close()
        return jsonify({"error": "El ingrediente tiene registros relacionados"}), 409

    sql = "DELETE FROM ingrediente WHERE id_ingrediente = %s"
    cursor.execute(sql, (id_ingrediente,))
    mysql.connection.commit()
    cursor.close()

    return jsonify({"mensaje": "Ingrediente eliminado"})


# GET /api/recetas
@app.route('/api/recetas', methods=['GET'])
@jwt_required()
@roles_requeridos('administrador', 'produccion', 'consulta')
def listar_recetas():
    cursor = mysql.connection.cursor()
    sql = """SELECT p.id_producto, p.nombre AS producto,
                    i.id_ingrediente, i.nombre AS ingrediente,
                    i.unidad_medida, r.cantidad_por_unidad
             FROM receta_detalle r
             INNER JOIN producto p ON p.id_producto = r.id_producto
             INNER JOIN ingrediente i ON i.id_ingrediente = r.id_ingrediente
             ORDER BY p.nombre, i.nombre"""
    cursor.execute(sql)
    recetas = cursor.fetchall()
    cursor.close()
    return jsonify(recetas)


# POST /api/recetas
@app.route('/api/recetas', methods=['POST'])
@jwt_required()
@roles_requeridos('administrador')
def registrar_receta():
    datos = request.get_json(silent=True)

    if not isinstance(datos, dict):
        return jsonify({"error": "Se requiere un objeto JSON"}), 400

    id_producto = datos.get('id_producto')
    id_ingrediente = datos.get('id_ingrediente')
    cantidad = datos.get('cantidad_por_unidad')

    if type(id_producto) != int or type(id_ingrediente) != int:
        return jsonify({"error": "Identificadores inválidos"}), 400
    if id_producto <= 0 or id_ingrediente <= 0:
        return jsonify({"error": "Identificadores inválidos"}), 400
    if type(cantidad) not in (int, float):
        return jsonify({"error": "Cantidad inválida"}), 400
    if not 0 < cantidad <= 99999999.99 or round(cantidad, 2) != cantidad:
        return jsonify({"error": "Cantidad positiva con máximo dos decimales"}), 400

    cursor = mysql.connection.cursor()

    sql = "SELECT id_producto FROM producto WHERE id_producto = %s"
    cursor.execute(sql, (id_producto,))
    if cursor.fetchone() is None:
        cursor.close()
        return jsonify({"error": "Producto no encontrado"}), 404

    sql = "SELECT id_ingrediente FROM ingrediente WHERE id_ingrediente = %s"
    cursor.execute(sql, (id_ingrediente,))
    if cursor.fetchone() is None:
        cursor.close()
        return jsonify({"error": "Ingrediente no encontrado"}), 404

    sql = "SELECT * FROM receta_detalle WHERE id_producto = %s AND id_ingrediente = %s"
    cursor.execute(sql, (id_producto, id_ingrediente))
    if cursor.fetchone() is not None:
        cursor.close()
        return jsonify({"error": "El ingrediente ya está registrado en la receta"}), 409

    sql = """INSERT INTO receta_detalle (id_producto, id_ingrediente, cantidad_por_unidad)
             VALUES (%s, %s, %s)"""
    cursor.execute(sql, (id_producto, id_ingrediente, cantidad))
    mysql.connection.commit()
    cursor.close()

    return jsonify({"mensaje": "Receta registrada"}), 201


# GET /api/recetas/<id_producto>/<id_ingrediente>
@app.route('/api/recetas/<int:id_producto>/<int:id_ingrediente>', methods=['GET'])
@jwt_required()
@roles_requeridos('administrador', 'produccion', 'consulta')
def obtener_receta(id_producto, id_ingrediente):
    cursor = mysql.connection.cursor()
    sql = "SELECT * FROM receta_detalle WHERE id_producto = %s AND id_ingrediente = %s"
    cursor.execute(sql, (id_producto, id_ingrediente))
    receta = cursor.fetchone()
    cursor.close()

    if receta is None:
        return jsonify({"error": "Receta no encontrada"}), 404

    return jsonify(receta)


# PUT /api/recetas/<id_producto>/<id_ingrediente>
@app.route('/api/recetas/<int:id_producto>/<int:id_ingrediente>', methods=['PUT'])
@jwt_required()
@roles_requeridos('administrador')
def actualizar_receta(id_producto, id_ingrediente):
    datos = request.get_json(silent=True)

    if not isinstance(datos, dict):
        return jsonify({"error": "Se requiere un objeto JSON"}), 400

    cantidad = datos.get('cantidad_por_unidad')
    if type(cantidad) not in (int, float):
        return jsonify({"error": "Cantidad inválida"}), 400
    if not 0 < cantidad <= 99999999.99 or round(cantidad, 2) != cantidad:
        return jsonify({"error": "Cantidad positiva con máximo dos decimales"}), 400

    cursor = mysql.connection.cursor()
    sql = "SELECT * FROM receta_detalle WHERE id_producto = %s AND id_ingrediente = %s"
    cursor.execute(sql, (id_producto, id_ingrediente))
    if cursor.fetchone() is None:
        cursor.close()
        return jsonify({"error": "Receta no encontrada"}), 404

    sql = """UPDATE receta_detalle SET cantidad_por_unidad = %s
             WHERE id_producto = %s AND id_ingrediente = %s"""
    cursor.execute(sql, (cantidad, id_producto, id_ingrediente))
    mysql.connection.commit()
    cursor.close()

    return jsonify({"mensaje": "Receta actualizada"})


# DELETE /api/recetas/<id_producto>/<id_ingrediente>
@app.route('/api/recetas/<int:id_producto>/<int:id_ingrediente>', methods=['DELETE'])
@jwt_required()
@roles_requeridos('administrador')
def eliminar_receta(id_producto, id_ingrediente):
    cursor = mysql.connection.cursor()
    sql = "SELECT * FROM receta_detalle WHERE id_producto = %s AND id_ingrediente = %s"
    cursor.execute(sql, (id_producto, id_ingrediente))
    if cursor.fetchone() is None:
        cursor.close()
        return jsonify({"error": "Receta no encontrada"}), 404

    sql = "DELETE FROM receta_detalle WHERE id_producto = %s AND id_ingrediente = %s"
    cursor.execute(sql, (id_producto, id_ingrediente))
    mysql.connection.commit()
    cursor.close()

    return jsonify({"mensaje": "Receta eliminada"})


# ---------------------------------------------------------------
# LOTES DE PRODUCCIÓN Y CONSUMO DE INGREDIENTES
# ---------------------------------------------------------------
def leer_fecha(valor, campo="fecha"):
    try:
        fecha = date.fromisoformat(valor)
        if fecha.isoformat() != valor:
            raise ValueError()
        return fecha
    except (TypeError, ValueError):
        raise ValueError(f"{campo}: usa el formato AAAA-MM-DD")


def leer_id(valor, campo):
    if type(valor) != int or valor <= 0:
        raise ValueError(f"{campo} inválido")
    return valor


def datos_lote(datos):
    """Valida fecha y cantidades de un lote (se usa en POST y PUT)."""
    fecha = leer_fecha(datos.get("fecha_produccion"), "fecha_produccion")
    plan = cantidad_produccion(datos.get("cantidad_planificada"))
    producida = cantidad_produccion(datos.get("cantidad_producida"))
    if plan == 0:
        raise ValueError("La cantidad planificada debe ser mayor que cero")
    return fecha, plan, producida


# GET /api/lotes?desde=&hasta=&id_producto=
@app.route('/api/lotes', methods=['GET'])
@jwt_required()
@roles_requeridos('administrador', 'produccion', 'consulta')
def listar_lotes():
    sql = """SELECT l.id_lote, l.id_producto, p.nombre AS producto, p.unidad_producto,
                    l.fecha_produccion, l.cantidad_planificada, l.cantidad_producida,
                    (SELECT COUNT(*) FROM consumo_detalle c WHERE c.id_lote = l.id_lote) AS nro_consumos,
                    ROUND(l.cantidad_producida * 100 / l.cantidad_planificada, 1) AS rendimiento,
                    (SELECT COUNT(*) FROM consumo_detalle c
                     INNER JOIN receta_detalle r ON r.id_producto = l.id_producto
                                                AND r.id_ingrediente = c.id_ingrediente
                     WHERE c.id_lote = l.id_lote
                       AND c.cantidad_consumida > ROUND(r.cantidad_por_unidad * l.cantidad_producida, 2)
                    ) AS con_exceso
             FROM lote_produccion l
             INNER JOIN producto p ON p.id_producto = l.id_producto
             WHERE 1 = 1"""
    valores = []
    try:
        if request.args.get('desde'):
            sql += " AND l.fecha_produccion >= %s"
            valores.append(leer_fecha(request.args['desde'], "desde"))
        if request.args.get('hasta'):
            sql += " AND l.fecha_produccion <= %s"
            valores.append(leer_fecha(request.args['hasta'], "hasta"))
        if request.args.get('id_producto'):
            sql += " AND l.id_producto = %s"
            valores.append(leer_id(int(request.args['id_producto']), "id_producto"))
    except ValueError as error:
        return jsonify({"error": str(error)}), 400
    sql += " ORDER BY l.fecha_produccion DESC, l.id_lote DESC"
    cursor = mysql.connection.cursor()
    cursor.execute(sql, tuple(valores))
    lotes = cursor.fetchall()
    cursor.close()
    return jsonify(lotes)


# GET /api/lotes/<id_lote>
@app.route('/api/lotes/<int:id_lote>', methods=['GET'])
@jwt_required()
@roles_requeridos('administrador', 'produccion', 'consulta')
def obtener_lote(id_lote):
    cursor = mysql.connection.cursor()
    cursor.execute("""SELECT l.*, p.nombre AS producto, p.unidad_producto
                      FROM lote_produccion l
                      INNER JOIN producto p ON p.id_producto = l.id_producto
                      WHERE l.id_lote = %s""", (id_lote,))
    lote = cursor.fetchone()
    cursor.close()
    if lote is None:
        return jsonify({"error": "El lote no existe"}), 404
    return jsonify(lote)


# POST /api/lotes  (solo el lote; para lote + consumos usar POST /api/produccion)
@app.route('/api/lotes', methods=['POST'])
@jwt_required()
@roles_requeridos('administrador', 'produccion')
def registrar_lote():
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        return jsonify({"error": "Se requiere un objeto JSON"}), 400
    try:
        id_producto = leer_id(datos.get('id_producto'), "id_producto")
        fecha, plan, producida = datos_lote(datos)
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    cursor = mysql.connection.cursor()
    cursor.execute("SELECT estado FROM producto WHERE id_producto = %s", (id_producto,))
    producto = cursor.fetchone()
    if producto is None:
        cursor.close()
        return jsonify({"error": "Producto no encontrado"}), 404
    if producto['estado'] != 'Activo':
        cursor.close()
        return jsonify({"error": "El producto está inactivo"}), 409
    cursor.execute("""INSERT INTO lote_produccion
                      (id_producto, fecha_produccion, cantidad_planificada, cantidad_producida)
                      VALUES (%s, %s, %s, %s)""", (id_producto, fecha, plan, producida))
    id_lote = cursor.lastrowid
    mysql.connection.commit()
    cursor.close()
    return jsonify({"mensaje": "Lote de producción registrado", "id_lote": id_lote}), 201


# PUT /api/lotes/<id_lote>  (fecha y cantidades; el producto no cambia porque
# los consumos registrados corresponden a su receta)
@app.route('/api/lotes/<int:id_lote>', methods=['PUT'])
@jwt_required()
@roles_requeridos('administrador', 'produccion')
def actualizar_lote(id_lote):
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        return jsonify({"error": "Se requiere un objeto JSON"}), 400
    try:
        fecha, plan, producida = datos_lote(datos)
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    cursor = mysql.connection.cursor()
    cursor.execute("SELECT id_lote FROM lote_produccion WHERE id_lote = %s", (id_lote,))
    if cursor.fetchone() is None:
        cursor.close()
        return jsonify({"error": "El lote no existe"}), 404
    cursor.execute("""UPDATE lote_produccion
                      SET fecha_produccion = %s, cantidad_planificada = %s, cantidad_producida = %s
                      WHERE id_lote = %s""", (fecha, plan, producida, id_lote))
    mysql.connection.commit()
    cursor.close()
    return jsonify({"mensaje": "Lote actualizado"})


# DELETE /api/lotes/<id_lote>  (borra el lote y sus consumos en una transacción)
@app.route('/api/lotes/<int:id_lote>', methods=['DELETE'])
@jwt_required()
@roles_requeridos('administrador')
def eliminar_lote(id_lote):
    conexion = mysql.connection
    cursor = conexion.cursor()
    try:
        cursor.execute("SELECT id_lote FROM lote_produccion WHERE id_lote = %s FOR UPDATE", (id_lote,))
        if cursor.fetchone() is None:
            conexion.rollback()
            return jsonify({"error": "El lote no existe"}), 404
        cursor.execute("DELETE FROM consumo_detalle WHERE id_lote = %s", (id_lote,))
        consumos = cursor.rowcount
        cursor.execute("DELETE FROM lote_produccion WHERE id_lote = %s", (id_lote,))
        conexion.commit()
    except Exception:
        conexion.rollback()
        raise
    finally:
        cursor.close()
    return jsonify({"mensaje": f"Lote eliminado junto con {consumos} consumos"})


# GET /api/lotes/<id_lote>/consumo  (consumo real frente al previsto por la receta)
@app.route('/api/lotes/<int:id_lote>/consumo', methods=['GET'])
@jwt_required()
@roles_requeridos('administrador', 'produccion', 'consulta')
def consultar_consumo_lote(id_lote):
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT id_lote FROM lote_produccion WHERE id_lote = %s", (id_lote,))
    if cursor.fetchone() is None:
        cursor.close()
        return jsonify({"error": "El lote no existe"}), 404

    sql = """SELECT c.id_consumo, c.id_ingrediente, i.nombre AS ingrediente, i.unidad_medida,
                    c.cantidad_consumida AS cantidad,
                    ROUND(r.cantidad_por_unidad * l.cantidad_producida, 2) AS previsto,
                    ROUND(c.cantidad_consumida - r.cantidad_por_unidad * l.cantidad_producida, 2) AS diferencia
             FROM consumo_detalle c
             INNER JOIN lote_produccion l ON l.id_lote = c.id_lote
             INNER JOIN ingrediente i ON i.id_ingrediente = c.id_ingrediente
             LEFT JOIN receta_detalle r ON r.id_producto = l.id_producto
                                       AND r.id_ingrediente = c.id_ingrediente
             WHERE c.id_lote = %s
             ORDER BY i.nombre"""
    cursor.execute(sql, (id_lote,))
    consumos = cursor.fetchall()
    cursor.close()
    return jsonify(consumos)


# POST /api/lotes/<id_lote>/consumo
@app.route('/api/lotes/<int:id_lote>/consumo', methods=['POST'])
@jwt_required()
@roles_requeridos('administrador', 'produccion')
def registrar_consumo(id_lote):
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        return jsonify({"error": "Se requiere un objeto JSON"}), 400
    try:
        id_ingrediente = leer_id(datos.get('id_ingrediente'), "id_ingrediente")
        cantidad = cantidad_produccion(datos.get('cantidad_consumida'))
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    cursor = mysql.connection.cursor()
    cursor.execute("SELECT id_lote FROM lote_produccion WHERE id_lote = %s", (id_lote,))
    if cursor.fetchone() is None:
        cursor.close()
        return jsonify({"error": "El lote no existe"}), 404
    cursor.execute("SELECT id_ingrediente FROM ingrediente WHERE id_ingrediente = %s", (id_ingrediente,))
    if cursor.fetchone() is None:
        cursor.close()
        return jsonify({"error": "Ingrediente no encontrado"}), 404
    cursor.execute("""SELECT id_consumo FROM consumo_detalle
                      WHERE id_lote = %s AND id_ingrediente = %s""", (id_lote, id_ingrediente))
    if cursor.fetchone() is not None:
        cursor.close()
        return jsonify({"error": "Ese ingrediente ya tiene consumo en el lote; edítalo"}), 409

    cursor.execute("""INSERT INTO consumo_detalle (id_lote, id_ingrediente, cantidad_consumida)
                      VALUES (%s, %s, %s)""", (id_lote, id_ingrediente, cantidad))
    id_consumo = cursor.lastrowid
    mysql.connection.commit()
    cursor.close()
    return jsonify({"mensaje": "Consumo registrado", "id_consumo": id_consumo}), 201


# PUT /api/consumos/<id_consumo>
@app.route('/api/consumos/<int:id_consumo>', methods=['PUT'])
@jwt_required()
@roles_requeridos('administrador', 'produccion')
def actualizar_consumo(id_consumo):
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        return jsonify({"error": "Se requiere un objeto JSON"}), 400
    try:
        cantidad = cantidad_produccion(datos.get('cantidad_consumida'))
    except ValueError as error:
        return jsonify({"error": str(error)}), 400
    cursor = mysql.connection.cursor()
    cursor.execute("UPDATE consumo_detalle SET cantidad_consumida = %s WHERE id_consumo = %s",
                   (cantidad, id_consumo))
    cursor.execute("SELECT id_consumo FROM consumo_detalle WHERE id_consumo = %s", (id_consumo,))
    existe = cursor.fetchone() is not None
    mysql.connection.commit()
    cursor.close()
    if not existe:
        return jsonify({"error": "Consumo no encontrado"}), 404
    return jsonify({"mensaje": "Consumo actualizado"})


# DELETE /api/consumos/<id_consumo>
@app.route('/api/consumos/<int:id_consumo>', methods=['DELETE'])
@jwt_required()
@roles_requeridos('administrador')
def eliminar_consumo(id_consumo):
    cursor = mysql.connection.cursor()
    cursor.execute("DELETE FROM consumo_detalle WHERE id_consumo = %s", (id_consumo,))
    borrados = cursor.rowcount
    mysql.connection.commit()
    cursor.close()
    if not borrados:
        return jsonify({"error": "Consumo no encontrado"}), 404
    return jsonify({"mensaje": "Consumo eliminado"})


# Registro de producción: el lote y sus consumos se guardan juntos.
def cantidad_produccion(valor):
    if valor is None or isinstance(valor, bool) or not isinstance(valor, (int, float, str)):
        raise ValueError("Ingresa cantidades numéricas")
    try:
        cantidad = Decimal(str(valor))
    except InvalidOperation:
        raise ValueError("Ingresa cantidades numéricas")
    if not cantidad.is_finite() or not 0 <= cantidad <= Decimal("99999999.99"):
        raise ValueError("Cantidad fuera de rango")
    if cantidad != cantidad.quantize(Decimal("0.01")):
        raise ValueError("Usa hasta dos decimales")
    return cantidad


@app.route('/api/produccion', methods=['POST'])
@jwt_required()
@roles_requeridos('administrador', 'produccion')
def guardar_produccion():
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        return jsonify({"error": "Se requiere un objeto JSON"}), 400
    try:
        fecha = date.fromisoformat(datos.get("fecha_produccion", ""))
        if fecha.year < 1000:
            raise ValueError("Fecha fuera de rango")
        plan = cantidad_produccion(datos.get("cantidad_planificada"))
        producida = cantidad_produccion(datos.get("cantidad_producida"))
        if plan == 0:
            raise ValueError("La cantidad planificada debe ser mayor que cero")
        producto = datos.get("id_producto")
        if type(producto) != int or producto <= 0:
            raise ValueError("Selecciona un producto válido")
        lineas = datos.get("consumos")
        if not isinstance(lineas, list) or not lineas:
            raise ValueError("Completa los consumos de la receta")
        reales = {}
        tasas = {}
        for linea in lineas:
            if not isinstance(linea, dict):
                raise ValueError("Consumo inválido")
            ingrediente = linea.get("id_ingrediente")
            if type(ingrediente) != int or ingrediente <= 0 or ingrediente in reales:
                raise ValueError("Ingrediente inválido o repetido")
            reales[ingrediente] = cantidad_produccion(linea.get("cantidad_consumida"))
            tasas[ingrediente] = cantidad_produccion(linea.get("cantidad_por_unidad"))
    except (ValueError, TypeError) as error:
        return jsonify({"error": str(error)}), 400

    try:
        lote = guardar_lote_con_consumos(mysql.connection, producto, fecha, plan, producida, reales, tasas)
    except ValueError as error:
        return jsonify({"error": str(error)}), 409
    return jsonify({"id_lote": lote, "mensaje": "Producción registrada"}), 201


# GET /api/reportes/resumen
@app.route('/api/reportes/resumen', methods=['GET'])
@jwt_required()
@roles_requeridos('administrador', 'produccion', 'consulta')
def reporte_resumen():
    # Filtro opcional por periodo: ?desde=AAAA-MM-DD&hasta=AAAA-MM-DD
    filtro, valores = "", []
    try:
        if request.args.get('desde'):
            filtro += " AND l.fecha_produccion >= %s"
            valores.append(leer_fecha(request.args['desde'], "desde"))
        if request.args.get('hasta'):
            filtro += " AND l.fecha_produccion <= %s"
            valores.append(leer_fecha(request.args['hasta'], "hasta"))
    except ValueError as error:
        return jsonify({"error": str(error)}), 400
    if len(valores) == 2 and valores[0] > valores[1]:
        return jsonify({"error": "Desde debe ser anterior o igual a Hasta"}), 400

    cursor = mysql.connection.cursor()
    sql = """SELECT p.nombre AS producto, COUNT(l.id_lote) AS lotes,
                    SUM(l.cantidad_producida) AS total_producido
             FROM lote_produccion l
             INNER JOIN producto p ON p.id_producto = l.id_producto
             WHERE 1 = 1""" + filtro + """
             GROUP BY p.id_producto, p.nombre
             ORDER BY p.nombre"""
    cursor.execute(sql, tuple(valores))
    produccion = cursor.fetchall()

    sql = """SELECT i.nombre AS ingrediente, i.unidad_medida,
                    SUM(c.cantidad_consumida) AS total_consumido
             FROM consumo_detalle c
             INNER JOIN ingrediente i ON i.id_ingrediente = c.id_ingrediente
             INNER JOIN lote_produccion l ON l.id_lote = c.id_lote
             WHERE 1 = 1""" + filtro + """
             GROUP BY i.id_ingrediente, i.nombre, i.unidad_medida
             ORDER BY i.nombre"""
    cursor.execute(sql, tuple(valores))
    consumo = cursor.fetchall()
    cursor.close()

    return jsonify({
        "produccion_por_producto": produccion,
        "consumo_por_ingrediente": consumo
    })


# GET /api/reportes/historial
@app.route('/api/reportes/historial', methods=['GET'])
@jwt_required()
@roles_requeridos('administrador', 'produccion', 'consulta')
def historial_produccion():
    producto = request.args.get('producto')
    fecha = request.args.get('fecha')

    desde = request.args.get('desde')
    hasta = request.args.get('hasta')
    if fecha and (desde or hasta):
        return jsonify({"error": "Elige una fecha exacta o un intervalo"}), 400
    for limite in (fecha, desde, hasta):
        if limite:
            try:
                if date.fromisoformat(limite).isoformat() != limite:
                    raise ValueError()
            except ValueError:
                return jsonify({"error": "Fecha inválida. Usa AAAA-MM-DD"}), 400
    if desde and hasta and desde > hasta:
        return jsonify({"error": "Desde debe ser anterior o igual a Hasta"}), 400

    sql = """SELECT l.id_lote, p.nombre AS producto, l.fecha_produccion,
                    l.cantidad_planificada, l.cantidad_producida
             FROM lote_produccion l
             INNER JOIN producto p ON p.id_producto = l.id_producto
             WHERE 1 = 1"""
    valores = []

    if producto:
        sql += " AND p.nombre LIKE %s"
        valores.append("%" + producto + "%")
    if fecha:
        sql += " AND l.fecha_produccion = %s"
        valores.append(fecha)
    if desde:
        sql += " AND l.fecha_produccion >= %s"
        valores.append(desde)
    if hasta:
        sql += " AND l.fecha_produccion <= %s"
        valores.append(hasta)

    sql += " ORDER BY l.fecha_produccion DESC, l.id_lote DESC"

    cursor = mysql.connection.cursor()
    cursor.execute(sql, tuple(valores))
    lotes = cursor.fetchall()
    cursor.close()

    return jsonify(lotes)


if __name__ == '__main__':
    app.run(debug=os.getenv('FLASK_DEBUG') == '1')
