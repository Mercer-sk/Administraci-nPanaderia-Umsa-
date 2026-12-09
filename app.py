import os
from dotenv import load_dotenv
from flask import Flask, request, jsonify
from flask_mysqldb import MySQL
from MySQLdb import IntegrityError
from flask_jwt_extended import JWTManager, create_access_token, jwt_required

load_dotenv(override=True)

app = Flask(__name__)

# Conexion a la BD
app.config['MYSQL_HOST'] = os.getenv('DB_HOST', 'localhost')
app.config['MYSQL_USER'] = os.getenv('DB_USER', 'root')
app.config['MYSQL_PASSWORD'] = os.getenv('DB_PASSWORD', '')
app.config['MYSQL_DB'] = os.getenv('DB_NAME', 'panaderia_db')
app.config['MYSQL_CURSORCLASS'] = 'DictCursor'
app.config['JWT_SECRET_KEY'] = os.getenv('JWT_SECRET_KEY', 'miclavedddddd')

mysql = MySQL(app)
jwt = JWTManager(app)


@app.route('/')
def inicio():
    return jsonify({"mensaje": "API Panaderia funcionando"})


@app.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    username = data['username']
    password = data['password']
    if username == 'admin' and password == '123':
        token = create_access_token(identity=username)
        return jsonify(access_token=token)
    return jsonify({"error": "credenciales incorrectas"}), 401


# Validaciones para productos e ingredientes
def texto_valido(valor, limite):
    return isinstance(valor, str) and bool(valor.strip()) and len(valor.strip()) <= limite


def datos_producto():
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        raise ValueError("Se requiere un objeto JSON")
    nombre = datos.get('nombre')
    descripcion = datos.get('descripcion')
    unidad = datos.get('unidad_producto', 'Unidad')
    estado = datos.get('estado', 'Activo')
    if not texto_valido(nombre, 100):
        raise ValueError("Nombre obligatorio (máximo 100 caracteres)")
    if descripcion is not None and (not isinstance(descripcion, str) or len(descripcion) > 255):
        raise ValueError("Descripción inválida (máximo 255 caracteres)")
    if not texto_valido(unidad, 50):
        raise ValueError("Unidad de producto inválida")
    if estado not in ('Activo', 'Inactivo'):
        raise ValueError("Estado debe ser Activo o Inactivo")
    return nombre.strip(), descripcion, unidad.strip(), estado


def datos_ingrediente():
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        raise ValueError("Se requiere un objeto JSON")
    nombre = datos.get('nombre')
    unidad = datos.get('unidad_medida', 'Kilogramos')
    if not texto_valido(nombre, 100):
        raise ValueError("Nombre obligatorio (máximo 100 caracteres)")
    if not texto_valido(unidad, 50):
        raise ValueError("Unidad de medida inválida")
    return nombre.strip(), unidad.strip()


# GET /api/productos
@app.route('/api/productos', methods=['GET'])
@jwt_required()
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
def registrar_producto():
    try:
        valores = datos_producto()
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    cursor = mysql.connection.cursor()
    try:
        sql = "INSERT INTO producto (nombre, descripcion, unidad_producto, estado) VALUES (%s, %s, %s, %s)"
        cursor.execute(sql, valores)
        id_producto = cursor.lastrowid
        mysql.connection.commit()
        return jsonify({"mensaje": "Producto registrado", "id_producto": id_producto}), 201
    finally:
        cursor.close()


# GET /api/productos/<id_producto>
@app.route('/api/productos/<int:id_producto>', methods=['GET'])
@jwt_required()
def obtener_producto(id_producto):
    cursor = mysql.connection.cursor()
    try:
        cursor.execute("SELECT * FROM producto WHERE id_producto = %s", (id_producto,))
        producto = cursor.fetchone()
        if producto is None:
            return jsonify({"error": "Producto no encontrado"}), 404
        return jsonify(producto)
    finally:
        cursor.close()


# PUT /api/productos/<id_producto>
@app.route('/api/productos/<int:id_producto>', methods=['PUT'])
@jwt_required()
def actualizar_producto(id_producto):
    try:
        valores = datos_producto()
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    cursor = mysql.connection.cursor()
    try:
        cursor.execute("SELECT id_producto FROM producto WHERE id_producto = %s", (id_producto,))
        if cursor.fetchone() is None:
            return jsonify({"error": "Producto no encontrado"}), 404
        sql = """UPDATE producto SET nombre = %s, descripcion = %s,
                 unidad_producto = %s, estado = %s WHERE id_producto = %s"""
        cursor.execute(sql, valores + (id_producto,))
        mysql.connection.commit()
        return jsonify({"mensaje": "Producto actualizado"})
    finally:
        cursor.close()


# DELETE /api/productos/<id_producto>
@app.route('/api/productos/<int:id_producto>', methods=['DELETE'])
@jwt_required()
def eliminar_producto(id_producto):
    cursor = mysql.connection.cursor()
    try:
        cursor.execute("DELETE FROM producto WHERE id_producto = %s", (id_producto,))
        if cursor.rowcount == 0:
            mysql.connection.rollback()
            return jsonify({"error": "Producto no encontrado"}), 404
        mysql.connection.commit()
        return jsonify({"mensaje": "Producto eliminado"})
    except IntegrityError as error:
        mysql.connection.rollback()
        if error.args[0] == 1451:
            return jsonify({"error": "El producto tiene recetas o lotes relacionados"}), 409
        raise
    finally:
        cursor.close()


# GET /api/ingredientes
@app.route('/api/ingredientes', methods=['GET'])
@jwt_required()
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
def registrar_ingrediente():
    try:
        valores = datos_ingrediente()
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    cursor = mysql.connection.cursor()
    try:
        sql = "INSERT INTO ingrediente (nombre, unidad_medida) VALUES (%s, %s)"
        cursor.execute(sql, valores)
        id_ingrediente = cursor.lastrowid
        mysql.connection.commit()
        return jsonify({"mensaje": "Ingrediente registrado", "id_ingrediente": id_ingrediente}), 201
    finally:
        cursor.close()


# GET /api/ingredientes/<id_ingrediente>
@app.route('/api/ingredientes/<int:id_ingrediente>', methods=['GET'])
@jwt_required()
def obtener_ingrediente(id_ingrediente):
    cursor = mysql.connection.cursor()
    try:
        cursor.execute("SELECT * FROM ingrediente WHERE id_ingrediente = %s", (id_ingrediente,))
        ingrediente = cursor.fetchone()
        if ingrediente is None:
            return jsonify({"error": "Ingrediente no encontrado"}), 404
        return jsonify(ingrediente)
    finally:
        cursor.close()


# PUT /api/ingredientes/<id_ingrediente>
@app.route('/api/ingredientes/<int:id_ingrediente>', methods=['PUT'])
@jwt_required()
def actualizar_ingrediente(id_ingrediente):
    try:
        valores = datos_ingrediente()
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    cursor = mysql.connection.cursor()
    try:
        cursor.execute("SELECT id_ingrediente FROM ingrediente WHERE id_ingrediente = %s", (id_ingrediente,))
        if cursor.fetchone() is None:
            return jsonify({"error": "Ingrediente no encontrado"}), 404
        sql = "UPDATE ingrediente SET nombre = %s, unidad_medida = %s WHERE id_ingrediente = %s"
        cursor.execute(sql, valores + (id_ingrediente,))
        mysql.connection.commit()
        return jsonify({"mensaje": "Ingrediente actualizado"})
    finally:
        cursor.close()


# DELETE /api/ingredientes/<id_ingrediente>
@app.route('/api/ingredientes/<int:id_ingrediente>', methods=['DELETE'])
@jwt_required()
def eliminar_ingrediente(id_ingrediente):
    cursor = mysql.connection.cursor()
    try:
        cursor.execute("DELETE FROM ingrediente WHERE id_ingrediente = %s", (id_ingrediente,))
        if cursor.rowcount == 0:
            mysql.connection.rollback()
            return jsonify({"error": "Ingrediente no encontrado"}), 404
        mysql.connection.commit()
        return jsonify({"mensaje": "Ingrediente eliminado"})
    except IntegrityError as error:
        mysql.connection.rollback()
        if error.args[0] == 1451:
            return jsonify({"error": "El ingrediente tiene recetas o consumos relacionados"}), 409
        raise
    finally:
        cursor.close()


# GET /api/recetas
@app.route('/api/recetas', methods=['GET'])
@jwt_required()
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


# GET /api/lotes
@app.route('/api/lotes', methods=['GET'])
@jwt_required()
def listar_lotes():
    cursor = mysql.connection.cursor()
    sql = """SELECT l.id_lote, l.id_producto, p.nombre AS producto,
                    l.fecha_produccion, l.cantidad_planificada, l.cantidad_producida
             FROM lote_produccion l
             INNER JOIN producto p ON p.id_producto = l.id_producto
             ORDER BY l.fecha_produccion DESC, l.id_lote DESC"""
    cursor.execute(sql)
    lotes = cursor.fetchall()
    cursor.close()
    return jsonify(lotes)


# POST /api/lotes
@app.route('/api/lotes', methods=['POST'])
@jwt_required()
def registrar_lote():
    datos = request.get_json(silent=True)

    id_producto = datos.get('id_producto')
    fecha_produccion = datos.get('fecha_produccion')
    cantidad_planificada = datos.get('cantidad_planificada')
    cantidad_producida = datos.get('cantidad_producida')

    cursor = mysql.connection.cursor()
    sql = """INSERT INTO lote_produccion
             (id_producto, fecha_produccion, cantidad_planificada, cantidad_producida)
             VALUES (%s, %s, %s, %s)"""
    cursor.execute(sql, (id_producto, fecha_produccion, cantidad_planificada, cantidad_producida))
    mysql.connection.commit()
    cursor.close()

    return jsonify({"mensaje": "Lote de produccion registrado"}), 201


# POST /api/lotes/<id_lote>/consumo
@app.route('/api/lotes/<int:id_lote>/consumo', methods=['POST'])
@jwt_required()
def registrar_consumo(id_lote):
    datos = request.get_json(silent=True)

    id_ingrediente = datos.get('id_ingrediente')
    cantidad_consumida = datos.get('cantidad_consumida')

    cursor = mysql.connection.cursor()

    sql = "SELECT id_lote FROM lote_produccion WHERE id_lote = %s"
    cursor.execute(sql, (id_lote,))
    lote = cursor.fetchone()

    if lote is None:
        cursor.close()
        return jsonify({"error": "El lote no existe"}), 404

    sql = "INSERT INTO consumo_detalle (id_lote, id_ingrediente, cantidad_consumida) VALUES (%s, %s, %s)"
    cursor.execute(sql, (id_lote, id_ingrediente, cantidad_consumida))
    mysql.connection.commit()
    cursor.close()

    return jsonify({"mensaje": "Consumo registrado"}), 201


# GET /api/reportes/resumen
@app.route('/api/reportes/resumen', methods=['GET'])
@jwt_required()
def reporte_resumen():
    cursor = mysql.connection.cursor()

    sql = """SELECT p.nombre AS producto, SUM(l.cantidad_producida) AS total_producido
             FROM lote_produccion l
             INNER JOIN producto p ON p.id_producto = l.id_producto
             GROUP BY p.id_producto, p.nombre
             ORDER BY p.nombre"""
    cursor.execute(sql)
    produccion = cursor.fetchall()

    sql = """SELECT i.nombre AS ingrediente, i.unidad_medida,
                    SUM(c.cantidad_consumida) AS total_consumido
             FROM consumo_detalle c
             INNER JOIN ingrediente i ON i.id_ingrediente = c.id_ingrediente
             GROUP BY i.id_ingrediente, i.nombre, i.unidad_medida
             ORDER BY i.nombre"""
    cursor.execute(sql)
    consumo = cursor.fetchall()
    cursor.close()

    return jsonify({
        "produccion_por_producto": produccion,
        "consumo_por_ingrediente": consumo
    })


# GET /api/reportes/historial
@app.route('/api/reportes/historial', methods=['GET'])
@jwt_required()
def historial_produccion():
    producto = request.args.get('producto')
    fecha = request.args.get('fecha')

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

    sql += " ORDER BY l.fecha_produccion DESC, l.id_lote DESC"

    cursor = mysql.connection.cursor()
    cursor.execute(sql, tuple(valores))
    lotes = cursor.fetchall()
    cursor.close()

    return jsonify(lotes)


if __name__ == '__main__':
    app.run(debug=True)