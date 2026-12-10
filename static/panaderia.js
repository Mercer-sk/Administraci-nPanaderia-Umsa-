document.getElementById("formulario").addEventListener("submit", async function(evento) {
    evento.preventDefault();
    const boton = document.getElementById("entrar");
    const mensaje = document.getElementById("mensaje");
    boton.disabled = true;
    mensaje.textContent = "Ingresando…";
    try {
        const respuesta = await fetch("/login", {method:"POST", headers:{"Content-Type":"application/json"},
            body:JSON.stringify({username:document.getElementById("usuario").value,password:document.getElementById("clave").value})});
        if (!respuesta.ok) throw new Error(respuesta.status === 401 ? "Revisa tu usuario y contraseña." : "No se pudo iniciar sesión.");
        const datos = await respuesta.json();
        sessionStorage.setItem(claveSesion,datos.access_token);
        sessionStorage.setItem("panaderia.roles", JSON.stringify(datos.roles || []));
        location.replace("catalogo.html");
    } catch(error) { mensaje.textContent = error.message; }
    finally { boton.disabled = false; }
});
