const selector = document.getElementById("lote");
const mensaje = document.getElementById("mensaje");
const detalle = document.getElementById("detalle");
const filas = document.getElementById("filas");
let lotes = [];
let consulta = 0;
async function mostrarLote() {
    const actual = ++consulta;
    const lote = lotes.find(l => String(l.id_lote) === selector.value);
    detalle.hidden = !lote;
    filas.replaceChildren();
    mensaje.textContent = "";
    if (!lote) return;
    document.getElementById("fecha").textContent = fechaCorta(lote.fecha_produccion);
    document.getElementById("plan").textContent = lote.cantidad_planificada;
    document.getElementById("real").textContent = lote.cantidad_producida;
    try {
        const datos = await consultarAPI("/api/lotes/"+lote.id_lote+"/consumo");
        if (actual !== consulta) return;
        for (const c of datos) agregarFila(filas,[c.ingrediente,c.cantidad,c.unidad_medida]);
        mensaje.textContent = datos.length ? "" : "Este lote todavía no tiene consumos registrados.";
    } catch (e) {if (actual === consulta) mensaje.textContent=e.message;}
}
selector.addEventListener("change",mostrarLote);
consultarAPI("/api/lotes").then(datos => {
    lotes=datos;
    selector.add(new Option("Selecciona un lote",""));
    for (const l of datos) selector.add(new Option("Lote "+l.id_lote+" · "+l.producto,l.id_lote));
    const id = new URLSearchParams(location.search).get("id");
    if (datos.some(l => String(l.id_lote)===id)) {selector.value=id; mostrarLote();}
    if (!datos.length) mensaje.textContent="Todavía no hay lotes registrados.";
}).catch(e => mensaje.textContent=e.message);
