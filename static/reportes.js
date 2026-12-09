const filtros = document.getElementById("filtros");
const mensaje = document.getElementById("mensaje");
let consulta = 0;
async function historial() {
    const actual = ++consulta;
    const params = new URLSearchParams(new FormData(filtros));
    const filas = document.getElementById("historial");
    filas.replaceChildren();
    if (params.get("desde") && params.get("hasta") && params.get("desde") > params.get("hasta")) {
        mensaje.textContent = "Desde debe ser anterior o igual a Hasta.";
        return;
    }
    mensaje.textContent = "Consultando…";
    try {
        const datos = await consultarAPI("/api/reportes/historial?"+params);
        if (actual !== consulta) return;
        for (const l of datos) agregarFila(filas,[l.id_lote,l.producto,fechaCorta(l.fecha_produccion),l.cantidad_producida]);
        mensaje.textContent = datos.length + " lotes";
    } catch(e) {if(actual === consulta) mensaje.textContent=e.message;}
}
filtros.addEventListener("submit", e => {e.preventDefault(); historial();});
historial();
consultarAPI("/api/reportes/resumen").then(resumen => {
    for (const p of resumen.produccion_por_producto) agregarFila(document.getElementById("productos"),[p.producto,p.total_producido]);
    for (const i of resumen.consumo_por_ingrediente) agregarFila(document.getElementById("consumos"),[i.ingrediente,i.total_consumido,i.unidad_medida]);
    if (!resumen.produccion_por_producto.length && !resumen.consumo_por_ingrediente.length) document.getElementById("estado-resumen").textContent="Todavía no hay producción ni consumos registrados.";
}).catch(e => document.getElementById("estado-resumen").textContent=e.message);
