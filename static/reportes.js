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
// Totales por producto e ingrediente del mismo período (desde/hasta del formulario)
async function resumen() {
    const params = new URLSearchParams();
    const datosFiltro = new FormData(filtros);
    for (const campo of ["desde", "hasta"]) if (datosFiltro.get(campo)) params.set(campo, datosFiltro.get(campo));
    const estado = document.getElementById("estado-resumen");
    const productos = document.getElementById("productos"), consumos = document.getElementById("consumos");
    productos.replaceChildren(); consumos.replaceChildren(); estado.textContent = "";
    try {
        const r = await consultarAPI("/api/reportes/resumen" + (params.toString() ? "?" + params : ""));
        for (const p of r.produccion_por_producto) agregarFila(productos,[p.producto,p.total_producido]);
        for (const i of r.consumo_por_ingrediente) agregarFila(consumos,[i.ingrediente,i.total_consumido,i.unidad_medida]);
        if (!r.produccion_por_producto.length && !r.consumo_por_ingrediente.length) estado.textContent="No hay producción ni consumos en ese período.";
    } catch (e) { estado.textContent = e.message; }
}
filtros.addEventListener("submit", e => {e.preventDefault(); historial(); resumen();});
historial();
resumen();
