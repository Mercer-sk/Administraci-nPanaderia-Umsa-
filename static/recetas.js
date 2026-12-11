// Recetas: ingredientes y cantidad por unidad de cada producto (receta_detalle)
const selProducto = document.getElementById("producto");
const selIngrediente = document.getElementById("ingrediente");
const cantidad = document.getElementById("cantidad");
const filas = document.getElementById("filas");
const mensaje = document.getElementById("mensaje");
const detalle = document.getElementById("detalle");
const esAdmin = tieneRol("administrador");
let productos = [], ingredientes = [], recetas = [];

async function cargar() {
    [productos, ingredientes, recetas] = await Promise.all([
        consultarAPI("/api/productos"), consultarAPI("/api/ingredientes"), consultarAPI("/api/recetas")
    ]);
}

function pintar() {
    const id = Number(selProducto.value);
    const producto = productos.find(p => p.id_producto === id);
    detalle.hidden = !producto;
    filas.replaceChildren();
    if (!producto) return;
    document.getElementById("nombre-producto").textContent = producto.nombre;
    const lineas = recetas.filter(r => r.id_producto === id);
    for (const r of lineas) {
        const fila = filas.insertRow();
        fila.insertCell().textContent = r.ingrediente;
        const celdaCantidad = fila.insertCell();
        celdaCantidad.textContent = r.cantidad_por_unidad;
        const necesario = fila.insertCell();
        necesario.className = "fw-bold";
        necesario.textContent = (Number(r.cantidad_por_unidad) * unidades()).toFixed(2);
        fila.insertCell().textContent = r.unidad_medida;
        if (esAdmin) {
            const acciones = fila.insertCell();
            acciones.className = "acciones";
            acciones.append(
                boton("Editar", "secundario", () => editar(r, celdaCantidad, acciones)),
                boton("Quitar", "peligro", () => quitar(r))
            );
        }
    }
    if (!lineas.length) {
        const celda = filas.insertRow().insertCell();
        celda.colSpan = esAdmin ? 5 : 4;
        celda.textContent = "Este producto todavía no tiene ingredientes en su receta.";
    }
    // Solo se ofrecen ingredientes que aún no están en la receta (PK compuesta)
    const usados = new Set(lineas.map(r => r.id_ingrediente));
    selIngrediente.replaceChildren(new Option("Selecciona un ingrediente", ""));
    for (const i of ingredientes.filter(i => !usados.has(i.id_ingrediente))) {
        selIngrediente.add(new Option(i.nombre + " (" + i.unidad_medida + ")", i.id_ingrediente));
    }
}

function editar(receta, celda, acciones) {
    const entrada = document.createElement("input");
    entrada.type = "number"; entrada.min = "0.01"; entrada.step = "0.01"; entrada.max = "99999999.99";
    entrada.value = receta.cantidad_por_unidad;
    entrada.setAttribute("aria-label", "Cantidad de " + receta.ingrediente);
    celda.replaceChildren(entrada);
    entrada.focus();
    acciones.replaceChildren(
        boton("Guardar", "primario", async () => {
            if (!entrada.checkValidity() || entrada.value === "") { entrada.reportValidity(); return; }
            try {
                const r = await enviarAPI(`/api/recetas/${receta.id_producto}/${receta.id_ingrediente}`, "PUT",
                    {cantidad_por_unidad: Number(entrada.value)});
                mensaje.textContent = r.mensaje;
                await recargar();
            } catch (e) { mensaje.textContent = e.message; }
        }),
        boton("Cancelar", "secundario", pintar)
    );
}

async function quitar(receta) {
    if (!confirm(`¿Quitar ${receta.ingrediente} de la receta de ${receta.producto}?`)) return;
    try {
        const r = await enviarAPI(`/api/recetas/${receta.id_producto}/${receta.id_ingrediente}`, "DELETE");
        mensaje.textContent = r.mensaje;
        await recargar();
    } catch (e) { mensaje.textContent = e.message; }
}

async function recargar() {
    recetas = await consultarAPI("/api/recetas");
    pintar();
}

document.getElementById("form-receta").addEventListener("submit", async evento => {
    evento.preventDefault();
    const agregar = document.getElementById("agregar");
    agregar.disabled = true;
    try {
        const r = await enviarAPI("/api/recetas", "POST", {
            id_producto: Number(selProducto.value),
            id_ingrediente: Number(selIngrediente.value),
            cantidad_por_unidad: Number(cantidad.value)
        });
        mensaje.textContent = r.mensaje;
        cantidad.value = "";
        await recargar();
    } catch (e) { mensaje.textContent = e.message; }
    finally { agregar.disabled = false; }
});

// Cantidad necesaria = cantidad por unidad × unidades a producir
function unidades() {
    const valor = Number(document.getElementById("unidades").value);
    return valor > 0 ? valor : 1;
}
document.getElementById("unidades").addEventListener("input", pintar);

selProducto.addEventListener("change", () => { mensaje.textContent = ""; pintar(); });

cargar().then(() => {
    selProducto.add(new Option("Selecciona un producto", ""));
    for (const p of productos) selProducto.add(new Option(p.nombre + (p.estado === "Activo" ? "" : " (inactivo)"), p.id_producto));
    if (productos.length) { selProducto.value = productos[0].id_producto; pintar(); }
}).catch(e => mensaje.textContent = e.message);
