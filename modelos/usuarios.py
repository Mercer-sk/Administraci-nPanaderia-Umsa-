from functools import wraps

from flask import jsonify
from flask_jwt_extended import get_jwt_identity
from werkzeug.security import check_password_hash, generate_password_hash


ROLES_VALIDOS = {"administrador", "produccion", "consulta"}


def roles_requeridos(*roles):
    """Comprueba el rol actual en MySQL en cada solicitud protegida."""
    def decorar(vista):
        @wraps(vista)
        def protegida(*args, **kwargs):
            from app import mysql

            cursor = mysql.connection.cursor()
            try:
                cursor.execute(
                    """SELECT u.activo, r.nombre AS rol
                       FROM usuario u
                       JOIN usuario_rol ur ON ur.id_usuario = u.id_usuario
                       JOIN rol r ON r.id_rol = ur.id_rol
                       WHERE u.id_usuario = %s""",
                    (get_jwt_identity(),),
                )
                asignaciones = cursor.fetchall()
            finally:
                cursor.close()
            if not asignaciones or not asignaciones[0]["activo"]:
                return jsonify({"error": "La cuenta está desactivada"}), 401
            if not any(fila["rol"] in roles for fila in asignaciones):
                return jsonify({"error": "No tienes permiso para esta operación"}), 403
            return vista(*args, **kwargs)
        return protegida
    return decorar


def verificar_credenciales(cursor, username, password):
    cursor.execute(
        """SELECT u.id_usuario, u.password_hash
           FROM usuario u WHERE u.username = %s AND u.activo = 1""",
        (username,),
    )
    usuario = cursor.fetchone()
    if not usuario:
        return None

    almacenada = usuario["password_hash"]
    try:
        coincide = check_password_hash(almacenada, password)
    except (TypeError, ValueError):
        coincide = False

    if coincide:
        return usuario["id_usuario"]

    # Compatibilidad de un solo inicio para el primer administrador creado por SQL:
    # al validar la contraseña legible, sustituirla inmediatamente por un hash.
    if almacenada == password:
        cursor.execute(
            "UPDATE usuario SET password_hash = %s WHERE id_usuario = %s",
            (hash_password(password), usuario["id_usuario"]),
        )
        return usuario["id_usuario"]
    return None


def hash_password(password):
    return generate_password_hash(password)
