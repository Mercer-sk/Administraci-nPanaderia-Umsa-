const formulario = document.getElementById("formulario");
const mensaje = document.getElementById("mensaje");
const filas = document.getElementById("filas");
const acceso = document.getElementById("acceso");
const catalogo = document.getElementById("catalogo");
const entrar = document.getElementById("entrar");

formulario.addEventListener("submit", async function (evento) {
    evento.preventDefault();
    entrar.disabled = true;
    mensaje.textContent = "Ingresando…";
    try {
        const login = await fetch("/login", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({
                username: document.getElementById("usuario").value,
                password: document.getElementById("clave").value
            })
        });
        if (!login.ok) {
            mensaje.textContent = login.status === 401 ? "Revisa tu usuario y contraseña." : "Error al iniciar sesión.";
            return;
        }
        const sesion = await login.json();
        const respuesta = await fetch("/api/productos", {
            headers: {Authorization: "Bearer " + sesion.access_token}
        });
        if (!respuesta.ok) {
            mensaje.textContent = "Error al consultar productos. Vuelve a intentar.";
            return;
        }
        const productos = await respuesta.json();
        filas.replaceChildren();
        for (const producto of productos) {
            const fila = filas.insertRow();
            fila.insertCell().textContent = producto.id_producto;
            fila.insertCell().textContent = producto.nombre;
            fila.insertCell().textContent = producto.unidad_producto;
            fila.insertCell().textContent = producto.estado;
        }
        formulario.reset();
        acceso.hidden = true;
        catalogo.hidden = false;
        mensaje.textContent = productos.length === 0 ? "Todavía no hay productos registrados." : "";
        document.getElementById("salir").focus();
    } catch {
        mensaje.textContent = "No se pudo cargar el catálogo. Comprueba que Flask y MySQL estén activos.";
    } finally {
        entrar.disabled = false;
    }
});

document.getElementById("salir").addEventListener("click", function () {
    filas.replaceChildren();
    catalogo.hidden = true;
    acceso.hidden = false;
    mensaje.textContent = "";
    document.getElementById("usuario").focus();
});
