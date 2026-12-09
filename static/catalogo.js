const buscar = document.getElementById("buscar");
const mensaje = document.getElementById("mensaje");
const filas = document.getElementById("filas");
let productos = [];
function mostrar() {
    const termino = buscar.value.trim().toLocaleLowerCase();
    filas.replaceChildren();
    for (const p of productos.filter(p => p.nombre.toLocaleLowerCase().includes(termino))) {
        agregarFila(filas,[p.id_producto,p.nombre,p.unidad_producto,p.estado]);
    }
    mensaje.textContent = filas.rows.length + " productos";
}
buscar.addEventListener("input",mostrar);
consultarAPI("/api/productos").then(datos => {productos=datos; mostrar();}).catch(error => mensaje.textContent=error.message);
