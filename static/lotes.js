// Lotes de producción y consumo de ingredientes
const tablaLotes = document.getElementById("lotes");
const tablaConsumos = document.getElementById("consumos");
const mensaje = document.getElementById("mensaje");
const mensajeConsumo = document.getElementById("mensaje-consumo");
const editorLote = document.getElementById("editor");
const detalle = document.getElementById("detalle");
const puedeEditar = tieneRol("administrador", "produccion");
const esAdmin = tieneRol("administrador");
let lotes = [], ingredientes = [], loteActual = null, consulta = 0;

// ---------- Listado con filtros ----------
async function cargarLotes() {
    const actual = ++consulta;
    const params = new URLSearchParams();
    const producto = document.getElementById("filtro-producto").value;
    const desde = document.getElementById("filtro-desde").value;
    const hasta = document.getElementById("filtro-hasta").value;
    if (desde && hasta && desde > hasta) { mensaje.textContent = "Desde debe ser anterior o igual a Hasta."; return; }
    if (producto) params.set("id_producto", producto);
    if (desde) params.set("desde", desde);
    if (hasta) params.set("hasta", hasta);
    mensaje.textContent = "Consultando…";
    try {
        const datos = await consultarAPI("/api/lotes" + (params.toString() ? "?" + params : ""));
        if (actual !== consulta) return;
        lotes = datos;
        pintarLotes();
        mensaje.textContent = lotes.length ? lotes.length + " lotes" : "No hay lotes con esos filtros.";
    } catch (e) { if (actual === consulta) mensaje.textContent = e.message; }
}

function pintarLotes() {
    tablaLotes.replaceChildren();
    for (const l of lotes) {
        const fila = tablaLotes.insertRow();
        if (loteActual && loteActual.id_lote === l.id_lote) fila.className = "seleccionada";
        for (const valor of [l.id_lote, l.producto, fechaCorta(l.fecha_produccion), l.cantidad_planificada,
                             l.cantidad_producida + " " + (l.unidad_producto || ""), l.rendimiento + " %"]) {
            fila.insertCell().textContent = valor ?? "—";
        }
        fila.insertCell().append(etiquetaControl(l));
        const acciones = fila.insertCell();
        acciones.className = "acciones";
        acciones.append(boton("Ver consumo", "secundario", () => verConsumo(l)));
        if (puedeEditar) acciones.append(boton("Editar", "secundario", () => abrirEditor(l)));
        if (esAdmin) acciones.append(boton("Eliminar", "peligro", () => eliminarLote(l)));
    }
}

// Etiqueta (badge de Bootstrap) según el consumo del lote frente a la receta
function etiquetaControl(lote) {
    const etiqueta = document.createElement("span");
    if (Number(lote.nro_consumos) === 0) {
        etiqueta.className = "badge rounded-pill text-bg-secondary";
        etiqueta.textContent = "Sin consumos";
    } else if (Number(lote.con_exceso) > 0) {
        etiqueta.className = "badge rounded-pill text-bg-danger";
        etiqueta.textContent = lote.con_exceso + " con exceso";
    } else {
        etiqueta.className = "badge rounded-pill text-bg-success";
        etiqueta.textContent = "Según receta";
    }
    return etiqueta;
}

document.getElementById("filtros").addEventListener("submit", e => { e.preventDefault(); cargarLotes(); });

// ---------- Editar / eliminar lote ----------
function abrirEditor(lote) {
    document.getElementById("editor-id").textContent = "#" + lote.id_lote + " · " + lote.producto;
    document.getElementById("edit-fecha").value = lote.fecha_produccion;
    document.getElementById("edit-plan").value = lote.cantidad_planificada;
    document.getElementById("edit-producida").value = lote.cantidad_producida;
    editorLote.dataset.id = lote.id_lote;
    editorLote.hidden = false;
    editorLote.scrollIntoView({behavior: "smooth", block: "start"});
}

document.getElementById("cancelar-edicion").addEventListener("click", () => { editorLote.hidden = true; });

document.getElementById("form-lote").addEventListener("submit", async evento => {
    evento.preventDefault();
    const id = Number(editorLote.dataset.id);
    try {
        const r = await enviarAPI("/api/lotes/" + id, "PUT", {
            fecha_produccion: document.getElementById("edit-fecha").value,
            cantidad_planificada: document.getElementById("edit-plan").value,
            cantidad_producida: document.getElementById("edit-producida").value
        });
        editorLote.hidden = true;
        await cargarLotes();
        mensaje.textContent = r.mensaje;
        const lote = lotes.find(l => l.id_lote === id);
        if (lote && loteActual && loteActual.id_lote === id) await verConsumo(lote);
    } catch (e) { mensaje.textContent = e.message; }
});

async function eliminarLote(lote) {
    if (!confirm(`¿Eliminar el lote ${lote.id_lote} (${lote.producto}) y todos sus consumos?`)) return;
    try {
        const r = await enviarAPI("/api/lotes/" + lote.id_lote, "DELETE");
        if (loteActual && loteActual.id_lote === lote.id_lote) { loteActual = null; detalle.hidden = true; }
        editorLote.hidden = true;
        await cargarLotes();
        mensaje.textContent = r.mensaje;
    } catch (e) { mensaje.textContent = e.message; }
}

// ---------- Consumo de ingredientes del lote ----------
async function verConsumo(lote) {
    loteActual = lote;
    pintarLotes();
    document.getElementById("detalle-id").textContent = "#" + lote.id_lote;
    document.getElementById("d-producto").textContent = lote.producto;
    document.getElementById("d-fecha").textContent = fechaCorta(lote.fecha_produccion);
    document.getElementById("d-plan").textContent = lote.cantidad_planificada;
    document.getElementById("d-real").textContent = lote.cantidad_producida;
    document.getElementById("d-rendimiento").textContent = lote.rendimiento + " %";
    detalle.hidden = false;
    await cargarConsumos();
    detalle.scrollIntoView({behavior: "smooth", block: "start"});
}

async function cargarConsumos() {
    const id = loteActual.id_lote;
    tablaConsumos.replaceChildren();
    try {
        const consumos = await consultarAPI("/api/lotes/" + id + "/consumo");
        if (!loteActual || loteActual.id_lote !== id) return;
        for (const c of consumos) {
            const fila = tablaConsumos.insertRow();
            fila.insertCell().textContent = c.previsto === null ? c.ingrediente + " (fuera de receta)" : c.ingrediente;
            fila.insertCell().textContent = c.previsto ?? "—";
            const celdaReal = fila.insertCell();
            celdaReal.textContent = c.cantidad;
            const celdaDif = fila.insertCell();
            celdaDif.textContent = c.diferencia ?? "—";
            if (Number(c.diferencia) > 0) celdaDif.className = "exceso";
            fila.insertCell().textContent = c.unidad_medida;
            if (puedeEditar) {
                const acciones = fila.insertCell();
                acciones.className = "acciones";
                acciones.append(boton("Editar", "secundario", () => editarConsumo(c, celdaReal, acciones)));
                if (esAdmin) acciones.append(boton("Eliminar", "peligro", () => eliminarConsumo(c)));
            }
        }
        mensajeConsumo.textContent = consumos.length ? "" : "Este lote todavía no tiene consumos registrados.";
        const usados = new Set(consumos.map(c => c.id_ingrediente));
        const selector = document.getElementById("nuevo-ingrediente");
        selector.replaceChildren(new Option("Selecciona un ingrediente", ""));
        for (const i of ingredientes.filter(i => !usados.has(i.id_ingrediente))) {
            selector.add(new Option(i.nombre + " (" + i.unidad_medida + ")", i.id_ingrediente));
        }
    } catch (e) { mensajeConsumo.textContent = e.message; }
}

function editarConsumo(consumo, celda, acciones) {
    const entrada = document.createElement("input");
    entrada.type = "number"; entrada.min = "0"; entrada.step = "0.01"; entrada.max = "99999999.99";
    entrada.value = consumo.cantidad;
    entrada.setAttribute("aria-label", "Consumo real de " + consumo.ingrediente);
    celda.replaceChildren(entrada);
    entrada.focus();
    acciones.replaceChildren(
        boton("Guardar", "primario", async () => {
            if (!entrada.checkValidity() || entrada.value === "") { entrada.reportValidity(); return; }
            try {
                const r = await enviarAPI("/api/consumos/" + consumo.id_consumo, "PUT", {cantidad_consumida: entrada.value});
                await cargarConsumos();
                mensajeConsumo.textContent = r.mensaje;
            } catch (e) { mensajeConsumo.textContent = e.message; }
        }),
        boton("Cancelar", "secundario", cargarConsumos)
    );
}

async function eliminarConsumo(consumo) {
    if (!confirm(`¿Eliminar el consumo de ${consumo.ingrediente} del lote ${loteActual.id_lote}?`)) return;
    try {
        const r = await enviarAPI("/api/consumos/" + consumo.id_consumo, "DELETE");
        await cargarConsumos();
        await actualizarConteo();
        mensajeConsumo.textContent = r.mensaje;
    } catch (e) { mensajeConsumo.textContent = e.message; }
}

document.getElementById("form-consumo").addEventListener("submit", async evento => {
    evento.preventDefault();
    try {
        const r = await enviarAPI("/api/lotes/" + loteActual.id_lote + "/consumo", "POST", {
            id_ingrediente: Number(document.getElementById("nuevo-ingrediente").value),
            cantidad_consumida: document.getElementById("nueva-cantidad").value
        });
        document.getElementById("nueva-cantidad").value = "";
        await cargarConsumos();
        await actualizarConteo();
        mensajeConsumo.textContent = r.mensaje;
    } catch (e) { mensajeConsumo.textContent = e.message; }
});

async function actualizarConteo() {
    const id = loteActual.id_lote;
    await cargarLotes();
    loteActual = lotes.find(l => l.id_lote === id) || loteActual;
    pintarLotes();
}

// ---------- Inicio ----------
Promise.all([consultarAPI("/api/productos"), consultarAPI("/api/ingredientes")]).then(async ([productos, ings]) => {
    ingredientes = ings;
    const filtro = document.getElementById("filtro-producto");
    for (const p of productos) filtro.add(new Option(p.nombre, p.id_producto));
    await cargarLotes();
    // lotes.html?id=8 (al terminar Registrar producción) abre directamente ese lote
    const id = new URLSearchParams(location.search).get("id");
    const lote = lotes.find(l => String(l.id_lote) === id);
    if (lote) await verConsumo(lote);
}).catch(e => mensaje.textContent = e.message);
