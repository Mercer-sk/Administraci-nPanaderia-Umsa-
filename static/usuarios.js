const apiUsuarios = "/api/usuarios";
async function cargarUsuarios() {
    const respuesta = await fetch(apiUsuarios, { headers: { Authorization: "Bearer " + sessionStorage.getItem(claveSesion) }, cache: "no-store" });
    if (respuesta.status === 403) { document.getElementById("mensaje").textContent = "Solo un administrador puede gestionar usuarios."; return; }
    if (!respuesta.ok) throw new Error("No se pudieron cargar los usuarios.");
    const usuarios = await respuesta.json();
    const cuerpo = document.getElementById("filas"); cuerpo.replaceChildren();
    for (const usuario of usuarios) {
        const fila = cuerpo.insertRow();
        for (const valor of [usuario.username, usuario.nombre, (usuario.roles || "").replaceAll(",", ", "), usuario.activo ? "Activo" : "Inactivo"]) fila.insertCell().textContent = valor;
        const celda = fila.insertCell();
        const boton = document.createElement("button"); boton.type = "button"; boton.textContent = usuario.activo ? "Desactivar" : "Activar";
        boton.addEventListener("click", () => cambiarEstado(usuario.id_usuario, !usuario.activo)); celda.append(boton);
    }
}
async function cambiarEstado(id, activo) {
    const respuesta = await fetch(`${apiUsuarios}/${id}/activo`, { method: "PATCH", headers: { "Content-Type": "application/json", Authorization: "Bearer " + sessionStorage.getItem(claveSesion) }, body: JSON.stringify({ activo }) });
    const datos = await respuesta.json();
    document.getElementById("mensaje").textContent = datos.mensaje || datos.error || "Error al actualizar la cuenta.";
    if (respuesta.ok) await cargarUsuarios();
}
document.getElementById("form-usuario").addEventListener("submit", async evento => {
    evento.preventDefault(); const boton = document.getElementById("crear"); boton.disabled = true;
    try {
        const respuesta = await fetch(apiUsuarios, { method: "POST", headers: { "Content-Type": "application/json", Authorization: "Bearer " + sessionStorage.getItem(claveSesion) }, body: JSON.stringify({ username: document.getElementById("username").value, nombre: document.getElementById("nombre").value, password: document.getElementById("password").value, rol: document.getElementById("rol").value }) });
        const datos = await respuesta.json(); document.getElementById("mensaje").textContent = datos.mensaje || datos.error || "Error al crear la cuenta.";
        if (respuesta.ok) { evento.target.reset(); await cargarUsuarios(); }
    } catch { document.getElementById("mensaje").textContent = "No se pudo conectar con el servidor."; }
    finally { boton.disabled = false; }
});
cargarUsuarios().catch(error => document.getElementById("mensaje").textContent = error.message);
