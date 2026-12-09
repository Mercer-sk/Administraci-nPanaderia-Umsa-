def guardar_lote_con_consumos(conexion, producto, fecha, plan, producida, reales, tasas):
    cursor = conexion.cursor()
    try:
        cursor.execute("SELECT estado FROM producto WHERE id_producto = %s FOR UPDATE", (producto,))
        fila = cursor.fetchone()
        if not fila or fila["estado"] != "Activo":
            raise ValueError("Selecciona un producto activo")
        cursor.execute("""SELECT id_ingrediente, cantidad_por_unidad FROM receta_detalle
                          WHERE id_producto = %s FOR UPDATE""", (producto,))
        receta = {r["id_ingrediente"]: r["cantidad_por_unidad"] for r in cursor.fetchall()}
        if receta != tasas:
            raise ValueError("La receta cambió. Carga otra vez el formulario.")
        cursor.execute("""INSERT INTO lote_produccion
                          (id_producto, fecha_produccion, cantidad_planificada, cantidad_producida)
                          VALUES (%s, %s, %s, %s)""", (producto, fecha, plan, producida))
        lote = cursor.lastrowid
        for ingrediente, cantidad in reales.items():
            cursor.execute("""INSERT INTO consumo_detalle (id_lote, id_ingrediente, cantidad_consumida)
                              VALUES (%s, %s, %s)""", (lote, ingrediente, cantidad))
        conexion.commit()
        return lote
    except Exception:
        conexion.rollback()
        raise
    finally:
        cursor.close()
