const claveSesion = "panaderia.jwt";
function salir() {
    sessionStorage.removeItem(claveSesion);
    location.replace("panaderia.html");
}
function revisarAcceso() {
    const acceso = document.body.dataset.vista === "panaderia";
    if (!acceso && !sessionStorage.getItem(claveSesion)) salir();
    if (acceso && sessionStorage.getItem(claveSesion)) location.replace("catalogo.html");
}
revisarAcceso();
window.addEventListener("pageshow", revisarAcceso);
document.getElementById("salir")?.addEventListener("click", salir);
async function consultarAPI(ruta) {
    const respuesta = await fetch(ruta, {headers:{Authorization:"Bearer "+sessionStorage.getItem(claveSesion)}, cache:"no-store"});
    if ([401,422].includes(respuesta.status)) { salir(); throw new Error("Inicia sesión para continuar."); }
    if (!respuesta.ok) throw new Error("Error al consultar los datos (" + respuesta.status + ").");
    return respuesta.json();
}
function agregarFila(tabla, valores) {
    const fila = tabla.insertRow();
    for (const valor of valores) fila.insertCell().textContent = valor ?? "—";
}
function fechaCorta(valor) {
    const fecha = new Date(valor);
    return Number.isNaN(fecha.getTime()) ? valor : fecha.toLocaleDateString("es-BO", {timeZone:"UTC"});
}
