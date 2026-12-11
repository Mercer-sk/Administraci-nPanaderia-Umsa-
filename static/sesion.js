const claveSesion = "panaderia.jwt";
function salir() {
    sessionStorage.removeItem(claveSesion);
    sessionStorage.removeItem("panaderia.roles");
    location.replace("panaderia.html");
}
function rolesSesion() {
    return JSON.parse(sessionStorage.getItem("panaderia.roles") || "[]");
}
function tieneRol(...permitidos) {
    return rolesSesion().some(rol => permitidos.includes(rol));
}
function mostrarAdministracion() {
    const roles = rolesSesion();
    document.querySelectorAll("[data-solo-admin]").forEach(enlace => {
        enlace.hidden = !roles.includes("administrador");
    });
    // data-roles="administrador,produccion": solo visible para esos roles
    document.querySelectorAll("[data-roles]").forEach(elemento => {
        elemento.hidden = !tieneRol(...elemento.dataset.roles.split(","));
    });
}
function revisarAcceso() {
    const acceso = document.body.dataset.vista === "panaderia";
    if (!acceso && !sessionStorage.getItem(claveSesion)) salir();
    if (acceso && sessionStorage.getItem(claveSesion)) location.replace("catalogo.html");
}
revisarAcceso();
mostrarAdministracion();
window.addEventListener("pageshow", revisarAcceso);
document.getElementById("salir")?.addEventListener("click", salir);
async function consultarAPI(ruta) {
    const respuesta = await fetch(ruta, {headers:{Authorization:"Bearer "+sessionStorage.getItem(claveSesion)}, cache:"no-store"});
    if ([401,422].includes(respuesta.status)) { salir(); throw new Error("Inicia sesión para continuar."); }
    if (!respuesta.ok) throw new Error("Error al consultar los datos (" + respuesta.status + ").");
    return respuesta.json();
}
async function enviarAPI(ruta, metodo, datos) {
    const respuesta = await fetch(ruta, {
        method: metodo,
        headers: {"Content-Type": "application/json", Authorization: "Bearer " + sessionStorage.getItem(claveSesion)},
        body: datos === undefined ? undefined : JSON.stringify(datos)
    });
    if ([401,422].includes(respuesta.status)) { salir(); throw new Error("Inicia sesión para continuar."); }
    const resultado = await respuesta.json().catch(() => ({}));
    if (!respuesta.ok) throw new Error(resultado.error || "No se pudo completar la operación (" + respuesta.status + ").");
    return resultado;
}
function boton(texto, clase, accion) {
    const b = document.createElement("button");
    b.type = "button";
    b.className = clase;
    b.textContent = texto;
    b.addEventListener("click", accion);
    return b;
}
function agregarFila(tabla, valores) {
    const fila = tabla.insertRow();
    for (const valor of valores) fila.insertCell().textContent = valor ?? "—";
}
function fechaCorta(valor) {
    const fecha = new Date(valor);
    return Number.isNaN(fecha.getTime()) ? valor : fecha.toLocaleDateString("es-BO", {timeZone:"UTC"});
}
